import unittest
from seneca_desktop.tutor_core import Conversation,FocusClock,ProviderConfig

class ProviderTests(unittest.TestCase):
    def test_local_mode_is_literal_loopback_and_canonicalizes_localhost(self):
        value=ProviderConfig('local','http://localhost:11434/v1/','installed-model').validated()
        self.assertEqual(value.endpoint,'http://127.0.0.1:11434/v1/chat/completions')
        self.assertEqual(ProviderConfig('local','http://[::1]:11434/v1','m').validated().base_url,'http://[::1]:11434/v1')
        for url in ['http://localhost.evil/v1','http://127.0.0.1.evil/v1','http://192.168.1.2/v1','http://0.0.0.0/v1','https://api.example.com/v1']:
            with self.assertRaises(ValueError):ProviderConfig('local',url,'m').validated()

    def test_cloud_requires_https_without_hidden_url_credentials(self):
        for url in ['http://example.com/v1','https://key@example.com/v1','https://example.com/v1?key=secret','https://example.com/v1#fragment','file:///tmp/model','https://example.com/v1/chat/completions']:
            with self.assertRaises(ValueError):ProviderConfig('cloud',url,'m').validated()
        value=ProviderConfig('cloud','https://api.example.com/v1','m','not-a-real-key').validated()
        self.assertNotIn('not-a-real-key',repr(value))
        with self.assertRaises(ValueError):ProviderConfig('cloud','https://example.com/v1','m','x\r\ny').validated()

class ConversationTests(unittest.TestCase):
    def test_only_successful_exchanges_enter_later_context(self):
        session=Conversation();first=session.prepare('Explain a limit','Explain');session.begin(first)
        self.assertEqual(session.abandon(first.token),'Explain a limit')
        retry=session.prepare('Try a derivative','Guide me');self.assertEqual(len(retry.messages),2)
        session.begin(retry);self.assertTrue(session.complete(retry.token,'Which function are you differentiating?'))
        turn=session.prepare('x squared','Check my work');self.assertEqual(turn.history_pairs,1)
        self.assertEqual(turn.messages[-1]['content'],'x squared')
        self.assertNotIn('Explain a limit',str(turn.messages))

    def test_clear_invalidates_late_responses_and_preview_does_not_commit(self):
        session=Conversation();turn=session.prepare('Question','Explain')
        self.assertIsNone(session.pending);self.assertEqual(session.messages,[])
        session.begin(turn);session.clear();self.assertFalse(session.complete(turn.token,'late answer'))
        self.assertEqual(session.messages,[])

    def test_context_is_bounded_in_whole_exchanges_and_has_no_api_key(self):
        session=Conversation()
        for i in range(15):
            t=session.prepare('Q'+str(i),'Explain');session.begin(t);session.complete(t.token,'A'+str(i))
        t=session.prepare('Current question','Explain');self.assertEqual(t.history_pairs,6)
        payload=t.payload(ProviderConfig('local','http://127.0.0.1/v1','m','private-test-key'))
        self.assertNotIn('private-test-key',str(payload));self.assertEqual(payload['messages'][1]['role'],'user')
        with self.assertRaises(ValueError):session.prepare('x'*8001,'Explain')

class FocusTests(unittest.TestCase):
    def test_focus_pause_resume_reset_and_completion_use_real_elapsed_time(self):
        now=[0.0];clock=FocusClock(lambda:now[0]);clock.start(1);now[0]=20;self.assertEqual(clock.remaining(),40)
        clock.pause();now[0]=100;self.assertEqual(clock.remaining(),40)
        clock.start();now[0]=141;self.assertTrue(clock.poll_complete());self.assertFalse(clock.poll_complete())
        self.assertEqual(clock.remaining(),0);clock.reset();self.assertEqual(clock.remaining(),60)
