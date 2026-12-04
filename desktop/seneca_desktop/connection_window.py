"""Reviewed connection test and explicit disconnect/credential deletion."""
from PySide6.QtCore import Qt,Signal
from PySide6.QtWidgets import QDialog,QVBoxLayout,QLabel,QPushButton,QMessageBox
from .theme import PanelHeader, role, WORK_WINDOW
from .tutor_core import Conversation
from .tutor_transport import TutorTransport


class ConnectionWindow(QDialog):
    tested=Signal(bool)
    def __init__(self,study):
        super().__init__(study,WORK_WINDOW);self.study=study
        self.setWindowTitle('Seneca · Connection');self.resize(540,650)
        layout=QVBoxLayout(self);layout.addWidget(PanelHeader('Your AI connection','Connection','Choose, check, and stay in control.'))
        self.summary=QLabel();self.summary.setWordWrap(True);self.summary.setTextFormat(Qt.TextFormat.PlainText);layout.addWidget(self.summary)
        self.note=QLabel('A connection test sends a short test question without your chat history. Cloud tests show the exact request before sending; provider usage charges or quotas may apply.');self.note.setWordWrap(True);layout.addWidget(self.note)
        self.edit=QPushButton('Configure connection…');self.edit.clicked.connect(self.configure);layout.addWidget(self.edit)
        self.connect_button=QPushButton('Reconnect saved connection');self.connect_button.clicked.connect(self.reconnect);layout.addWidget(self.connect_button)
        self.test_button=role(QPushButton('Test connection…'),'primary');self.test_button.clicked.connect(self.test);layout.addWidget(self.test_button)
        self.disconnect_button=QPushButton('Disconnect');self.disconnect_button.clicked.connect(self.disconnect);layout.addWidget(self.disconnect_button)
        self.forget=QPushButton('Forget saved tutor API key…');self.forget.clicked.connect(self.forget_key);layout.addWidget(self.forget)
        self.status=role(QLabel('No test has been run.'),'status');self.status.setWordWrap(True);layout.addWidget(self.status)
        self.stop=QPushButton('Stop test');self.stop.clicked.connect(self.cancel);layout.addWidget(self.stop)
        close=QPushButton('Back');close.clicked.connect(self.close);layout.addWidget(close)
        self.transport=TutorTransport(self);self.token=None;self.tested_config=None
        self.transport.succeeded.connect(self.success);self.transport.failed.connect(self.failure);self.transport.cancelled.connect(self.cancelled)
        self.refresh()

    def refresh(self):
        config=self.study.config or self.study.saved_config
        self.summary.setText(('Connected' if self.study.config else 'Disconnected')+'\n'+config.destination+'\nTutor API key: '+('saved with Windows protection' if config.api_key else 'not saved') if config else 'No provider configured. Add a local server or cloud connection.')
        busy=self.transport.reply is not None
        self.edit.setEnabled(not busy);self.test_button.setEnabled(self.study.config is not None and not busy)
        self.connect_button.setEnabled(config is not None and self.study.config is None and not busy)
        self.disconnect_button.setEnabled(self.study.config is not None and not busy)
        self.forget.setEnabled(config is not None and bool(config.api_key) and not busy);self.stop.setEnabled(busy)

    def configure(self):self.study.configure();self.refresh()
    def reconnect(self):
        try:self.study.set_config(self.study.saved_config)
        except (TypeError,ValueError,AttributeError):self.configure()
        self.refresh()
    def disconnect(self):self.study.disconnect();self.refresh()
    def forget_key(self):
        if QMessageBox.question(self,'Forget saved tutor key?','Remove the tutor API key from this connection and its recovery save? You can keep your model, endpoint and chat history. Transcription and Fish Audio use their own separate keys.',QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.Cancel,QMessageBox.StandardButton.Cancel)!=QMessageBox.StandardButton.Yes:return
        self.study.forget_key();self.status.setText(self.study.state.text());self.refresh()

    def test(self):
        if self.transport.reply is not None or self.study.config is None:return
        if self.study.conversation.pending:
            self.status.setText('Finish or stop the current response first.');return
        from .study_window import RequestPreview
        config=self.study.config;turn=Conversation().prepare('Connection test only: reply with READY.','Explain',help_action=None)
        from .privacy import protect_turn
        try:turn,_=protect_turn(config,turn,self)
        except ValueError as error:self.status.setText(str(error));return
        if config.kind=='cloud' and RequestPreview(config,turn,self).exec()!=QDialog.DialogCode.Accepted:
            self.status.setText('Connection test cancelled. Nothing was sent.');return
        self.token=turn.token;self.tested_config=config;self.status.setText('Testing the configured provider…')
        self.transport.send(config,turn);self.refresh()
    def success(self,token,answer):
        if token!=self.token:return
        if self.study.config!=self.tested_config:
            self.token=None;self.status.setText('The saved connection changed during the test. Test the current connection again.');self.refresh();return
        self.token=None;self.status.setText('Connection works: the provider returned text. This checks access, not tutoring quality. No test messages were added to your chat.')
        self.refresh();self.tested.emit(True)
    def failure(self,token,error):
        if token!=self.token:return
        self.token=None;self.status.setText(error);self.refresh();self.tested.emit(False)
    def cancelled(self,token):
        if token!=self.token:return
        self.token=None;self.status.setText('Test stopped. No test history was saved.');self.refresh()
    def cancel(self):self.transport.cancel()
    def closeEvent(self,event):self.cancel();event.accept()
    def reject(self):self.cancel();super().reject()
