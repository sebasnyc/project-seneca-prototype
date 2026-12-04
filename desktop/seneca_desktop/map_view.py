"""A native, zoomable map with stable framing during selection."""
from .ui import tokens
from .ui.typography import diagram_font

import math
from html import escape

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFontMetrics, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QGraphicsPathItem, QGraphicsTextItem, QGraphicsView

NODE_WIDTH = 176
NODE_HEIGHT = 70


class StudyMapView(QGraphicsView):
    def __init__(self,scene):
        super().__init__(scene)
        self.setAccessibleName('Topic map. Drag the background to pan. Scroll or use Plus and Minus to zoom.')
        self.setMinimumHeight(235)
        self.setFrameShape(QGraphicsView.Shape.NoFrame)
        self.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.setDragMode(QGraphicsView.DragMode.ScrollHandDrag)
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.setBackgroundBrush(QColor(tokens.MAP_BACKGROUND))
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.pending_fit=False

    def drawBackground(self,painter,rect):
        super().drawBackground(painter,rect)
        if self.transform().m11()<.34:
            return
        painter.setPen(QPen(QColor(tokens.MAP_GRID),0))
        step=26
        x0=math.floor(rect.left()/step)*step
        y0=math.floor(rect.top()/step)*step
        points=[QPointF(x,y) for x in range(x0,math.ceil(rect.right()),step)
                for y in range(y0,math.ceil(rect.bottom()),step)]
        if len(points)<8000:
            painter.drawPoints(points)

    def zoom(self,factor):
        current=self.transform().m11()
        bound=max(.09,min(2.0,current*factor))
        self.scale(bound/current,bound/current)

    def wheelEvent(self,event):
        if event.angleDelta().y():
            self.zoom(1.17**(event.angleDelta().y()/120))
            event.accept()
        else:
            super().wheelEvent(event)

    def keyPressEvent(self,event):
        if event.key() in (Qt.Key.Key_Plus,Qt.Key.Key_Equal,Qt.Key.Key_Minus):
            self.zoom(.83 if event.key()==Qt.Key.Key_Minus else 1.2)
        elif event.key()==Qt.Key.Key_0:
            self.fit_nodes()
        else:
            super().keyPressEvent(event)

    def showEvent(self,event):
        super().showEvent(event)
        if self.pending_fit:
            QTimer.singleShot(0,self.fit_nodes)

    def fit_nodes(self):
        if not self.isVisible():
            self.pending_fit=True
            return
        self.pending_fit=False
        if self.scene().items():
            bounds=self.scene().itemsBoundingRect().adjusted(-24,-22,24,22)
            self.resetTransform()
            self.fitInView(bounds,Qt.AspectRatioMode.KeepAspectRatio)
            if self.transform().m11()>1.2:
                self.resetTransform()
            self.centerOn(bounds.center())


class MapNode(QGraphicsPathItem):
    def __init__(self,record,active,emphasized,select,activate):
        outline=QPainterPath()
        outline.addRoundedRect(QRectF(-NODE_WIDTH/2,-NODE_HEIGHT/2,NODE_WIDTH,NODE_HEIGHT),7,7)
        super().__init__(outline)
        self.record=record
        self.select=select
        self.activate=activate
        self.active=active
        self.emphasized=emphasized
        self.fill,self.accent=tokens.MAP_NODES[record['kind']]
        self.setAcceptHoverEvents(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setBrush(QColor(self.fill))
        self.setZValue(3 if active else 2)
        self.setToolTip(escape(record['kind'].title()+' · '+record['label']))
        self.setOpacity(1 if emphasized else .53)
        self.highlight(False)
        kind=self.label(record['kind'].title().upper(),tokens.SECONDARY,self.accent,True)
        kind.setPos(-77,-31)
        label=self.label(record['label'],tokens.BODY,tokens.MAP_INK,False)
        label.setTextWidth(157)
        label.setPos(-77,-12)
        self.kind_label,self.title_label=kind,label
        label.setPlainText(QFontMetrics(label.font()).elidedText(record['label'],Qt.TextElideMode.ElideRight,148))

    def label(self,value,size,color,bold):
        label=QGraphicsTextItem(self)
        label.setFont(diagram_font(size, bold=bold))
        label.setDefaultTextColor(QColor(color))
        label.setPlainText(value)
        label.setAcceptedMouseButtons(Qt.MouseButton.NoButton)
        return label

    def highlight(self,hover):
        color=QColor(tokens.TEAL if self.active or hover else tokens.MAP_OUTLINE)
        self.setPen(QPen(color,3 if self.active else 2 if hover else 1))
        if hover:
            self.setOpacity(1)
        elif not self.emphasized:
            self.setOpacity(.53)

    def hoverEnterEvent(self,event):
        self.highlight(True)
        super().hoverEnterEvent(event)

    def hoverLeaveEvent(self,event):
        self.highlight(False)
        super().hoverLeaveEvent(event)

    def mousePressEvent(self,event):
        if event.button()==Qt.MouseButton.LeftButton:
            event.accept()
        else:
            super().mousePressEvent(event)

    def mouseReleaseEvent(self,event):
        if event.button()==Qt.MouseButton.LeftButton:
            self.select(self.record['id'])
            event.accept()

    def mouseDoubleClickEvent(self,event):
        if event.button()==Qt.MouseButton.LeftButton:
            self.activate(self.record)
            event.accept()
