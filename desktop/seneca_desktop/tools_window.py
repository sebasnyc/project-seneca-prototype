"""User-operated study tools, with a separate review for every file/app action."""
from .theme import PanelHeader
import sys
from pathlib import Path
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QDialog,QVBoxLayout,QHBoxLayout,QLabel,QPushButton,QPlainTextEdit,QFileDialog,QDialogButtonBox,QTabWidget,QWidget,QTableWidget,QTableWidgetItem,QHeaderView)
from .tools_core import ApprovalGate,AuditLog,ReadPlan,SavePlan,CalculatorPlan,prepare_read,prepare_save,prepare_calculator,target
from .tool_files import MAX_FILE_BYTES
from .tools_runner import ToolRunner

class ActionReview(QDialog):
    def __init__(self,plan,parent=None):
        super().__init__(parent);self.setWindowTitle('Review this action');self.resize(540,410 if isinstance(plan,SavePlan) else 270)
        self.plan=plan;layout=QVBoxLayout(self)
        summary=QLabel(plan.action+'\n'+target(plan));summary.setTextFormat(Qt.TextFormat.PlainText);summary.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse);summary.setWordWrap(True);layout.addWidget(summary)
        if isinstance(plan,ReadPlan):
            description=f'Read this one selected UTF-8 .txt/.md file ({plan.file_identity[2]:,} bytes) into a local preview. Its contents have not been read yet. Nothing will be added to the draft or sent to an AI until you choose those separate steps.';label='Read this file'
        elif isinstance(plan,SavePlan):
            description=f'Create one new UTF-8 file ({len(plan.text.encode("utf-8")):,} bytes) containing exactly the notes below. Existing files are never overwritten. Nothing is uploaded.';label='Create this note'
            preview=QPlainTextEdit();preview.setReadOnly(True);preview.setPlainText(plan.text);preview.setAccessibleName('Exact note to create');layout.addWidget(preview,1)
        else:
            description='Request one launch of the system Windows Calculator shown above, with no arguments. Seneca will not type into it, control other windows or execute a shell command. Cancel prevents the launch; a submitted launch cannot be recalled.';label='Launch Calculator'
        note=QLabel(description);note.setWordWrap(True);layout.addWidget(note)
        buttons=QDialogButtonBox();buttons.addButton('Cancel',QDialogButtonBox.ButtonRole.RejectRole)
        approve=buttons.addButton(label,QDialogButtonBox.ButtonRole.AcceptRole);approve.setAutoDefault(False);approve.setDefault(False)
        buttons.accepted.connect(self.accept);buttons.rejected.connect(self.reject);layout.addWidget(buttons)

