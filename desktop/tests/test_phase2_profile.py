"""Regression fixture produced by 0.12.0's profile and workspace serializers."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from seneca_desktop.brain_core import backlinks
from seneca_desktop.chat_history import ChatLibrary
from seneca_desktop.profile import ProfileFile
from seneca_desktop.workspace_core import Workspace
from tests.test_profile import FixtureProtection


class PhaseTwoProfileTests(unittest.TestCase):
    def test_phase_two_loads_and_resaves_a_012_profile(self):
        fixture = Path(__file__).parent / 'fixtures' / 'profile-0.12.json'
        original = json.loads(fixture.read_text(encoding='utf-8'))['data']
        with TemporaryDirectory() as directory:
            profile = ProfileFile(directory, FixtureProtection())
            profile.path.write_bytes(profile.protection.encrypt(fixture.read_bytes()))
            saved = profile.load()
            workspace = Workspace(saved['workspace'])
            self.assertEqual(workspace.classes, original['workspace']['subjects'])
            self.assertEqual(len(workspace.classes), 3)
            self.assertEqual(workspace.data['brain_notes'], original['workspace']['brain_notes'])
            self.assertEqual(len(workspace.data['brain_notes']), 10)
            self.assertEqual(workspace.data['tasks'], original['workspace']['tasks'])
            self.assertEqual(len(workspace.data['tasks']), 2)
            notes = workspace.data['brain_notes']
            self.assertEqual(backlinks(workspace.data, notes[3]['id'])[0]['id'], notes[0]['id'])
            chat = ChatLibrary(saved).current['state']
            self.assertEqual(chat['draft'], 'Original unsent question.')
            self.assertEqual(chat['brain_note_id'], notes[0]['id'])
            saved['workspace'] = workspace.data
            saved['home_geometry'] = [20, 20, 1100, 720]
            profile.save(saved)
            self.assertEqual(profile.load(), saved)
