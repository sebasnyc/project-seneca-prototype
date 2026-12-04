"""Opt-in synthetic voice QA. Never opens a real microphone or speech engine."""
import json,time,platform
from pathlib import Path
from PySide6.QtCore import QObject,QTimer,Signal,Qt,QLocale
from PySide6.QtWidgets import QApplication,QDialog
from .voice_core import Clip,TranscriptionConfig
from .voice_window import RecordingReview
from tests.support import VoiceFixture

class FixtureMicrophone(QObject):
    started=Signal();elapsed=Signal(float);finished=Signal(object);failed=Signal(str)
    def __init__(self,clip,parent):super().__init__(parent);self.clip=clip;self.recording=False;self.starts=0;self.audio=None
    def start(self,device):self.starts+=1;self.recording=True;self.started.emit()
    def stop(self,discard=False):
        active=self.recording;self.recording=False
        if active and not discard:self.finished.emit(self.clip)

class FixtureVoice:
    def name(self):return 'SYNTHESIS FIXTURE ONLY'
    def locale(self):return QLocale('en_US')

class FixtureSpeech(QObject):
    active=Signal(bool);failed=Signal(str)
    def __init__(self,parent):super().__init__(parent);self.reading=False;self.spoken=[]
    def voices(self):return [FixtureVoice()]
    def select(self,index):pass
    def say(self,text):self.reading=True;self.spoken.append(text);self.active.emit(True)
    def stop(self):
        if self.reading:self.reading=False;self.active.emit(False)

