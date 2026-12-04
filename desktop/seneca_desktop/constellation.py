"""A cached, zoomable Qt canvas for real note links and course relationships."""
from collections import defaultdict
from hashlib import blake2b
import math
from random import Random

from PySide6.QtCore import QEvent, QLineF, QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen, QPixmap, QRadialGradient
from PySide6.QtWidgets import QApplication, QMenu, QWidget

from .ui.themes import notebook_colors

COLORS = ('#e8c67e', '#72d9e0', '#bca6fb', '#e7a7c0', '#87cdb6', '#88b3fa', '#eaa887')
TURN = math.pi * (3 - math.sqrt(5))
CELL = 60
WORLD_LIMIT = 50000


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
    layout_changed = Signal()

    def __init__(self):
        super().__init__()
        self.setMinimumSize(220, 230)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setCursor(Qt.CursorShape.OpenHandCursor)
        self.setAccessibleName('Knowledge graph')
        self.setAccessibleDescription('Arrow keys pan, plus and minus zoom, Home fits the map, and Enter opens the selected item.')
        self.records = {}
        self.position = {}
        self.default_positions = {}
        self.manual_positions = {}
        self.index = defaultdict(list)
        self.adjacent = defaultdict(set)
        self.raster = QPixmap()
        self.backdrop = QPixmap()
        self.colors = notebook_colors()
        self.raster_bounds = QRectF()
        self.chosen = ''
        self.hover = ''
        self.scale = 1.
        self.offset = QPointF()
        self.start = None
        self.previous = None
        self.press_button = Qt.MouseButton.NoButton
        self.dragged = False
        self.drag_node = ''
        self.drag_origin = QPointF()
        rng = Random(2018)
        self.sky = [(rng.random(), rng.random(), rng.choice((.5, .8, 1.1)), rng.randrange(18, 115))
                    for _ in range(240)]

    def set_graph(self, records, edges, chosen='', *, refit=True, positions=None):
        self.end_drag(cancel=True)
        self.chosen = chosen or ''
        self.hover = ''
        self.records = {rec['id']: rec for rec in records}
        self.adjacent = defaultdict(set)
        for edge in edges:
            a, b = edge['from_id'], edge['to_id']
            if a in self.records and b in self.records and a != b:
                self.adjacent[a].add(b)
                self.adjacent[b].add(a)
        self.default_positions = place_nodes(records, self.adjacent)
        self.position = self.default_positions.copy()
        self.manual_positions = {}
        for ident, pair in (positions.items() if isinstance(positions, dict) else ()):
            if (ident in self.position and isinstance(pair, (list, tuple)) and len(pair) == 2
                    and all(type(value) in (int, float) and abs(value) <= WORLD_LIMIT for value in pair)):
                self.position[ident] = QPointF(*pair)
                self.manual_positions[ident] = list(pair)
        self.rebuild_geometry()
        if refit:
            self.fit_nodes()
        self.update()

    def rebuild_geometry(self):
        self.index = defaultdict(list)
        for ident, at in self.position.items():
            self.index[self.cell(at)].append(ident)
        self.raster = QPixmap()
        if self.position:
            self.raster_bounds = self.bounds().adjusted(-12, -12, 12, 12)
            self.rasterize()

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
                self.rasterize(self.drag_node if self.dragged else '')
            self.update()

    def rasterize(self, excluded=''):
        # Draw stable geometry at a bounded resolution once per layout. Camera
        # motion and node dragging reuse it between pointer events.
        edges = []
        stars = [QPainterPath() for _ in COLORS]
        for ident, at in self.position.items():
            if ident == excluded:
                continue
            edges.extend(QLineF(at, self.position[other]) for other in self.adjacent[ident]
                         if ident < other and other != excluded)
            size = min(7.6, 2.4 + math.sqrt(len(self.adjacent[ident])) * .88)
            color = palette_index(group_of(self.records[ident]))
            stars[color].addEllipse(at, size, size)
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
        if edges:
            painter.drawLines(edges)
        painter.setPen(Qt.PenStyle.NoPen)
        for color, path in zip(COLORS, stars):
            painter.setBrush(QColor(color))
            painter.drawPath(path)
        painter.end()

    def restore_positions(self, identity=None):
        self.end_drag(cancel=True)
        if identity in self.manual_positions:
            self.position[identity] = self.default_positions[identity]
            del self.manual_positions[identity]
        elif identity is None and self.manual_positions:
            self.position = self.default_positions.copy()
            self.manual_positions.clear()
            self.fit_nodes()
        else:
            return
        self.rebuild_geometry()
        self.layout_changed.emit()
        self.update()

    def fit_nodes(self):
        if self.position:
            box = self.bounds()
            max_scale = 2.8 if len(self.position) <= 16 else 1.45
            self.scale = min(max_scale, max(.09, min((self.width()-48)/(box.width()+105),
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

    def center_selection(self):
        if self.chosen in self.position:
            self.offset = -self.position[self.chosen] * self.scale
            self.update()

    def hit(self, point):
        world = (QPointF(point) - self.origin() - self.offset) / self.scale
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
        active = self.drag_node if self.dragged and self.drag_node else self.chosen
        painter.setOpacity(.61 if active else 1.)
        painter.drawPixmap(self.raster_bounds, self.raster, QRectF(self.raster.rect()))
        painter.setOpacity(1.)
        if active in self.position:
            center = self.position[active]
            highlight = QPen(self.color('accent'), 1.15)
            highlight.setCosmetic(True)
            painter.setPen(highlight)
            for other in self.adjacent[active]:
                painter.drawLine(center, self.position[other])
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(self.color('accent'))
            for other in self.adjacent[active]:
                painter.drawEllipse(self.position[other], 4., 4.)
        painter.restore()

        painter.setFont(QFont('sans-serif', 10))
        labels = []
        for ident in dict.fromkeys((active, self.hover)):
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
            labels.append(label)
            painter.setBrush(self.color('raised'))
            painter.drawRoundedRect(label, 5, 5)
            painter.setPen(self.color('ink'))
            painter.drawText(label, Qt.AlignmentFlag.AlignCenter, title)
        if not self.dragged and (len(self.position) <= 16 or self.scale >= .85):
            self.draw_context_labels(painter, labels, active)

    def draw_context_labels(self, painter, labels, active):
        painter.setPen(self.color('muted'))
        metrics = painter.fontMetrics()
        visible = QRectF(self.rect()).adjusted(6, 5, -6, -5)
        camera = self.origin() + self.offset
        left, top = self.cell((visible.topLeft() - camera) / self.scale)
        right, bottom = self.cell((visible.bottomRight() - camera) / self.scale)
        for row in range(top, bottom + 1):
            for column in range(left, right + 1):
                for ident in self.index.get((column, row), ()):
                    if ident in (active, self.hover):
                        continue
                    point = self.canvas_point(ident)
                    if not visible.contains(point):
                        continue
                    title = metrics.elidedText(self.records[ident]['label'], Qt.TextElideMode.ElideRight, 150)
                    label = QRectF(point.x()+12, point.y()-12, metrics.horizontalAdvance(title)+3, 24)
                    if visible.contains(label) and not any(label.intersects(existing) for existing in labels):
                        painter.drawText(label, Qt.AlignmentFlag.AlignVCenter, title)
                        labels.append(label)
                    if len(labels) >= 32:
                        return

    def wheelEvent(self, event):
        pixels = event.pixelDelta()
        degrees = event.angleDelta()
        if not pixels.isNull() and not event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            self.offset = self.offset + QPointF(pixels)
            self.update()
        else:
            steps = pixels.y()/60 if not pixels.isNull() else degrees.y()/120
            self.zoom(1.16 ** steps, event.position())
        event.accept()

    def event(self, event):
        if (event.type() == QEvent.Type.NativeGesture
                and event.gestureType() == Qt.NativeGestureType.ZoomNativeGesture):
            self.zoom(1.0 + event.value(), event.position())
            event.accept()
            return True
        return super().event(event)

    def mousePressEvent(self, event):
        if event.button() in (Qt.MouseButton.LeftButton, Qt.MouseButton.MiddleButton):
            self.end_drag(cancel=True)
            self.start = self.previous = event.position()
            self.press_button = event.button()
            self.drag_node = self.hit(self.start) if self.press_button == Qt.MouseButton.LeftButton else ''
            if self.drag_node:
                self.drag_origin = self.position[self.drag_node]
            self.setFocus(Qt.FocusReason.MouseFocusReason)
            self.dragged = False
            event.accept()

    def mouseMoveEvent(self, event):
        pos = event.position()
        if self.start is not None and (self.dragged or (pos - self.start).manhattanLength() >= QApplication.startDragDistance()):
            if not self.dragged and self.drag_node:
                self.rasterize(self.drag_node)
            self.dragged = True
            self.hover = ''
            if self.drag_node:
                point = self.drag_origin + (pos - self.start) / self.scale
                self.position[self.drag_node] = QPointF(max(-WORLD_LIMIT, min(WORLD_LIMIT, point.x())),
                                                        max(-WORLD_LIMIT, min(WORLD_LIMIT, point.y())))
            else:
                self.offset = self.offset + pos - self.previous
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
        if self.start is None or event.button() != self.press_button:
            return
        identity = self.hit(event.position()) if not self.dragged else ''
        click = not self.dragged and event.button() == Qt.MouseButton.LeftButton
        self.end_drag()
        if click:
            self.selected.emit(identity)
        event.accept()

    def end_drag(self, *, cancel=False):
        ident = self.drag_node
        moving_node = bool(ident and self.dragged)
        if moving_node and cancel:
            self.position[ident] = self.drag_origin
        moved = moving_node and self.position[ident] != self.drag_origin
        if moved:
            point = self.position[ident]
            self.manual_positions[ident] = [point.x(), point.y()]
        self.start = self.previous = None
        self.dragged = False
        self.drag_node = ''
        self.press_button = Qt.MouseButton.NoButton
        self.setCursor(Qt.CursorShape.OpenHandCursor)
        if moving_node:
            self.rebuild_geometry()
            self.update()
        if moved:
            self.layout_changed.emit()

    def mouseDoubleClickEvent(self, event):
        if event.button() != Qt.MouseButton.LeftButton:
            return
        ident = self.hit(event.position())
        if ident:
            self.opened.emit(ident)

    def contextMenuEvent(self, event):
        ident = self.hit(event.pos()) if event.reason() == event.Reason.Mouse else self.chosen
        if ident not in self.records:
            return
        menu = QMenu(self)
        menu.addAction('Open', lambda: self.opened.emit(ident))
        restore = menu.addAction('Restore star position', lambda: self.restore_positions(ident))
        restore.setEnabled(ident in self.manual_positions)
        menu.exec(event.globalPos())

    def keyPressEvent(self, event):
        if event.modifiers() & (Qt.KeyboardModifier.AltModifier | Qt.KeyboardModifier.ControlModifier):
            super().keyPressEvent(event)
            return
        key = event.key()
        directions = {Qt.Key.Key_Left: (48, 0), Qt.Key.Key_Right: (-48, 0),
                      Qt.Key.Key_Up: (0, 48), Qt.Key.Key_Down: (0, -48)}
        if key in directions:
            self.offset = self.offset + QPointF(*directions[key])
            self.update()
        elif key in (Qt.Key.Key_Plus, Qt.Key.Key_Equal, Qt.Key.Key_Minus):
            self.zoom(.83 if key == Qt.Key.Key_Minus else 1.2)
        elif key == Qt.Key.Key_Home:
            self.fit_nodes()
        elif key in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and self.chosen in self.records:
            self.opened.emit(self.chosen)
        elif key == Qt.Key.Key_Escape and self.start is not None:
            self.end_drag(cancel=True)
        else:
            super().keyPressEvent(event)
            return
        event.accept()

    def hideEvent(self, event):
        self.end_drag(cancel=True)
        super().hideEvent(event)

    def leaveEvent(self, event):
        self.hover = ''
        self.update()
        super().leaveEvent(event)
