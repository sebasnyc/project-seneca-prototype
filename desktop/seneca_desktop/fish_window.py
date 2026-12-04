"""Native Fish Audio configuration and per-request exact text review."""
import json
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog,QVBoxLayout,QFormLayout,QLabel,QLineEdit,QComboBox,QDialogButtonBox,QPlainTextEdit
from .fish_audio import FishConfig,MODELS,ENDPOINT


class FishDialog(QDialog):
    def __init__(self,current=None,parent=None):
        super().__init__(parent);self.config=None;self.setWindowTitle('Seneca · Fish Audio');self.resize(540,410)
        layout=QVBoxLayout(self);note=QLabel('Fish Audio turns reviewed reply text into speech. It uses its own API key, separate from tutoring and transcription. Account/model charges or quotas may apply. Unknown models and redirects are blocked; no fallback is requested.');note.setWordWrap(True);layout.addWidget(note)
        form=QFormLayout();layout.addLayout(form)
        self.key=QLineEdit();self.key.setEchoMode(QLineEdit.EchoMode.Password);form.addRow('Fish Audio API key',self.key)
        self.model=QComboBox();self.model.addItems(MODELS);form.addRow('Speech model',self.model)
        self.voice=QLineEdit();self.voice.setPlaceholderText('Optional reference_id from your Fish voice library');form.addRow('Voice ID',self.voice)
        link=QLabel('<a href="https://fish.audio">Fish Audio</a> · <a href="https://docs.fish.audio/api-reference/endpoint/openapi-v1/text-to-speech">API documentation</a>');link.setOpenExternalLinks(True);layout.addWidget(link)
        self.error=QLabel();self.error.setWordWrap(True);layout.addWidget(self.error)
        buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Save|QDialogButtonBox.StandardButton.Cancel);buttons.accepted.connect(self.save);buttons.rejected.connect(self.reject);layout.addWidget(buttons)
        if current:self.key.setText(current.api_key);self.model.setCurrentText(current.model);self.voice.setText(current.voice)
    def save(self):
        try:self.config=FishConfig(self.key.text(),self.model.currentText(),self.voice.text().strip()).validated()
        except ValueError as error:self.error.setText(str(error));return
        self.accept()


class SpeechReview(QDialog):
    def __init__(self,config,text,parent=None):
        super().__init__(parent);self.setWindowTitle('Review text for Fish Audio');self.resize(570,500);self.config=config;self.value=None
        layout=QVBoxLayout(self);label=QLabel('Send only this text to '+ENDPOINT+'\nModel: '+config.model+' · Voice: '+(config.voice or 'provider default')+'\nNo chat history, documents, microphone audio or API key is included in the JSON body. The key is a native authorization header.');label.setWordWrap(True);label.setTextFormat(Qt.TextFormat.PlainText);layout.addWidget(label)
        self.text=QPlainTextEdit();self.text.setPlainText(text);self.text.setAccessibleName('Exact speech text');layout.addWidget(self.text,1)
        self.error=QLabel();self.error.setWordWrap(True);layout.addWidget(self.error)
        buttons=QDialogButtonBox();buttons.addButton('Cancel',QDialogButtonBox.ButtonRole.RejectRole);buttons.addButton('Generate speech with Fish Audio',QDialogButtonBox.ButtonRole.AcceptRole)
        buttons.rejected.connect(self.reject);buttons.accepted.connect(self.approve);layout.addWidget(buttons)
    def approve(self):
        from .privacy import cloud_text
        try:
            safe,kinds=cloud_text(self.text.toPlainText(),self)
            if kinds:self.text.setPlainText(safe);self.error.setText('Private details were removed. Review this text and approve again.');return
            self.config.payload(safe)
        except ValueError as error:self.error.setText(str(error));return
        self.value=self.text.toPlainText();self.accept()
