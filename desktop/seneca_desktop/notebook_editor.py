"""An isolated, offline CodeMirror editor with a plain Markdown recovery view."""
import base64
import binascii
import json

from PySide6.QtCore import QByteArray, QBuffer, QIODevice, QObject, QTimer, QUrl, Qt, Signal, Slot
from PySide6.QtGui import QColor, QImageReader, QTextCursor
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import QPlainTextEdit, QStackedWidget

from .brain_core import link_index, resolve_link
from .notebook_core import ASSET, NOTE_LIMIT, image_format, note_path
from .web_runtime import AvatarPage, WEB_ROOT, configure_web

ORIGIN = QUrl('seneca://notebook/index.html')
ASSETS = {'/index.html': 'text/html', '/notebook.js': 'application/javascript', '/notebook.css': 'text/css'}


class NotebookPage(AvatarPage):
    origin = ORIGIN


class NotebookBridge(QObject):
    load = Signal(str)
    catalog = Signal(str)
    preview = Signal(bool)
    palette = Signal(str)
    insert = Signal(int, int, int, str, str, str)

    def __init__(self, editor):
        super().__init__(editor)
        self.editor = editor

    @Slot()
    def ready(self):
        self.editor.connect_web()

    @Slot(int, str, int, int)
    def changed(self, epoch, body, start, end):
        if epoch == self.editor.epoch and self.editor.isEnabled() and len(body) <= 500000:
            self.editor.receive(body, start, end)
        elif epoch != self.editor.epoch and len(body) <= 500000:
            self.editor.lateEdit.emit(epoch, body)

    @Slot(int, int, int)
    def selection(self, epoch, start, end):
        if epoch == self.editor.epoch:
            self.editor.select_offsets(start, end)

    @Slot(int, str)
    def follow(self, epoch, title):
        if epoch == self.editor.epoch and len(title) <= 640:
            self.editor.followLink.emit(title)

    @Slot(int, str, int, int)
    def image(self, epoch, encoded, start, end):
        if epoch != self.editor.epoch or not self.editor.isEnabled():
            return
        if not encoded or len(encoded) > 2796204:
            self.editor.status.emit('Paste a PNG, JPEG, WebP or GIF up to 2 MiB.')
            return
        try:
            raw = base64.b64decode(encoded, validate=True)
            kind = image_format(raw)
            buf = QBuffer()
            buf.setData(QByteArray(raw))
            buf.open(QIODevice.OpenModeFlag.ReadOnly)
            reader = QImageReader(buf, kind.encode())
            dimensions = reader.size()
            if (not dimensions.isValid() or dimensions.width() > 6000 or dimensions.height() > 6000
                    or dimensions.width() * dimensions.height() > 16_000_000 or not reader.canRead()):
                raise ValueError('Use a valid image under 16 megapixels.')
        except (binascii.Error, ValueError):
            self.editor.status.emit('This image could not be pasted. Use a supported image under 2 MiB and 16 megapixels.')
            return
        self.editor.imagePaste.emit(raw, start, end)


