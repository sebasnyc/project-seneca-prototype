"""One stop/control surface for native or explicitly reviewed Fish Audio speech."""
from PySide6.QtCore import QObject,Signal
from .voice_devices import SystemSpeech
from .audio_output import AudioPlayer
from .fish_audio import FishTransport


class SpeechRouter(QObject):
    active=Signal(bool);failed=Signal(str);reviewRequested=Signal(str);generating=Signal(bool)
    def __init__(self,parent=None):
        super().__init__(parent);self.mode='system';self.config=None
        self.native=SystemSpeech(self);self.player=AudioPlayer(self);self.fish=FishTransport(self)
        self.native.active.connect(self.active);self.native.failed.connect(self.failed)
        self.player.active.connect(self.active);self.player.failed.connect(self.failed)
        self.fish.ready.connect(lambda data:self.player.play(data,'mp3'));self.fish.failed.connect(self.failed);self.fish.generating.connect(self.generating)
    @property
    def reading(self):return self.native.reading or self.player.reading or self.fish.reply is not None
    def voices(self):return self.native.voices()
    def select(self,index):self.native.select(index)
    def set_mode(self,mode):self.stop();self.mode=mode
    def set_output(self,identity):self.native.set_output(identity);self.player.set_output(identity)
    def say(self,text):
        self.stop()
        if self.mode=='fish':
            if self.config is None:self.failed.emit('Configure your Fish Audio key and voice first.');return
            self.reviewRequested.emit(text)
        else:self.native.say(text)
    def send_fish(self,text):
        if self.config is None:raise ValueError('Configure Fish Audio first.')
        self.fish.send(self.config,text)
    def stop(self):self.native.stop();self.player.stop();self.fish.cancel()
