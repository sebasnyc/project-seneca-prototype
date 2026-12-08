"""Settings page: browse, download, install and remove offline textbook packs."""
import hashlib
import os
import shutil
import tempfile
from pathlib import Path

from PySide6.QtCore import QObject, Qt, QUrl, Signal
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkReply, QNetworkRequest
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QComboBox, QHBoxLayout, QLabel, QPushButton,
                               QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget, QHeaderView)

from . import hardware_tier
from .pack_core import CATALOG_URL, MAX_CATALOG, PackLibrary, default_root, parse_catalog, status
from .theme import role
from .update_core import download_url_allowed


class PackDownloads(QObject):
    """One request at a time from the fixed release; manual redirects only to GitHub release hosts."""
    catalogReady = Signal(list)
    packReady = Signal(object, str)
    progress = Signal(str)
    failed = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.manager = QNetworkAccessManager(self)
        self.reply = None
        self.stream = None
        self.folder = None

    @property
    def busy(self):
        return self.reply is not None

    def catalog(self):
        if not self.busy:
            self.body = bytearray()
            self.request(CATALOG_URL, None)

    def download(self, entry):
        if self.busy:
            return
        self.cleanup()
        try:
            self.folder = Path(tempfile.mkdtemp(prefix='seneca-pack-'))
            self.target = self.folder / f'{entry.id}.senecapack'
            self.stream = self.target.open('xb')
        except OSError:
            self.failed.emit('Could not create a temporary download file.')
            return
        self.count, self.digest = 0, hashlib.sha256()
        self.request(entry.url, entry)

    def request(self, url, entry, redirects=0):
        request = QNetworkRequest(QUrl(url))
        request.setAttribute(QNetworkRequest.Attribute.RedirectPolicyAttribute, QNetworkRequest.RedirectPolicy.ManualRedirectPolicy)
        request.setTransferTimeout(30000)
        request.setRawHeader(b'User-Agent', b'Seneca-Packs')
        reply = self.manager.get(request)
        self.reply = reply
        reply.readyRead.connect(lambda: self.read(reply, entry))
        reply.finished.connect(lambda: self.finished(reply, entry, redirects))

    def read(self, reply, entry):
        if reply is not self.reply or reply.attribute(QNetworkRequest.Attribute.HttpStatusCodeAttribute) != 200:
            return
        data = bytes(reply.readAll())
        if entry is None:
            self.body.extend(data)
            if len(self.body) > MAX_CATALOG:
                self.stop('The pack catalog was too large.')
            return
        self.count += len(data)
        if self.count > entry.size:
            self.stop(f'{entry.title} was larger than expected. The download was discarded.')
            return
        try:
            self.stream.write(data)
        except OSError:
            self.stop('Could not save the download.')
            return
        self.digest.update(data)
        self.progress.emit(f'Downloading {entry.title} · {self.count * 100 // entry.size}%')

    def finished(self, reply, entry, redirects):
        if reply is not self.reply:
            reply.deleteLater()
            return
        self.read(reply, entry)
        if reply is not self.reply:
            return
        redirect = reply.attribute(QNetworkRequest.Attribute.RedirectionTargetAttribute)
        code = reply.attribute(QNetworkRequest.Attribute.HttpStatusCodeAttribute)
        error = reply.error()
        self.reply = None
        reply.deleteLater()
        if redirect:
            target = reply.url().resolved(redirect).toString()
            if redirects >= 5 or not download_url_allowed(target):
                self.stop('A download was redirected outside GitHub releases.')
                return
            self.request(target, entry, redirects + 1)
            return
        if error != QNetworkReply.NetworkError.NoError or code != 200:
            self.stop('Could not reach the Seneca pack release. Check your connection and try again.')
            return
        if entry is None:
            try:
                self.catalogReady.emit(parse_catalog(bytes(self.body)))
            except (ValueError, UnicodeDecodeError):
                self.failed.emit('The pack catalog could not be verified.')
            return
        try:
            self.stream.close()
        except OSError:
            self.stop('Could not finish saving the download.')
            return
        self.stream = None
        if self.count != entry.size or self.digest.hexdigest() != entry.sha256:
            self.stop(f'{entry.title} failed its checksum. The download was discarded.')
            return
        self.packReady.emit(entry, str(self.target))

    def cancel(self):
        if self.reply is not None:
            reply, self.reply = self.reply, None
            reply.abort()
            reply.deleteLater()
        self.cleanup()

    def stop(self, message):
        self.cancel()
        self.failed.emit(message)

    def cleanup(self):
        if self.stream is not None:
            try:
                self.stream.close()
            except OSError:
                pass
            self.stream = None
        if self.folder is not None:
            shutil.rmtree(self.folder, ignore_errors=True)
            self.folder = None


