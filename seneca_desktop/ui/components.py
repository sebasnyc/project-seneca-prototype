"""Shared widgets and window placement for the native interface."""
from PySide6.QtCore import Qt, QPointF, QRectF
from PySide6.QtGui import QBrush, QColor, QFont, QGuiApplication, QLinearGradient, QPainter, QPainterPath, QPen, QPolygonF
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout

from ..geometry import Rect, clamp_position
from . import tokens
from .tokens import SPACE, WINDOW_PADDING


def draw_brackets(widget, color, length=None, inset=0):
    length = length or tokens.BRACKET
    p = QPainter(widget)
    p.setPen(QPen(QColor(color), 2))
    w, h, i = widget.width() - 1, widget.height() - 1, inset
    for x, y, dx, dy in ((i, i, 1, 1), (w - i, i, -1, 1), (i, h - i, 1, -1), (w - i, h - i, -1, -1)):
        p.drawLine(x, y, x + dx * length, y)
        p.drawLine(x, y, x, y + dy * length)
    p.end()


def alpha(color, a):
    c = QColor(color)
    c.setAlphaF(a)
    return c


def paint_frame(widget, *, dark=False, cut=14, band=36):
    w, h = widget.width() - 1, widget.height() - 1
    if w < 4 * cut or h < 3 * cut:
        cut = 6
    base, line, accent = (tokens.NIGHT, tokens.NIGHT_LINE, tokens.GOLD) if dark else (tokens.PAPER, tokens.BORDER, tokens.GOLD)
    shape = QPolygonF([QPointF(0, 0), QPointF(w - cut, 0), QPointF(w, cut), QPointF(w, h),
                       QPointF(cut, h), QPointF(0, h - cut)])
    p = QPainter(widget)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    fill = QLinearGradient(0, 0, 0, h)
    fill.setColorAt(0, QColor(base).lighter(104) if dark else QColor(base))
    fill.setColorAt(1, QColor(tokens.WASH) if not dark else QColor(base))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QBrush(fill))
    p.drawPolygon(shape)
    path = QPainterPath()
    path.addPolygon(shape)
    p.setClipPath(path)
    head = QLinearGradient(0, 0, w, 0)
    head.setColorAt(0, alpha(accent, 0.20 if dark else 0.13))
    head.setColorAt(0.7, alpha(accent, 0.0))
    p.fillRect(QRectF(0, 0, w, band), QBrush(head))
    p.setPen(QPen(alpha(accent, 0.35), 1))
    p.drawLine(QPointF(16, band), QPointF(w * 0.6, band))
    x0 = w - cut - 74
    p.setPen(QPen(alpha(accent, 0.55), 3))
    for k in range(7):
        x = x0 + k * 9
        p.drawLine(QPointF(x, 14), QPointF(x + 6, 6))
    p.setClipping(False)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(QPen(alpha(accent, 0.18), 4))
    p.drawPolygon(shape)
    p.setPen(QPen(QColor(line), 1))
    p.drawPolygon(shape)
    p.setPen(QPen(QColor(accent), 2))
    p.drawLine(QPointF(w - cut - 22, 0), QPointF(w - cut, 0))
    p.drawLine(QPointF(w - cut, 0), QPointF(w, cut))
    p.drawLine(QPointF(w, cut), QPointF(w, cut + 22))
    p.drawLine(QPointF(0, h - cut - 22), QPointF(0, h - cut))
    p.drawLine(QPointF(0, h - cut), QPointF(cut, h))
    p.drawLine(QPointF(cut, h), QPointF(cut + 22, h))
    p.drawLine(QPointF(0, 0), QPointF(tokens.BRACKET, 0))
    p.drawLine(QPointF(0, 0), QPointF(0, tokens.BRACKET))
    p.drawLine(QPointF(w, h), QPointF(w - tokens.BRACKET, h))
    p.drawLine(QPointF(w, h), QPointF(w, h - tokens.BRACKET))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(alpha(accent, 0.7))
    for k in range(4):
        p.drawRect(QRectF(w - 16 - k * 8, h - 7, 5, 3))
    p.drawPolygon(QPolygonF([QPointF(w - 50, h - 8), QPointF(w - 44, h - 8), QPointF(w - 47, h - 4)]))
    p.end()


def hud_label(label):
    font = label.font()
    font.setLetterSpacing(QFont.SpacingType.PercentageSpacing, 112)
    label.setFont(font)
    return label

WORK_WINDOW = Qt.WindowType.Window | Qt.WindowType.WindowMinimizeButtonHint | Qt.WindowType.WindowCloseButtonHint


def workspace_card(title, kind='card'):
    frame = Card(title, kind)
    return frame, frame.content


def restore_window(window, *, screen=None):
    if not window.isVisible() and not window.isMinimized():
        parent=window.parentWidget()
        screen=screen or (parent.screen() if parent else QGuiApplication.primaryScreen())
        if screen:
            area=screen.availableGeometry()
            work=Rect(area.x(),area.y(),area.width(),area.height())
            window.resize(min(window.width(),work.width),min(window.height(),work.height-28))
            if getattr(window,'_opened_from_seneca',False):
                x,y=window.x(),window.y()
            else:
                x=work.x+(work.width-window.width())//2
                y=work.y+(work.height-window.height())//2
            window.move(*clamp_position(x,y,window.width(),window.height()+28,work))
            window._opened_from_seneca=True
    if window.isMinimized():
        window.setWindowState(window.windowState() & ~Qt.WindowState.WindowMinimized)
    window.show()
    window.raise_()
    window.activateWindow()