class ToolsWindow(QWidget):
    def __init__(self,study):
        super().__init__(study);self.study=study
        self.gate=ApprovalGate();self.audit=AuditLog();self.runner=ToolRunner(self.gate,self);self.runner.finished.connect(self.receive_result)
        self.snapshot=None;self.review=None;self.epoch=0;self.job_epoch=0
        layout=QVBoxLayout(self);layout.addWidget(PanelHeader('Study utilities','Tools','A few useful tools. Every action stays yours.'))
        intro=QLabel('Choose an action, review it, then approve. Model replies and file contents never execute commands. These tools make no AI or network requests.');intro.setWordWrap(True);layout.addWidget(intro)
        self.tabs=QTabWidget();layout.addWidget(self.tabs,1)
        sources=QWidget();source=QVBoxLayout(sources);self.choose=QPushButton('Choose a text / Markdown file…');self.choose.clicked.connect(self.choose_file);source.addWidget(self.choose)
        self.source=QLabel('No file selected');self.source.setWordWrap(True);self.source.setTextFormat(Qt.TextFormat.PlainText);source.addWidget(self.source)
        self.preview=QPlainTextEdit();self.preview.setReadOnly(True);self.preview.setAccessibleName('Selected file snapshot');self.preview.setPlaceholderText('A reviewed, read-only snapshot will appear here. Only the file you choose is read.');source.addWidget(self.preview,1)
        self.add=QPushButton('Add this snapshot to the Study draft');self.add.clicked.connect(self.add_to_draft);source.addWidget(self.add)
        self.tabs.addTab(sources,'Study file')
        notes=QWidget();note=QVBoxLayout(notes);self.use_reply=QPushButton('Use the latest tutor reply');self.use_reply.clicked.connect(self.use_latest);note.addWidget(self.use_reply)
        self.notes=QPlainTextEdit();self.notes.setAccessibleName('Study note to save');self.notes.setPlaceholderText('Write or paste notes here, or use the latest reply. You will review the exact contents and choose a new .txt/.md filename.');note.addWidget(self.notes,1)
        if study.profile:
            draft=study.profile.data.get('note_draft','')
            if isinstance(draft,str):self.notes.setPlainText(draft)
            self.notes.textChanged.connect(lambda:study.profile.put('note_draft',self.notes.toPlainText()))
        self.save=QPushButton('Save as a new note…');self.save.clicked.connect(self.choose_save);note.addWidget(self.save);self.tabs.addTab(notes,'Notes')
        apps=QWidget();app=QVBoxLayout(apps);explain=QLabel('Choose Calculator or the fixed local security checks below. Custom commands and voice-triggered app actions are not supported.');explain.setWordWrap(True);app.addWidget(explain)
        self.calculator=QPushButton('Review Windows Calculator launch…');self.calculator.clicked.connect(self.open_calculator);self.calculator.setEnabled(sys.platform=='win32');app.addWidget(self.calculator)
        available=QLabel('Available on Windows 11.' if sys.platform=='win32' else 'Calculator launch is disabled on this non-Windows desktop.');app.addWidget(available);security=QPushButton('Open local security terminal…');security.clicked.connect(lambda:study.owner.open_security() if hasattr(study.owner,'open_security') else None);app.addWidget(security);app.addStretch();self.tabs.addTab(apps,'Apps / security')
        activity=QWidget();history=QVBoxLayout(activity);notice=QLabel('Session-only activity · last 200 events · elapsed time since Tools opened. File paths and outcomes are recorded here; file contents, notes, keys and audio are not. Closing the app clears the log.');notice.setWordWrap(True);history.addWidget(notice)
        self.table=QTableWidget(0,5);self.table.setHorizontalHeaderLabels(['Elapsed','Action','Result','Target','Details']);self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers);self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents);history.addWidget(self.table,1);self.tabs.addTab(activity,'Activity')
        self.status=QLabel('No tool action has run. Read limits: 64 KiB / 8,000 characters. Save limit: 64 KiB.');self.status.setTextFormat(Qt.TextFormat.PlainText);self.status.setWordWrap(True);layout.addWidget(self.status)
        row=QHBoxLayout();self.cancel=QPushButton('Cancel pending action');self.cancel.clicked.connect(self.cancel_work);row.addWidget(self.cancel)
        layout.addLayout(row);self.notes.textChanged.connect(self.sync);self.sync()

    def record(self,action,outcome,path,detail=''):
        self.audit.record(action,outcome,path,detail);self.table.setRowCount(len(self.audit.entries))
        for row,item in enumerate(self.audit.entries):
            for col,value in enumerate((item.elapsed,item.action,item.outcome,item.target,item.detail)):self.table.setItem(row,col,QTableWidgetItem(value))
        self.table.scrollToBottom()
    def sync(self):
        idle=not self.runner.busy and self.review is None
        self.choose.setEnabled(idle);self.add.setEnabled(idle and self.snapshot is not None);self.use_reply.setEnabled(idle)
        self.save.setEnabled(idle and bool(self.notes.toPlainText().strip()));self.calculator.setEnabled(idle and sys.platform=='win32')
        self.cancel.setEnabled(not idle)
    def choose_file(self):
        if self.runner.busy:return
        name,_=QFileDialog.getOpenFileName(self,'Choose one local study file','','Text and Markdown (*.txt *.md)')
        if name:self.read_selected(name)
    def read_selected(self,name):
        try:plan=prepare_read(name)
        except (OSError,ValueError) as error:self.problem('Read selected text file',name,error);return
        self.review_and_run(plan)
    def choose_save(self):
        if self.runner.busy:return
        if not self.notes.toPlainText().strip():return
        name,_=QFileDialog.getSaveFileName(self,'Create a new study note','Seneca-notes.txt','Text and Markdown (*.txt *.md)',options=QFileDialog.Option.DontConfirmOverwrite)
        if not name:return
        if not Path(name).suffix:name+='.txt'
        self.save_selected(name)
    def save_selected(self,name):
        try:plan=prepare_save(name,self.notes.toPlainText())
        except (OSError,ValueError) as error:self.problem('Create new study note',name,error);return
        self.review_and_run(plan)
    def open_calculator(self):
        try:plan=prepare_calculator()
        except (OSError,ValueError) as error:self.problem('Request Windows Calculator launch','Windows Calculator',error);return
        self.review_and_run(plan)
    def review_and_run(self,plan):
        if self.runner.busy:return
        epoch=self.epoch;dialog=ActionReview(plan,self);self.review=dialog;self.sync()
        accepted=dialog.exec()==QDialog.DialogCode.Accepted;self.review=None
        if not accepted or epoch!=self.epoch or not self.isVisible():
            self.record(plan.action,'Cancelled',target(plan),'Review cancelled; the reviewed action was not submitted.');self.status.setText('Action not submitted.');self.sync();return
        self.record(plan.action,'Approved',target(plan),'One use, for this exact reviewed action.')
        self.job_epoch=self.epoch;permit=self.gate.approve(plan)
        try:self.runner.submit(plan,permit)
        except ValueError as error:self.problem(plan.action,target(plan),error);return
        self.status.setText('Working on the approved action…');self.sync()
    def receive_result(self,result):
        self.record(result.action,result.outcome,result.target,result.message)
        if result.action=='Read selected text file' and result.outcome=='Completed':
            if self.job_epoch==self.epoch and self.isVisible():
                self.snapshot=result.value;self.preview.setPlainText(self.snapshot.text);self.source.setText(self.snapshot.path+f'\n{self.snapshot.size:,} bytes · local snapshot; tools never upload')
            else:
                self.record(result.action,'Discarded',result.target,'Read completed after cancellation/close; no text was added to the draft.')
        self.status.setText(result.message);self.sync()
    def add_to_draft(self):
        if self.snapshot is None or self.runner.busy:return
        fragment='[Selected study file: '+Path(self.snapshot.path).name+']\n'+self.snapshot.text
        try:self.study.append_tool_draft(fragment)
        except ValueError as error:self.problem('Add snapshot to draft',self.snapshot.path,error);return
        self.record('Add snapshot to draft','Added',self.snapshot.path,'Added the reviewed text; no AI request was sent.')
        self.status.setText('Snapshot added to the Study draft. Review it and press Send when ready; cloud requests still show the exact outgoing text.')
    def use_latest(self):
        text=next((m['content'] for m in reversed(self.study.conversation.messages) if m['role']=='assistant'),'')
        if not text:self.status.setText('There is no received tutor reply yet. You can write your own notes.');return
        if len(text.encode('utf-8'))>MAX_FILE_BYTES:self.status.setText('That reply exceeds the note limit. Copy a smaller selection yourself.');return
        self.notes.setPlainText(text);self.status.setText('Latest reply copied to the note editor. Review/edit it before saving.')
    def problem(self,action,path,error):
        self.record(action,'Failed',str(path),str(error));self.status.setText(str(error));self.sync()
    def cancel_work(self):
        self.epoch+=1;self.gate.revoke();self.runner.cancel()
        if self.review:self.review.reject()
        self.snapshot=None;self.preview.clear();self.source.setText('No file selected')
        self.status.setText('Cancellation requested. A completed save or accepted app launch cannot be undone here.' if self.runner.busy else 'Pending actions and the file snapshot were discarded.')
        self.sync()
    def reject(self):self.cancel_work();super().reject()
    def closeEvent(self,event):self.cancel_work();event.accept()
    def hideEvent(self,event):self.cancel_work();super().hideEvent(event)
    def shutdown(self):self.cancel_work();self.runner.shutdown();self.close()
