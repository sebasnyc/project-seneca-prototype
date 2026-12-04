import os,subprocess,sys,textwrap,unittest


class SavedConnectionTests(unittest.TestCase):
    def test_disconnect_reconnect_forget_clears_primary_and_recovery_without_losing_chats(self):
        code=r'''
import json,tempfile
from unittest.mock import patch
from PySide6.QtWidgets import QApplication
from seneca_desktop.saved_state import SavedState
from seneca_desktop.study_window import StudyWindow
from seneca_desktop.tutor_core import ProviderConfig,OPENROUTER_URL
class Fixture:
    def encrypt(self,v):return b'FIXTURE:'+v[::-1]
    def decrypt(self,v):return v[8:][::-1]
app=QApplication([])
with tempfile.TemporaryDirectory() as root,patch('PySide6.QtNetwork.QNetworkAccessManager.post',side_effect=AssertionError('Unexpected request')):
    saved=SavedState(root=root,protection=Fixture());study=StudyWindow(profile=saved)
    study.set_config(ProviderConfig('cloud',OPENROUTER_URL,'openrouter/free','FORGET-KEY-FIXTURE',True))
    study.input.setPlainText('Keep my draft');study.persist();saved.flush()
    study.disconnect();assert study.config is None and study.saved_config.api_key=='FORGET-KEY-FIXTURE'
    restored=StudyWindow(profile=SavedState(root=root,protection=Fixture()));assert restored.config is None and restored.saved_config.api_key=='FORGET-KEY-FIXTURE'
    study.set_config(study.saved_config);assert study.config.api_key=='FORGET-KEY-FIXTURE'
    assert study.forget_key();assert study.config is None
    primary=saved.file._read(saved.file.path);backup=saved.file._read(saved.file.backup)
    assert 'FORGET-KEY-FIXTURE' not in json.dumps(primary) and 'FORGET-KEY-FIXTURE' not in json.dumps(backup)
    assert primary['study']['draft']=='Keep my draft'
    final=StudyWindow(profile=SavedState(root=root,protection=Fixture()))
    assert final.config is None and not final.saved_config.api_key and final.saved_config.model=='openrouter/free'
    assert final.input.toPlainText()=='Keep my draft'
    final.shutdown();study.shutdown();restored.profile=None;restored.shutdown()
print('Disconnect/reconnect and key deletion preserved history with no request.')
'''
        r=subprocess.run([sys.executable,'-c',textwrap.dedent(code)],env={**os.environ,'QT_QPA_PLATFORM':'offscreen'},capture_output=True,text=True,timeout=25)
        self.assertEqual(r.returncode,0,r.stdout+r.stderr)