def role(widget, name):
    previous = widget.property('role')
    widget.setProperty('role', name)
    if previous and previous != name and widget.isVisible():
        widget.style().unpolish(widget)
        widget.style().polish(widget)
    return widget


def panel_layout(widget, *, compact=False):
    padding = SPACE * 2 if compact else WINDOW_PADDING
    layout = QVBoxLayout(widget)
    layout.setContentsMargins(padding, padding, padding, padding)
    layout.setSpacing(SPACE)
    return layout


class Sigil(QFrame):
    """Small native solar seal, echoing the character's existing sun emblem."""
    def __init__(self):
        super().__init__()
        self.setFixedSize(40,44)

    def paintEvent(self, event):
        import math
        p=QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(QPen(QColor(tokens.GOLD),1.5))
        p.drawEllipse(QRectF(11,13,18,18))
        p.drawEllipse(QRectF(16,18,8,8))
        for i in range(12):
            a=math.tau*i/12
            p.drawLine(round(20+12*math.cos(a)),round(22+12*math.sin(a)),
                       round(20+16*math.cos(a)),round(22+16*math.sin(a)))
        p.end()


class PanelHeader(QFrame):
    def __init__(self, section, title, subtitle, *, prominent=False):
        super().__init__()
        self.setAccessibleName(section)
        row=QHBoxLayout(self)
        row.setContentsMargins(0, SPACE, 0, SPACE * 2)
        row.setSpacing(SPACE)
        row.addWidget(Sigil(),0,Qt.AlignmentFlag.AlignVCenter)
        text=QVBoxLayout()
        text.setSpacing(4)
        heading=QLabel(title)
        heading.setWordWrap(True)
        role(heading, 'hero' if prominent else 'title')
        text.addWidget(heading)
        if subtitle:
            description=role(QLabel(subtitle),'muted')
            description.setWordWrap(True)
            text.addWidget(description)
        row.addLayout(text,1)

    def paintEvent(self,event):
        super().paintEvent(event)
        p=QPainter(self)
        y=self.height()-1
        p.setPen(QPen(QColor(tokens.BORDER),1))
        p.drawLine(0,y,self.width(),y)
        p.setPen(QPen(QColor(tokens.GOLD),2))
        p.drawLine(0,y,40,y)
        p.setPen(QPen(QColor(tokens.GOLD_LINE),1))
        for k in range(3):
            x=self.width()-6-k*7
            p.drawLine(x,y-4,x,y)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(QPen(alpha(tokens.GOLD,0.5),3))
        for k in range(6):
            x=self.width()-40-k*8
            p.drawLine(QPointF(x-5,y-2),QPointF(x,y-9))
        p.end()


class PrimaryButton(QPushButton):
    def __init__(self, text, parent=None):
        super().__init__(text, parent)
        role(self, 'primary')


class SecondaryButton(QPushButton):
    def __init__(self, text, parent=None):
        super().__init__(text, parent)
        role(self, 'secondary')


class DangerButton(QPushButton):
    def __init__(self, text, parent=None):
        super().__init__(text, parent)
        role(self, 'danger')


class SectionHeader(QLabel):
    def __init__(self, text, parent=None):
        super().__init__(text, parent)
        role(self, 'section')
        self.setTextFormat(Qt.TextFormat.PlainText)
        self.setWordWrap(True)


class Card(QFrame):
    def __init__(self, title, kind='card', parent=None):
        super().__init__(parent)
        role(self, kind)
        self.content = QVBoxLayout(self)
        self.content.setContentsMargins(SPACE * 2, SPACE * 2, SPACE * 2, SPACE * 2)
        self.content.setSpacing(SPACE)
        heading = SectionHeader(title.upper())
        heading.setAccessibleName(title)
        role(heading, 'cardTitle')
        hud_label(heading)
        self.heading = heading
        self.content.addWidget(heading)

    def paintEvent(self, event):
        paint_frame(self, dark=self.property('role') == 'resume')


class EmptyState(QFrame):
    def __init__(self, text, action, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, SPACE, 0, SPACE)
        layout.setSpacing(SPACE)
        description = role(QLabel(text), 'empty')
        description.setTextFormat(Qt.TextFormat.PlainText)
        description.setWordWrap(True)
        layout.addWidget(description)
        if action:
            title, callback = action
            self.action = PrimaryButton(title)
            self.action.clicked.connect(callback)
            layout.addWidget(self.action)


class Sidebar(QFrame):
    def __init__(self, parent=None):
        super().__init__(parent)
        role(self, 'sidebar')


class Chip(QLabel):
    def __init__(self, text='', parent=None):
        super().__init__(text, parent)
        role(self, 'chip')
        self.setTextFormat(Qt.TextFormat.PlainText)


class Toast(QLabel):
    def __init__(self, text='', parent=None):
        super().__init__(text, parent)
        role(self, 'status')
        self.setTextFormat(Qt.TextFormat.PlainText)
        self.setWordWrap(True)
        if not text:
            self.hide()

    def setText(self, text):
        super().setText(text)
        self.setVisible(bool(text))
