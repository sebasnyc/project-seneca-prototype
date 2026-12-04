"""OpenRouter policy tests. No account, real key or remote model is used."""
import unittest
from dataclasses import replace
from seneca_desktop.tutor_core import Conversation,ProviderConfig,OPENROUTER_URL

class OpenRouterTests(unittest.TestCase):
    def config(self,**changes):
        return replace(ProviderConfig('cloud',OPENROUTER_URL,'openrouter/free','FIXTURE-KEY-NOT-REAL',True),**changes)

    def test_default_and_named_free_models_preserve_free_only_policy(self):
        for model in ['openrouter/free','example/model-v1:free']:
            config=self.config(model=model).validated()
            self.assertTrue(config.free_only)
            self.assertEqual(config.kind,'cloud')
            self.assertEqual(config.endpoint,'https://openrouter.ai/api/v1/chat/completions')
            payload=Conversation().prepare('TEST QUESTION','Explain').payload(config)
            self.assertEqual(payload['provider']['max_price'],{'prompt':0,'completion':0,'request':0})
            self.assertEqual(payload['model'],model)
            self.assertNotIn('models',payload)
            self.assertNotIn(config.api_key,str(payload))
            self.assertNotIn(config.api_key,repr(config))

    def test_paid_models_and_other_destinations_are_rejected_before_network(self):
        for change in [
            {'model':'openai/paid-model'}, {'model':'openrouter/auto'},
            {'model':'example/model:free:online'}, {'model':'@preset/hidden'},
            {'base_url':'https://openrouter.ai.evil/api/v1'},
            {'base_url':'https://other.example/v1'},
            {'kind':'local','base_url':'http://127.0.0.1/v1'},
            {'api_key':' '}, {'free_only':'yes'},
        ]:
            with self.subTest(change=change),self.assertRaises(ValueError):
                self.config(**change).validated()

    def test_custom_and_local_payloads_keep_the_existing_api_shape(self):
        for kind,url in [('cloud','https://example.invalid/v1'),('local','http://127.0.0.1/v1')]:
            config=ProviderConfig(kind,url,'model').validated()
            self.assertNotIn('provider',Conversation().prepare('TEST','Explain').payload(config))

class OpenRouterTransportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from PySide6.QtCore import QCoreApplication
        cls.app=QCoreApplication.instance() or QCoreApplication([])

    def reply(self,status,body):
        from PySide6.QtCore import QObject,Signal,QByteArray
        from PySide6.QtNetwork import QNetworkReply
        class Reply(QObject):
            readyRead=Signal()
            finished=Signal()
            def isOpen(self):return True
            def readAll(self):return QByteArray(body)
            def attribute(self,_):return status
            def error(self):return QNetworkReply.NetworkError.NoError
        return Reply()

    def test_native_send_keeps_key_in_header_and_exact_zero_price_payload(self):
        import json
        from types import SimpleNamespace
        from seneca_desktop.tutor_transport import TutorTransport
        config=ProviderConfig('cloud',OPENROUTER_URL,'openrouter/free','FIXTURE-KEY-NOT-REAL',True).validated()
        turn=Conversation().prepare('TEST QUESTION','Explain')
        transport=TutorTransport();sent=[];answers=[]
        reply=self.reply(200,b'{"choices":[{"message":{"content":"PROTOCOL FIXTURE ONLY"}}]}')
        def post(request,body):
            sent.append((request.url().toString(),bytes(request.rawHeader('Authorization')),json.loads(bytes(body))))
            return reply
        transport.cloud=SimpleNamespace(post=post)
        transport.succeeded.connect(lambda token,text:answers.append((token,text)))
        transport.send(config,turn);reply.finished.emit()
        self.assertEqual(sent[0][0],'https://openrouter.ai/api/v1/chat/completions')
        self.assertEqual(sent[0][1],b'Bearer FIXTURE-KEY-NOT-REAL')
        self.assertEqual(sent[0][2],turn.payload(config))
        self.assertNotIn(config.api_key,str(sent[0][2]))
        self.assertEqual(answers,[(turn.token,'PROTOCOL FIXTURE ONLY')])
        transport.shutdown()

    def test_quota_credit_and_unavailable_errors_never_become_model_answers(self):
        from seneca_desktop.tutor_transport import TutorTransport
        for status,word in [(402,'credit limits'),(429,'quota'),(503,'No available free model')]:
            with self.subTest(status=status):
                transport=TutorTransport();failed=[];answers=[]
                transport.reply=self.reply(status,b'{"error":{"message":"RAW FIXTURE SECRET MUST NOT BE DISPLAYED"}}')
                transport.active_token='fixture';transport.free_only=True
                transport.failed.connect(lambda token,text:failed.append(text))
                transport.succeeded.connect(lambda *args:answers.append(args))
                transport._finished()
                self.assertEqual(answers,[]);self.assertEqual(len(failed),1)
                self.assertIn(word,failed[0]);self.assertNotIn('RAW FIXTURE SECRET',failed[0])
                self.assertIsNone(transport.reply);transport.shutdown()
