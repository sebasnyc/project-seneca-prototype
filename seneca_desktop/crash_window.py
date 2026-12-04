"""User-reviewed browser delivery. No automatic upload, GitHub token or fake sent status."""
from PySide6.QtCore import Qt,QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QDialog,QVBoxLayout,QHBoxLayout,QLabel,QPushButton,QComboBox,QPlainTextEdit,QCheckBox,QApplication,QMessageBox
from .theme import PanelHeader, role, WORK_WINDOW
from .crash_core import CrashStore,report,issue_body,issue_url,ISSUES


class CrashWindow(QDialog):
    def __init__(self,owner):
        super().__init__(owner,WORK_WINDOW);self.owner=owner
        self.setWindowTitle('Seneca · Report a problem');self.resize(660,740)
        recorder=getattr(owner,'crash_recorder',None)
        self.store=recorder.store if recorder else None;self.current=None;self.records=[]
        layout=QVBoxLayout(self);layout.addWidget(PanelHeader('Help Seneca improve','Reports','Review it. Share only when you choose.'))
        self.notice=QLabel('Reports stay on this PC until you choose to share. GitHub reports are PUBLIC and require your browser login. Opening a draft does not submit it.');self.notice.setWordWrap(True);layout.addWidget(self.notice)
        self.choices=QComboBox();self.choices.setAccessibleName('Saved local error reports');self.choices.currentIndexChanged.connect(self.select);layout.addWidget(self.choices)
        row=QHBoxLayout();refresh=QPushButton('Refresh');refresh.clicked.connect(self.refresh);row.addWidget(refresh)
        manual=QPushButton('New problem report');manual.clicked.connect(self.manual);row.addWidget(manual)
        delete=QPushButton('Delete local report');delete.clicked.connect(self.delete);row.addWidget(delete);layout.addLayout(row)
        self.context=QLabel();self.context.setWordWrap(True);self.context.setTextFormat(Qt.TextFormat.PlainText);layout.addWidget(self.context)
        self.notes=QPlainTextEdit();self.notes.setMaximumHeight(90);self.notes.setPlaceholderText('Optional: what happened? Avoid names, keys, personal information or pasted chat. Up to 600 characters.');self.notes.setAccessibleName('Optional reproduction steps');self.notes.textChanged.connect(self.update_preview);layout.addWidget(self.notes)
        self.preview=QPlainTextEdit();self.preview.setReadOnly(True);self.preview.setAccessibleName('Exact report to share');layout.addWidget(self.preview,1)
        self.approval=QCheckBox('I reviewed this report and want to open a public GitHub draft');layout.addWidget(self.approval)
        row=QHBoxLayout();self.open=role(QPushButton('Open GitHub report draft'),'primary');self.open.clicked.connect(self.open_draft);row.addWidget(self.open)
        copy=QPushButton('Copy reviewed report');copy.clicked.connect(self.copy);row.addWidget(copy);layout.addLayout(row)
        self.status=role(QLabel('Nothing has been shared.'),'status');self.status.setWordWrap(True);self.status.setTextFormat(Qt.TextFormat.PlainText);layout.addWidget(self.status)
        close=QPushButton('Back');close.clicked.connect(self.close);layout.addWidget(close);self.refresh()
    def refresh(self):
        self.records=self.store.load() if self.store else []
        self.choices.blockSignals(True);self.choices.clear()
        for r in self.records:self.choices.addItem(r['time']+' · '+r['kind'],r['id'])
        self.choices.blockSignals(False)
        if self.records:self.select(0)
        else:self.manual()
    def select(self,index):
        if not 0<=index<len(self.records):return
        self.current=self.records[index];self.notes.clear();self.update_preview()
    def manual(self):self.current=report('manual');self.notes.clear();self.update_preview()
    def update_preview(self):
        self.approval.setChecked(False)
        if not self.current:return
        text='This contains only limited technical metadata. No raw error message, file paths, chats, documents, audio or saved keys are collected.'
        if self.current['kind']=='previous_session_ended':text='The previous session ended without normal shutdown. This could be a crash, forced quit, power loss or Windows shutdown; it is not a confirmed crash.'
        self.context.setText(text)
        try:self.preview.setPlainText(issue_body(self.current,self.protected_notes()));self.open.setEnabled(True)
        except ValueError as error:self.preview.clear();self.status.setText(str(error));self.open.setEnabled(False)
    def protected_notes(self):
        from .privacy import scrub,policy
        return scrub(self.notes.toPlainText(),policy(self)['terms'])[0]
    def open_draft(self):
        if not self.approval.isChecked():self.status.setText('Review the report and check the public-sharing box first.');return
        try:url=issue_url(self.current,self.protected_notes())
        except ValueError as error:self.status.setText(str(error));return
        if QDesktopServices.openUrl(QUrl(url)):self.status.setText('Draft opened. Nothing is sent yet: review it in GitHub and press Submit new issue to share it.')
        else:self.status.setText('The browser could not open. Copy the reviewed report and paste it at '+ISSUES)
    def copy(self):
        if self.preview.toPlainText():QApplication.clipboard().setText(self.preview.toPlainText());self.status.setText('Report copied. It has not been sent.')
    def delete(self):
        if not self.store or not self.current:return
        if QMessageBox.question(self,'Delete local report?','Delete this report from this PC? This does not delete any GitHub issue you already submitted.',QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.Cancel,QMessageBox.StandardButton.Cancel)!=QMessageBox.StandardButton.Yes:return
        try:self.store.delete(self.current['id']);self.refresh()
        except OSError:self.status.setText('Could not delete the local report.')
