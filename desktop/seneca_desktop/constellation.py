"""A cached, zoomable Qt canvas for real note links and course relationships."""
from collections import defaultdict
from hashlib import blake2b
import math
from random import Random

from PySide6.QtCore import QLineF, QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen, QPixmap, QRadialGradient
from PySide6.QtWidgets import QWidget

from .ui.themes import notebook_colors

COLORS = ('#e8c67e', '#72d9e0', '#bca6fb', '#e7a7c0', '#87cdb6', '#88b3fa', '#eaa887')
TURN = math.pi * (3 - math.sqrt(5))
CELL = 60


def group_of(record):
    return record.get('folder', '').split('/', 1)[0] or record.get('subject') or 'Unfiled'


def palette_index(value):
    return int.from_bytes(blake2b(value.encode(), digest_size=2).digest(), 'big') % len(COLORS)


def place_nodes(records, neighbors):
    groups = defaultdict(list)
    for rec in records:
        groups[group_of(rec)].append(rec)
    positions = {}
    total = len(records)
    spread = 100 + math.sqrt(total) * 13
    order = sorted(groups.items(), key=lambda row: (-len(row[1]), row[0].casefold()))
    for gi, (_, members) in enumerate(order):
        # The largest cluster anchors the map; small clusters spiral outward.
        distance = spread * (math.sqrt(gi / max(1, len(order) - 1))) if gi else 0
        offset_x = distance * math.cos(gi * TURN)
        offset_y = distance * math.sin(gi * TURN) * .74
        members.sort(key=lambda node: (-len(neighbors[node['id']]), node['label'].casefold(), node['id']))
        for index, node in enumerate(members):
            radius = math.sqrt(index) * (29 if len(order) == 1 else 23)
            angle = (gi + index) * TURN
            positions[node['id']] = QPointF(offset_x + radius * math.cos(angle),
                                             offset_y + .8 * radius * math.sin(angle))
    return positions


