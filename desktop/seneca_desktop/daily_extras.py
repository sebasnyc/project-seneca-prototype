"""Local convenience panels. Searching and actions never send AI requests."""
from datetime import datetime
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog,QWidget,QVBoxLayout,QHBoxLayout,QLineEdit,QListWidget,QListWidgetItem,QLabel,QPushButton,QSpinBox,QCheckBox,QFormLayout,QTimeEdit,QApplication,QPlainTextEdit
from .theme import PanelHeader


def quiet_hours(data,hour):
    if not data.get('quiet_hours_enabled',False):return False
    start=data.get('quiet_hours_start',22);end=data.get('quiet_hours_end',8)
    return start<=hour<end if start<end else hour>=start or hour<end


def search_local(data,query):
    words=query.casefold().split()
    if not words:return []
    results=[]
    def add(kind,title,body,ref):
        if len(results)<100 and all(w in (title+' '+body).casefold() for w in words):results.append((kind,title,body,ref))
    workspace=data.get('workspace',{})
    for s in workspace.get('subjects',[]):
        for r in [s]+s.get('topics',[]):
            add('Course notes',s['name']+' / '+r['name'],'\n'.join(r.get(k,'') for k in ('notes','checkpoint','scratchpad')),('course',s['id'],r.get('id') if r is not s else None))
            for b in r.get('bookmarks',[]):add('Pinned answer',b['title'],b['text'],('course',s['id'],r.get('id') if r is not s else None))
            for g in r.get('glossary',[]):add('Glossary',g['term'],g['definition'],('course',s['id'],r.get('id') if r is not s else None))
    for n in workspace.get('brain_notes',[]):add('Connected note',n['title'],n['body']+' '+' '.join(n.get('tags',[])),('note',n['id']))
    for d in workspace.get('documents',[]):add('Source snapshot',d['name'],'\n'.join(p['text'] for p in d['pages']),None)
    for r in data.get('chat_library',{}).get('records',[]):add('Conversation',r['title'],'\n'.join(m['content'] for m in r['state'].get('messages',[]))+'\n'+r['state'].get('draft',''),('chat',r['id']))
    add('Note draft','Unsent note',data.get('note_draft',''),None)
    return results


class ActionPalette(QWidget):
    def __init__(self,owner):
        super().__init__(owner);self.owner=owner
        layout=QVBoxLayout(self);self.query=QLineEdit();self.query.setPlaceholderText('Find an action…');layout.addWidget(self.query);self.list=QListWidget();layout.addWidget(self.list)
        self.actions=[('Engineering assistant · Project guides & resources',owner.open_engineering),('Teach Seneca',owner.open_teach),('Second brain',owner.open_brain),('School day',owner.open_school),('Personal touches',owner.open_personal),('Today',owner.open_today),('Opportunities: internships, jobs, research, scholarships',owner.open_opportunities),('My courses',owner.open_courses),('Search my study material',owner.open_search),('Quick question',owner.open_quick_chat),('Subjects and documents',owner.open_workspace),('Weekly study summary',owner.open_weekly),('Quiet Study on / off',lambda:owner.set_quiet(not owner.manual_quiet)),('Privacy controls',owner.open_privacy),('Backup and restore',owner.open_backup),('Transcription and voice',lambda:owner.ensure_study().open_voice()),('Report a problem',owner.open_reports),('Updates',owner.open_updates),('Settings',owner.open_preferences),('Menu',owner.open_controls),('Perch on taskbar',owner.perch_taskbar)]
        self.query.textChanged.connect(self.refresh);self.query.returnPressed.connect(self.run);self.list.itemActivated.connect(self.run);self.refresh()
    def refresh(self):
        self.list.clear()
        for i,(name,_) in enumerate(self.actions):
            if self.query.text().casefold() in name.casefold():item=QListWidgetItem(name);item.setData(Qt.ItemDataRole.UserRole,i);self.list.addItem(item)
        self.list.setCurrentRow(0)
    def run(self,*_):
        item=self.list.currentItem()
        if item:self.owner.open_today();self.actions[item.data(Qt.ItemDataRole.UserRole)][1]()
    def showEvent(self,event):super().showEvent(event);self.query.setFocus();self.query.selectAll()


