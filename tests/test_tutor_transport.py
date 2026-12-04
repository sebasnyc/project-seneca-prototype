import unittest
from PySide6.QtCore import QCoreApplication,QEventLoop,QTimer
from seneca_desktop.tutor_core import Conversation,ProviderConfig
from seneca_desktop.tutor_transport import TutorTransport
from tests.support import Fixture

class TransportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=QCoreApplication.instance() or QCoreApplication([])
        cls.fixture=Fixture().start()
    @classmethod
    def tearDownClass(cls):cls.fixture.stop()

    def request(self,model,cancel=False):
        transport=TutorTransport();result=[];loop=QEventLoop()
        def done(kind,*args):result.append((kind,*args));loop.quit()
        transport.succeeded.connect(lambda *args:done('success',*args));transport.failed.connect(lambda *args:done('failed',*args));transport.cancelled.connect(lambda *args:done('cancelled',*args))
        config=ProviderConfig('local',self.fixture.base_url,model).validated();turn=Conversation().prepare('TEST FIXTURE QUESTION','Explain')
        transport.send(config,turn)
        if cancel:QTimer.singleShot(30,transport.cancel)
        timer=QTimer();timer.setSingleShot(True);timer.timeout.connect(loop.quit);timer.start(5000);loop.exec();timer.stop()
        self.assertEqual(len(result),1,result);transport.shutdown();transport.deleteLater();self.app.processEvents()
        return result[0]

    def test_actual_http_payload_and_success_shape(self):
        response=self.request('fixture-ok');self.assertEqual(response[0],'success');self.assertIn('PROTOCOL FIXTURE',response[2])
        captured=self.fixture.requests[-1];self.assertEqual(captured['path'],'/v1/chat/completions');self.assertIsNone(captured['auth'])
        self.assertEqual(captured['payload']['messages'][-1]['content'],'TEST FIXTURE QUESTION')
        self.assertFalse(captured['payload']['stream'])

    def test_cancellation_is_not_reported_as_a_model_answer(self):
        self.assertEqual(self.request('fixture-slow',cancel=True)[0],'cancelled')

    def test_redirect_is_not_followed(self):
        result=self.request('fixture-redirect');self.assertEqual(result[0],'failed');self.assertIn('Redirects are not followed',result[2])

    def test_http_and_malformed_errors_are_explicit(self):
        self.assertIn('HTTP 500',self.request('fixture-failure')[2]);self.assertIn('unsupported or empty',self.request('fixture-malformed')[2])
