"""Native movable study cards and interoperable JSON Canvas files."""
from .ui import tokens

import json
from copy import deepcopy
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor,QPen,QBrush,QPolygonF
from PySide6.QtCore import QPointF
from PySide6.QtWidgets import QDialog,QVBoxLayout,QHBoxLayout,QLabel,QPushButton,QInputDialog,QFileDialog,QMessageBox,QGraphicsScene,QGraphicsView,QGraphicsRectItem,QGraphicsTextItem,QGraphicsItem,QPlainTextEdit,QDialogButtonBox,QFormLayout,QComboBox,QLineEdit
from .theme import role
from .workspace_core import key
from .brain_core import clean_canvas,stamp

class BoardWindow(QDialog):
    def __init__(self,owner,board,parent=None):
        super().__init__(parent or owner);self.owner=owner;self.board=board;self.history=[];self.cards={};self.loading=False
        self.setWindowTitle('Seneca · '+board['title']);self.resize(960,740);self.setMinimumSize(650,450)
        layout=QVBoxLayout(self);note=QLabel('Drag cards to arrange ideas. Ctrl-click to select two, then Connect. Double-click a card to edit its text. File/link cards remain labels; Seneca never opens their targets automatically.');note.setWordWrap(True);layout.addWidget(note)
        window=self
        class Scene(QGraphicsScene):
            def mousePressEvent(scene,event):window.drag_before=deepcopy(window.board);super().mousePressEvent(event)
            def mouseReleaseEvent(scene,event):
                super().mouseReleaseEvent(event)
                if window.loading:return
                changed=False
                for identity,item in window.cards.items():
                    n=next(n for n in window.board['nodes'] if n['id']==identity);x=round(max(-10000,min(10000,item.x())));y=round(max(-10000,min(10000,item.y())))
                    if (n['x'],n['y'])!=(x,y):n.update(x=x,y=y);changed=True
                if changed:window.history.append(window.drag_before);window.history=window.history[-20:];window.save();window.render()
        self.scene=Scene(self);self.view=QGraphicsView(self.scene);self.view.setDragMode(QGraphicsView.DragMode.RubberBandDrag);layout.addWidget(self.view,1)
        row=QHBoxLayout()
        for label,callback in [('Add card',self.add),('Add group',lambda:self.add(group=True)),('Connect',self.connect_cards),('Remove selected',self.remove),('Undo',self.undo),('Fit',self.fit)]:b=QPushButton(label);b.clicked.connect(callback);row.addWidget(b)
        layout.addLayout(row);row=QHBoxLayout()
        for label,callback in [('Import .canvas',self.import_canvas),('Export .canvas',self.export_canvas),('Zoom in',lambda:self.view.scale(1.2,1.2)),('Zoom out',lambda:self.view.scale(1/1.2,1/1.2))]:b=QPushButton(label);b.clicked.connect(callback);row.addWidget(b)
        layout.addLayout(row);self.status=role(QLabel('Board changes are saved locally. Undo retains the last 20 board edits.'),'status');self.status.setWordWrap(True);layout.addWidget(self.status);self.render();self.fit()
    def remember(self):self.history.append(deepcopy(self.board));self.history=self.history[-20:]
    def save(self):self.board['updated_at']=stamp();self.owner.save_workspace()
    def add(self,*_,group=False):
        if len(self.board['nodes'])>=100:self.status.setText('This board supports 100 cards.');return
        value,ok=QInputDialog.getMultiLineText(self,'Group label' if group else 'New study card','Text')
        if not ok:return
        if len(value)>(120 if group else 4000):self.status.setText('Text exceeds this card’s limit.');return
        self.remember();center=self.view.mapToScene(self.view.viewport().rect().center());node={'id':key(),'type':'group' if group else 'text','x':max(-10000,min(10000,center.x())),'y':max(-10000,min(10000,center.y())),'width':420 if group else 240,'height':280 if group else 160,'label' if group else 'text':value};self.board['nodes'].append(node);self.save();self.render()
    def edit(self,identity):
        node=next(n for n in self.board['nodes'] if n['id']==identity)
        if node['type'] not in {'text','group'}:self.status.setText('Imported file/link cards are inert references. Add a text card to annotate them.');return
        field='text' if node['type']=='text' else 'label';value,ok=QInputDialog.getMultiLineText(self,'Edit card','Text',node.get(field,''))
        if not ok:return
        if len(value)>(4000 if field=='text' else 120):self.status.setText('Text exceeds this card’s limit.');return
        self.remember();node[field]=value;self.save();self.render()
    def connect_cards(self):
        selected=[i for i in self.scene.selectedItems() if hasattr(i,'identity')]
        if len(selected)!=2:self.status.setText('Select two cards with Ctrl-click.');return
        d=QDialog(self);d.setWindowTitle('Connect two cards');form=QFormLayout(d);source_box=QComboBox();target_box=QComboBox()
        for i,card in enumerate(selected):source_box.addItem(str(i+1)+' · '+card.label[:50],card.identity);target_box.addItem(str(i+1)+' · '+card.label[:50],card.identity)
        target_box.setCurrentIndex(1);label_box=QLineEdit();label_box.setMaxLength(120);form.addRow('Arrow from',source_box);form.addRow('Arrow to',target_box);form.addRow('Label',label_box);buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Save|QDialogButtonBox.StandardButton.Cancel);buttons.accepted.connect(d.accept);buttons.rejected.connect(d.reject);form.addRow(buttons)
        if d.exec()!=QDialog.DialogCode.Accepted:return
        if source_box.currentData()==target_box.currentData():self.status.setText('Choose two different cards.');return
        source=next(c for c in selected if c.identity==source_box.currentData());target=next(c for c in selected if c.identity==target_box.currentData());label=label_box.text()
        if len(self.board['edges'])>=300:self.status.setText('This board supports up to 300 connections.');return
        self.remember();self.board['edges'].append({'id':key(),'fromNode':source.identity,'toNode':target.identity,'label':label,'toEnd':'arrow'});self.save();self.render()
    def remove(self):
        ids={i.identity for i in self.scene.selectedItems() if hasattr(i,'identity')}
        if not ids:return
        self.remember();self.board['nodes']=[n for n in self.board['nodes'] if n['id'] not in ids];self.board['edges']=[e for e in self.board['edges'] if e['fromNode'] not in ids and e['toNode'] not in ids];self.save();self.render()
    def undo(self):
        if self.history:previous=self.history.pop();self.board.clear();self.board.update(previous);self.save();self.render()
    def fit(self):
        if self.scene.items():self.view.fitInView(self.scene.itemsBoundingRect().adjusted(-30,-30,30,30),Qt.AspectRatioMode.KeepAspectRatio)
    def render(self):
        self.loading=True;self.scene.clear();self.labels=[];self.cards={};window=self
        class Card(QGraphicsRectItem):
            def mouseDoubleClickEvent(card,event):window.edit(card.identity)
        for n in self.board['nodes']:
            card=Card(0,0,n['width'],n['height']);card.identity=n['id'];card.label=n.get('text',n.get('label',n.get('url',n.get('file',''))));card.setPos(n['x'],n['y']);card.setFlags(QGraphicsItem.GraphicsItemFlag.ItemIsMovable|QGraphicsItem.GraphicsItemFlag.ItemIsSelectable)
            color=n.get('color','');card.setBrush(QBrush(QColor(tokens.BOARD_PALETTE.get(color,color if color.startswith('#') else tokens.PAPER))));card.setPen(QPen(QColor(tokens.BOARD_BORDER),1.5));card.setZValue(-1 if n['type']=='group' else 1)
            self.scene.addItem(card);label=QGraphicsTextItem(card);self.labels.append(label);label.setDefaultTextColor(QColor(tokens.BOARD_INK));label.setPlainText(card.label);label.setTextWidth(n['width']-16);label.setPos(8,6);label.setAcceptedMouseButtons(Qt.MouseButton.NoButton)
            label.setFlag(QGraphicsItem.GraphicsItemFlag.ItemClipsToShape,True);card.setFlag(QGraphicsItem.GraphicsItemFlag.ItemClipsChildrenToShape,True);self.cards[n['id']]=card
        from math import atan2,cos,sin
        for e in self.board['edges']:
            a=self.cards[e['fromNode']].sceneBoundingRect().center();b=self.cards[e['toNode']].sceneBoundingRect().center();self.scene.addLine(a.x(),a.y(),b.x(),b.y(),QPen(QColor(tokens.BOARD_LINK),2)).setZValue(0)
            angle=atan2(b.y()-a.y(),b.x()-a.x());mid=(a+b)*.5
            for direction,enabled in [(angle,e.get('toEnd','arrow')=='arrow'),(angle+3.141592653589793,e.get('fromEnd','none')=='arrow')]:
                if enabled:
                    tip=QPointF(mid.x()+18*cos(direction),mid.y()+18*sin(direction));triangle=QPolygonF([tip,QPointF(tip.x()-12*cos(direction-.45),tip.y()-12*sin(direction-.45)),QPointF(tip.x()-12*cos(direction+.45),tip.y()-12*sin(direction+.45))]);self.scene.addPolygon(triangle,QPen(QColor(tokens.BOARD_LINK)),QBrush(QColor(tokens.BOARD_LINK)))
            if e.get('label'):label=self.scene.addText(e['label']);label.setDefaultTextColor(QColor(tokens.BOARD_INK));label.setPos(mid);label.setZValue(3)
        self.loading=False
    def import_canvas(self):
        path,_=QFileDialog.getOpenFileName(self,'Choose JSON Canvas','','JSON Canvas (*.canvas)')
        if not path:return
        from .exchange_files import read_selected
        try:
            canvas=clean_canvas(json.loads(read_selected(path,{'.canvas'})))
            if QMessageBox.question(self,'Import board?',f'Replace this board with {len(canvas["nodes"])} cards and {len(canvas["edges"])} connections? Undo will keep the previous board. Linked files and URLs will remain inert.',QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.Cancel,QMessageBox.StandardButton.Cancel)!=QMessageBox.StandardButton.Yes:return
            self.remember();self.board.update(canvas);self.save();self.render();self.fit()
        except (OSError,ValueError,TypeError,RecursionError) as e:self.status.setText('Could not import canvas: '+str(e))
    def export_canvas(self):
        from .exchange_files import write_new
        try:raw=json.dumps(clean_canvas(self.board),ensure_ascii=False,indent=2)
        except ValueError as e:self.status.setText(str(e));return
        d=QDialog(self);d.setWindowTitle('Review exact canvas export');d.resize(650,500);layout=QVBoxLayout(d);view=QPlainTextEdit();view.setReadOnly(True);view.setPlainText(raw);layout.addWidget(view);buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Save|QDialogButtonBox.StandardButton.Cancel);buttons.accepted.connect(d.accept);buttons.rejected.connect(d.reject);layout.addWidget(buttons)
        if d.exec()!=QDialog.DialogCode.Accepted:return
        path,_=QFileDialog.getSaveFileName(self,'Save a new canvas file','Seneca-board.canvas','JSON Canvas (*.canvas)')
        if path:
            try:write_new(path,raw,{'.canvas'});self.status.setText('New canvas file saved. Review its text before sharing.')
            except (OSError,ValueError) as e:self.status.setText(str(e))
