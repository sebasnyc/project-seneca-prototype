import os,subprocess,sys,textwrap,unittest
from seneca_desktop.fish_audio import FishConfig


class FishTests(unittest.TestCase):
    def test_fixed_model_and_payload_policy(self):
        cfg=FishConfig('FISH-KEY-FIXTURE','s2.1-pro-free','voice_reference_1')
        payload=cfg.payload('Reviewed speech only.')
        self.assertEqual(payload,{'text':'Reviewed speech only.','format':'mp3','latency':'normal','reference_id':'voice_reference_1'})
        self.assertNotIn('api_key',payload)
        for cfg in [FishConfig(''),FishConfig('fixture\nkey'),FishConfig('fixture','unknown-model'),FishConfig('fixture',voice='https://other.invalid')]:
            with self.assertRaises(ValueError):cfg.validated()
        with self.assertRaises(ValueError):FishConfig('fixture').payload('x'*4001)
    def test_native_transport_headers_cancellation_redirects_and_errors(self):
        code=r'''
from unittest.mock import patch
import json
from PySide6.QtCore import QObject,Signal,QByteArray,QTimer
from PySide6.QtNetwork import QNetworkRequest,QNetworkReply
from PySide6.QtWidgets import QApplication
from seneca_desktop.fish_audio import FishConfig,FishTransport,ENDPOINT
app=QApplication([]);transport=FishTransport();ready=[];errors=[]
transport.ready.connect(ready.append);transport.failed.connect(errors.append)
class Reply(QObject):
    readyRead=Signal();finished=Signal()
    def __init__(self,body,status=200):super().__init__();self.body=body;self.status=status
    def readAll(self):body=self.body;self.body=b'';return QByteArray(body)
    def isOpen(self):return True
    def attribute(self,key):return self.status if key==QNetworkRequest.Attribute.HttpStatusCodeAttribute else None
    def header(self,key):return 'audio/mpeg'
    def error(self):return QNetworkReply.NetworkError.NoError
    def abort(self):pass
    def fire(self):self.readyRead.emit();self.finished.emit()
responses=[];requests=[]
def post(request,body):
    requests.append((request,bytes(body)));response=responses.pop(0);QTimer.singleShot(0,response.fire);return response
def settle():
    for _ in range(8):app.processEvents()
with patch.object(transport.manager,'post',side_effect=post):
    responses.append(Reply(b'ID3'+b'FIXTURE AUDIO DATA'*2));transport.send(FishConfig('FISH-QA-KEY'),'Reviewed text');settle()
    assert ready and not errors
    request,body=requests[0];assert request.url().toString()==ENDPOINT
    assert bytes(request.rawHeader('Authorization'))==b'Bearer FISH-QA-KEY'
    assert bytes(request.rawHeader('model'))==b's2.1-pro-free'
    assert b'FISH-QA-KEY' not in body and json.loads(body)['text']=='Reviewed text'
    responses.append(Reply(b'RAW ERROR SHOULD NOT LEAK',302));transport.send(FishConfig('FISH-QA-KEY'),'Text');settle()
    assert 'Redirects are blocked' in errors[-1] and 'RAW ERROR' not in errors[-1]
    count=len(ready);responses.append(Reply(b'ID3'+b'FISH FIXTURE AUDIO'*2));transport.send(FishConfig('fixture'),'Cancel me');transport.cancel();settle();assert len(ready)==count
    responses.append(Reply(b'RAW PRIVATE ERROR',401));transport.send(FishConfig('fixture'),'Text');settle();assert 'key or voice access' in errors[-1] and 'RAW PRIVATE' not in errors[-1]
print('Native Fish request policy and cancellation passed; no real request or playback.')
'''
        r=subprocess.run([sys.executable,'-c',textwrap.dedent(code)],env={**os.environ,'QT_QPA_PLATFORM':'offscreen'},capture_output=True,text=True,timeout=20)
        self.assertEqual(r.returncode,0,r.stdout+r.stderr)
    def test_output_selection_uses_selected_device_without_silent_fallback(self):
        code=r'''
from unittest.mock import patch
from PySide6.QtCore import QObject,Signal
from PySide6.QtWidgets import QApplication
from PySide6.QtMultimedia import QMediaPlayer as RealPlayer
from seneca_desktop.audio_output import AudioPlayer
app=QApplication([]);outputs=[]
class Device:
    def __init__(self,identity):self.identity=identity
    def id(self):return self.identity
    def isNull(self):return False
class Output:
    def __init__(self,*_):pass
    def setDevice(self,value):outputs.append(value.id())
    def deleteLater(self):pass
class Player(QObject):
    playbackStateChanged=Signal(object);errorOccurred=Signal()
    PlaybackState=RealPlayer.PlaybackState
    def __init__(self,*_):super().__init__()
    def setAudioOutput(self,value):pass
    def setSourceDevice(self,*_):pass
    def play(self):self.playbackStateChanged.emit(self.PlaybackState.PlayingState)
    def stop(self):self.playbackStateChanged.emit(self.PlaybackState.StoppedState)
player=AudioPlayer();errors=[];player.failed.connect(errors.append)
with patch('PySide6.QtMultimedia.QMediaDevices.audioOutputs',return_value=[Device(b'headphones')]),patch('PySide6.QtMultimedia.QMediaDevices.defaultAudioOutput',return_value=Device(b'default')) as default,patch('PySide6.QtMultimedia.QAudioOutput',Output),patch('PySide6.QtMultimedia.QMediaPlayer',Player):
    player.set_output(b'headphones');player.play(b'FIXTURE');assert outputs[-1]==b'headphones' and player.reading;default.assert_not_called()
    player.stop();player.set_output(b'missing');player.play(b'FIXTURE');assert errors and player.player is None;default.assert_not_called()
    player.set_output(None);player.play(b'FIXTURE');assert outputs[-1]==b'default';player.stop()
print('Speaker routing and unavailable-device behavior passed with synthetic devices; no hardware opened.')
'''
        r=subprocess.run([sys.executable,'-c',textwrap.dedent(code)],env={**os.environ,'QT_QPA_PLATFORM':'offscreen'},capture_output=True,text=True,timeout=20)
        self.assertEqual(r.returncode,0,r.stdout+r.stderr)
