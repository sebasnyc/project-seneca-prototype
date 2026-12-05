"""Native account controls and background sync scheduling."""
from concurrent.futures import ThreadPoolExecutor
import sys

from PySide6.QtCore import QObject, QTimer, QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QApplication, QInputDialog, QLabel, QLineEdit, QMessageBox, QPushButton

from .account_client import AccountClient, SessionEnded
from .daily_extras import apply_scale
from .sync_store import SyncStore, setting_id
from .study_sync import StudyStore


class AccountController(QObject):
    status = Signal(str)
    scale_changed = Signal(int)
    study_status = Signal(str)
    study_updated = Signal()
    study_owner_changed = Signal()
    key = 'interface_scale'

    def __init__(self, profile):
        super().__init__(profile)
        self.profile = profile
        self.client = AccountClient()
        self.store = None
        self.study = None
        self.worker = ThreadPoolExecutor(max_workers=1)
        self.future = None
        self.owner = None
        self.message = 'Cloud sync is unavailable in this build.'
        self.retry = 5000
        self.poll = QTimer(self, interval=150)
        self.poll.timeout.connect(self.completed)
        self.schedule = QTimer(self, interval=5000)
        self.schedule.timeout.connect(self.sync)
        if not self.client.available:
            return
        try:
            self.client.open_vault()
            self.store = SyncStore(profile.file.root / 'cloud.sqlite3')
            self.study = StudyStore(self.store.path, profile.file.protection)
        except Exception:
            self.message = 'Cloud sync needs a working OS keychain and local storage.'
            return
        self.message = 'Sign in to sync your text size.'
        if self.client.session:
            self.attach()
            self.sync()

    def show(self, message):
        self.message = message
        self.status.emit(message)

    def add_controls(self, layout, window):
        status = QLabel(self.message)
        status.setWordWrap(True)
        self.status.connect(status.setText)
        layout.addWidget(status)
        for title, action in [('Sign in with your browser', self.login), ('Use this device’s original text size', self.import_scale), ('Disconnect this app', self.disconnect)]:
            button = QPushButton(title)
            button.setEnabled(self.store is not None)
            button.clicked.connect(action)
            layout.addWidget(button)
        study = QPushButton('Cloud Study')
        study.clicked.connect(lambda: self.open_study(window))
        layout.addWidget(study)
        phone_sync = QPushButton('Sync with Phone (E2EE Vault)')
        phone_sync.setEnabled(self.store is not None)
        phone_sync.clicked.connect(lambda: self.sync_phone_vault(window))
        layout.addWidget(phone_sync)
        if self.client.site:
            manage = QPushButton('Manage account on the website')
            manage.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(self.client.site).resolved(QUrl('/account'))))
            layout.addWidget(manage)
        layout.addStretch()

    def open_study(self, window):
        if not self.owner or not self.study:
            QMessageBox.information(window, 'Cloud Study', 'Sign in to your Seneca account to use Cloud Study.')
            return
        if not self.study.active(self.owner):
            answer = QMessageBox.question(
                window, 'Enable Cloud Study?',
                'Keep an encrypted offline copy of your shared notes and assignments on this device? '
                'Local study items are only uploaded when you choose to copy and save them.',
            )
            if answer != QMessageBox.StandardButton.Yes:
                return
            try:
                self.study.enable(self.owner)
            except Exception:
                QMessageBox.warning(window, 'Cloud Study', 'This device could not open encrypted study storage.')
                return
        from .study_cloud_window import CloudStudyWindow
        CloudStudyWindow(window, self).exec()

    def login(self):
        if self.owner or self.future or not self.store:
            return
        if QDesktopServices.openUrl(QUrl(self.client.begin())):
            self.show('Finish signing in in your browser.')
        else:
            self.show('Could not open your browser.')

    def callback(self, url):
        if not self.store or self.owner or self.future:
            return
        parameters = self.client.callback(url)
        if parameters:
            self.submit('sign-in', self.client.exchange, *parameters)

    def attach(self):
        self.owner = self.client.session['owner']
        self.set_scale_from_replica()
        self.schedule.start()
        self.show('Connected to your SENECA account.')
        self.profile.account = self

    def disconnect(self):
        if self.future:
            self.show('Wait for the current sync to finish.')
            return
        try:
            self.client.forget()
        except Exception:
            self.show('The OS keychain could not remove your credentials.')
            return
        self.detach()

    def detach(self):
        self.schedule.stop()
        self.owner = None
        self.study_owner_changed.emit()
        self.show('Sign in to sync your text size.')
        self.set_scale_from_replica()

    def import_scale(self):
        if self.owner:
            self.edit(self.key, self.profile.data.get(self.key, 100))
            self.set_scale_from_replica()

    def edit(self, key, value):
        if key != self.key or not self.owner:
            return False
        self.store.set(self.owner, 'settings', setting_id(self.owner, key), {'key': key, 'value': value})
        self.sync()
        return True

    def scale(self):
        if self.owner:
            record = self.store.read(self.owner, 'settings', setting_id(self.owner, self.key))
            return record['value'] if record else 100
        return self.profile.data.get(self.key, 100)

    def set_scale_from_replica(self):
        value = self.scale()
        if QApplication.instance().property('senecaScale') != value:
            apply_scale(value)
        self.scale_changed.emit(value)

    def submit(self, name, action, *arguments):
        self.future = self.worker.submit(action, *arguments)
        self.job = name
        self.poll.start()

    def sync(self):
        if self.owner and not self.future:
            self.submit('sync', self.sync_account, self.owner)

    def sync_account(self, owner):
        self.store.sync(owner, self.client.rpc)
        for entity, record_id, payload in [
            ('profiles', owner, {}),
            ('devices', self.store.device_id(owner), {'label': 'Seneca Desktop', 'platform': sys.platform}),
        ]:
            if self.store.read(owner, entity, record_id) is None:
                self.store.set(owner, entity, record_id, payload)
        self.store.sync(owner, self.client.rpc)
        if self.study and self.study.active(owner):
            return self.study.sync(owner, self.client.rpc)
        return None

    def completed(self):
        if not self.future.done():
            return
        self.poll.stop()
        task, self.future = self.future, None
        try:
            outcomes = task.result()
        except SessionEnded:
            self.disconnect()
            self.show('Your session ended. Sign in again to sync.')
        except Exception:
            self.retry = min(self.retry * 2, 60000)
            self.schedule.setInterval(self.retry)
            self.study_status.emit('Cloud sync paused. Saved edits stay on this device.')
            self.show('Cloud sync paused. Your edits are saved on this device.' if self.owner
                      else 'Sign-in failed. Open your browser to try again.')
        else:
            if self.job == 'sign-in':
                self.attach()
                self.sync()
            else:
                self.retry = 5000
                self.schedule.setInterval(self.retry)
                self.set_scale_from_replica()
                self.show('Text size is up to date.')
                if outcomes is None:
                    return
                self.study_updated.emit()
                if 'conflict' in outcomes:
                    self.study_status.emit('Both edits were kept. The list includes a conflict copy.')
                elif 'delete_skipped' in outcomes:
                    self.study_status.emit('The item changed on another device and was kept.')
                else:
                    self.study_status.emit('Cloud Study is up to date.')

    def sync_phone_vault(self, window):
        if not self.owner or not self.client.session:
            QMessageBox.information(window, 'Phone Sync', 'Sign in to your Seneca account first.')
            return
        passphrase, ok = QInputDialog.getText(
            window,
            'Phone E2EE Sync Vault',
            'Enter your sync passphrase (at least 10 characters; same passphrase as mobile):',
            QLineEdit.EchoMode.Password,
        )
        if not ok or not passphrase:
            return
        try:
            from .phone_sync import PhoneSyncClient
            client = PhoneSyncClient(self.client, device_name='desktop-' + sys.platform)
            key = client.ensure_vault(passphrase)
            ws = (self.profile.data or {}).get('workspace', {})
            records = []
            for subj in ws.get('subjects', []):
                records.append(('subject', subj['id'], {'id': subj['id'], 'name': subj['name']}, None))
            for note in ws.get('brain_notes', []):
                records.append(('note', note['id'], {
                    'id': note['id'],
                    'title': note.get('title', 'Untitled'),
                    'body': note.get('body', ''),
                    'subject': note.get('subject'),
                    'topic': note.get('topic'),
                    'tags': note.get('tags', []),
                    'created_at': note.get('created_at', ''),
                    'updated_at': note.get('updated_at', ''),
                }, note.get('updated_at')))
            for deck in ws.get('decks', []):
                records.append(('deck', deck['id'], {
                    'id': deck['id'],
                    'name': deck.get('name', 'Deck'),
                    'kind': deck.get('kind', 'flashcards'),
                    'items': deck.get('items', []),
                    'subject': deck.get('subject'),
                    'topic': deck.get('topic'),
                    'key_reviewed': bool(deck.get('key_reviewed', False)),
                }, None))
            pushed = client.sync_workspace_records(key, records)
            pulled = client.pull_encrypted(since_seq=0, limit=200)
            QMessageBox.information(
                window,
                'Phone E2EE Sync Complete',
                f'Encrypted & pushed {pushed} record(s); {len(pulled)} encrypted vault record(s) on server.',
            )
        except Exception as exc:
            QMessageBox.warning(window, 'Phone Sync Failed', str(exc))
