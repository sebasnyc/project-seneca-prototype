"""Opt-in QA fixture. This never substitutes a canned answer in normal app use."""
import json,platform,time
from pathlib import Path
from PySide6.QtCore import QObject,QTimer
from PySide6.QtWidgets import QApplication,QDialog,QPlainTextEdit
from .tutor_core import ProviderConfig
from .study_window import RequestPreview
from tests.support import Fixture

class StudentSmoke(QObject):
    def __init__(self,window,path):
        super().__init__(window);self.window=window;self.path=Path(path);self.stage='load';self.started=time.monotonic();self.done=False;self.commands=[]
        self.fixture=Fixture().start();self.study=None;self.before=0;self.preview_ok=False
        self.report={'platform':platform.system(),'backend':'explicit local HTTP protocol fixture; NOT an AI model','checks':[]}
        self.timer=QTimer(self);self.timer.setInterval(100);self.timer.timeout.connect(self.poll)
        window.bridge.command.connect(self.commands.append)

    def start(self):self.timer.start()
    def mark(self,value):self.report['checks'].append(value)
    def config(self,model):return ProviderConfig('local',self.fixture.base_url,model).validated()

    def finish(self,success,error=None):
        if self.done:return
        self.done=True;self.timer.stop()
        self.report.update(status='passed' if success else 'failed',stage=self.stage,duration_seconds=round(time.monotonic()-self.started,2))
        if error:self.report['error']=str(error)
        self.path.parent.mkdir(parents=True,exist_ok=True);self.path.write_text(json.dumps(self.report,indent=2))
        print(json.dumps(self.report),flush=True)
        if self.study:self.study.shutdown()
        self.fixture.stop();self.window.bridge.send('dispose');QTimer.singleShot(120,lambda:QApplication.instance().exit(0 if success else 1))

    def poll(self):
        if self.done:return
        try:
            if time.monotonic()-self.started>45:raise AssertionError('Student smoke timed out at '+self.stage)
            if self.stage=='load' and self.window.ready:
                self.window.open_study();self.study=self.window.study
                assert self.study.config is None and self.study.transcript.toPlainText()==''
                self.mark('on-demand study workspace starts disconnected with no fabricated transcript')
                self.study.set_config(self.config('fixture-slow'));assert len(self.fixture.requests)==0
                self.mark('saving connection settings makes no request')
                self.study.input.setPlainText('TEST-ONLY QUESTION: verify request wiring');self.study.mode.setCurrentText('Guide me');self.study.send.click();self.stage='answer'
            elif self.stage=='answer' and len(self.study.conversation.messages)==2:
                assert 'PROTOCOL FIXTURE ONLY' in self.study.transcript.toPlainText()
                assert len(self.fixture.requests)==1
                assert self.fixture.requests[0]['payload']['messages'][-1]['content'].startswith('TEST-ONLY QUESTION')
                self.mark('native Send reaches local HTTP endpoint and displays its explicitly labeled fixture response')
                self.study.input.setPlainText('TEST-ONLY CANCELLED QUESTION');self.study.send.click();QTimer.singleShot(50,self.study.transport.cancel);self.stage='cancel'
            elif self.stage=='cancel' and self.study.conversation.pending is None and 'CANCELLED' in self.study.transcript.toPlainText():
                assert len(self.study.conversation.messages)==2
                self.mark('Stop cancels transport and excludes cancelled turn from future context')
                self.study.set_config(self.config('fixture-failure'));self.study.input.setPlainText('TEST-ONLY ERROR QUESTION');self.study.send.click();self.stage='error'
            elif self.stage=='error' and 'REQUEST FAILED' in self.study.transcript.toPlainText():
                assert len(self.study.conversation.messages)==2 and self.study.stop.isEnabled() is False
                self.mark('provider error is visible, retry is available and no fake assistant turn is committed')
                self.study.new.click();assert self.study.transcript.toPlainText()=='' and self.study.conversation.messages==[]
                self.mark('New chat clears session history')
                focus=self.study.focus;focus.minutes.setValue(1);focus.start.click();assert focus.clock.started is not None
                focus.start.click();assert focus.clock.started is None
                focus.start.click();focus.clock.started-=61;focus.refresh();assert 'Focus session complete' in self.study.state.text()
                focus.reset.click();assert focus.clock.remaining()==60
                self.mark('focus UI pause/resume/reset and synthetic elapsed-time completion are connected')
                self.study.set_config(ProviderConfig('cloud','https://api.example.invalid/v1','test-model','TEST-KEY-NOT-REAL'))
                self.study.input.setPlainText('TEST-ONLY CLOUD PREVIEW');self.before=len(self.fixture.requests)
                self.stage='modal';QTimer.singleShot(100,self.inspect_preview)
                self.study.send_message()
                if self.done:return
                assert self.preview_ok and self.study.transport.reply is None
                assert len(self.fixture.requests)==self.before
                self.mark('cloud preview contains exact text context, excludes credentials and Cancel sends nothing')
                wire=''.join(self.commands)
                assert 'TEST-ONLY QUESTION' not in wire and 'TEST-KEY-NOT-REAL' not in wire
                self.mark('avatar bridge carries no prompt content or API key')
                self.finish(True)
        except Exception as error:self.finish(False,error)

    def inspect_preview(self):
        try:
            previews=[w for w in QApplication.topLevelWidgets() if isinstance(w,RequestPreview) and w.isVisible()]
            assert len(previews)==1
            preview=previews[0];text=preview.findChild(QPlainTextEdit).toPlainText()
            assert 'TEST-ONLY CLOUD PREVIEW' in text and 'TEST-KEY-NOT-REAL' not in text
            self.preview_ok=True;preview.reject()
        except Exception as error:
            for widget in QApplication.topLevelWidgets():
                if isinstance(widget,RequestPreview):widget.reject()
            self.finish(False,error)
