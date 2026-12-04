"""Explicit opt-in voice panel. Audio never enters the web avatar or saved files."""
from .ui.components import role
from .theme import PanelHeader, WORK_WINDOW
from .conversation_view import spoken_response
import uuid
from PySide6.QtCore import Qt,QEvent,QMicrophonePermission,QByteArray,QBuffer,QIODevice,QUrl
from PySide6.QtWidgets import (QApplication,QDialog,QVBoxLayout,QHBoxLayout,QLabel,QPushButton,QCheckBox,QComboBox,QDialogButtonBox,QScrollArea,QWidget,QLayout,QSizePolicy)
from .study_window import ProviderDialog
from .voice_core import TranscriptionConfig
from .voice_devices import Microphone
from .speech_router import SpeechRouter as SystemSpeech
from .voice_transport import TranscriptionTransport

class VoiceProviderDialog(ProviderDialog):
    def __init__(self,current=None,parent=None):
        super().__init__(current,parent,allow_openrouter=False);self.setWindowTitle('Seneca · Transcription connection')
        self.intro.setText('Choose where recorded audio goes for transcription. Saving makes no connection.')
        self.kind.setItemText(0,'Local · compatible transcription server')
        self.kind.setItemText(1,'Cloud · compatible transcription provider')
        self.url.setPlaceholderText('https://api.groq.com/openai/v1')
        if current is None:
            self.kind.setCurrentIndex(1);self.url.setText('https://api.groq.com/openai/v1');self.model.setText('whisper-large-v3-turbo')
        self.intro.setText('Suggested: Groq free tier, with its own Groq key. Free quotas apply. Saving does not record or upload anything.')
        self.model.setPlaceholderText('whisper-large-v3-turbo for Groq')
    def kind_changed(self,index):
        defaults={'','http://127.0.0.1:8000/v1','https://api.openai.com/v1'}
        if self.url.text().strip() in defaults:self.url.setText('http://127.0.0.1:8000/v1' if index==0 else 'https://api.openai.com/v1')
        self.note.setText('Configure a separate OpenAI-compatible /audio/transcriptions service. Ollama chat alone does not provide this route. Local accepts loopback only; Cloud requires HTTPS. Saving makes no request. Recording uploads require review each time. Connection settings and keys are protected by Windows and saved on this PC. Microphone and speech start off.')

class RecordingReview(QDialog):
    def __init__(self,config,clip,parent=None):
        super().__init__(parent);self.setWindowTitle('Review recording before transcription');self.resize(460,260)
        self.player=None;self.output=None;self.buffer=None
        layout=QVBoxLayout(self)
        text=QLabel(f'Send {clip.seconds:.1f} seconds of recorded audio ({len(clip.wav()):,} bytes) to:\n{config.endpoint}\nModel: {config.model}')
        text.setTextFormat(Qt.TextFormat.PlainText);text.setWordWrap(True);layout.addWidget(text)
        note=QLabel('Only this recording and model ID are sent. No chat history is included. A configured key is added as a native authorization header. The transcript will become an editable draft; it is not automatically sent to the tutor.'+(' Cloud processing may incur provider charges.' if config.kind=='cloud' else ' A local server may have its own downstream behavior.'))
        note.setWordWrap(True);layout.addWidget(note)
        listen=QPushButton('Listen to recording');listen.clicked.connect(lambda:self.play(clip));layout.addWidget(listen)
        self.playback=QLabel('Recording stays in memory. Cancel discards it.');self.playback.setWordWrap(True);layout.addWidget(self.playback)
        buttons=QDialogButtonBox();buttons.addButton('Cancel',QDialogButtonBox.ButtonRole.RejectRole)
        send=buttons.addButton('Send recording to '+('cloud' if config.kind=='cloud' else 'local service'),QDialogButtonBox.ButtonRole.AcceptRole);send.setDefault(False)
        buttons.accepted.connect(self.accept);buttons.rejected.connect(self.reject);layout.addWidget(buttons)

    def play(self,clip):
        from PySide6.QtMultimedia import QMediaPlayer,QAudioOutput
        self.stop_playback();self.buffer=QBuffer(self);self.buffer.setData(QByteArray(clip.wav()));self.buffer.open(QIODevice.OpenModeFlag.ReadOnly)
        self.output=QAudioOutput(self);self.player=QMediaPlayer(self);self.player.setAudioOutput(self.output)
        self.player.errorOccurred.connect(lambda *_:self.playback.setText('Cannot play the preview. Check the system audio output; you can cancel and try recording again.'))
        self.player.setSourceDevice(self.buffer,QUrl('recording.wav'));self.player.play()
    def stop_playback(self):
        if self.player:self.player.stop();self.player.deleteLater();self.player=None
        if self.output:self.output.deleteLater();self.output=None
        if self.buffer:self.buffer.close();self.buffer.deleteLater();self.buffer=None
    def done(self,result):self.stop_playback();super().done(result)

