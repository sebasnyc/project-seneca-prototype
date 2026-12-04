from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog,QVBoxLayout,QLabel,QCheckBox,QPlainTextEdit,QPushButton
from .theme import PanelHeader, WORK_WINDOW


class PrivacyWindow(QDialog):
    def __init__(self,owner):
        super().__init__(owner,WORK_WINDOW);self.owner=owner;self.setWindowTitle('Seneca · Privacy');self.resize(570,650)
        layout=QVBoxLayout(self);layout.addWidget(PanelHeader('Your information, your choice','Privacy','Keep private details close.'))
        note=QLabel('Cloud text is checked locally for recognized keys, passwords, emails, phone/SSN/card numbers, IP addresses, local user paths and your private terms. Matches are replaced before the exact request preview. Original study data stays local. Detection cannot identify every name or private context; Local-only AI blocks all cloud AI requests.');note.setWordWrap(True);layout.addWidget(note)
        data=owner.profile.data if owner.profile else {}
        self.local=QCheckBox('Local-only AI · block cloud tutor, transcription and speech');self.local.setChecked(data.get('local_only_ai') is True);layout.addWidget(self.local)
        self.audio=QCheckBox('Allow reviewed cloud microphone uploads');self.audio.setChecked(data.get('cloud_audio_allowed') is True);layout.addWidget(self.audio)
        warning=QLabel('Audio cannot be checked reliably before transcription. Keep cloud audio off to keep recordings local. Groq needs this separate opt-in and a review of every recording.');warning.setWordWrap(True);layout.addWidget(warning)
        layout.addWidget(QLabel('Additional private names or phrases · one per line'))
        self.terms=QPlainTextEdit();self.terms.setPlainText('\n'.join(data.get('private_terms',[])));layout.addWidget(self.terms)
        self.status=QLabel();self.status.setWordWrap(True);layout.addWidget(self.status)
        save=QPushButton('Save privacy choices');save.clicked.connect(self.save);layout.addWidget(save)
        close=QPushButton('Back');close.clicked.connect(self.close);layout.addWidget(close)
    def save(self):
        terms=[t.strip() for t in self.terms.toPlainText().splitlines() if t.strip()]
        if len(terms)>100 or any(not 3<=len(t)<=200 for t in terms):self.status.setText('Use up to 100 private phrases, each 3–200 characters.');return
        if self.owner.profile:
            for key,value in [('local_only_ai',self.local.isChecked()),('cloud_audio_allowed',self.audio.isChecked()),('private_terms',terms)]:self.owner.profile.put(key,value)
            self.owner.profile.flush()
        if self.local.isChecked() and self.owner.study:self.owner.study.stop_all()
        self.status.setText('Privacy choices saved. No request was sent.')