class VoiceSmoke(QObject):
    def __init__(self,window,path):
        super().__init__(window);self.window=window;self.path=Path(path);self.started=time.monotonic();self.stage='load';self.done=False
        self.fixture=VoiceFixture().start();self.clip=Clip(b'\0\0'*8000,16000,1);self.commands=[]
        self.report={'platform':platform.system(),'backend':'Synthetic PCM/microphone/speech fixtures and local HTTP; NOT real recording, recognition or audible synthesis','checks':[]}
        self.timer=QTimer(self);self.timer.setInterval(100);self.timer.timeout.connect(self.poll);window.bridge.command.connect(self.commands.append)
    def start(self):self.timer.start()
    def mark(self,value):self.report['checks'].append(value)
    def finish(self,success,error=None):
        if self.done:return
        self.done=True;self.timer.stop()
        self.report.update(status='passed' if success else 'failed',stage=self.stage,duration_seconds=round(time.monotonic()-self.started,2))
        if error:self.report['error']=str(error)
        self.path.parent.mkdir(parents=True,exist_ok=True);self.path.write_text(json.dumps(self.report,indent=2));print(json.dumps(self.report),flush=True)
        if hasattr(self,'voice'):self.voice.shutdown()
        self.fixture.stop();self.window.bridge.send('dispose');QTimer.singleShot(120,lambda:QApplication.instance().exit(0 if success else 1))
    def inspect_review(self,accept):
        try:
            dialog=self.voice.review;assert isinstance(dialog,RecordingReview) and dialog.isVisible()
            assert dialog.player is None and self.voice.capture.recording is False
            (dialog.accept if accept else dialog.reject)()
        except Exception as error:self.finish(False,error)
    def record(self,accept):
        self.voice.record.pressed.emit();assert self.voice.capture.recording and 'RECORDING' in self.voice.indicator.text()
        assert self.window.student_activity=='listening'
        QTimer.singleShot(80,lambda:self.inspect_review(accept));self.voice.record.released.emit()
    def poll(self):
        if self.done:return
        try:
            if time.monotonic()-self.started>40:raise AssertionError('Voice smoke timed out: '+self.stage)
            if self.stage=='load' and self.window.ready:
                self.window.open_study();self.study=self.window.study;self.study.open_voice();self.voice=self.study.voice
                v=self.voice
                assert not v.enabled.isChecked() and not v.spoken.isChecked() and v.config is None
                assert v.capture.audio is None and v.speech.native.engine is None and not v.record.isEnabled()
                self.mark('voice starts off: no microphone, speech engine, provider or automatic request')
                self.original_capture=v.capture;v.capture=FixtureMicrophone(self.clip,v)
                for name in ('started','elapsed','finished','failed'):getattr(v.capture,name).connect(getattr(v,{'finished':'review_clip','failed':'fail'}.get(name,name)))
                v.speech=FixtureSpeech(v);v.speech.active.connect(v.speaking);v.speech.failed.connect(v.speech_failed)
                def inputs():v.devices.clear();v.devices.addItem('SYNTHETIC MICROPHONE FIXTURE',b'fixture');v.sync()
                v.refresh_devices=inputs;v.permission_status=lambda:Qt.PermissionStatus.Granted
                v.set_config(TranscriptionConfig('local',self.fixture.base_url,'voice-ok','TEST-VOICE-SECRET'))
                assert not self.fixture.requests;v.enabled.setChecked(True)
                v.permission_status=lambda:Qt.PermissionStatus.Denied
                v.record.pressed.emit();assert v.capture.starts==0 and not v.capture.recording
                callbacks=[];v.permission_status=lambda:Qt.PermissionStatus.Undetermined;v.request_permission=lambda cb:callbacks.append(cb)
                v.record.pressed.emit();v.record.released.emit();v.permission_status=lambda:Qt.PermissionStatus.Granted
                callbacks[0]();assert v.capture.starts==0
                self.mark('denied permission and a late grant after button release never start capture')
                v.record.setDown(True);v.record.pressed.emit();v.capture.stop()
                assert v.queued_clip is not None and v.review is None and not v.capture.recording
                QTimer.singleShot(80,lambda:self.inspect_review(False));v.record.setDown(False);v.record.released.emit()
                assert v.queued_clip is None and not self.fixture.requests
                self.mark('synthetic auto-stop queues review until button release; no held-button upload')
                self.study.input.setPlainText('Typed draft retained')
                self.record(False);assert not self.fixture.requests and not v.pending
                self.mark('push-to-talk indicator and release/review wired; Cancel uploads nothing')
                self.stage='answer';self.record(True)
            elif self.stage=='answer' and not self.voice.pending:
                v=self.voice;text=self.study.input.toPlainText()
                assert text.startswith('Typed draft retained\nVOICE PROTOCOL FIXTURE')
                assert self.study.conversation.messages==[] and self.study.transport.reply is None
                assert self.original_capture.audio is None
                self.mark('approved synthetic WAV reaches actual native HTTP; transcript appends to draft without automatic tutor Send')
                old=text;v.transcribed('stale','SHOULD NOT ENTER DRAFT');assert self.study.input.toPlainText()==old
                v.set_config(TranscriptionConfig('cloud','https://api.example.invalid/v1','speech-model','TEST-VOICE-SECRET'))
                before=len(self.fixture.requests);self.record(False);assert len(self.fixture.requests)==before and v.transport.reply is None
                self.mark('cloud recording review Cancel makes no upload; late transcript is ignored')
                v.set_config(TranscriptionConfig('local',self.fixture.base_url,'voice-slow'));self.before=self.study.input.toPlainText()
                self.stage='cancel';self.record(True);QTimer.singleShot(30,v.cancel)
            elif self.stage=='cancel' and not self.voice.pending:
                v=self.voice;assert self.study.input.toPlainText()==self.before
                self.mark('Stop cancels transcription and preserves the existing draft')
                v.spoken.setChecked(True);v.reply('SYNTHETIC SPEECH FIXTURE, NOT AUDIBLE OUTPUT')
                assert v.speech.reading and self.window.student_activity=='speaking';v.stop.click();assert not v.speech.reading
                self.mark('opt-in spoken reply drives speaking; Stop interrupts synthetic speech')
                v.record.pressed.emit();assert v.capture.recording;v.close()
                assert not v.capture.recording and not v.enabled.isChecked() and not v.spoken.isChecked() and v.pending is None
                assert not v.isVisible() and self.study.isVisible() and self.window.isVisible()
                self.mark('closing Voice discards capture, cancels work and switches voice off while leaving Study/avatar visible')
                wire=''.join(self.commands)
                for secret in ('TEST-VOICE-SECRET','Typed draft retained','VOICE PROTOCOL FIXTURE','SYNTHETIC SPEECH'):assert secret not in wire
                self.mark('avatar bridge receives only activity flags; no audio, transcript, spoken text or key')
                self.finish(True)
        except Exception as error:self.finish(False,error)
