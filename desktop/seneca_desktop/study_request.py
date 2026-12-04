"""Separate reviewed generation requests; results never become actions automatically."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog,QVBoxLayout,QLabel,QPlainTextEdit,QPushButton,QHBoxLayout
from .theme import role
from .tutor_core import Conversation
from .tutor_transport import TutorTransport
from .document_core import context


class StudyRequest(QDialog):
    def __init__(self,study,prompt,excerpts,review,parent=None,*,mode='Explain'):
        super().__init__(parent);self.study=study;self.excerpts=list(excerpts);self.submitted_excerpts=[];self.review=review;self.token=None;self.mode=mode
        self.setWindowTitle('Seneca · Generate study material');self.resize(680,720);self.setWindowModality(Qt.WindowModality.ApplicationModal)
        layout=QVBoxLayout(self);note=QLabel('Review the task below. A cloud request shows its exact context before sending. Generated topics and answer keys need your review before they enter the workspace.');note.setWordWrap(True);layout.addWidget(note)
        self.prompt=QPlainTextEdit();self.prompt.setPlainText(prompt);self.prompt.setAccessibleName('Study generation task');layout.addWidget(self.prompt,1)
        self.result=QPlainTextEdit();self.result.setAccessibleName('Generated study material for review');self.result.setPlaceholderText('The real model response will appear here. You can correct its JSON before reviewing it.');layout.addWidget(self.result,1)
        self.status=role(QLabel('No request has been sent.'),'status');self.status.setWordWrap(True);layout.addWidget(self.status)
        row=QHBoxLayout();self.send=QPushButton('Generate with Seneca…');self.send.clicked.connect(self.generate);row.addWidget(self.send)
        self.apply=QPushButton('Review for workspace…');self.apply.setEnabled(False);self.apply.clicked.connect(self.apply_result);row.addWidget(self.apply)
        stop=QPushButton('Stop');stop.clicked.connect(self.cancel);row.addWidget(stop);layout.addLayout(row)
        sources=QPushButton('Review supplied sources');sources.clicked.connect(self.show_sources);layout.addWidget(sources)
        close=QPushButton('Back');close.clicked.connect(self.close);layout.addWidget(close)
        self.transport=TutorTransport(self);self.transport.succeeded.connect(self.success);self.transport.failed.connect(self.failure);self.transport.cancelled.connect(self.cancelled)
    def generate(self):
        if self.transport.reply is not None:return
        if self.study.config is None:self.study.configure()
        if self.study.config is None:return
        from .study_window import RequestPreview
        try:turn=Conversation().prepare(self.prompt.toPlainText(),self.mode,context(self.excerpts),len(self.excerpts),help_action=None)
        except ValueError as error:self.status.setText(str(error));return
        config=self.study.config
        from .privacy import protect_turn
        try:turn,_=protect_turn(config,turn,self)
        except ValueError as error:self.status.setText(str(error));return
        shared=self.excerpts
        if config.kind=='cloud':
            from dataclasses import replace
            from .privacy import scrub,policy
            terms=policy(self)['terms']+([config.api_key] if config.api_key else [])
            shared=[replace(e,text=scrub(e.text,terms)[0],name=scrub(e.name,terms)[0]) for e in self.excerpts]
        if config.kind=='cloud' and RequestPreview(config,turn,self).exec()!=QDialog.DialogCode.Accepted:self.status.setText('Request cancelled. Nothing was sent.');return
        self.submitted_excerpts=shared;self.token=turn.token;self.send.setEnabled(False);self.apply.setEnabled(False);self.status.setText('Generating from the reviewed task…');self.transport.send(config,turn)
    def success(self,token,result):
        if token!=self.token:return
        self.token=None;self.result.setPlainText(result);self.send.setEnabled(True);self.apply.setEnabled(True);self.status.setText('Review the generated content and answer keys. Nothing has been added automatically.')
    def failure(self,token,message):
        if token!=self.token:return
        self.token=None;self.send.setEnabled(True);self.status.setText(message)
    def cancelled(self,token):
        if token!=self.token:return
        self.token=None;self.send.setEnabled(True);self.status.setText('Generation cancelled. Nothing was added.')
    def show_sources(self):
        from .document_window import SourceWindow
        self.source_window=SourceWindow(self.submitted_excerpts if self.result.toPlainText() else self.excerpts,self.result.toPlainText(),self);self.source_window.show()
    def apply_result(self):
        try:self.review(self.result.toPlainText())
        except ValueError as error:self.status.setText(str(error));return
    def cancel(self):self.transport.cancel()
    def closeEvent(self,event):self.cancel();event.accept()
    def reject(self):self.cancel();super().reject()
