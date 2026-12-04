"""An explicit, local capture strip and dismissible save receipt."""
from base64 import b64encode
from datetime import datetime
from pathlib import Path
import shutil
from PySide6.QtCore import QByteArray, QBuffer, QIODevice, QProcess, QRect, QSize, Qt, QTimer
from PySide6.QtGui import QCursor, QGuiApplication, QImageReader, QPixmap
from PySide6.QtWidgets import (QApplication, QDialog, QFileDialog, QHBoxLayout,
                               QLabel, QLineEdit, QMenu, QPlainTextEdit, QPushButton, QTextEdit, QToolButton)
from .brain_core import has_title, stamp
from .capture_core import (IMAGE_BYTES, IMAGE_DIMENSION, capture_image_bytes,
                           capture_subject, note_from_capture)
from .screen_context import RegionPreview
from .geometry import Rect, clamp_position
from .theme import role
from .ui.components import Toast, panel_layout


def selected_text():
    widget = QApplication.focusWidget()
    if isinstance(widget, QLineEdit) and widget.echoMode() == QLineEdit.EchoMode.Normal:
        return widget.selectedText()
    if isinstance(widget, (QPlainTextEdit, QTextEdit)):
        if hasattr(widget, 'math_images'):
            data = widget.createMimeDataFromSelection()
            return data.text() if data else ''
        return widget.textCursor().selectedText().replace('\u2029', '\n')
    return ''


