import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import textwrap
import unittest
from unittest.mock import patch
from seneca_desktop.profile import ProfileFile, ProfileError, SQLiteProfile, WindowsProtection


class FixtureProtection:
    """Reversible TEST FIXTURE, never used by the app."""
    def encrypt(self, value): return b'FIXTURE:'+value[::-1]
    def decrypt(self, value):
        if not value.startswith(b'FIXTURE:'): raise ProfileError('Fixture rejected.')
        return value[8:][::-1]


class ProfileTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name)
        self.file=ProfileFile(self.root,FixtureProtection())
    def tearDown(self):self.temp.cleanup()
    def test_roundtrip_preserves_unknown_fields_and_rotates_recovery(self):
        self.file.save({'key':'FIXTURE-KEY','future_field':{'v':4}})
        self.assertNotIn(b'FIXTURE-KEY',self.file.path.read_bytes())
        self.assertEqual(self.file.load()['future_field'],{'v':4})
        self.file.save({'key':'FIXTURE-NEW','future_field':{'v':4}})
        self.file.path.write_bytes(b'CORRUPT FIXTURE')
        restored=self.file.load();self.assertTrue(self.file.recovered)
        self.assertEqual(restored['key'],'FIXTURE-KEY')
        self.file.save(restored);self.assertEqual(self.file.load(),restored)
    def test_newer_schema_or_unrecoverable_data_is_never_overwritten(self):
        self.file.save({'v':1});self.file.save({'v':2})
        raw=self.file.protection.encrypt(json.dumps({'schema':9,'data':{}}).encode())
        self.file.path.write_bytes(raw)
        with self.assertRaises(ProfileError):self.file.load()
        with self.assertRaises(ProfileError):self.file.save({'wrong':True})
        self.assertEqual(self.file.path.read_bytes(),raw)
        self.file.path.write_bytes(b'bad');self.file.backup.write_bytes(b'bad')
        other=ProfileFile(self.root,FixtureProtection())
        with self.assertRaises(ProfileError):other.load()
        with self.assertRaises(ProfileError):other.save({})
        self.assertEqual(other.path.read_bytes(),b'bad')
    def test_atomic_write_failure_retains_current_profile(self):
        self.file.save({'v':1})
        with patch('seneca_desktop.profile.os.replace',side_effect=OSError('fixture disk failure')):
            with self.assertRaises(OSError):self.file.save({'v':2})
        self.assertEqual(self.file.load(),{'v':1})
        self.assertFalse(list(self.root.glob('.seneca-*')))
    def test_sqlite_migrates_protected_profile_and_recovers(self):
        original = {'interface_scale': 130, 'secret': 'FIXTURE-KEY', 'workspace': {'future': 1}}
        self.file.save(original)
        database = SQLiteProfile(self.root, FixtureProtection())
        self.assertEqual(database.load(), original)
        self.assertNotIn(b'FIXTURE-KEY', database.database.read_bytes())
        self.assertEqual(self.file.load(), original)
        database.save({**original, 'interface_scale': 120})
        with database.connect() as db:
            database.write(db, 'current', b'corrupt fixture')
        self.assertEqual(database.load(), original)
        self.assertTrue(database.recovered)
        database.save(original)
        self.assertEqual(SQLiteProfile(self.root, FixtureProtection()).load(), original)

    @unittest.skipUnless(sys.platform=='win32','Real Windows DPAPI only')
    def test_actual_windows_user_protection_roundtrip_and_no_plaintext(self):
        profile=ProfileFile(self.root)
        profile.save({'api_key':'DPAPI-FIXTURE-KEY-NOT-REAL','chat':'DPAPI fixture private text'})
        raw=profile.path.read_bytes()
        self.assertNotIn(b'DPAPI-FIXTURE',raw);self.assertNotIn(b'private text',raw)
        self.assertEqual(ProfileFile(self.root).load()['api_key'],'DPAPI-FIXTURE-KEY-NOT-REAL')
        with self.assertRaises(ProfileError):WindowsProtection().decrypt(b'corrupt fixture')
    def test_actual_qt_restore_chat_draft_and_key_without_request(self):
        code=r'''
import faulthandler;faulthandler.dump_traceback_later(15,repeat=True)
import tempfile
from pathlib import Path
from unittest.mock import patch
from PySide6.QtWidgets import QApplication
from seneca_desktop.saved_state import SavedState
from seneca_desktop.study_window import StudyWindow
from seneca_desktop.tutor_core import ProviderConfig,OPENROUTER_URL
class FixtureProtection:
    def encrypt(self,v):return b'FIXTURE:'+v[::-1]
    def decrypt(self,v):return v[8:][::-1]
app=QApplication([])
with tempfile.TemporaryDirectory() as root, patch('PySide6.QtNetwork.QNetworkAccessManager.post',side_effect=AssertionError('Unexpected request')), patch('PySide6.QtNetwork.QNetworkAccessManager.get',side_effect=AssertionError('Unexpected request')):
    saved=SavedState(root=root,protection=FixtureProtection())
    first=StudyWindow(profile=saved)
    first.set_config(ProviderConfig('cloud',OPENROUTER_URL,'openrouter/free','FIXTURE-KEY',True))
    turn=first.conversation.prepare('Retain my question','Guide me');first.conversation.begin(turn)
    first.success(turn.token,'Fixture answer x^2')
    first.input.setPlainText('Unsent draft');first.mode.setCurrentText('Guide me');first.focus.minutes.setValue(37)
    first.shutdown()
    second=StudyWindow(profile=SavedState(root=root,protection=FixtureProtection()))
    assert second.config.api_key=='FIXTURE-KEY' and second.config.free_only
    assert second.input.toPlainText()=='Unsent draft' and second.mode.currentText()=='Guide me'
    assert second.focus.minutes.value()==37 and len(second.conversation.messages)==2
    assert 'Fixture answer' in second.transcript.toPlainText()
    # A pending prompt is recovered as a draft, never replayed automatically.
    second.input.clear();turn=second.conversation.prepare('Interrupted question','Explain');second.conversation.begin(turn)
    second.persist();assert second.profile.flush()
    third=StudyWindow(profile=SavedState(root=root,protection=FixtureProtection()))
    assert third.input.toPlainText()=='Interrupted question' and third.conversation.pending is None
    third.new_chat();third.shutdown()
    fourth=StudyWindow(profile=SavedState(root=root,protection=FixtureProtection()))
    assert not fourth.entries and not fourth.conversation.messages and not fourth.input.toPlainText()
    second.conversation.pending=None
    first.shutdown();second.shutdown();fourth.shutdown()
print('Qt saved state restored, pending request kept as draft, and no request was sent.')
'''
        result=subprocess.run([sys.executable,'-c',textwrap.dedent(code)],env={**os.environ,'QT_QPA_PLATFORM':('cocoa' if sys.platform=='darwin' else 'offscreen')},capture_output=True,text=True,timeout=90 if sys.platform=='darwin' else 30)
        self.assertEqual(result.returncode,0,result.stdout+result.stderr)
