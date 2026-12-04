import unittest,wave
from io import BytesIO
from PySide6.QtCore import QCoreApplication,QEventLoop,QTimer
from seneca_desktop.voice_core import Clip,TranscriptionConfig
from seneca_desktop.voice_transport import TranscriptionTransport
from tests.support import VoiceFixture

class VoiceTransportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.app=QCoreApplication.instance() or QCoreApplication([]);cls.fixture=VoiceFixture().start()
    @classmethod
    def tearDownClass(cls):cls.fixture.stop()
    def request(self,model,cancel=False):
        obj=TranscriptionTransport();result=[];loop=QEventLoop()
        def done(kind,*args):result.append((kind,*args));loop.quit()
        obj.succeeded.connect(lambda *a:done('success',*a));obj.failed.connect(lambda *a:done('failed',*a));obj.cancelled.connect(lambda *a:done('cancelled',*a))
        obj.send(TranscriptionConfig('local',self.fixture.base_url,model,'TEST-VOICE-KEY'),Clip(b'\0\0'*8000,16000,1),'token')
        if cancel:QTimer.singleShot(30,obj.cancel)
        timer=QTimer();timer.setSingleShot(True);timer.timeout.connect(loop.quit);timer.start(4000);loop.exec();timer.stop()
        self.assertEqual(len(result),1);obj.shutdown();obj.deleteLater();self.app.processEvents();return result[0]
    def test_actual_multipart_upload_sends_only_wav_and_model(self):
        result=self.request('voice-ok');self.assertEqual(result[0],'success');self.assertIn('FIXTURE ONLY',result[2])
        r=self.fixture.requests[-1];self.assertEqual(r['path'],'/v1/audio/transcriptions');self.assertEqual(set(r['parts']),{'file','model','response_format'})
        self.assertEqual(r['auth'],'Bearer TEST-VOICE-KEY');self.assertNotIn(b'TEST-VOICE-KEY',r['body'])
        with wave.open(BytesIO(r['parts']['file'])) as w:self.assertEqual(w.getnframes(),8000)
    def test_cancel_never_commits_a_transcript(self):self.assertEqual(self.request('voice-slow',True)[0],'cancelled')
    def test_redirect_is_refused(self):self.assertIn('redirects are not followed',self.request('voice-redirect')[2])
    def test_errors_malformed_and_oversized_transcripts_are_disclosed(self):
        self.assertIn('HTTP 500',self.request('voice-error')[2]);self.assertIn('unsupported transcript',self.request('voice-malformed')[2]);self.assertIn('unsupported transcript',self.request('voice-large')[2])
