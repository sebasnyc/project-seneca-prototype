"""Native controls and a local, non-activating companion speech bubble."""
from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QColor, QPainter, QPen, QPolygon
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from .geometry import Rect, companion_bubble_position
from .ui import tokens


def outline(widget, pen, fill):
    w, h = widget.width() - 2, widget.height() - 2
    painter = QPainter(widget)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(QPen(QColor(pen), 2 if widget.hasFocus() else 1))
    painter.setBrush(QColor(fill))
    painter.drawPolygon(QPolygon([
        QPoint(1, 1), QPoint(w - 7, 1), QPoint(w, 8),
        QPoint(w, h), QPoint(8, h), QPoint(1, h - 7),
    ]))
    return painter


class HudButton(QPushButton):
    def paintEvent(self, event):
        fill = tokens.GOLD if self.isDown() else tokens.NIGHT_SELECT if self.underMouse() else tokens.NIGHT
        painter = outline(self, tokens.GOLD if self.isEnabled() else tokens.NIGHT_LINE, fill)
        painter.setPen(QColor(tokens.ON_ACCENT if self.isDown() else
                              tokens.NIGHT_INK if self.isEnabled() else tokens.MUTED))
        painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, self.text())
        painter.end()


class CompanionHud(QWidget):
    def __init__(self, owner):
        super().__init__(owner)
        self.setFixedHeight(40)
        row = QHBoxLayout(self)
        row.setContentsMargins(6, 0, 6, 4)
        row.setSpacing(5)
        self.type = HudButton('Type', self)
        self.type.setAccessibleName('Type a message to Seneca')
        self.type.clicked.connect(owner.open_quick_chat)
        self.mic = HudButton('Hold mic', self)
        self.mic.setAccessibleName('Hold to talk to Seneca')
        self.mic.setToolTip('Hold to record. Release to review the recording.')
        self.mic.pressed.connect(owner.hold_hud_mic)
        self.mic.released.connect(owner.release_hud_mic)
        row.addWidget(self.type)
        row.addWidget(self.mic)


class CompanionMessage(QWidget):
    def __init__(self, owner):
        super().__init__(owner, Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint |
                         Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.WindowDoesNotAcceptFocus |
                         Qt.WindowType.WindowTransparentForInput)
        self.owner = owner
        self.setAccessibleName('Seneca companion message')
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(13, 9, 13, 9)
        self.text = QLabel(self)
        self.text.setTextFormat(Qt.TextFormat.PlainText)
        self.text.setWordWrap(True)
        layout.addWidget(self.text)
        self.refresh_theme()

    def speak(self, text):
        self.refresh_theme()
        self.text.setText('Seneca\n' + text)
        self.reposition()
        self.show()

    def reposition(self):
        work = self.owner._work_area()
        self.setFixedWidth(min(300, work.width))
        self.resize(self.width(), self.sizeHint().height())
        anchor = Rect(self.owner.x(), self.owner.y(), self.owner.width(), self.owner.height())
        self.move(*companion_bubble_position(anchor, work, self.width(), self.height()))

    def refresh_theme(self):
        self.text.setStyleSheet(f'color: {tokens.NIGHT_INK}; background: transparent;')

    def paintEvent(self, event):
        outline(self, tokens.GOLD, tokens.NIGHT).end()
