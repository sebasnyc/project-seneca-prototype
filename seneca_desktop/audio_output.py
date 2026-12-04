"""In-memory speech playback on the system default or an explicitly selected output."""
from PySide6.QtCore import QObject,QBuffer,QByteArray,QIODevice,QUrl,Signal


class AudioPlayer(QObject):
    active=Signal(bool)
    failed=Signal(str)
    def __init__(self,parent=None):
        super().__init__(parent);self.player=None;self.output=None;self.buffer=None;self.reading=False;self.device_id=None
    def set_output(self,identity):self.stop();self.device_id=identity
    def play(self,audio,format='mp3'):
        self.stop()
        from PySide6.QtMultimedia import QMediaDevices,QMediaPlayer,QAudioOutput
        device=QMediaDevices.defaultAudioOutput() if self.device_id is None else next((d for d in QMediaDevices.audioOutputs() if bytes(d.id())==self.device_id),None)
        if device is None or device.isNull():self.failed.emit('The selected speaker is unavailable. Choose another output; audio was not rerouted.');return
        self.buffer=QBuffer(self);self.buffer.setData(QByteArray(audio));self.buffer.open(QIODevice.OpenModeFlag.ReadOnly)
        self.output=QAudioOutput(self);self.output.setDevice(device)
        self.player=QMediaPlayer(self);self.player.setAudioOutput(self.output)
        current=self.player
        self.player.playbackStateChanged.connect(lambda value:self.state(current,value))
        self.player.errorOccurred.connect(lambda *_:self.error(current))
        self.player.setSourceDevice(self.buffer,QUrl('speech.'+format));self.player.play()
    def state(self,player,state):
        if player is not self.player:return
        from PySide6.QtMultimedia import QMediaPlayer
        value=state==QMediaPlayer.PlaybackState.PlayingState
        if value!=self.reading:self.reading=value;self.active.emit(value)
    def error(self,player):
        if player is not self.player:return
        self.stop();self.failed.emit('Speech playback failed. Check your selected output device.')
    def stop(self):
        was=self.reading;self.reading=False
        player=self.player;self.player=None
        if player:player.stop();player.deleteLater()
        if self.output:self.output.deleteLater();self.output=None
        if self.buffer:self.buffer.close();self.buffer.deleteLater();self.buffer=None
        if was:self.active.emit(False)
