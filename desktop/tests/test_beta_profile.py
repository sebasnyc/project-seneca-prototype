import json
from pathlib import Path
import tempfile
import unittest

from seneca_desktop.profile_migrations import migrate
from seneca_desktop.profile import ProfileFile
from seneca_desktop.strings import progress_text
from test_profile import FixtureProtection

FIXTURE = Path(__file__).parent / 'fixtures' / 'profile-0.14.1.json'


class BetaProfileTests(unittest.TestCase):
    def test_load_real_0141_profile(self):
        raw = FIXTURE.read_bytes()
        fixture = json.loads(raw)['data']
        with tempfile.TemporaryDirectory() as root:
            protection = FixtureProtection()
            profile = ProfileFile(root, protection)
            profile.path.parent.mkdir(parents=True, exist_ok=True)
            profile.path.write_bytes(protection.encrypt(raw))
            migrated = migrate(profile.load())
            self.assertEqual(migrated['workspace'], fixture['workspace'])
            self.assertEqual(migrated['chat_library'], fixture['chat_library'])
            self.assertEqual(migrated['connection'], fixture['connection'])
            self.assertEqual(migrated['companion']['position'], [120, 155])
            self.assertIs(migrated['companion']['attention'], True)
            self.assertIs(migrated['companion']['roaming'], False)
            for key, count in [('subjects', 3), ('brain_notes', 10), ('tasks', 2)]:
                self.assertEqual(len(migrated['workspace'][key]), count)
            self.assertEqual(len(migrated['workspace']['decks'][0]['items']), 5)
            self.assertEqual(len(migrated['chat_library']['records']), 1)
            profile.save(migrated)
            self.assertEqual(migrate(profile.load()), migrated)

    def test_new_motion_preferences_and_progress(self):
        self.assertEqual(migrate({})['companion'], {'roaming': False, 'attention': False})
        self.assertEqual(progress_text(0, 0), '')
        self.assertEqual(progress_text(0, 3), '0 of 3 done')
        self.assertEqual(progress_text(2, 3), '2 of 3 done')
