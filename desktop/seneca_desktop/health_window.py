"""Native recovery and sanitized diagnostics remain usable without WebEngine rendering."""
from .theme import PanelHeader, WORK_WINDOW
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog,QVBoxLayout,QHBoxLayout,QLabel,QPlainTextEdit,QPushButton,QApplication
from .diagnostics import ProcessSample,health_report,report_text

class HealthWindow(QDialog):
    def __init__(self,owner):
        super().__init__(owner,WORK_WINDOW);self.owner=owner;self.sampler=ProcessSample();self.setWindowTitle('Seneca · Help and diagnostics');self.resize(640,690)
        layout=QVBoxLayout(self);layout.addWidget(PanelHeader('System support','Diagnostics','Keep Seneca within reach.'))
        intro=QLabel('F1: this panel · Ctrl+Comma: Settings · Ctrl+Shift+P: pause/resume · Ctrl+Shift+H: return home. Shortcuts work only while a Seneca window has focus.');intro.setWordWrap(True);layout.addWidget(intro)
        self.report=QPlainTextEdit();self.report.setReadOnly(True);self.report.setAccessibleName('Sanitized diagnostic report');layout.addWidget(self.report,1)
        note=QLabel('Refresh samples this Python process; WebEngine children and GPU memory are excluded. Copy is explicit, and nothing is uploaded. No prompts, file paths, model IDs, endpoints, keys, audio or raw errors are included.');note.setWordWrap(True);layout.addWidget(note)
        row=QHBoxLayout()
        for text,callback in [('Refresh report',self.refresh),('Copy report',self.copy_report),('Safe mode',owner.enter_safe_mode)]:
            button=QPushButton(text);button.clicked.connect(callback);row.addWidget(button)
        layout.addLayout(row)
        reports=QPushButton('Review / send a problem report');reports.clicked.connect(owner.open_reports);layout.addWidget(reports)
        row=QHBoxLayout()
        for text,callback in [('Retry avatar',owner.retry),('Return home',owner.reset_position),('Close',self.close)]:
            button=QPushButton(text);button.clicked.connect(callback);row.addWidget(button)
        layout.addLayout(row);self.refresh()
    def refresh(self):self.report.setPlainText(report_text(health_report(self.owner,self.sampler)))
    def copy_report(self):QApplication.clipboard().setText(self.report.toPlainText())

class RecoveryWindow(QDialog):
    def __init__(self,owner):
        super().__init__(owner,Qt.WindowType.Tool|Qt.WindowType.WindowStaysOnTopHint);self.owner=owner
        self.setWindowTitle('Seneca · Avatar recovery');self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating);self.resize(390,210)
        layout=QVBoxLayout(self);message=QLabel('Seneca’s avatar could not finish loading or stopped rendering. Your native controls are still available. Retry once, use Safe mode for a quiet recovery session, or quit.');message.setWordWrap(True);layout.addWidget(message)
        for label,callback in [('Retry avatar',owner.retry),('Safe mode / Settings',owner.enter_safe_mode),('Help and diagnostics',owner.open_health),('Report a problem',owner.open_reports),('Quit Seneca',owner.request_quit)]:
            button=QPushButton(label);button.clicked.connect(callback);layout.addWidget(button)