class Constellation(QWidget):
    selected = Signal(str)
    opened = Signal(str)

    def __init__(self):
        super().__init__()
        self.setMinimumSize(220, 230)
        self.setMouseTracking(True)
        self.setAccessibleName('Knowledge graph. Use the idea selector for keyboard navigation.')
        self.records = {}
        self.position = {}
        self.index = defaultdict(list)
        self.adjacent = defaultdict(set)
        self.raster = QPixmap()
        self.backdrop = QPixmap()
        self.colors = notebook_colors()
        self.lines = []
        self.stars = []
        self.raster_bounds = QRectF()
        self.chosen = ''
        self.hover = ''
        self.scale = 1.
        self.offset = QPointF()
        self.start = None
        self.previous = None
        self.dragged = False
        rng = Random(2018)
        self.sky = [(rng.random(), rng.random(), rng.choice((.5, .8, 1.1)), rng.randrange(18, 115))
                    for _ in range(240)]

    def set_graph(self, records, edges, chosen='', *, refit=True):
        self.chosen = chosen or ''
        self.hover = ''
        self.records = {rec['id']: rec for rec in records}
        self.adjacent = defaultdict(set)
        for edge in edges:
            a, b = edge['from_id'], edge['to_id']
            if a in self.records and b in self.records and a != b:
                self.adjacent[a].add(b)
                self.adjacent[b].add(a)
        self.position = place_nodes(records, self.adjacent)
        edges = []
        stars = [QPainterPath() for _ in COLORS]
        self.index = defaultdict(list)
        for ident, at in self.position.items():
            self.index[self.cell(at)].append(ident)
            for other in self.adjacent[ident]:
                if ident < other:
                    edges.append(QLineF(at, self.position[other]))
            size = min(7.6, 2.4 + math.sqrt(len(self.adjacent[ident])) * .88)
            color = palette_index(group_of(self.records[ident]))
            stars[color].addEllipse(at, size, size)
        self.lines, self.stars = edges, stars
        self.raster = QPixmap()
        if self.position:
            self.raster_bounds = self.bounds().adjusted(-12, -12, 12, 12)
            self.rasterize()
        if refit:
            self.fit_nodes()
        self.update()

    @staticmethod
    def cell(point):
        return (math.floor(point.x()/CELL), math.floor(point.y()/CELL))

    def origin(self):
        return QPointF(self.width()/2, self.height()/2)

    def canvas_point(self, identity):
        return self.origin() + self.offset + self.position[identity] * self.scale

    def bounds(self):
        points = list(self.position.values())
        return QRectF(QPointF(min(p.x() for p in points), min(p.y() for p in points)),
                      QPointF(max(p.x() for p in points), max(p.y() for p in points)))

    def apply_theme(self, colors):
        if colors != self.colors:
            self.colors = colors
            self.backdrop = QPixmap()
            if self.position:
                self.rasterize()
            self.update()

    def rasterize(self):
        # Draw stable geometry at a bounded resolution once per layout. Camera
        # motion then composites a single raster and draws only selected edges.
        area = self.raster_bounds
        resolution = min(1.5, 2200 / max(area.width(), area.height()))
        self.raster = QPixmap(math.ceil(area.width()*resolution), math.ceil(area.height()*resolution))
        self.raster.fill(Qt.GlobalColor.transparent)
        painter = QPainter(self.raster)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.scale(self.raster.width()/area.width(), self.raster.height()/area.height())
        painter.translate(-area.topLeft())
        edge = self.color('link', 85)
        edge_pen = QPen(edge, 1)
        edge_pen.setCosmetic(True)
        painter.setPen(edge_pen)
        painter.drawLines(self.lines)
        painter.setPen(Qt.PenStyle.NoPen)
        for color, path in zip(COLORS, self.stars):
            painter.setBrush(QColor(color))
            painter.drawPath(path)
        painter.end()

    def fit_nodes(self):
        if self.position:
            box = self.bounds()
            self.scale = min(1.45, max(.09, min((self.width()-48)/(box.width()+105),
                                               (self.height()-48)/(box.height()+105))))
            self.offset = -box.center() * self.scale
        else:
            self.scale, self.offset = 1., QPointF()
        self.update()

    def zoom(self, ratio, at=None):
        anchor = self.origin() if at is None else at
        scale = max(.08, min(4.0, self.scale * ratio))
        self.offset = anchor - self.origin() - (anchor - self.origin() - self.offset) * (scale/self.scale)
        self.scale = scale
        self.update()

    def set_selection(self, identity):
        self.chosen = identity or ''
        self.update()

    def hit(self, point):
        world = (point - self.origin() - self.offset) / self.scale
        radius = 13 / self.scale
        left, top = self.cell(world - QPointF(radius, radius))
        right, bottom = self.cell(world + QPointF(radius, radius))
        candidates = (ident for x in range(left, right+1) for y in range(top, bottom+1)
                      for ident in self.index.get((x,y), ()))
        nearest = min(candidates, key=lambda ident: (self.position[ident] - world).manhattanLength(), default='')
        return nearest if nearest and (self.position[nearest] - world).manhattanLength() <= radius else ''

    def color(self, name, alpha=255):
        color = QColor(self.colors[name])
        color.setAlpha(alpha)
        return color

    def paint_backdrop(self):
        size = self.size()
        width, height = size.width(), size.height()
        self.backdrop = QPixmap(size)
        self.backdrop.fill(self.color('sky'))
        painter = QPainter(self.backdrop)
        for x, y, radius, hue in ((.31, .48, .65, 'cloud'), (.73, .73, .44, 'violet'),
                                  (.74, .21, .31, 'surface')):
            glow = QRadialGradient(QPointF(width*x, height*y), max(width, height)*radius)
            glow.setColorAt(0, self.color(hue))
            glow.setColorAt(1, QColor(0, 0, 0, 0))
            painter.fillRect(self.rect(), glow)
        painter.setPen(Qt.PenStyle.NoPen)
        for x, y, size, alpha in self.sky:
            painter.setBrush(self.color('muted', alpha))
            painter.drawEllipse(QPointF(x*width, y*height), size, size)
        painter.end()

    def paintEvent(self, _event):
        if self.backdrop.size() != self.size():
            self.paint_backdrop()
        painter = QPainter(self)
        painter.drawPixmap(0, 0, self.backdrop)
        width, height = self.width(), self.height()
        if not self.position:
            painter.setPen(self.color('muted'))
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, 'Create a note to start your knowledge graph')
            return

        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.save()
        painter.translate(self.origin() + self.offset)
        painter.scale(self.scale, self.scale)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        painter.setOpacity(.61 if self.chosen else 1.)
        painter.drawPixmap(self.raster_bounds, self.raster, QRectF(self.raster.rect()))
        painter.setOpacity(1.)
        if self.chosen in self.position:
            center = self.position[self.chosen]
            highlight = QPen(self.color('accent'), 1.15)
            highlight.setCosmetic(True)
            painter.setPen(highlight)
            for other in self.adjacent[self.chosen]:
                painter.drawLine(center, self.position[other])
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(self.color('accent'))
            for other in self.adjacent[self.chosen]:
                painter.drawEllipse(self.position[other], 4., 4.)
        painter.restore()

        painter.setFont(QFont('sans-serif', 10))
        for ident in dict.fromkeys((self.chosen, self.hover)):
            if ident not in self.position:
                continue
            p = self.canvas_point(ident)
            if not QRectF(self.rect()).contains(p):
                continue
            halo = QRadialGradient(p, 25)
            halo.setColorAt(0, self.color('accent', 245))
            halo.setColorAt(.25, self.color('accent', 182))
            halo.setColorAt(1, self.color('accent', 0))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(halo)
            painter.drawEllipse(p, 25, 25)
            painter.setBrush(self.color('ink'))
            painter.drawEllipse(p, 4, 4)
            title = painter.fontMetrics().elidedText(self.records[ident]['label'], Qt.TextElideMode.ElideRight, width-45)
            label_width = painter.fontMetrics().horizontalAdvance(title) + 15
            label = QRectF(min(p.x()+14, width-label_width-6), min(max(4., p.y()-12), height-28), label_width, 24)
            painter.setBrush(self.color('raised'))
            painter.drawRoundedRect(label, 5, 5)
            painter.setPen(self.color('ink'))
            painter.drawText(label, Qt.AlignmentFlag.AlignCenter, title)

    def wheelEvent(self, event):
        self.zoom(1.16 ** (event.angleDelta().y()/120), event.position())
        event.accept()

    def mousePressEvent(self, event):
        if event.button() in (Qt.MouseButton.LeftButton, Qt.MouseButton.MiddleButton):
            self.start = self.previous = event.position()
            self.dragged = False
            event.accept()

    def mouseMoveEvent(self, event):
        pos = event.position()
        if self.start is not None and (self.dragged or (pos - self.start).manhattanLength() > 5):
            self.dragged = True
            self.offset += pos - self.previous
            self.previous = pos
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
            self.update()
        elif self.start is None:
            near = self.hit(pos)
            if near != self.hover:
                self.hover = near
                self.setCursor(Qt.CursorShape.PointingHandCursor if near else Qt.CursorShape.OpenHandCursor)
                self.update()

    def mouseReleaseEvent(self, event):
        if self.start is not None and not self.dragged:
            self.selected.emit(self.hit(event.position()))
        self.start = self.previous = None
        self.setCursor(Qt.CursorShape.OpenHandCursor)

    def mouseDoubleClickEvent(self, event):
        ident = self.hit(event.position())
        if ident:
            self.opened.emit(ident)

    def leaveEvent(self, event):
        self.hover = ''
        self.update()
        super().leaveEvent(event)
