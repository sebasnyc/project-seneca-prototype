"""Actual Qt dialogs in a separate process; never sends an external request."""
import os,subprocess,sys,textwrap,unittest

class OpenRouterUITests(unittest.TestCase):
    def test_preset_validation_preview_cancellation_and_voice_separation(self):
        code=r"""
from unittest.mock import patch
import json
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication,QPlainTextEdit
from seneca_desktop.study_window import ProviderDialog,RequestPreview,StudyWindow
from seneca_desktop.voice_window import VoiceProviderDialog
app=QApplication([])
from seneca_desktop.typography import apply_typography
apply_typography(app)
with patch('seneca_desktop.tutor_transport.QNetworkAccessManager.post',side_effect=AssertionError('Unexpected network request')):
    d=ProviderDialog();d.kind.setCurrentIndex(2)
    assert d.url.text()=='https://openrouter.ai/api/v1' and d.url.isReadOnly()
    assert d.model.text()=='openrouter/free'
    d.save();assert d.config is None and 'API key' in d.error.text()
    d.key.setText('FIXTURE-KEY-NOT-REAL')
    d.model.setText('openai/paid-model');d.save();assert d.config is None and 'Paid models' in d.error.text()
    d.model.setText('openrouter/free');d.save();config=d.config
    assert config.free_only and config.kind=='cloud'
    restored=ProviderDialog(config)
    assert restored.kind.currentIndex()==2 and restored.model.text()==config.model
    restored.kind.setCurrentIndex(1)
    assert not restored.url.isReadOnly() and not restored.key.text()
    assert restored.model.text()==''
    voice=VoiceProviderDialog()
    assert voice.kind.count()==2
    study=StudyWindow();study.set_config(config);study.input.setPlainText('TEST OPENROUTER PREVIEW')
    seen=[]
    def cancel():
        preview=app.activeModalWidget()
        assert isinstance(preview,RequestPreview)
        raw=preview.findChild(QPlainTextEdit).toPlainText()
        payload=json.loads(raw)
        assert payload['model']=='openrouter/free'
        assert payload['provider']['max_price']['completion']==0
        assert 'FIXTURE-KEY-NOT-REAL' not in raw
        seen.append(True);preview.reject()
    QTimer.singleShot(50,cancel);study.send_message()
    assert seen and study.transport.reply is None
    assert study.conversation.messages==[] and study.input.toPlainText()=='TEST OPENROUTER PREVIEW'
    study.shutdown()
print('OpenRouter UI policy and cloud-preview Cancel passed.')
"""
        result=subprocess.run([sys.executable,'-c',textwrap.dedent(code)],env={**os.environ,'QT_QPA_PLATFORM':'offscreen'},capture_output=True,text=True,timeout=20)
        self.assertEqual(result.returncode,0,result.stdout+result.stderr)
