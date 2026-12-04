"""Settings › Appearance: pick the window theme and Seneca's colors from preview tiles."""
from PySide6.QtCore import QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import QButtonGroup, QGridLayout, QHBoxLayout, QLabel, QPushButton

from .theme import role
from .ui import themes, tokens
from .ui.components import SectionHeader

MATCH = 'Match windows'


class ThemeTile(QPushButton):
    def __init__(self, name, kind):
        super().__init__(name)
        self.name, self.kind = name, kind
        self.setCheckable(True)
        role(self, 'themeTile')
        self.setFixedSize(156, 96)
        self.setAccessibleName(f'{name} {"window theme" if kind == "ui" else "Seneca colors"}')
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def sizeHint(self):
        return QSize(156, 96)

    def minimumSizeHint(self):
        return QSize(156, 96)

    def colors(self):
        return themes.THEMES[themes.resolve(self.name if self.name != MATCH else themes.current)]

    def paintEvent(self, event):
        t = self.colors()
        a = t['avatar']
        w, h, cut = self.width() - 1, self.height() - 1, 10
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        shape = QPolygonF([QPointF(0, 0), QPointF(w - cut, 0), QPointF(w, cut), QPointF(w, h), QPointF(cut, h), QPointF(0, h - cut)])
        p.setBrush(QColor(t['IVORY']))
        on = self.isChecked()
        p.setPen(QPen(QColor(t['GOLD'] if on else t['BORDER']), 3 if on else 1))
        p.drawPolygon(shape)
        if self.kind == 'ui':
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(t['NIGHT']))
            p.drawRect(QRectF(8, 8, 26, h - 34))
            p.setBrush(QColor(t['GOLD']))
            p.drawRect(QRectF(8, 18, 3, 8))
            p.setBrush(QColor(t['PAPER']))
            p.setPen(QPen(QColor(t['BORDER']), 1))
            p.drawRect(QRectF(40, 8, w - 50, h - 34))
            p.setPen(Qt.PenStyle.NoPen)
            for i, key in enumerate(('GOLD', 'TEAL', 'INK', 'RED')):
                p.setBrush(QColor(t[key]))
                p.drawRect(QRectF(48 + i * 16, 18, 12, 6))
            p.setBrush(QColor(t['GOLD']))
            p.drawRect(QRectF(48, h - 44, 40, 9))
        else:
            cx = w / 2
            p.setPen(QPen(QColor(a['ink']), 1.5))
            p.setBrush(QColor(a['shell']))
            p.drawRoundedRect(QRectF(cx - 36, 8, 72, 34), 15, 15)
            p.drawRoundedRect(QRectF(cx - 14, 44, 28, 14), 5, 5)
            for dx in (-16, 16):
                p.setBrush(QColor(a['trim']))
                p.drawEllipse(QPointF(cx + dx, 25), 11, 11)
                p.setBrush(QColor(a['accent']))
                p.drawEllipse(QPointF(cx + dx, 25), 7, 7)
                p.setBrush(QColor('#2B1D14'))
                p.drawEllipse(QPointF(cx + dx, 25), 4, 4)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(a['circuit']))
            p.drawEllipse(QPointF(cx, 51), 2.5, 2.5)
        p.setPen(QColor(t['INK']))
        font = self.font()
        font.setPixelSize(12)
        font.setBold(on)
        p.setFont(font)
        p.drawText(QRectF(10, h - 22, w - 20, 18), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, self.name)
        p.end()


def grid(layout, names, kind, current, pick):
    group = QButtonGroup(layout)
    box = QGridLayout()
    box.setSpacing(10)
    tiles = {}
    for i, name in enumerate(names):
        tile = ThemeTile(name, kind)
        tile.setChecked(name == current)
        tile.clicked.connect(lambda _=False, n=name: pick(n))
        group.addButton(tile)
        box.addWidget(tile, i // 3, i % 3)
        tiles[name] = tile
    box.setColumnStretch(3, 1)
    layout.addLayout(box)
    return tiles


class AppearancePage:
    def __init__(self, layout, owner):
        self.owner = owner
        layout.addWidget(SectionHeader('Windows and menus'))
        self.ui = grid(layout, themes.names(), 'ui', themes.current, self.pick_ui)
        layout.addSpacing(tokens.SPACE)
        layout.addWidget(SectionHeader('Seneca’s colors'))
        status = QHBoxLayout()
        self.avatar_status = role(QLabel(), 'muted')
        self.avatar_status.setWordWrap(True)
        self.avatar_status.setAccessibleName('Current Seneca color theme')
        status.addWidget(self.avatar_status, 1)
        self.match_button = QPushButton('Match windows')
        self.match_button.clicked.connect(lambda: self.pick_avatar(MATCH))
        status.addWidget(self.match_button)
        layout.addLayout(status)
        self.avatar = grid(layout, [MATCH, *themes.names()], 'avatar',
                           owner.avatar_theme_selection() or MATCH, self.pick_avatar)
        layout.addStretch()
        self.refresh_selection()

    def refresh_selection(self):
        override = self.owner.avatar_theme_selection()
        self.ui[themes.current].setChecked(True)
        self.avatar[override or MATCH].setChecked(True)
        self.avatar_status.setText(f'Seneca uses {override} independently.' if override
                                   else f'Seneca matches the windows · {themes.current}')
        self.match_button.setVisible(override is not None)
        for tile in (*self.ui.values(), *self.avatar.values()):
            tile.update()

    def pick_ui(self, name):
        self.owner.set_theme(name)
        self.refresh_selection()

    def pick_avatar(self, name):
        self.owner.set_avatar_theme(None if name == MATCH else name)
        self.refresh_selection()