class NotebookEditor(QStackedWidget):
    textChanged = Signal()
    followLink = Signal(str)
    imagePaste = Signal(bytes, int, int)
    status = Signal(str)
    lateEdit = Signal(int, str)

    def __init__(self):
        super().__init__()
        self.ready = False
        self.live = True
        self.epoch = 0
        self.assets = {}
        self.rows = []
        self.colors = {}
        self.plain = QPlainTextEdit()
        self.plain.setAccessibleName('Plain Markdown editor')
        self.plain.setPlaceholderText('Write in Markdown')
        self.plain.textChanged.connect(self.textChanged)
        self.addWidget(self.plain)
        self.web = None
        self.bridge = NotebookBridge(self)

    def start_web(self):
        if self.web is not None:
            return
        self.web = QWebEngineView(self)
        self.addWidget(self.web)
        page = configure_web(self.web, self.bridge, page_class=NotebookPage, bridge_name='notebook',
                             host='notebook', root=WEB_ROOT / 'notebook', assets=ASSETS, embedded_data=True)
        page.setBackgroundColor(QColor(self.colors.get('paper', '#101722')))
        self.web.setContextMenuPolicy(Qt.ContextMenuPolicy.NoContextMenu)
        self.web.loadFinished.connect(lambda ok: None if ok else self.web_failed())
        self.web.page().renderProcessTerminated.connect(lambda *_: self.web_failed())
        self.web.setUrl(ORIGIN)
        QTimer.singleShot(6000, lambda: None if self.ready else self.web_failed())

    def web_failed(self):
        self.ready = False
        self.setCurrentWidget(self.plain)
        self.status.emit('Live preview is unavailable. Your Markdown can still be edited here.')

    def showEvent(self, event):
        super().showEvent(event)
        self.start_web()

    def connect_web(self):
        self.ready = True
        self.bridge.palette.emit(json.dumps(self.colors))
        self.send_body()
        self.setCurrentWidget(self.web)

    def apply_theme(self, colors):
        self.colors = colors
        if self.web is not None:
            self.web.page().setBackgroundColor(QColor(colors['paper']))
        if self.ready:
            self.bridge.palette.emit(json.dumps(colors))

    def load_note(self, body, assets, enabled):
        self.epoch += 1
        self.setEnabled(enabled)
        self.assets = assets
        self.plain.setPlainText(body)
        self.send_body()

    def update_catalog(self, notes, subject, current):
        notes = list(notes)[:NOTE_LIMIT]
        index = link_index(notes)
        location = next((n.get('folder', '') for n in notes if n['id'] == current), '')
        rows = []
        for note in notes:
            path = note_path(note)
            if note['id'] == current or any(c in path for c in '[]|#'):
                continue
            target = resolve_link(notes, path, subject, index=index, folder=location)
            if target and target['id'] == note['id']:
                rows.append({'label':note['title'], 'folder':note.get('folder', ''), 'path':path})
        self.rows = rows
        if self.ready:
            self.bridge.catalog.emit(json.dumps(rows))

    def send_body(self):
        if not self.ready:
            return
        body = self.toPlainText()
        images = {i: self.data_url(self.assets[i]) for i in set(ASSET.findall(body)) if i in self.assets}
        self.bridge.load.emit(json.dumps({'generation': self.epoch, 'body': body, 'catalog': self.rows,
                                          'attachments': images, 'live': self.live,
                                          'editable': self.isEnabled()}, ensure_ascii=True))

    @staticmethod
    def data_url(asset):
        return f'data:image/{asset["kind"]};base64,{asset["data"]}'

    def toggle_preview(self):
        self.live = not self.live
        self.bridge.preview.emit(self.live)
        return self.live

    def toPlainText(self):
        return self.plain.toPlainText()

    def textCursor(self):
        return self.plain.textCursor()

    def setPlainText(self, body):
        self.plain.setPlainText(body)
        self.send_body()

    def undo(self):
        self.plain.undo()
        self.send_body()

    def select_offsets(self, start, end):
        cursor = self.plain.textCursor()
        if 0 <= start <= end < self.plain.document().characterCount():
            cursor.setPosition(start)
            cursor.setPosition(end, QTextCursor.MoveMode.KeepAnchor)
            self.plain.setTextCursor(cursor)

    def receive(self, body, start, end):
        self.plain.setPlainText(body)
        self.select_offsets(start, end)

    def insert_text(self, start, end, text, asset_id='', asset=None):
        if not 0 <= start <= end < self.plain.document().characterCount():
            return False
        self.select_offsets(start, end)
        cursor = self.plain.textCursor()
        cursor.insertText(text)
        if self.ready:
            self.bridge.insert.emit(self.epoch, start, end, text, asset_id, self.data_url(asset) if asset else '')
        return True
