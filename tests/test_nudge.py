from datetime import datetime, timedelta
import unittest
from seneca_desktop.nudge import NudgeEngine
from seneca_desktop.school_core import manual_class
from seneca_desktop.workspace_core import Workspace


class NudgeWeekTests(unittest.TestCase):
    def setUp(self):
        self.week = Workspace()
        self.class_id = self.week.add_subject('Calculus')['id']
        self.data = self.week.data
        self.data['school_classes'] = [
            manual_class('Calculus', self.class_id, day, '17:00', '18:00', '2026-11-16', '2026-11-20')
            for day in range(5)
        ]
        self.start = datetime.fromisoformat(self.data['school_classes'][0]['meetings'][0]['start'])
        for hours, name in [(3, 'Worksheet'), (4, 'Read chapter')]:
            self.week.add_task(name, (self.start + timedelta(hours=hours)).isoformat(), 40, self.class_id)
        deck = self.week.add_deck('Series', 'flashcards', [{'front':'Q','back':'A'}], self.class_id)
        self.week.attempt(deck['id'], 0, False, self.start-timedelta(days=2))

    def test_class_blocks_suppress_and_rank_both_sides_of_class(self):
        engine = NudgeEngine(self.data)
        for row in self.data['school_classes']:
            start = datetime.fromisoformat(row['meetings'][0]['start'])
            self.assertEqual(engine.top(start-timedelta(minutes=10)).kind, 'before_class')
            self.assertNotEqual(getattr(engine.top(start-timedelta(minutes=11)), 'kind', None), 'before_class')
            for minute in range(60):
                self.assertIsNone(engine.top(start+timedelta(minutes=minute)))
            self.assertEqual(engine.top(start+timedelta(hours=1)).kind, 'after_class')
        self.assertEqual(engine.top(self.start+timedelta(hours=1, minutes=16)).kind, 'deadline')
        self.assertEqual(engine.top(self.start+timedelta(hours=5)).kind, 'review')

    def test_daily_budget_snoozing_dismissal_and_quiet(self):
        before = self.start-timedelta(minutes=10)
        engine = NudgeEngine(self.data)
        first = engine.due(before)
        engine.shown(first, before)
        engine.respond(first, before, dismiss=True)
        self.assertNotEqual(engine.top(before+timedelta(minutes=1)).kind, 'before_class')
        after = self.start+timedelta(hours=1)
        second = engine.due(after)
        engine.shown(second, after)
        engine.respond(second, after, dismiss=True)
        restarted = NudgeEngine(self.data, state=engine.state)
        self.assertIsNone(restarted.due(after+timedelta(minutes=40)))
        self.assertIsNotNone(restarted.due(before+timedelta(days=1)))
        capped = NudgeEngine(self.data, {'nudge_max': 1})
        capped.shown(capped.due(before), before)
        self.assertIsNone(capped.due(after))
        self.assertIsNone(NudgeEngine(self.data, {'quiet_hours_enabled': True,
                                                'quiet_hours_start': 16, 'quiet_hours_end': 20}).due(before))
        self.assertIsNone(NudgeEngine(self.data, focus=True).due(before))

    def test_morning_nudges_stay_in_the_morning(self):
        engine = NudgeEngine(Workspace().data)
        for hour, expected in ((5, None), (6, 'morning'), (11, 'morning'), (12, None), (22, None)):
            at = self.start.replace(hour=hour)
            self.assertEqual(getattr(engine.top(at), 'kind', None), expected)
