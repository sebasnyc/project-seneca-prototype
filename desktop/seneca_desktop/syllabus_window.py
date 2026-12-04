"""Selected syllabus snapshots to an editable, explicitly approved local course plan."""
import json
from datetime import datetime
from PySide6.QtCore import Qt,QDateTime
from PySide6.QtWidgets import QDialog,QVBoxLayout,QLabel,QPushButton,QPlainTextEdit,QDialogButtonBox,QListWidget,QListWidgetItem,QLineEdit,QTableWidget,QTableWidgetItem,QCheckBox,QDateTimeEdit,QSpinBox,QComboBox,QHBoxLayout,QWidget,QHeaderView
from .theme import PanelHeader, role, WORK_WINDOW
from .daily_core import parse_syllabus,import_syllabus


class SyllabusWindow(QDialog):
    def __init__(self,owner,*,embedded=False):
        super().__init__(owner,Qt.WindowType.Widget if embedded else WORK_WINDOW);self.owner=owner;self.request=None;self.setWindowTitle('Seneca · Syllabus to plan');self.resize(690,720)
        layout=QVBoxLayout(self)
        if not embedded:layout.addWidget(PanelHeader('Your class, organized','Syllabus','Review the details. Make the plan yours.'))
        note=QLabel('Import a syllabus snapshot, then choose it below. Review suggested topics and dates before saving. Missing dates stay unscheduled.');note.setWordWrap(True);layout.addWidget(note)
        self.sources=QListWidget();self.sources.setAccessibleName('Syllabus snapshots');layout.addWidget(self.sources,1)
        refresh=QPushButton('Refresh document snapshots');refresh.clicked.connect(self.refresh);layout.addWidget(refresh)
        generate=role(QPushButton('Draft plan from selected syllabus…'),'primary');generate.clicked.connect(self.generate);layout.addWidget(generate)
        self.editor=QPlainTextEdit();self.editor.setAccessibleName('Editable syllabus plan JSON');self.editor.setPlaceholderText('Or paste a plan JSON with subject, topics, and assignments here. Unknown due dates use null.');layout.addWidget(self.editor,1)
        review=QPushButton('Review imported plan…');review.clicked.connect(self.review_manual);layout.addWidget(review)
        self.editor.hide();review.hide()
        advanced=QPushButton('Advanced · import a structured plan');advanced.clicked.connect(lambda:(self.editor.setVisible(not self.editor.isVisible()),review.setVisible(not review.isVisible())));layout.addWidget(advanced)
        workspace=QPushButton('Open document workspace');workspace.clicked.connect(lambda:(owner.open_workspace(),owner.workspace_view.tabs.setCurrentIndex(1)));layout.addWidget(workspace)
        self.status=role(QLabel('No course plan has been added.'),'status');self.status.setWordWrap(True);self.status.setTextFormat(Qt.TextFormat.PlainText);layout.addWidget(self.status)
        if not embedded:
            close=QPushButton('Back');close.clicked.connect(self.close);layout.addWidget(close)
    def refresh(self):
        self.sources.clear()
        for d in self.owner.workspace().data['documents']:
            item=QListWidgetItem(d['name']+f' · {len(d["pages"])} extracted sections');item.setFlags(item.flags()|Qt.ItemFlag.ItemIsUserCheckable);item.setCheckState(Qt.CheckState.Unchecked);item.setData(Qt.ItemDataRole.UserRole,d['id']);self.sources.addItem(item)
    def generate(self):
        selected=[self.sources.item(i).data(Qt.ItemDataRole.UserRole) for i in range(self.sources.count()) if self.sources.item(i).checkState()==Qt.CheckState.Checked]
        documents=[d for d in self.owner.workspace().data['documents'] if d['id'] in selected]
        if not documents:self.status.setText('Choose at least one reviewed syllabus snapshot.');return
        from .document_core import Excerpt
        excerpts=[];size=0
        # Preserve syllabus page order; never silently omit a later deadline page.
        for d in documents:
            for p in d['pages']:
                if not p['text'].strip():continue
                size+=len(p['text'])
                excerpts.append(Excerpt('S'+str(d['citation_id'])+' p.'+str(p['number']),d['id'],d['name'],p['number'],p['label'],p['text']))
        if size>12000 or len(excerpts)>50:
            self.status.setText('Selected syllabus text is too long for one reviewed request. Import a smaller page range, or make separate plans. No pages were silently omitted.');return
        now=datetime.now().astimezone().isoformat()
        prompt='Extract a draft course plan from the complete supplied syllabus snapshots. Current local date/time: '+now+'. Return only JSON: {"subject":"Course name","topics":["Topic"],"assignments":[{"name":"Assignment","due":"2026-12-01T17:00:00-05:00","minutes":60,"topic":"Topic"}]}. Use actual course dates and timezone only when supported by the syllabus. For ambiguous year/time/timezone or unknown deadlines use null; never guess or copy the example date. Topic must be a listed name or null. Estimates are editable suggestions. At most 80 topics and 100 assignments.'
        from .study_request import StudyRequest
        self.request=StudyRequest(self.owner.ensure_study(),prompt,excerpts,self.review,self)
        self.request.result.hide()
        advanced=QPushButton('Advanced · show/edit raw draft');advanced.clicked.connect(lambda:self.request.result.setVisible(not self.request.result.isVisible()));self.request.layout().insertWidget(self.request.layout().count()-1,advanced)
        self.request.show()
    def review_manual(self):
        try:self.review(self.editor.toPlainText())
        except ValueError as error:self.status.setText(str(error))
    def review(self,raw):
        plan=parse_syllabus(raw)
        dialog=QDialog(self);dialog.setWindowTitle('Approve syllabus plan');dialog.resize(900,700);layout=QVBoxLayout(dialog)
        note=QLabel('Review the course, topics and assignments. Check Set deadline only when the date is known; dates use this device’s local timezone. Save adds a new course and keeps your existing courses.');note.setWordWrap(True);layout.addWidget(note)
        course=QLineEdit(plan['subject']);course.setAccessibleName('Course name');layout.addWidget(course)
        layout.addWidget(QLabel('Topics · one per line'))
        topics=QPlainTextEdit();topics.setPlainText('\n'.join(plan['topics']));topics.setMaximumHeight(110);topics.setAccessibleName('Course topics');layout.addWidget(topics)
        table=QTableWidget(len(plan['assignments']),4);table.setHorizontalHeaderLabels(['Assignment','Deadline · local time','Minutes','Topic']);table.setAccessibleName('Reviewed assignments');layout.addWidget(table,1)
        table.horizontalHeader().setSectionResizeMode(0,QHeaderView.ResizeMode.Stretch)
        table.horizontalHeader().setSectionResizeMode(1,QHeaderView.ResizeMode.ResizeToContents)
        table.horizontalHeader().setSectionResizeMode(2,QHeaderView.ResizeMode.ResizeToContents)
        table.horizontalHeader().setSectionResizeMode(3,QHeaderView.ResizeMode.ResizeToContents)
        controls=[]
        for row,task in enumerate(plan['assignments']):
            table.setItem(row,0,QTableWidgetItem(task['name']))
            date_cell=QWidget();date_row=QHBoxLayout(date_cell);date_row.setContentsMargins(2,2,2,2)
            known=QCheckBox('Set deadline');known.setChecked(task['due'] is not None);date_row.addWidget(known)
            due=QDateTimeEdit(QDateTime.fromString(task['due'],Qt.DateFormat.ISODate).toLocalTime() if task['due'] else QDateTime.currentDateTime().addDays(1))
            due.setCalendarPopup(True);due.setDisplayFormat('MMM d yyyy, h:mm AP');due.setEnabled(known.isChecked());known.toggled.connect(due.setEnabled);date_row.addWidget(due);table.setCellWidget(row,1,date_cell)
            minutes=QSpinBox();minutes.setRange(5,600);minutes.setValue(task['minutes']);table.setCellWidget(row,2,minutes)
            topic=QComboBox();topic.addItem('No topic',None)
            for name in plan['topics']:topic.addItem(name,name)
            topic.setCurrentIndex(topic.findData(task['topic']));table.setCellWidget(row,3,topic)
            controls.append((known,due,minutes,topic));table.setRowHeight(row,44)
        def update_topics():
            names=[line.strip() for line in topics.toPlainText().splitlines() if line.strip()]
            for _,_,_,combo in controls:
                previous=combo.currentData();combo.clear();combo.addItem('No topic',None)
                for name in names:combo.addItem(name,name)
                if previous and previous not in names:combo.addItem(previous+' · rename or choose another',previous)
                combo.setCurrentIndex(max(0,combo.findData(previous)))
        topics.textChanged.connect(update_topics)
        error=QLabel();error.setWordWrap(True);layout.addWidget(error)
        buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Save|QDialogButtonBox.StandardButton.Cancel);layout.addWidget(buttons);buttons.rejected.connect(dialog.reject)
        def accept():
            value={'subject':course.text(),'topics':[line.strip() for line in topics.toPlainText().splitlines() if line.strip()],'assignments':[]}
            for row,(known,due,minutes,topic) in enumerate(controls):
                value['assignments'].append({'name':table.item(row,0).text(),'due':due.dateTime().toPython().astimezone().isoformat() if known.isChecked() else None,'minutes':minutes.value(),'topic':topic.currentData()})
            try:dialog.plan=parse_syllabus(json.dumps(value))
            except ValueError as e:error.setText(str(e));return
            dialog.accept()
        buttons.accepted.connect(accept)
        if dialog.exec()!=QDialog.DialogCode.Accepted:return
        subject=import_syllabus(self.owner.workspace(),dialog.plan);self.owner.save_workspace()
        if self.owner.workspace_view:self.owner.workspace_view.refresh()
        self.editor.setPlainText(json.dumps(dialog.plan,indent=2,ensure_ascii=False));self.status.setText('Added '+subject['name']+f'. {len(subject["unscheduled"])} assignment(s) need dates in the workspace. No study activity was marked complete.')
    def showEvent(self,event):super().showEvent(event);self.refresh()
    def closeEvent(self,event):
        if self.request:self.request.cancel()
        event.accept()
    def reject(self):
        if self.request:self.request.cancel()
        super().reject()
