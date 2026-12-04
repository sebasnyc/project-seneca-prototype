import os,subprocess,sys,textwrap,unittest


class QuickVoiceTests(unittest.TestCase):
    def test_hidden_voice_controller_requires_visible_host_and_release_before_review(self):
        code=r'''
from unittest.mock import patch
from PySide6.QtCore import QObject,Signal,Qt
from PySide6.QtWidgets import QApplication,QWidget,QPushButton
from seneca_desktop.voice_core import Clip,TranscriptionConfig
import seneca_desktop.voice_window as module
app=QApplication([])
class Capture(QObject):
    started=Signal();elapsed=Signal(float);finished=Signal(object);failed=Signal(str)
    def __init__(self,parent=None):super().__init__(parent);self.recording=False;self.starts=0
    def start(self,device):self.recording=True;self.starts+=1;self.started.emit()
    def stop(self,discard=False):self.recording=False
class Speech(QObject):
    active=Signal(bool);failed=Signal(str)
    def __init__(self,parent=None):super().__init__(parent);self.reading=False
    def stop(self):self.reading=False
    def voices(self):return []
    def select(self,index):pass
class Host(QWidget):
    def __init__(self):super().__init__();self.mic=QPushButton(self)
with patch.object(module,'Microphone',Capture),patch.object(module,'SystemSpeech',Speech):
    voice=module.VoiceWindow();host=Host();voice.quick_host=host
    voice.refresh_devices=lambda:(voice.devices.clear(),voice.devices.addItem('SYNTHETIC MICROPHONE',b'fixture'),voice.sync())
    voice.permission_status=lambda:Qt.PermissionStatus.Granted
    voice.set_config(TranscriptionConfig('local','http://127.0.0.1:8000/v1','fixture'))
    voice.enabled.setChecked(True);host.show();app.processEvents()
    assert not voice.isVisible() and voice.capture_visible()
    host.mic.setDown(True);voice.press();assert voice.capture.recording and voice.capture.starts==1
    # A synthetic limit completion while the compact button is held must queue,
    # never open a review/upload under a held button.
    clip=Clip(b'\0\0'*8000,16000,1);voice.capture.recording=False;voice.review_clip(clip)
    assert voice.queued_clip is clip and voice.review is None and voice.transport.reply is None
    voice.cancel();host.hide();voice.held=False;voice.press()
    # Permission callback checks visibility before actual capture.
    assert voice.capture.starts==1
    voice.shutdown()
print('Compact hold/release and visibility boundaries passed with synthetic audio; no microphone opened.')
'''
        r=subprocess.run([sys.executable,'-c',textwrap.dedent(code)],env={**os.environ,'QT_QPA_PLATFORM':'offscreen'},capture_output=True,text=True,timeout=25)
        self.assertEqual(r.returncode,0,r.stdout+r.stderr)
