"""Bounded push-to-talk capture and explicitly selected local system speech."""
import time
from PySide6.QtCore import QObject,QTimer,Signal
from .voice_core import RecordingBuffer,MAX_SECONDS

class Microphone(QObject):
    started=Signal()
    elapsed=Signal(float)
    finished=Signal(object)
    failed=Signal(str)
    def __init__(self,parent=None):
        super().__init__(parent);self.audio=None;self.io=None;self.recording=False;self.buffer=None
        self.timer=QTimer(self);self.timer.setInterval(100);self.timer.timeout.connect(self.tick)

    def start(self,device_id):
        if self.recording:return
        from PySide6.QtMultimedia import QMediaDevices,QAudioFormat,QAudioSource,QAudio
        devices=[d for d in QMediaDevices.audioInputs() if bytes(d.id())==device_id]
        if not devices:self.failed.emit('The chosen microphone is unavailable. Refresh devices and choose one.');return
        device=devices[0];selected=None
        for channels in (1,2):
            for rate in (16000,48000,44100):
                fmt=QAudioFormat();fmt.setSampleRate(rate);fmt.setChannelCount(channels);fmt.setSampleFormat(QAudioFormat.SampleFormat.Int16)
                if device.isFormatSupported(fmt):selected=fmt;break
            if selected:break
        if selected is None:self.failed.emit('This microphone does not support a compatible 16-bit PCM format. Choose another input.');return
        self.buffer=RecordingBuffer(selected.sampleRate(),selected.channelCount())
        self.audio=QAudioSource(device,selected,self);self.audio.setBufferSize(selected.sampleRate()*selected.channelCount()*2//5)
        self.audio.stateChanged.connect(self.audio_state)
        self.io=self.audio.start()
        if self.io is None or self.audio.error()!=QAudio.Error.NoError:
            self.stop(True);self.failed.emit('Microphone access failed. Check system microphone privacy settings and the input device.');return
        self.recording=True;self.since=time.monotonic();self.io.readyRead.connect(self.read);self.timer.start();self.started.emit()

    def read(self):
        if not self.recording or self.io is None:return
        if self.buffer.append(bytes(self.io.readAll())):self.stop()

    def tick(self):
        if not self.recording:return
        seconds=time.monotonic()-self.since;self.elapsed.emit(seconds)
        if seconds>=MAX_SECONDS:self.stop()

    def audio_state(self,state):
        from PySide6.QtMultimedia import QAudio
        if self.recording and state==QAudio.State.StoppedState and self.audio.error()!=QAudio.Error.NoError:
            self.stop(True);self.failed.emit('Recording stopped because microphone access or the device was lost.')

    def stop(self,discard=False):
        active=self.recording;self.recording=False;self.timer.stop()
        if active and not discard and self.io is not None and self.buffer is not None:
            # Preserve the final syllable still queued when the user releases the button.
            try:self.buffer.append(bytes(self.io.readAll()))
            except RuntimeError:pass
        if self.audio is not None:
            self.audio.stop();self.audio.deleteLater();self.audio=None
        self.io=None;buffer=self.buffer;self.buffer=None
        if buffer is None:return
        if discard or not active:buffer.clear();return
        try:clip=buffer.finish()
        except ValueError as error:self.failed.emit(str(error));return
        self.finished.emit(clip)

class SystemSpeech(QObject):
    active=Signal(bool)
    failed=Signal(str)
    def __init__(self,parent=None):
        super().__init__(parent);self.engine=None;self.reading=False;self.device_id=None;self.routing=False
        from .audio_output import AudioPlayer
        from .system_wave import WindowsWave
        self.player=AudioPlayer(self);self.wave=WindowsWave(self)
        self.player.active.connect(self.routed_state);self.player.failed.connect(self.routed_error)
        self.wave.ready.connect(lambda data:self.player.play(data,'wav'));self.wave.failed.connect(self.routed_error)

    def ensure(self):
        if self.engine is not None:return True
        from PySide6.QtTextToSpeech import QTextToSpeech
        available=QTextToSpeech.availableEngines()
        # Never select Qt's test/mock engine or an unreviewed remote backend.
        name=next((n for n in ('sapi','winrt','darwin','speechd','flite') if n in available),None)
        if name is None:self.failed.emit('No supported system speech engine is installed. Text replies remain available.');return False
        self.engine=QTextToSpeech(name,self);self.engine.stateChanged.connect(self.state)
        self.engine.errorOccurred.connect(lambda *_:self.error())
        if self.engine.state()==QTextToSpeech.State.Error:self.error();return False
        return True

    def voices(self):return self.engine.availableVoices() if self.ensure() else []
    def select(self,index):
        if self.engine and 0<=index<len(self.engine.availableVoices()):self.engine.setVoice(self.engine.availableVoices()[index])

    def set_output(self,identity):
        self.stop();self.device_id=identity;self.player.set_output(identity)

    def routed_state(self,value):
        self.reading=value;self.active.emit(value)

    def routed_error(self,message):
        self.reading=False;self.active.emit(False);self.failed.emit(message)

    def say(self,text):
        self.stop()
        if not text.strip() or not self.ensure():return
        self.routing=self.device_id is not None
        self.reading=True
        if self.routing:self.wave.say(text,self.engine.voice().name())
        else:self.active.emit(True);self.engine.say(text)

    def state(self,value):
        if self.routing:return
        from PySide6.QtTextToSpeech import QTextToSpeech
        if value==QTextToSpeech.State.Ready and self.reading:self.reading=False;self.active.emit(False)
        elif value==QTextToSpeech.State.Error:self.error()

    def error(self):
        self.reading=False;self.active.emit(False)
        self.failed.emit('The system speech engine is unavailable. Check installed voices and audio output; text replies are still available.')

    def stop(self):
        was=self.reading;self.reading=False;self.routing=False
        self.wave.stop();self.player.stop()
        if self.engine:
            from PySide6.QtTextToSpeech import QTextToSpeech
            self.engine.stop(QTextToSpeech.BoundaryHint.Immediate)
        if was:self.active.emit(False)
