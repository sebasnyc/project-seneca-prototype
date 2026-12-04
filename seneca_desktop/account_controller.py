"""Native account controls and background sync scheduling."""
from concurrent.futures import ThreadPoolExecutor
import sys

from PySide6.QtCore import QObject, QTimer, QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QApplication, QLabel, QPushButton

from .account_client import AccountClient, SessionEnded
from .daily_extras import apply_scale
from .sync_store import SyncStore, setting_id


class AccountController(QObject):
    status = Signal(str)
    scale_changed = Signal(int)
    key = 'interface_scale'

    def __init__(self, profile):
        super().__init__(profile)
        self.profile = profile
        self.client = AccountClient()
        self.store = None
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

    def add_controls(self, layout):
        status = QLabel(self.message)
        status.setWordWrap(True)
        self.status.connect(status.setText)
        layout.addWidget(status)
        for title, action in [('Sign in with your browser', self.login), ('Use this device’s original text size', self.import_scale), ('Disconnect this app', self.disconnect)]:
            button = QPushButton(title)
            button.setEnabled(self.store is not None)
            button.clicked.connect(action)
            layout.addWidget(button)
        if self.client.site:
            manage = QPushButton('Manage account on the website')
            manage.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(self.client.site).resolved(QUrl('/account'))))
            layout.addWidget(manage)
        layout.addStretch()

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

    def completed(self):
        if not self.future.done():
            return
        self.poll.stop()
        task, self.future = self.future, None
        try:
            task.result()
        except SessionEnded:
            self.disconnect()
            self.show('Your session ended. Sign in again to sync.')
        except Exception:
            self.retry = min(self.retry * 2, 60000)
            self.schedule.setInterval(self.retry)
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
