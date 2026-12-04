"""Native presentation/history/voice boundary in a separate Qt process."""
import os,subprocess,sys,textwrap,unittest

class ConversationViewTests(unittest.TestCase):
    def test_real_native_transcript_keeps_raw_history_and_clean_speech(self):
        script=r"""
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QUrl
from seneca_desktop.study_window import StudyWindow
from seneca_desktop.conversation_view import spoken_response
from seneca_desktop.voice_window import VoiceWindow
app=QApplication([])
from seneca_desktop.typography import apply_typography
apply_typography(app)
study=StudyWindow()
raw=r'**Answer:** $$x = \frac{12}{2} = 6$$. Also \(x^{2}\).'
turn=study.conversation.prepare('Show $x$ source','Explain');study.conversation.begin(turn)
study.append('YOU · Explain',turn.prompt);study.success(turn.token,raw)
display=study.transcript.toPlainText()
assert 'Answer:' in display and '(12)/(2)' in display and 'x²' in display,display
assert '$$' not in display and '**' not in display
assert 'Show $x$ source' in display
assert study.conversation.messages[-1]['content']==raw
later=study.conversation.prepare('Follow-up','Explain')
assert later.messages[-2]['content']==raw
assert not study.transcript.openLinks() and not study.transcript.openExternalLinks()
assert study.transcript.loadResource(2,QUrl('file:///private.txt')) is None
study.append('SENECA','![image](https://example.invalid/pixel)')
assert 'https://example.invalid/pixel' not in study.transcript.toHtml()
assert study.transcript.math_images.assets
assert all(key.startswith('seneca-math:/') for key in study.transcript.math_images.assets)
speech=spoken_response(raw)
assert '$$' not in speech and '**' not in speech and '(12)/(2)' in speech
voice=VoiceWindow(study);said=[]
voice.speech.say=said.append
voice.spoken.blockSignals(True);voice.spoken.setChecked(True);voice.show();app.processEvents()
voice.reply(raw);voice.read_reply()
assert said==[speech,speech],said
assert voice.last_reply==speech
study.new_chat();assert study.transcript.toPlainText()=='' and not study.conversation.messages
voice.shutdown();study.shutdown()
print('Native rich transcript, raw history, resource denial and speech formatting passed.')
"""
        result=subprocess.run([sys.executable,'-c',textwrap.dedent(script)],env={**os.environ,'QT_QPA_PLATFORM':('cocoa' if sys.platform=='darwin' else 'offscreen')},capture_output=True,text=True,timeout=60 if sys.platform=='darwin' else 20)
        self.assertEqual(result.returncode,0,result.stdout+result.stderr)