class LocalSearch(QDialog):
    def __init__(self,owner):
        super().__init__(owner);self.owner=owner;self.rows=[];self.setWindowTitle('Seneca · Search my study material');self.resize(740,680)
        layout=QVBoxLayout(self);layout.addWidget(QLabel('Local search · conversations, notes and source snapshots. No internet request.'))
        self.query=QLineEdit();self.query.setPlaceholderText('Words to find…');layout.addWidget(self.query);self.list=QListWidget();layout.addWidget(self.list);self.preview=QPlainTextEdit();self.preview.setReadOnly(True);layout.addWidget(self.preview)
        open_button=QPushButton('Open selected course / conversation');open_button.clicked.connect(self.open_result);layout.addWidget(open_button)
        self.query.textChanged.connect(self.search);self.list.currentRowChanged.connect(self.select)
    def search(self):
        study=self.owner.ensure_study();study.persist();data=dict(self.owner.profile.data) if self.owner.profile else {'chat_library':study.library.export()};data['workspace']=self.owner.workspace().data
        self.rows=search_local(data,self.query.text());self.list.clear();self.preview.clear()
        for kind,title,_,ref in self.rows:self.list.addItem(kind+' · '+title)
        self.list.setCurrentRow(0)
    def select(self,i):self.preview.setPlainText(self.rows[i][2] if 0<=i<len(self.rows) else '')
    def open_result(self):
        i=self.list.currentRow()
        if not 0<=i<len(self.rows):return
        ref=self.rows[i][3]
        if not ref:return
        if ref[0]=='note':self.owner.open_brain();self.owner.brain.open_note(ref[1])
        elif ref[0]=='chat':self.owner.ensure_study().switch_chat(ref[1]);self.owner.open_study()
        else:
            self.owner.open_courses();v=self.owner.course_view;v.courses.setCurrentIndex(v.courses.findData(ref[1]));v.topics.setCurrentIndex(max(0,v.topics.findData(ref[2])));v.tabs.setCurrentIndex(0)


class WeeklyWindow(QWidget):
    def __init__(self,owner):
        super().__init__(owner);self.owner=owner;layout=QVBoxLayout(self);layout.addWidget(PanelHeader('Your effort adds up','This week','A reflection, never a ranking.'));self.body=QLabel();self.body.setWordWrap(True);self.body.setTextFormat(Qt.TextFormat.PlainText);layout.addWidget(self.body);refresh=QPushButton('Refresh');refresh.clicked.connect(self.refresh);layout.addWidget(refresh);self.refresh()
    def refresh(self):
        from .course_core import weekly_summary
        r=weekly_summary(self.owner.workspace().data)
        self.body.setText(f'{r["from"]} to {r["to"]}\n\nFocus: {r["focus_minutes"]} completed minutes\nAssignments completed: {r["assignments_completed"]}\nPractice attempts: {r["practice_attempts"]} across {r["distinct_items"]} items\nReviewed answer-key matches: {r["reviewed_key_matches"]}/{r["reviewed_key_attempts"]}\nSelf-reported card recall: {r["self_reported_recall"]}\n\n'+r['note'])


def apply_scale(percent):
    from .ui.typography import apply_scale as apply_theme_scale
    apply_theme_scale(QApplication.instance(), percent)


class ComfortWindow(QDialog):
    def __init__(self,owner):
        super().__init__(owner);self.owner=owner;self.setWindowTitle('Seneca · Reading and quiet hours');form=QFormLayout(self);data=owner.profile.data if owner.profile else {}
        self.scale=QSpinBox();self.scale.setRange(100,150);self.scale.setSingleStep(10);self.scale.setSuffix('%');self.scale.setValue(owner.profile.account.scale() if owner.profile and owner.profile.account else data.get('interface_scale',100));form.addRow('Text size',self.scale)
        self.hours=QCheckBox('Keep reminders quiet during these hours');self.hours.setChecked(data.get('quiet_hours_enabled',False));form.addRow(self.hours)
        self.start=QSpinBox();self.start.setRange(0,23);self.start.setValue(data.get('quiet_hours_start',22));form.addRow('From hour (local)',self.start)
        self.end=QSpinBox();self.end.setRange(0,23);self.end.setValue(data.get('quiet_hours_end',8));form.addRow('Until hour (local)',self.end)
        self.reduced=QCheckBox('Reduced motion · pause avatar animation');self.reduced.setChecked(owner.user_paused);form.addRow(self.reduced)
        save=QPushButton('Save');save.clicked.connect(self.save);form.addRow(save)
    def save(self):
        if self.owner.profile:
            for k,v in [('interface_scale',self.scale.value()),('quiet_hours_enabled',self.hours.isChecked()),('quiet_hours_start',self.start.value()),('quiet_hours_end',self.end.value())]:self.owner.profile.put(k,v)
        apply_scale(self.scale.value());self.owner.set_paused(self.reduced.isChecked());self.accept()
