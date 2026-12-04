from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from seneca_desktop import __version__
from seneca_desktop.school_core import schedule_study_block
from seneca_desktop.workspace_core import Workspace
from tools.portable_readme import write_readme


class BetaPhaseZeroTests(unittest.TestCase):
    def test_calendar_study_block_keeps_deadline_and_rejects_conflicts(self):
        workspace = Workspace()
        start = datetime(2026, 11, 20, 10, tzinfo=timezone.utc)
        deadline = (start + timedelta(hours=2)).isoformat()
        assignment = workspace.add_task('Calculus practice', deadline, 40)
        schedule_study_block(workspace.data, assignment['id'], start, 25)
        block, = workspace.data['school_blocks']
        self.assertEqual(block['start'], start.isoformat())
        self.assertEqual(block['end'], (start + timedelta(minutes=25)).isoformat())
        self.assertEqual(block['deadline'], deadline)
        self.assertEqual(assignment['due'], deadline)
        with self.assertRaisesRegex(ValueError, 'overlaps'):
            schedule_study_block(workspace.data, assignment['id'], start, 20)
        self.assertEqual(workspace.data['school_blocks'], [block])

    def test_packaged_guide_uses_current_release_and_navigation(self):
        with TemporaryDirectory() as directory:
            guide = Path(directory) / 'README.txt'
            for platform, title in [('windows', 'Windows x64'), ('macos', 'macOS arm64')]:
                with self.subTest(platform=platform):
                    write_readme(guide, platform, arch='arm64', minimum='14.0')
                    contents = guide.read_text(encoding='utf-8')
                    self.assertTrue(contents.startswith(f'Seneca {__version__} for {title}\n'))
                    self.assertIn('Settings → Updates', contents)
                    self.assertIn('password-protected study backup', contents)
                    self.assertNotIn('readable .seneca-backup', contents)