class PacksPage(QWidget):
    COLUMNS = ('Pack', 'Subject', 'Size', 'License', 'Status')

    def __init__(self, owner, root=None, parent=None):
        super().__init__(parent)
        self.owner = owner
        self.library = PackLibrary(root or default_root())
        self.entries, self.queue = [], []
        self.downloads = PackDownloads(self)
        self.downloads.catalogReady.connect(self.show_catalog)
        self.downloads.packReady.connect(self.install)
        self.downloads.progress.connect(self.say)
        self.downloads.failed.connect(self.failed)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        profile = getattr(owner, 'profile', None)
        self.enabled = QCheckBox('Use installed textbooks in tutor answers')
        self.enabled.setChecked(not profile or profile.data.get('textbook_packs') is not False)
        self.enabled.setEnabled(profile is not None)
        self.enabled.toggled.connect(lambda value: profile.put('textbook_packs', value) if profile else None)
        layout.addWidget(self.enabled)
        intro = QLabel('Free, openly licensed textbooks from OpenStax, searchable offline. Seneca adds the most relevant '
                       'passages after your own sources and cites them, for example [T1 p.42].')
        intro.setWordWrap(True)
        layout.addWidget(intro)
        memory = hardware_tier.total_memory()
        cpus = os.cpu_count()
        self.tier = QLabel('This computer: ' + hardware_tier.summary(hardware_tier.recommend(memory, cpus), memory, cpus))
        self.tier.setWordWrap(True)
        layout.addWidget(role(self.tier, 'muted'))
        row = QHBoxLayout()
        self.subject = QComboBox()
        self.subject.setAccessibleName('Filter by subject')
        self.subject.addItem('All subjects', None)
        self.subject.currentIndexChanged.connect(self.fill)
        row.addWidget(self.subject, 1)
        self.refresh = QPushButton('Check catalog')
        self.refresh.clicked.connect(self.check)
        row.addWidget(self.refresh)
        layout.addLayout(row)
        self.table = QTableWidget(0, len(self.COLUMNS))
        self.table.setAccessibleName('Textbook packs')
        self.table.setHorizontalHeaderLabels(self.COLUMNS)
        self.table.verticalHeader().hide()
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.table.setMinimumHeight(240)
        self.table.itemSelectionChanged.connect(self.update_buttons)
        layout.addWidget(self.table, 1)
        row = QHBoxLayout()
        self.install_button = role(QPushButton('Install selected'), 'primary')
        self.install_button.clicked.connect(self.install_selected)
        self.remove_button = QPushButton('Remove selected')
        self.remove_button.clicked.connect(self.remove_selected)
        row.addWidget(self.install_button)
        row.addWidget(self.remove_button)
        row.addStretch()
        layout.addLayout(row)
        self.state = QLabel()
        self.state.setWordWrap(True)
        self.state.setTextFormat(Qt.TextFormat.PlainText)
        layout.addWidget(self.state)
        self.fill()
        problems = f' Skipped damaged files: {", ".join(self.library.problems)}.' if self.library.problems else ''
        self.say(f'{len(self.library.packs)} pack(s) installed. Choose Check catalog to see every available textbook.{problems}')

    def say(self, text):
        self.state.setText(text)

    def check(self):
        self.refresh.setEnabled(False)
        self.say('Checking the Seneca pack catalog…')
        self.downloads.catalog()

    def show_catalog(self, entries):
        self.entries = sorted(entries, key=lambda e: (e.subject.casefold(), e.title.casefold()))
        current = self.subject.currentData()
        self.subject.blockSignals(True)
        self.subject.clear()
        self.subject.addItem('All subjects', None)
        for name in sorted({e.subject for e in self.entries}, key=str.casefold):
            self.subject.addItem(name, name)
        self.subject.setCurrentIndex(max(0, self.subject.findData(current)))
        self.subject.blockSignals(False)
        self.refresh.setEnabled(True)
        self.fill()
        self.say(f'{len(self.entries)} textbook packs available · {len(self.library.packs)} installed.')

    def rows(self):
        installed = self.library.installed()
        known = {e.id for e in self.entries}
        rows = [(e, status(e, installed)) for e in self.entries if self.subject.currentData() in (None, e.subject)]
        rows += [(pack, 'Installed') for pack in self.library.packs if pack.id not in known
                 and self.subject.currentData() in (None, pack.subject)]
        return rows

    def fill(self, *_):
        self.table.setRowCount(0)
        for item, state in self.rows():
            size = getattr(item, 'size', None) or item.path.stat().st_size
            licence = getattr(item, 'license', None) or ', '.join(sorted({s['license'] for s in item.sources.values()}))
            books = getattr(item, 'books', None) or tuple(s['title'] for s in item.sources.values())
            row = self.table.rowCount()
            self.table.insertRow(row)
            for column, text in enumerate((item.title, item.subject, f'{size / 1048576:.1f} MB', licence, state)):
                cell = QTableWidgetItem(text)
                cell.setData(Qt.ItemDataRole.UserRole, item.id)
                cell.setToolTip('\n'.join(books))
                self.table.setItem(row, column, cell)
        self.update_buttons()

    def selected(self):
        ids = {self.table.item(i.row(), 0).data(Qt.ItemDataRole.UserRole) for i in self.table.selectedIndexes()}
        return [(item, state) for item, state in self.rows() if item.id in ids]

    def update_buttons(self):
        chosen = self.selected()
        idle = not self.downloads.busy and not self.queue
        self.install_button.setEnabled(idle and any(state != 'Installed' for _, state in chosen))
        self.remove_button.setEnabled(idle and any(state != 'Available' for _, state in chosen))

    def install_selected(self):
        self.queue = [item for item, state in self.selected() if state != 'Installed' and hasattr(item, 'url')]
        self.next()

    def next(self):
        if self.queue:
            self.downloads.download(self.queue.pop(0))
        self.update_buttons()

    def install(self, entry, path):
        self.refresh_tutor()  # Windows cannot replace a pack file the tutor still has open
        try:
            self.library.install(path, replace=True)
            self.say(f'Installed {entry.title}.')
        except (OSError, ValueError) as error:
            self.say(f'{entry.title} could not be installed: {error}')
            self.queue.clear()
        finally:
            self.downloads.cleanup()
        self.fill()
        self.next()

    def remove_selected(self):
        self.refresh_tutor()
        names = []
        for item, state in self.selected():
            if state != 'Available':
                try:
                    self.library.remove(item.id)
                    names.append(item.title)
                except (OSError, ValueError) as error:
                    self.say(f'{item.title} could not be removed: {error}')
                    return
        self.fill()
        self.say('Removed ' + ', '.join(names) + '.' if names else 'Nothing to remove.')

    def failed(self, message):
        self.queue.clear()
        self.refresh.setEnabled(True)
        self.say(message)
        self.update_buttons()

    def refresh_tutor(self):
        """Release the tutor's pack handles; it reopens the library on its next request."""
        study = getattr(self.owner, 'study', None)
        if study is not None and getattr(study, 'packs', None) is not None:
            study.packs.close()
            study.packs = None

    def shutdown(self):
        self.queue.clear()
        self.downloads.cancel()
        self.library.close()