def capture_image(pixmap):
    image = pixmap.toImage()
    size = QSize(IMAGE_DIMENSION, IMAGE_DIMENSION)
    if image.width() > size.width() or image.height() > size.height():
        image = image.scaled(size, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
    for quality in (90, 77, 60, 40):
        buffer = QBuffer()
        buffer.open(QIODevice.OpenModeFlag.WriteOnly)
        if image.save(buffer, 'JPEG', quality) and buffer.size() <= IMAGE_BYTES:
            return b64encode(bytes(buffer.data())).decode('ascii')
    raise ValueError('This image exceeds the attachment limit. Select a smaller region.')


def decode_capture_image(encoded):
    try:
        raw = capture_image_bytes(encoded)
    except ValueError:
        return QPixmap()
    buffer = QBuffer()
    buffer.setData(QByteArray(raw))
    buffer.open(QIODevice.OpenModeFlag.ReadOnly)
    reader = QImageReader(buffer, QByteArray(b'jpeg'))
    size = reader.size()
    if not size.isValid() or max(size.width(), size.height()) > IMAGE_DIMENSION:
        return QPixmap()
    return QPixmap.fromImage(reader.read())


class CaptureRegion(RegionPreview):
    def __init__(self, save, cancel):
        super().__init__()
        self.save = save
        self.cancel = cancel
        self.setAccessibleName('Drag on the screen snapshot to save a region')
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

    def mouseReleaseEvent(self, event):
        if self.origin is not None and event.button() == Qt.MouseButton.LeftButton:
            self.selection = QRect(self.origin, event.position().toPoint()).normalized()
            if self.selection.width() >= 4 and self.selection.height() >= 4:
                self.save(self.crop())
        super().mouseReleaseEvent(event)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self.cancel()
        else:
            super().keyPressEvent(event)


class CaptureStrip(QDialog):
    def __init__(self, owner):
        super().__init__(owner, Qt.WindowType.Tool | Qt.WindowType.WindowStaysOnTopHint)
        self.owner = owner
        self.selection = ''
        self.last = None
        self.screen_pending = False
        self.ocr_job = None
        self.screen = None
        self.setWindowTitle('Seneca · Capture')
        layout = panel_layout(self, compact=True)
        self.field = QLineEdit()
        self.field.setMaxLength(40000)
        self.field.setPlaceholderText('Capture a line…')
        self.field.setAccessibleName('Text to capture')
        self.field.returnPressed.connect(self.capture_line)
        layout.addWidget(self.field)

        for actions in (
            [('Save line', self.capture_line), ('Selection', self.capture_selection), ('Clipboard', self.capture_clipboard)],
            [('Screenshot region', self.capture_region), ('Photo/file', self.capture_file)],
        ):
            row = QHBoxLayout()
            for label, action in actions:
                button = QPushButton(label)
                button.setAutoDefault(False)
                button.clicked.connect(action)
                row.addWidget(button)
                if label == 'Save line':
                    role(button, 'primary')
            row.addStretch()
            layout.addLayout(row)

        self.preview = CaptureRegion(self.save_region, self.clear_region)
        self.preview.hide()
        layout.addWidget(self.preview, 1)
        self.cancel_region = QPushButton('Cancel region')
        self.cancel_region.clicked.connect(self.clear_region)
        self.cancel_region.hide()
        layout.addWidget(self.cancel_region)

        self.status = Toast('')
        layout.addWidget(self.status)
        flags = Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint
        self.receipt = QDialog(owner, flags)
        self.receipt.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.receipt.setWindowTitle('Capture saved')
        receipt_layout = panel_layout(self.receipt, compact=True)
        heading = QHBoxLayout()
        self.receipt_status = role(QLabel(), 'reading')
        self.receipt_status.setTextFormat(Qt.TextFormat.PlainText)
        self.receipt_status.setWordWrap(True)
        self.receipt_status.setMinimumWidth(160)
        self.receipt_status.setMaximumWidth(240)
        heading.addWidget(self.receipt_status, 1)
        self.undo_button = QPushButton('Undo')
        self.undo_button.clicked.connect(self.undo_capture)
        heading.addWidget(self.undo_button)
        more = QToolButton()
        more.setText('More')
        more.setAccessibleName('More capture actions')
        more.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self.receipt_menu = QMenu(more)
        self.receipt_menu.addAction('Open note', self.open_note)
        self.move_menu = self.receipt_menu.addMenu('Move to')
        more.setMenu(self.receipt_menu)
        heading.addWidget(more)
        close = QPushButton('×')
        close.setAccessibleName('Dismiss capture receipt')
        close.setFixedWidth(32)
        close.clicked.connect(self.receipt.hide)
        heading.addWidget(close)
        receipt_layout.addLayout(heading)
        self.receipt_timer = QTimer(self)
        self.receipt_timer.setSingleShot(True)
        self.receipt_timer.timeout.connect(self.expire_receipt)

    @property
    def data(self):
        return self.owner.workspace().data

    def fit_to_screen(self, widget, point):
        screen = self.screen if self.screen in QGuiApplication.screens() else QGuiApplication.screenAt(point)
        screen = screen or QGuiApplication.primaryScreen()
        if screen is not None:
            work = screen.availableGeometry()
            area = Rect(work.left(), work.top(), work.width(), work.height())
            frame = widget.frameGeometry()
            widget.move(*clamp_position(point.x(), point.y(), frame.width(), frame.height(), area))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self.isVisible():
            QTimer.singleShot(0, lambda: self.fit_to_screen(self, self.frameGeometry().topLeft()))

    def expire_receipt(self):
        if self.receipt.underMouse() or self.receipt.isActiveWindow() or self.receipt_menu.isVisible():
            self.receipt_timer.start(3000)
        else:
            self.receipt.hide()

    def open_at_cursor(self, selection):
        self.receipt.hide()
        self.selection = selection
        cursor = QCursor.pos()
        self.screen = QGuiApplication.screenAt(cursor) or QGuiApplication.primaryScreen()
        self.status.setText('')
        self.adjustSize()
        self.show()
        self.fit_to_screen(self, cursor)
        self.raise_()
        self.activateWindow()
        self.field.setFocus()

    def capture_line(self):
        self.save(text=self.field.text())

    def capture_selection(self):
        text = self.selection
        if not text and QApplication.clipboard().supportsSelection():
            from PySide6.QtGui import QClipboard
            text = QApplication.clipboard().text(QClipboard.Mode.Selection)
        if text:
            self.save(text=text)
        else:
            self.status.setText('Select text in Seneca or copy text in another app and choose Clipboard.')

    def capture_clipboard(self):
        clipboard = QApplication.clipboard()
        text = clipboard.text()
        if text:
            self.save(text=text)
        elif clipboard.mimeData().hasImage():
            try:
                self.save(image=capture_image(clipboard.pixmap()))
            except ValueError as error:
                self.status.setText(str(error))
        else:
            self.status.setText('Copy text or an image first.')

    def capture_file(self):
        path, _ = QFileDialog.getOpenFileName(self, 'Capture a photo or text file', '',
                                              'Images and text (*.png *.jpg *.jpeg *.webp *.bmp *.txt *.md)')
        if not path:
            return
        file = Path(path)
        try:
            if not file.is_file():
                raise ValueError('Choose a local photo or text file.')
            if file.suffix.lower() in {'.txt', '.md'}:
                with file.open('rb') as stream:
                    body = stream.read(160001)
                if len(body) > 160000:
                    raise ValueError('Choose a text file of at most 40,000 characters.')
                self.save(text=body.decode('utf-8-sig'))
                return
            if file.stat().st_size > 60*1024*1024:
                raise ValueError('Choose a photo smaller than 60 MB.')
            reader = QImageReader(path)
            reader.setAutoTransform(True)
            size = reader.size()
            if not size.isValid() or size.width()*size.height() > 60000000:
                raise ValueError('That image cannot be opened at this size.')
            if max(size.width(), size.height()) > IMAGE_DIMENSION:
                reader.setScaledSize(size.scaled(QSize(IMAGE_DIMENSION, IMAGE_DIMENSION), Qt.AspectRatioMode.KeepAspectRatio))
            image = reader.read()
            if image.isNull():
                raise ValueError('That image could not be opened.')
            self.save(image=capture_image(QPixmap.fromImage(image)))
        except (OSError, ValueError) as error:
            self.status.setText(str(error))

    def capture_region(self):
        if self.screen_pending or self.screen not in QGuiApplication.screens():
            return
        self.screen_pending = True
        self.hide()
        QTimer.singleShot(160, self.grab_screen)

    def grab_screen(self):
        if not self.screen_pending:
            return
        self.screen_pending = False
        # The full image is temporary. Only an explicitly dragged region is saved.
        pixmap = self.screen.grabWindow(0) if self.screen in QGuiApplication.screens() else None
        self.show()
        self.raise_()
        self.activateWindow()
        if pixmap is None or pixmap.isNull():
            self.status.setText('Screen capture is unavailable. Check screen recording access for Seneca.')
            return
        self.preview.image = pixmap
        self.preview.show()
        self.cancel_region.show()
        work = self.screen.availableGeometry()
        self.resize(min(860, work.width()-24), min(650, work.height()-95))
        self.move(work.center().x()-self.width()//2, work.top()+min(65, work.height()//10))
        self.fit_to_screen(self, self.frameGeometry().topLeft())
        self.preview.setFocus()
        self.status.setText('Drag over the part to save. Esc cancels.')

    def save_region(self, pixmap):
        self.clear_region()
        try:
            self.save(image=capture_image(pixmap))
        except ValueError as error:
            self.status.setText(str(error))

    def clear_region(self):
        self.preview.image = None
        self.preview.selection = QRect()
        self.preview.origin = None
        self.preview.hide()
        self.cancel_region.hide()
        self.status.setText('')
        self.adjustSize()

    def persist(self):
        self.owner.profile.put('workspace', self.data)
        if self.owner.profile.flush():
            return True
        self.set_status('Couldn’t save. ' + self.owner.profile.message)
        return False

    def save(self, *, text='', image=None):
        if not self.owner.profile:
            self.status.setText('A protected local profile is required to save captures.')
            return
        now = datetime.now().astimezone()
        profile_data = self.owner.profile.data
        chat_class = self.owner.study.subject_id if self.owner.study else profile_data.get('study', {}).get('subject_id')
        recent = [profile_data.get('active_course'), chat_class]
        if profile_data.get('last_study_place') == 'conversation':
            recent.reverse()
        subject = capture_subject(self.data, now, recent)
        try:
            note = note_from_capture(self.data, now, subject, text, image)
        except ValueError as error:
            self.status.setText(str(error))
            return
        if not self.persist():
            self.data['brain_notes'].remove(note)
            return
        self.last = note.copy()
        self.owner.usage.record('captures')
        self.field.clear()
        self.selection = ''
        anchor = self.frameGeometry().topLeft()
        self.hide()
        self.refresh_receipt(note)
        self.receipt.adjustSize()
        self.fit_to_screen(self.receipt, anchor)
        self.receipt.show()
        self.receipt_timer.start(10000)
        if image:
            self.scan_text(note, image)

    def scan_text(self, note, image):
        executable = shutil.which('tesseract')
        if not executable or self.ocr_job is not None:
            return
        process = QProcess(self)
        self.ocr_job = process
        started_with = note['body']

        def load_input():
            process.write(capture_image_bytes(image))
            process.closeWriteChannel()

        def done(code, *_):
            text = bytes(process.readAllStandardOutput())[:160000].decode('utf-8', 'replace').strip()[:40000]
            self.ocr_job = None
            process.deleteLater()
            if code or not text or note not in self.data.get('brain_notes', []) or note['body'] != started_with:
                return
            previous = note.copy()
            note.update(body=text, updated_at=stamp())
            note['original'] = {**note['original'], 'body': text}
            if not self.persist():
                note.update(previous)
                return
            if previous == self.last:
                self.last = note.copy()
                self.refresh_receipt(note, 'Saved with text')

        def failed(error):
            if error == QProcess.ProcessError.FailedToStart:
                self.ocr_job = None
                process.deleteLater()

        timeout = QTimer(process)
        timeout.setSingleShot(True)
        timeout.timeout.connect(process.kill)
        timeout.start(12000)
        process.started.connect(load_input)
        process.finished.connect(done)
        process.errorOccurred.connect(failed)
        process.start(executable, ['stdin', 'stdout', '--psm', '6'])

    def refresh_receipt(self, note, message='Saved'):
        self.move_menu.clear()
        subject = note.get('subject')
        name = 'Inbox'
        options = [(None, name)] + [(course['id'], course['name']) for course in self.data['subjects']]
        for identity, title in options:
            if identity == subject:
                name = title
            action = self.move_menu.addAction(title.replace('&', '&&'))
            action.setEnabled(identity != subject)
            action.triggered.connect(lambda _checked, identity=identity: self.move_capture(identity))
        self.receipt_status.setText(f'{message} to {name}')
        if self.receipt.isVisible():
            self.receipt.adjustSize()
            self.fit_to_screen(self.receipt, self.receipt.frameGeometry().topLeft())
        if self.owner.brain and self.owner.brain.isVisible():
            self.owner.brain.refresh_list()
        if self.owner.today and self.owner.today.isVisible():
            self.owner.today.refresh()

    def set_status(self, message):
        label = self.receipt_status if self.receipt.isVisible() else self.status
        label.setText(message)
        if self.receipt.isVisible():
            self.receipt.adjustSize()
            self.fit_to_screen(self.receipt, self.receipt.frameGeometry().topLeft())

    def last_note(self):
        note = next((note for note in self.data.get('brain_notes', []) if self.last and note['id'] == self.last['id']), None)
        return note

    def move_capture(self, subject):
        note = self.last_note()
        if note is None:
            return
        if subject == note.get('subject'):
            return
        if any(other is not note and other.get('subject') == subject and has_title(other, note['title'])
               for other in self.data['brain_notes']):
            self.set_status('A note in that class already has this title. Use Open note to rename it first.')
            return
        previous = note.copy()
        note.update(subject=subject, topic=None, updated_at=stamp())
        if not self.persist():
            note.update(previous)
            return
        if previous == self.last:
            self.last = note.copy()
        self.refresh_receipt(note, 'Moved')

    def undo_capture(self):
        note = self.last_note()
        if note is None:
            return
        identity = note['id']
        if (note != self.last or identity in self.data.get('brain_note_drafts', {})
                or any(identity in (link['from_id'], link['to_id']) for link in self.data.get('knowledge_links', []))):
            self.set_status('This capture has changed. Open it to review the note.')
            return
        notes = self.data['brain_notes']
        index = notes.index(note)
        notes.remove(note)
        if not self.persist():
            notes.insert(index, note)
            return
        self.last = None
        self.receipt.hide()
        if self.owner.brain and self.owner.brain.isVisible():
            self.owner.brain.refresh_list()
        if self.owner.today and self.owner.today.isVisible():
            self.owner.today.refresh()

    def open_note(self):
        note = self.last_note()
        if note:
            self.close()
            self.owner.open_brain(note.get('subject'))
            self.owner.brain.open_note(note['id'])

    def closeEvent(self, event):
        self.selection = ''
        self.screen_pending = False
        self.clear_region()
        self.last = None
        self.receipt.hide()
        super().closeEvent(event)
