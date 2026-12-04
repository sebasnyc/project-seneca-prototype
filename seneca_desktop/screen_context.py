"""A user-triggered screen snapshot, locally cropped and transcribed."""
from .ui import tokens

import shutil
from pathlib import Path

from PySide6.QtCore import QPoint, QRect, QSize, Qt, QProcess, QTimer
from PySide6.QtGui import QGuiApplication, QPainter, QPen, QColor
from PySide6.QtWidgets import (
    QComboBox,QDialog,QFileDialog,QHBoxLayout,QLabel,QPlainTextEdit,QPushButton,
    QSizePolicy,QVBoxLayout,QWidget,
)



class RegionPreview(QWidget):
    def __init__(self):
        super().__init__()
        self.image = None
        self.origin = None
        self.selection = QRect()
        self.setMinimumHeight(250)
        self.setSizePolicy(QSizePolicy.Policy.Expanding,QSizePolicy.Policy.Expanding)
        self.setAccessibleName('Screen snapshot. Drag to select a region or use the whole selected screen.')

    def bounds(self):
        if not self.image:
            return QRect()
        size = self.image.size().scaled(self.size(),Qt.AspectRatioMode.KeepAspectRatio)
        return QRect(QPoint((self.width()-size.width())//2,(self.height()-size.height())//2),size)

    def paintEvent(self,event):
        painter = QPainter(self)
        painter.fillRect(self.rect(),QColor(tokens.CAPTURE_CANVAS))
        if self.image:
            bounds = self.bounds()
            painter.drawPixmap(bounds,self.image)
            if not self.selection.isEmpty():
                painter.setPen(QPen(QColor(tokens.CAPTURE_REGION),2))
                painter.drawRect(self.selection.intersected(bounds))
        else:
            painter.setPen(QColor(tokens.CAPTURE_LABEL))
            painter.drawText(self.rect(),Qt.AlignmentFlag.AlignCenter,'Take a snapshot to select a region')

    def resizeEvent(self,event):
        self.selection = QRect()
        super().resizeEvent(event)

    def mousePressEvent(self,event):
        point = event.position().toPoint()
        if event.button()==Qt.MouseButton.LeftButton and self.bounds().contains(point):
            self.origin = point
            self.selection = QRect()
            self.update()

    def mouseMoveEvent(self,event):
        if self.origin is not None:
            self.selection = QRect(self.origin,event.position().toPoint()).normalized()
            self.update()

    def mouseReleaseEvent(self,event):
        self.origin = None

    def crop(self):
        if not self.image:
            return None
        if self.selection.isEmpty():
            return self.image
        bounds = self.bounds()
        selected = self.selection.intersected(bounds).translated(-bounds.topLeft())
        x_scale,y_scale = self.image.width()/bounds.width(),self.image.height()/bounds.height()
        return self.image.copy(round(selected.x()*x_scale),round(selected.y()*y_scale),
                               max(1,round(selected.width()*x_scale)),max(1,round(selected.height()*y_scale)))


class ScreenContext(QDialog):
    def __init__(self,parent):
        super().__init__(parent)
        self.setWindowTitle('Seneca · Screen context')

        self.resize(800,720)
        self.process = None
        self.snapshot_timer = QTimer(self)
        self.snapshot_timer.setSingleShot(True)
        self.snapshot_timer.timeout.connect(self.take_snapshot)
        self.screens = QGuiApplication.screens()
        self.ocr_program = shutil.which('tesseract') or ''
        layout = QVBoxLayout(self)
        self.status = QLabel('Take one snapshot, drag around the material, then extract text locally. You can edit or discard it before using it.')
        self.status.setWordWrap(True)
        self.status.setTextFormat(Qt.TextFormat.PlainText)
        layout.addWidget(self.status)
        row = QHBoxLayout()
        self.screen = QComboBox()
        self.screen.setAccessibleName('Select a display to capture')
        for index,screen in enumerate(self.screens):
            self.screen.addItem(f'Display {index+1} · {screen.geometry().width()} × {screen.geometry().height()}')
        row.addWidget(self.screen,1)
        for label,action in [('Take snapshot',self.snapshot),('Find Tesseract…',self.choose_engine),('Extract text',self.recognize)]:
            control = QPushButton(label)
            control.clicked.connect(action)
            row.addWidget(control)
        layout.addLayout(row)
        self.preview = RegionPreview()
        layout.addWidget(self.preview,2)
        self.extracted = QPlainTextEdit()
        self.extracted.setAccessibleName('Reviewed text from screen')
        self.extracted.setPlaceholderText('Review extracted text here. You can also paste or type the relevant part manually.')
        layout.addWidget(self.extracted,1)
        row = QHBoxLayout()
        for label,action in [('Use reviewed text',self.finish),('Cancel',self.reject)]:
            control = QPushButton(label)
            control.clicked.connect(action)
            row.addWidget(control)
        layout.addLayout(row)
        self.result_text = ''

    def snapshot(self):
        if not self.screens or self.snapshot_timer.isActive():
            return
        # Hiding a modal QDialog would end exec(). Temporarily make the preview transparent.
        self.setWindowOpacity(0.0)
        self.snapshot_timer.start(350)

    def take_snapshot(self):
        try:
            screen = self.screens[self.screen.currentIndex()]
            # Hide through the compositor before grabbing, then restore for local review.
            pixmap = screen.grabWindow(0)
        except (IndexError,RuntimeError):
            pixmap = None
        self.setWindowOpacity(1.0)
        self.activateWindow()
        if not pixmap or pixmap.isNull():
            self.status.setText('The system blocked the snapshot. Check screen recording permissions and try again, or paste the relevant text.')
            return
        self.preview.image = pixmap
        self.preview.selection = QRect()
        self.preview.update()
        self.status.setText('Drag to select only the relevant area. The preview stays in memory until this window closes.')

    def choose_engine(self):
        file,_ = QFileDialog.getOpenFileName(self,'Choose your local Tesseract executable')
        if file and Path(file).name.casefold() in {'tesseract','tesseract.exe'}:
            self.ocr_program = file
            self.status.setText('Local OCR executable selected for this session.')

    def recognize(self):
        if self.process:
            return
        image = self.preview.crop()
        if not image:
            self.status.setText('Take a snapshot first.')
            return
        if not self.ocr_program:
            self.status.setText('Local OCR needs Tesseract. Select your installed executable, or type or paste the relevant text below.')
            return
        from PySide6.QtCore import QByteArray,QBuffer,QIODevice
        image = image.scaled(QSize(2500,1600),Qt.AspectRatioMode.KeepAspectRatio,Qt.TransformationMode.SmoothTransformation) if image.width()>2500 or image.height()>1600 else image
        data = QByteArray()
        buffer = QBuffer(data)
        buffer.open(QIODevice.OpenModeFlag.WriteOnly)
        if not image.save(buffer,'PNG'):
            self.status.setText('Could not prepare this selection for local OCR.')
            return
        engine = QProcess(self)
        self.process = engine
        engine.started.connect(lambda:(engine.write(data),engine.closeWriteChannel()))
        engine.finished.connect(lambda code,state:self.ocr_done(engine,code))
        engine.errorOccurred.connect(lambda _:self.ocr_done(engine,-1))
        QTimer.singleShot(12000,lambda:engine.kill() if self.process is engine else None)
        engine.start(self.ocr_program,['stdin','stdout','--psm','6'])
        self.status.setText('Extracting text locally…')

    def ocr_done(self,engine,code):
        if self.process is not engine:
            return
        self.process = None
        raw = bytes(engine.readAllStandardOutput()).decode('utf-8',errors='replace').strip()
        engine.deleteLater()
        if code or not raw:
            self.status.setText('No text was extracted. Try a sharper selection or paste text manually.')
        elif len(raw)>6500:
            self.status.setText('The selection contains too much text. Choose a smaller area.')
        else:
            self.extracted.setPlainText(raw)
            self.status.setText('Review the text, including any math or private details, before using it.')

    def finish(self):
        result = self.extracted.toPlainText().strip()
        if not 0<len(result)<=6500:
            self.status.setText('Review 1–6,500 characters of text before adding it.')
            return
        self.result_text = result
        self.accept()

    def done(self, result):
        self.snapshot_timer.stop()
        self.setWindowOpacity(1.0)
        if self.process:
            self.process.kill()
        self.preview.image = None
        self.preview.update()
        super().done(result)
