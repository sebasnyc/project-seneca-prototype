from datetime import datetime, timedelta
from unittest import TestCase
from seneca_desktop.capture_core import capture_subject, note_from_capture
from seneca_desktop.daily_core import mark_chat_answer, mark_topic, night_review_queue, schedule
from seneca_desktop.backup_core import decode, encode, merge
from seneca_desktop.chat_history import ChatLibrary
from seneca_desktop.school_core import manual_class
from seneca_desktop.workspace_core import Workspace


class CaptureReviewTests(TestCase):
    def setUp(self):
        self.model = Workspace()
        self.one = self.model.add_subject('Calculus')['id']
        self.two = self.model.add_subject('Biology')['id']
        self.topic = self.model.add_topic(self.one, 'Series')['id']
        slot = manual_class('Calculus', self.one, 0, '10:00', '11:00', '2026-11-16', '2026-11-16')
        self.start = datetime.fromisoformat(slot['meetings'][0]['start'])
        self.model.data['school_classes'] = [slot]

    def test_capture_routing_from_timetable_and_recent_class(self):
        data = self.model.data
        self.assertEqual(capture_subject(data, self.start, [self.two]), self.one)
        after = self.start+timedelta(minutes=115)
        self.assertEqual(capture_subject(data, after, [self.two]), self.one)
        self.assertEqual(capture_subject(data, after+timedelta(minutes=10), [self.two]), self.two)
        self.assertIsNone(capture_subject(data, after+timedelta(minutes=10), []))
        note = note_from_capture(data, self.start, self.one, 'Review my derivative notes')
        self.assertEqual((note['subject'], note['body'], note['origin']),
                         (self.one, 'Review my derivative notes', 'capture'))

    def test_due_tomorrow_and_mixed_across_classes(self):
        data = self.model.data
        deck = self.model.add_deck('Practice', 'flashcards', [{'front':'Q', 'back':'A'}], self.two)
        self.model.attempt(deck['id'], 0, False, self.start)
        chats = ChatLibrary()
        card, first = mark_chat_answer(data, chats.active, 'Why?', 'Because…', self.one, self.topic, self.start)
        self.assertTrue(first)
        self.assertEqual(mark_chat_answer(data, chats.active, 'Why?', 'Because…', self.one, self.topic, self.start),
                         (card, False))
        self.assertTrue(mark_topic(data, self.one, self.topic, 'How does this work?', 'My notes', self.start))
        self.assertFalse(night_review_queue(data, self.start))
        tomorrow = self.start+timedelta(days=1)
        self.assertEqual({item['kind'] for item in night_review_queue(data, tomorrow)}, {'practice','chat','topic'})
        self.assertNotEqual(*[row['subject'] for row in night_review_queue(data, tomorrow)[:2]])
        data['review_days'] = [self.start.isoformat()]
        payload = {'workspace': data, 'chat_library': chats.export()}
        restored = decode(encode(payload))
        self.assertEqual(restored['workspace']['chat_reviews'], [card])
        combined = merge(payload, restored)
        self.assertEqual(len(combined['workspace']['chat_reviews']), 2)
        self.assertEqual(combined['workspace']['review_days'], restored['workspace']['review_days'])
        self.assertNotEqual(combined['workspace']['chat_reviews'][0]['subject'],
                            combined['workspace']['chat_reviews'][1]['subject'])

    def test_intervals_and_reset(self):
        stamp = self.start
        state = None
        for interval in (1, 3, 7, 14, 30, 30):
            state = schedule(state, True, stamp)
            self.assertEqual(datetime.fromisoformat(state['due'])-stamp, timedelta(days=interval))
        state = schedule(state, False, stamp)
        self.assertEqual(datetime.fromisoformat(state['due']).astimezone(stamp.tzinfo).date(),
                         (stamp+timedelta(days=1)).date())
        self.assertEqual(state['step'], 1)
