"""Review feedback locally and open a user-submitted GitHub issue draft."""
from urllib.parse import urlencode
import sys
from PySide6.QtCore import QSize, Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QFileDialog, QLabel, QPlainTextEdit, QPushButton
from . import __version__
from .ui.components import Toast

ISSUE = 'https://github.com/sebasnyc/project-seneca-downloads/issues/new'


def draft_text(message, screenshot=False):
    if not message.strip() or len(message) > 1500:
        raise ValueError('Enter feedback of up to 1,500 characters.')
    body = f'{message.strip()}\n\nSeneca {__version__} · {sys.platform}'
    if screenshot:
        body += '\n\nI saved a screenshot to attach to this draft.'
    return body


class Feedback:
    def __init__(self, owner, layout):
        self.owner = owner
        self.snapshot = None
        self.saved_screenshot = False
        self.editor = QPlainTextEdit()
        self.editor.setAccessibleName('Feedback for Seneca')
        self.editor.setPlaceholderText('What happened, or what would make Seneca better?')
        self.editor.setMaximumHeight(110)
        layout.addWidget(self.editor)
        self.preview = QLabel()
        self.preview.setAccessibleName('Screenshot to review')
        self.preview.hide()
        layout.addWidget(self.preview)
        screenshot = QPushButton('Preview a screenshot of Home')
        screenshot.clicked.connect(self.preview_capture)
        layout.addWidget(screenshot)
        self.save_image = QPushButton('Save screenshot to attach')
        self.save_image.clicked.connect(self.save_screenshot)
        self.save_image.hide()
        layout.addWidget(self.save_image)
        self.status = Toast('')
        layout.addWidget(self.status)
        self.open = QPushButton('Open GitHub issue draft')
        self.open.clicked.connect(self.open_issue)
        layout.addWidget(self.open)

    def preview_capture(self):
        if not self.owner.home or not self.owner.home.isVisible():
            self.status.setText('Open Home before taking its screenshot.')
            return
        self.snapshot = self.owner.home.grab()
        image = self.snapshot.scaled(QSize(340, 200), Qt.AspectRatioMode.KeepAspectRatio,
                                     Qt.TransformationMode.SmoothTransformation)
        self.preview.setPixmap(image)
        self.preview.show()
        self.save_image.show()
        self.saved_screenshot = False

    def save_screenshot(self):
        if self.snapshot is None:
            return
        path, _ = QFileDialog.getSaveFileName(self.editor, 'Save screenshot', 'Seneca-feedback.png', 'PNG (*.png)')
        if path and self.snapshot.save(path, 'PNG'):
            self.saved_screenshot = True
            self.status.setText('Screenshot saved. Attach it in GitHub when the draft opens.')

    def open_issue(self):
        try:
            body = draft_text(self.editor.toPlainText(), self.saved_screenshot)
            url = ISSUE+'?'+urlencode({'title':'Seneca feedback', 'body':body})
            if len(url) > 7500:
                raise ValueError('That text is too long for a browser draft. Shorten it and try again.')
            if QDesktopServices.openUrl(QUrl(url)):
                self.status.setText('Review and submit the draft in GitHub when you’re ready.')
        except ValueError as error:
            self.status.setText(str(error))