class VoiceWindow(QDialog):
    from PySide6.QtCore import Signal
    draftReady=Signal(str)
    activity=Signal(str)
    def __init__(self,parent=None,profile=None):
        super().__init__(parent,WORK_WINDOW);self.setWindowTitle('Seneca · Voice');self.resize(620,730)
        self.profile=profile;self.quick_host=None;self.speech_review=None
        self.config=None;self.pending=None;self.review=None;self.queued_clip=None;self.held=False;self.epoch=0;self.tutor_busy=False;self.last_reply='';self.activity_state='idle';self.speech_voices=[]
        self.capture=Microphone(self);self.transport=TranscriptionTransport(self);self.speech=SystemSpeech(self)
        self.capture.started.connect(self.started);self.capture.elapsed.connect(self.elapsed);self.capture.finished.connect(self.review_clip);self.capture.failed.connect(self.fail)
        self.transport.succeeded.connect(self.transcribed);self.transport.failed.connect(self.failed);self.transport.cancelled.connect(self.cancelled)
        self.speech.active.connect(self.speaking);self.speech.failed.connect(self.speech_failed)
        outer=QVBoxLayout(self);scroll=QScrollArea();scroll.setWidgetResizable(True);outer.addWidget(scroll)
        content=QWidget();content.setObjectName('settingsContent');scroll.setWidget(content)
        layout=QVBoxLayout(content);layout.setSizeConstraint(QLayout.SizeConstraint.SetMinimumSize)
        layout.addWidget(PanelHeader('Audio controls','Voice','Speak when you choose. Listen when you ask.'))
        self.enabled=QCheckBox('Enable push-to-talk for this session');layout.addWidget(self.enabled);self.enabled.toggled.connect(self.enable_changed)
        connection=QHBoxLayout();self.connection=QLabel('No transcription provider configured');self.connection.setWordWrap(True);self.connection.setTextFormat(Qt.TextFormat.PlainText);connection.addWidget(self.connection,1)
        self.settings=QPushButton('Set up transcription');self.settings.clicked.connect(self.configure);connection.addWidget(self.settings);layout.addLayout(connection)
        reuse=QPushButton('Use compatible saved tutor connection…');reuse.clicked.connect(self.reuse_tutor);layout.addWidget(reuse)
        inputs=QHBoxLayout();self.devices=QComboBox();self.devices.setAccessibleName('Microphone input');inputs.addWidget(self.devices,1)
        self.refresh=QPushButton('Refresh inputs');self.refresh.clicked.connect(self.refresh_devices);inputs.addWidget(self.refresh);layout.addLayout(inputs)
        self.record=QPushButton('Hold to talk · up to 20 seconds');self.record.setAutoDefault(False)
        self.record.pressed.connect(self.press);self.record.released.connect(self.release);layout.addWidget(self.record)
        self.indicator=QLabel('Microphone off');self.indicator.setAccessibleName('Recording indicator');self.indicator.setWordWrap(True);self.indicator.setTextFormat(Qt.TextFormat.PlainText);layout.addWidget(self.indicator)
        speech=QHBoxLayout();self.speech_mode=QComboBox();self.speech_mode.addItem('Installed system voice','system');self.speech_mode.addItem('Fish Audio · reviewed cloud speech','fish');speech.addWidget(self.speech_mode,1)
        self.fish_button=QPushButton('Fish Audio settings…');self.fish_button.clicked.connect(self.configure_fish);speech.addWidget(self.fish_button);layout.addLayout(speech)
        self.output=QComboBox();self.output.setAccessibleName('Speaker output');layout.addWidget(self.output)
        self.refresh_outputs=QPushButton('Refresh speaker outputs');self.refresh_outputs.clicked.connect(self.load_outputs);layout.addWidget(self.refresh_outputs)
        self.spoken=QCheckBox('Read new replies · Fish Audio asks for text review');self.spoken.toggled.connect(self.speech_changed);layout.addWidget(self.spoken)
        self.voices=QComboBox();self.voices.setAccessibleName('System voice');self.voices.addItem('Enable spoken replies to load installed voices');self.voices.currentIndexChanged.connect(self.select_voice);layout.addWidget(self.voices)
        playback=QHBoxLayout();self.read_last=QPushButton('Read last reply');self.read_last.clicked.connect(self.read_reply);playback.addWidget(self.read_last)
        self.stop=QPushButton('Stop voice / discard recording');self.stop.clicked.connect(self.cancel);playback.addWidget(self.stop);layout.addLayout(playback)
        self.status=QLabel('Cloud microphone uploads are off by default; enable reviewed uploads in Settings → Privacy for Groq. Voice starts off. Recordings are held only in memory. Review audio before upload, then review the transcript in Study before pressing Send. Closing this panel switches voice off.');self.status.setWordWrap(True);self.status.setTextFormat(Qt.TextFormat.PlainText);layout.addWidget(self.status)
        note=QLabel('No wake word or background listening. Transcription and tutoring are separate requests. Playback uses your selected speaker or the system default. Stop cannot recall text or audio already sent to a provider.');note.setWordWrap(True);role(note, 'muted');layout.addWidget(note)
        close=QPushButton('Close voice');close.clicked.connect(self.close);layout.addWidget(close);self.sync()
        from .fish_audio import FishConfig
        fish=self.profile.data.get('fish_audio') if self.profile else None
        if isinstance(fish,dict):
            try:self.speech.config=FishConfig(**fish).validated()
            except (TypeError,ValueError):pass
        preferred=self.profile.data.get('speech_provider','system') if self.profile else 'system'
        self.speech_mode.setCurrentIndex(1 if preferred=='fish' else 0)
        self.speech_mode.currentIndexChanged.connect(self.speech_mode_changed)
        if hasattr(self.speech,'reviewRequested'):self.speech.reviewRequested.connect(self.review_speech)
        if hasattr(self.speech,'generating'):self.speech.generating.connect(self.speech_generating)
        self.load_outputs();self.output.currentIndexChanged.connect(self.output_changed)
        if hasattr(self.speech,'set_mode'):self.speech.set_mode(self.speech_mode.currentData())
        self.voices.setVisible(self.speech_mode.currentData()=='system')
        for label in content.findChildren(QLabel):label.setSizePolicy(QSizePolicy.Policy.Preferred,QSizePolicy.Policy.Minimum)
        saved=self.profile.data.get('transcription') if self.profile else None
        if isinstance(saved,dict):
            try:self.set_config(TranscriptionConfig(**saved))
            except (TypeError,ValueError):self.status.setText('Saved transcription connection needs review.')

    @property
    def busy(self):return bool(self.pending or self.speech_review or self.review or self.queued_clip or self.capture.recording or self.held)
    def set_activity(self,value):self.activity_state=value;self.activity.emit(value)
    def sync(self):
        active=self.enabled.isChecked() and not self.tutor_busy
        self.record.setEnabled(active and self.config is not None and self.devices.currentData() is not None and not self.pending and self.review is None)
        for widget in (self.settings,self.refresh,self.devices):widget.setEnabled(not self.busy and not self.tutor_busy)
        self.stop.setEnabled(self.busy or self.speech.reading);self.read_last.setEnabled(self.spoken.isChecked() and bool(self.last_reply) and not self.busy and not self.tutor_busy)
        self.voices.setEnabled(self.spoken.isChecked() and not self.busy)

    def capture_visible(self):return self.isVisible() or bool(self.quick_host and self.quick_host.isVisible())
    def record_held(self):return self.record.isDown() or bool(self.quick_host and self.quick_host.mic.isDown())
    def capture_active(self):return self.isActiveWindow() or bool(self.quick_host and self.quick_host.isActiveWindow())

    def load_outputs(self):
        from PySide6.QtMultimedia import QMediaDevices
        stored=self.profile.data.get('speech_output') if self.profile else None
        if self.output.count():
            value=self.output.currentData();stored=value.hex() if isinstance(value,bytes) else None
        identity=None
        try:identity=bytes.fromhex(stored) if isinstance(stored,str) else None
        except ValueError:pass
        self.output.blockSignals(True);self.output.clear();self.output.addItem('Speakers · System default',None)
        for device in QMediaDevices.audioOutputs():self.output.addItem(device.description(),bytes(device.id()))
        if identity is not None:
            index=self.output.findData(identity)
            if index<0:self.output.addItem('Previously selected output · unavailable',identity);index=self.output.count()-1
            self.output.setCurrentIndex(index)
        self.output.blockSignals(False);self.output_changed()

    def output_changed(self,*_):
        identity=self.output.currentData()
        if hasattr(self.speech,'set_output'):self.speech.set_output(identity)
        if self.profile:self.profile.put('speech_output',identity.hex() if isinstance(identity,bytes) else None)

    def speech_mode_changed(self,*_):
        self.spoken.setChecked(False);self.speech.stop()
        if hasattr(self.speech,'set_mode'):self.speech.set_mode(self.speech_mode.currentData())
        self.voices.setVisible(self.speech_mode.currentData()=='system')
        if self.profile:self.profile.put('speech_provider',self.speech_mode.currentData())
        self.status.setText('Speech provider selected. Nothing was sent or played.');self.sync()

    def configure_fish(self):
        from .fish_window import FishDialog
        dialog=FishDialog(getattr(self.speech,'config',None),self)
        if dialog.exec()!=QDialog.DialogCode.Accepted:return
        self.speech.stop();self.speech.config=dialog.config
        if self.profile:
            from dataclasses import asdict
            self.profile.put('fish_audio',asdict(dialog.config));self.profile.flush()
        self.status.setText('Fish Audio connection saved. Each speech request shows the exact text before sending.')

    def review_speech(self,text):
        from .fish_window import SpeechReview
        config=getattr(self.speech,'config',None)
        if config is None:self.configure_fish();return
        parent=self if self.isVisible() else self.quick_host or self
        from .privacy import cloud_text
        try:text,_=cloud_text(text,self)
        except ValueError as error:self.status.setText(str(error));return
        epoch=self.epoch;dialog=SpeechReview(config,text,parent);self.speech_review=dialog;self.sync()
        accepted=dialog.exec()==QDialog.DialogCode.Accepted;self.speech_review=None
        if not accepted or epoch!=self.epoch or not self.capture_visible():
            self.status.setText('Speech request cancelled. Nothing was sent.');self.sync();return
        try:self.speech.send_fish(dialog.value)
        except ValueError as error:self.status.setText(str(error))
        self.sync()

    def speech_generating(self,value):
        self.set_activity('thinking' if value else 'idle')
        self.status.setText('Generating approved Fish Audio speech…' if value else 'Speech generation finished.');self.sync()

    def enable_changed(self,value):
        if value:self.refresh_devices()
        else:self.cancel()
        self.sync()
    def refresh_devices(self):
        from PySide6.QtMultimedia import QMediaDevices
        old=self.devices.currentData() or bytes(QMediaDevices.defaultAudioInput().id());self.devices.clear()
        for device in QMediaDevices.audioInputs():self.devices.addItem(device.description(),bytes(device.id()))
        if old is not None:
            index=self.devices.findData(old)
            if index>=0:self.devices.setCurrentIndex(index)
        if self.devices.count()==0:self.status.setText('No microphone input found. Connect one, check Windows microphone privacy settings, then refresh inputs.')
        self.sync()
    def reuse_tutor(self):
        tutor=getattr(self.parent(),'saved_config',None)
        if tutor is None:self.status.setText('Configure a tutor first, or use the suggested Groq transcription setup with a separate Groq key.');return
        self.cancel();dialog=VoiceProviderDialog(None,self)
        dialog.kind.setCurrentIndex(0 if tutor.kind=='local' else 1);dialog.url.setText(tutor.base_url);dialog.key.setText(tutor.api_key)
        from .tutor_core import OPENROUTER_URL
        dialog.model.setText('openai/whisper-large-v3' if tutor.base_url==OPENROUTER_URL else 'whisper-1' if tutor.base_url=='https://api.openai.com/v1' else '')
        dialog.intro.setText('Copy the saved tutor endpoint and key into a separate transcription connection. Choose a speech-to-text model supported there. OpenRouter Whisper is paid; Groq uses its own key. Changing the tutor later does not change this saved transcription connection.')
        if dialog.exec()==QDialog.DialogCode.Accepted:self.set_config(dialog.config)

    def configure(self):
        self.cancel();dialog=VoiceProviderDialog(self.config,self)
        if dialog.exec()==QDialog.DialogCode.Accepted:self.set_config(dialog.config)
    def set_config(self,value):
        self.config=TranscriptionConfig(value.kind,value.base_url,value.model,value.api_key).validated()
        if self.profile:
            from dataclasses import asdict
            self.profile.put('transcription',asdict(self.config));self.profile.flush()
        self.connection.setText(('Local' if self.config.kind=='local' else 'Cloud')+' · '+self.config.base_url+' · '+self.config.model);self.status.setText('Transcription configured. Nothing has been recorded or sent.');self.sync()

    def permission_status(self):return QApplication.instance().checkPermission(QMicrophonePermission())
    def request_permission(self,callback):QApplication.instance().requestPermission(QMicrophonePermission(),callback)

    def press(self):
        if not self.record.isEnabled() or self.busy or not self.capture_visible():return
        self.speech.stop();self.held=True;self.epoch+=1;epoch=self.epoch
        status=self.permission_status()
        def begin(result=None):
            if epoch!=self.epoch or not self.held or not self.enabled.isChecked() or not self.capture_visible():return
            if self.permission_status()!=Qt.PermissionStatus.Granted:
                self.fail('Microphone permission was denied. Allow it in system privacy settings to use push-to-talk.');return
            try:self.capture.start(self.devices.currentData())
            except (RuntimeError,TypeError) as error:self.capture.stop(True);self.fail('Microphone initialization failed. Check the selected input and system permissions.');return
            self.sync()
        if status==Qt.PermissionStatus.Denied:self.fail('Microphone permission was denied. Check system privacy settings.');return
        if status==Qt.PermissionStatus.Undetermined:
            self.status.setText('Allow microphone permission if prompted, then hold to talk again.')
            try:self.request_permission(begin)
            except (RuntimeError,TypeError):self.fail('Microphone permission could not be requested. Check your system privacy settings.');return
        else:begin()
        self.sync()
    def release(self):
        self.held=False
        if self.capture.recording:self.capture.stop()
        if self.queued_clip is not None:
            clip=self.queued_clip;self.queued_clip=None;self.review_clip(clip)
        self.sync()
    def started(self):
        self.indicator.setText('● RECORDING · 0.0 / 20 seconds');role(self.indicator, 'recording');self.set_activity('listening');self.sync()
    def elapsed(self,seconds):self.indicator.setText(f'● RECORDING · {min(20,seconds):.1f} / 20 seconds')
    def mic_off(self):self.indicator.setText('Microphone off');role(self.indicator, 'muted');self.held=False

    def review_clip(self,clip):
        self.mic_off();self.set_activity('idle')
        if self.config is None or not self.enabled.isChecked():self.sync();return
        if self.record_held():
            self.queued_clip=clip;self.status.setText('Recording limit reached. Release the button to review, or Stop to discard.');self.sync();return
        epoch=self.epoch;config=self.config;dialog=RecordingReview(config,clip,self if self.isVisible() else self.quick_host or self);self.review=dialog;self.sync()
        accepted=dialog.exec()==QDialog.DialogCode.Accepted;self.review=None
        if not accepted or epoch!=self.epoch or not self.enabled.isChecked() or not self.capture_visible():
            self.status.setText('Recording discarded. Nothing was sent.');self.sync();return
        self.pending=uuid.uuid4().hex;self.status.setText('Transcribing the approved recording…');self.set_activity('thinking');self.sync()
        try:self.transport.send(config,clip,self.pending)
        except ValueError as error:self.failed(self.pending,str(error))

    def transcribed(self,token,text):
        if token!=self.pending:return
        self.pending=None;self.status.setText('Transcript added to the Study draft. Review it, then press Send to ask the tutor.');self.set_activity('idle');self.draftReady.emit(text);self.sync()
    def failed(self,token,message):
        if token!=self.pending:return
        self.pending=None;self.fail(message)
    def cancelled(self,token):
        if token!=self.pending:return
        self.pending=None;self.status.setText('Transcription cancelled; no draft was added.');self.set_activity('idle');self.sync()
    def fail(self,message):
        self.held=False;self.mic_off();self.status.setText(message);self.set_activity('error');self.sync()
    def speaking(self,value):
        self.status.setText('Reading through the selected speaker…' if value else 'Speech finished or stopped.')
        self.set_activity('speaking' if value else 'idle');self.sync()
    def speech_failed(self,message):
        self.spoken.setChecked(False);self.status.setText(message);self.set_activity('idle');self.sync()
    def speech_changed(self,value):
        if not value:self.speech.stop();self.sync();return
        if self.speech_mode.currentData()=='fish':
            if getattr(self.speech,'config',None) is None:self.spoken.setChecked(False);self.configure_fish()
            self.sync();return
        voices=self.speech.voices()
        if not voices:self.spoken.setChecked(False);self.status.setText('No usable system voice is available. Install a system voice; text replies still work.');self.sync();return
        self.speech_voices=voices;self.voices.blockSignals(True);self.voices.clear()
        for voice in voices:self.voices.addItem(voice.name()+' · '+voice.locale().name())
        preferred=self.profile.data.get('system_voice') if self.profile else None
        selected=next((i for i,v in enumerate(voices) if v.name()==preferred),0)
        self.voices.setCurrentIndex(selected);self.voices.blockSignals(False);self.select_voice(selected);self.sync()
    def select_voice(self,index):
        self.speech.select(index)
        if self.profile and 0<=index<len(self.speech_voices):self.profile.put('system_voice',self.speech_voices[index].name())
    def reply(self,text):
        self.last_reply=spoken_response(text)
        if self.spoken.isChecked() and self.capture_visible() and not self.busy:self.speech.say(self.last_reply)
        self.sync()
    def read_reply(self):
        if self.last_reply and self.spoken.isChecked() and not self.busy:self.speech.say(self.last_reply)
    def set_tutor_busy(self,value):
        self.tutor_busy=bool(value)
        if value:self.cancel()
        self.sync()
    def cancel(self):
        self.epoch+=1;self.held=False;self.pending=None;self.queued_clip=None
        self.capture.stop(True);self.transport.cancel();self.speech.stop()
        if self.review:self.review.reject()
        if self.speech_review:self.speech_review.reject()
        self.mic_off();self.set_activity('idle');self.status.setText('Voice stopped. Unsent audio was discarded.');self.sync()
    def disable(self):self.cancel();self.enabled.setChecked(False);self.spoken.setChecked(False)
    def reject(self):self.disable();super().reject()
    def closeEvent(self,event):self.disable();event.accept()
    def hideEvent(self,event):self.disable();super().hideEvent(event)
    def changeEvent(self,event):
        if event.type()==QEvent.Type.ActivationChange and not self.capture_active() and (self.capture.recording or self.held or self.queued_clip is not None):self.cancel()
        super().changeEvent(event)
    def shutdown(self):self.disable();self.transport.shutdown();self.close()
