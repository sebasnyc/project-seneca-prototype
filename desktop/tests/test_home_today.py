from datetime import datetime, timezone, timedelta
import unittest
from seneca_desktop.today_page import next_up
from seneca_desktop.workspace_core import Workspace


class TodayTests(unittest.TestCase):
    def test_empty_then_a_class_then_upcoming(self):
        now = datetime(2026, 11, 19, 12, tzinfo=timezone.utc)
        model = Workspace()
        self.assertEqual(next_up(model.data, now), ('Add your classes', 'Add a class', 'class'))
        course = model.add_subject('Algebra')
        self.assertEqual(next_up(model.data, now)[2], 'focus')
        model.data['school_classes'] = [{'name': 'Algebra', 'subject': course['id'], 'id': course['id'],
            'meetings': [{'start': (now+timedelta(minutes=30)).isoformat(),
                          'end': (now+timedelta(minutes=90)).isoformat()}]}]
        self.assertEqual(next_up(model.data, now), ('Get ready for Algebra', 'Open calendar', 'calendar'))
