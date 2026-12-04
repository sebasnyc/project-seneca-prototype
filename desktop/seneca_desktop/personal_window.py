"""Small local personal touches and optional effort milestones."""
from PySide6.QtWidgets import QWidget,QVBoxLayout,QLabel,QComboBox,QCheckBox,QPushButton
from PySide6.QtCore import Qt
from .theme import PanelHeader
from .brain_core import ACCENTS


def milestones(data,known=()):
    earned=[]
    if data.get('brain_notes'):earned.append('First connected note')
    if data.get('school_captures'):earned.append('First after-class check-in')
    if sum(s.get('minutes',0) for s in data.get('sessions',[]))>=25:earned.append('25 minutes of completed focus')
    from .brain_core import graph_edges
    if 'Ideas linked together' not in known and any(e['kind']=='note link' for e in graph_edges(data)):earned.append('Ideas linked together')
    return earned


class PersonalWindow(QWidget):
    def __init__(self,owner):
        super().__init__(owner);self.owner=owner;layout=QVBoxLayout(self);layout.addWidget(PanelHeader('A companion of your own','Personal touches','Small choices. A little encouragement.'))
        pref=owner.profile.data.get('personal_touches',{}) if owner.profile else {};layout.addWidget(QLabel('Optic accent · match Seneca’s theme or choose a separate accent here. Change the full shell and trim in Settings → Appearance.'))
        self.accent=QComboBox();self.accent.addItems(['Match theme',*ACCENTS]);self.accent.setCurrentText(pref.get('accent','Match theme'));layout.addWidget(self.accent)
        layout.addWidget(QLabel('Favorite resting pose'));self.pose=QComboBox()
        for label,value in [('Standing','idle'),('Sitting','sit'),('Looking left','left'),('Looking right','right')]:self.pose.addItem(label,value)
        self.pose.setCurrentIndex(max(0,self.pose.findData(pref.get('pose','idle'))));layout.addWidget(self.pose)
        self.rewards=QCheckBox('Celebrate small effort milestones');self.rewards.setChecked(pref.get('rewards',False));layout.addWidget(self.rewards)
        earned=list(dict.fromkeys(pref.get('earned',[])+milestones(owner.workspace().data)));status=QLabel('Earned through your activity:\n'+('\n'.join('✓ '+v for v in earned) if earned else 'A note, a check-in or a completed focus block is a place to start.'));status.setWordWrap(True);status.setTextFormat(Qt.TextFormat.PlainText);layout.addWidget(status)
        note=QLabel('All accents are available. Milestones are optional, stay earned, and reflect effort rather than grades. Quiet Study and reduced motion remain in control.');note.setWordWrap(True);layout.addWidget(note)
        apply=QPushButton('Save and settle into my favorite pose');apply.clicked.connect(self.save);layout.addWidget(apply)
        for label in self.findChildren(QLabel):label.setWordWrap(True)
    def save(self):
        old=self.owner.profile.data.get('personal_touches',{}) if self.owner.profile else {};value={'accent':self.accent.currentText(),'pose':self.pose.currentData(),'rewards':self.rewards.isChecked(),'earned':list(dict.fromkeys(old.get('earned',[])+milestones(self.owner.workspace().data)))}
        if self.owner.profile:self.owner.profile.put('personal_touches',value)
        self.owner.apply_personal_touches(value);self.owner.open_today()
