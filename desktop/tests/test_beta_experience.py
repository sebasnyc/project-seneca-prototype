from datetime import datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from seneca_desktop.beta_core import streak, morning, weekly
from seneca_desktop.feedback import draft_text
from seneca_desktop.usage import Usage, allowed_endpoint
from seneca_desktop.update_core import version
from seneca_desktop.workspace_core import Workspace


class BetaExperienceTests(unittest.TestCase):
    def test_forgiving_streak_and_local_recaps(self):
        now = datetime(2026, 11, 22, 18).astimezone()
        today = now.date()
        self.assertEqual(streak([today, today-timedelta(days=2), today-timedelta(days=3)], today), 3)
        self.assertEqual(streak([today, today-timedelta(days=2), today-timedelta(days=4)], today), 2)
        self.assertEqual(streak([today-timedelta(days=3)], today), 0)
        data = Workspace().data
        self.assertEqual(morning(data, now), {'classes': [], 'deadline': '', 'due': 0})
        self.assertEqual(weekly(data, now)[:3], (0, 0, ''))

    def test_beta_versions_preserve_order(self):
        self.assertLess(version('0.14.1'), version('0.15.0-beta.1'))
        self.assertLess(version('0.15.0-beta.1'), version('0.15.0-beta.2'))
        self.assertLess(version('0.15.0-beta.2'), version('0.15.0'))
        from seneca_desktop import __version__
        self.assertIn(f'Seneca {__version__}', draft_text('Fixture feedback'))

    def test_usage_off_default_allowlisted_and_deletable(self):
        with TemporaryDirectory() as root:
            class Profile:
                data = {}
                file = SimpleNamespace(root=Path(root))
                def put(self, field, value):
                    self.data[field] = value
                def flush(self):
                    return True
            profile = Profile()
            service = Usage(SimpleNamespace(profile=profile))
            with patch('seneca_desktop.usage.ENDPOINT', ''):
                service.record('captures')
                self.assertFalse(service.path().exists())
                profile.data['usage_opt_in'] = True
                service.record('captures')
                service.record('this is private material')
                self.assertEqual(service.last()['captures'], 1)
                self.assertNotIn('private material', service.path().read_text())
                self.assertTrue(service.delete())
                self.assertFalse(profile.data['usage_opt_in'])
                self.assertFalse(service.path().exists())
            for endpoint in ('file:///local', 'https://user:pass@example.com', 'https://example.com/x?key=secret'):
                self.assertEqual(allowed_endpoint(endpoint), '')

    def test_multi_day_meetings_use_one_series_and_editable_term_default(self):
        from datetime import date, datetime
        from seneca_desktop.school_core import manual_class, term_end

        first = date(2026, 11, 16)
        last = term_end(first)
        self.assertEqual(last, date(2026, 12, 31))
        row = manual_class('Calculus', 'class', [0, 2], '09:15', '10:05',
                           first.isoformat(), last.isoformat())
        starts = [datetime.fromisoformat(meeting['start']) for meeting in row['meetings']]
        self.assertEqual({start.weekday() for start in starts}, {0, 2})
        self.assertEqual({start.strftime('%H:%M') for start in starts}, {'09:15'})
        self.assertGreater(len(starts), 2)
        with self.assertRaisesRegex(ValueError, 'meeting days'):
            manual_class('Calculus', 'class', [], '09:15', '10:05', first.isoformat(), last.isoformat())
