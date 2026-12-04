"""Bounded vector scratchpad, saved locally as strokes rather than screenshots."""
from .ui import tokens

from PySide6.QtCore import Qt,QPointF,Signal
from PySide6.QtGui import QPainter,QPen,QColor
from PySide6.QtWidgets import QWidget


def clean_strokes(raw):
    if not isinstance(raw,list) or len(raw)>200:raise ValueError('Drawing exceeds 200 strokes.')
    result=[];total=0
    for line in raw:
        if not isinstance(line,list) or not 1<=len(line)<=1500:raise ValueError('Invalid drawing stroke.')
        points=[]
        for p in line:
            if not isinstance(p,list) or len(p)!=2 or any(type(x) not in (int,float) or not 0<=x<=1 for x in p):raise ValueError('Invalid drawing point.')
            points.append([round(x,5) for x in p])
        total+=len(points)
        if total>12000:raise ValueError('Drawing exceeds 12,000 points.')
        result.append(points)
    return result


class ScratchCanvas(QWidget):
    changed=Signal()
    def __init__(self,parent=None):
        super().__init__(parent);self.strokes=[];self.drawing=False;self.setMinimumHeight(200);self.setAccessibleName('Local scratchpad drawing canvas');self.setToolTip('Drag to draw. Drawing stays local and is not sent to AI.')
    def load(self,raw):
        try:self.strokes=clean_strokes(raw)
        except ValueError:self.strokes=[]
        self.update()
    def paintEvent(self,event):
        p=QPainter(self);p.fillRect(self.rect(),QColor(tokens.PAPER));p.setRenderHint(QPainter.RenderHint.Antialiasing);p.setPen(QPen(QColor(tokens.BOARD_LINK),2.3,Qt.PenStyle.SolidLine,Qt.PenCapStyle.RoundCap,Qt.PenJoinStyle.RoundJoin))
        for line in self.strokes:
            pts=[QPointF(x*self.width(),y*self.height()) for x,y in line]
            if len(pts)==1:p.drawPoint(pts[0])
            for a,b in zip(pts,pts[1:]):p.drawLine(a,b)
    def point(self,event):return [round(max(0,min(1,event.position().x()/max(1,self.width()))),5),round(max(0,min(1,event.position().y()/max(1,self.height()))),5)]
    def mousePressEvent(self,event):
        if event.button()==Qt.MouseButton.LeftButton and len(self.strokes)<200 and sum(map(len,self.strokes))<12000:self.strokes.append([self.point(event)]);self.drawing=True;self.update();self.changed.emit()
    def mouseMoveEvent(self,event):
        if self.drawing and event.buttons()&Qt.MouseButton.LeftButton and len(self.strokes[-1])<1500 and sum(map(len,self.strokes))<12000:self.strokes[-1].append(self.point(event));self.update();self.changed.emit()
    def mouseReleaseEvent(self,event):self.drawing=False
    def undo(self):
        if self.strokes:self.strokes.pop();self.update();self.changed.emit()
    def clear(self):self.strokes=[];self.update();self.changed.emit()
