"""Offline Windows speech rendered to memory for explicit speaker routing."""
import base64,json
from PySide6.QtCore import QObject,QProcess,QTimer,Signal
from .windows_tools import powershell

SCRIPT=r'''
$ErrorActionPreference='Stop'
[Console]::InputEncoding=[System.Text.UTF8Encoding]::new($false)
$inputData=[Console]::In.ReadToEnd() | ConvertFrom-Json
Add-Type -AssemblyName System.Speech
$speaker=New-Object System.Speech.Synthesis.SpeechSynthesizer
$memory=New-Object System.IO.MemoryStream
try {
 if ($inputData.voice) { $speaker.SelectVoice([string]$inputData.voice) }
 $speaker.SetOutputToWaveStream($memory)
 $speaker.Speak([string]$inputData.text)
 [Console]::Out.Write([Convert]::ToBase64String($memory.ToArray()))
} finally { $speaker.Dispose(); $memory.Dispose() }
'''


class WindowsWave(QObject):
    ready=Signal(bytes);failed=Signal(str)
    def __init__(self,parent=None):
        super().__init__(parent);self.process=None;self.data=bytearray()
        self.timer=QTimer(self);self.timer.setSingleShot(True);self.timer.timeout.connect(self.timeout)
    def say(self,text,voice):
        self.stop()
        if len(text)>4000:self.failed.emit('Choose a reply of at most 4,000 characters for routed speech.');return
        try:program=powershell()
        except OSError:self.failed.emit('This system voice cannot use a selected output here. Choose system default or Fish Audio.');return
        process=QProcess(self);self.process=process;self.data.clear()
        process.readyReadStandardOutput.connect(lambda:self.read(process))
        process.finished.connect(lambda code,*_:self.finished(process,code));process.errorOccurred.connect(lambda *_:self.error(process))
        process.start(program,['-NoLogo','-NoProfile','-NonInteractive','-Command',SCRIPT])
        process.write(json.dumps({'text':text,'voice':voice},ensure_ascii=False).encode('utf-8'));process.closeWriteChannel();self.timer.start(90000)
    def read(self,process):
        if process is not self.process:return
        self.data.extend(bytes(process.readAllStandardOutput()))
        if len(self.data)>28*1024*1024:self.error(process)
    def finished(self,process,code):
        if process is not self.process:process.deleteLater();return
        self.read(process)
        if process is not self.process:return
        self.process=None;self.timer.stop();process.deleteLater()
        try:
            if code!=0:raise ValueError()
            data=base64.b64decode(self.data,validate=True)
            if not 44<=len(data)<=20*1024*1024 or data[:4]!=b'RIFF' or data[8:12]!=b'WAVE':raise ValueError()
        except ValueError:self.failed.emit('This system voice could not use the selected speaker. Try another installed voice, system default, or Fish Audio.');return
        finally:self.data.clear()
        self.ready.emit(data)
    def error(self,process):
        if process is self.process:self.stop();self.failed.emit('The selected system voice could not generate routed speech.')
    def timeout(self):
        if self.process:self.error(self.process)
    def stop(self):
        process=self.process;self.process=None;self.timer.stop();self.data.clear()
        if process:process.kill();process.deleteLater()
