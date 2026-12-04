"""Native readiness QA: synthetic failures and a local protocol fixture, never real accounts."""
import json,time,platform,math
from pathlib import Path
from PySide6.QtCore import QObject,QTimer
from PySide6.QtWidgets import QApplication
from .diagnostics import health_report,report_text,ProcessSample
from .tutor_core import ProviderConfig
from tests.support import Fixture

class HealthSmoke(QObject):
    def __init__(self,window,path):
        super().__init__(window);self.window=window;self.path=Path(path);self.started=time.monotonic();self.stage='load';self.done=False;self.fixture=Fixture().start()
        self.report={'platform':platform.system(),'backend':'Simulated renderer failure plus real reload, and a labeled local HTTP fixture; not real voice/model/Windows acceptance','checks':[]}
        self.timer=QTimer(self);self.timer.setInterval(100);self.timer.timeout.connect(self.poll)
    def start(self):self.timer.start()
    def mark(self,text):self.report['checks'].append(text)
    def finish(self,ok,error=None):
        if self.done:return
        self.done=True;self.timer.stop();self.fixture.stop();self.report.update(status='passed' if ok else 'failed',stage=self.stage,duration_seconds=round(time.monotonic()-self.started,2))
        if error:self.report['error']=str(error)
        self.path.parent.mkdir(parents=True,exist_ok=True);self.path.write_text(json.dumps(self.report,indent=2));print(json.dumps(self.report),flush=True)
        self.window.request_quit(0 if ok else 1)
    def poll(self):
        if self.done:return
        try:
            w=self.window
            if time.monotonic()-self.started>45:raise AssertionError('Health smoke timed out at '+self.stage)
            if self.stage=='load' and w.ready:
                w.open_study();s=w.study
                s.set_config(ProviderConfig('local',self.fixture.base_url,'fixture-slow','PRIVATE_KEY_FIXTURE'))
                s.input.setPlainText('PRIVATE_DRAFT_FIXTURE')
                w.open_health();text=w.health.report.toPlainText();assert w.health.isVisible()
                for secret in ('PRIVATE_KEY_FIXTURE','PRIVATE_DRAFT_FIXTURE',self.fixture.base_url,'fixture-slow',str(Path.home())):assert secret not in text
                assert json.loads(text)['services']['chat_configured'] is True
                assert s.voice is None and s.tools is None
                self.mark('native diagnostics uses an allowlist: no key, draft, endpoint, model or user path; no voice/tool initialization')
                s.send.click();assert s.conversation.pending is not None
                w.enter_safe_mode();self.stage='quiet'
            elif self.stage=='quiet' and not w.study.conversation.pending:
                assert w.user_paused and not w.roaming and not w.follow_cursor and not w.automatic and w.battery_saver
                assert w.study.transport.reply is None and w.study.conversation.messages==[] and w.preferences.isVisible()
                self.mark('safe mode cancels fixture request, preserves no fake turn, pauses/mutes and disables roaming/attention')
                assert len(w.shortcuts)==5
                previous_failures = w.failure_count
                w._failed('PRIVATE_RAW_ERROR_FIXTURE','renderer_stopped')
                assert w.failure_count == previous_failures+1, 'Fixture failure counter did not advance'
                assert not w.ready and w.recovery.isVisible()
                data=health_report(w,ProcessSample());assert data['renderer']['failure_code']=='renderer_stopped'
                assert 'PRIVATE_RAW_ERROR_FIXTURE' not in report_text(data)
                self.mark('simulated renderer failure exposes native Retry/Safe/Help/Quit without leaking a raw error')
                w.retry();self.stage='retry'
            elif self.stage=='retry' and w.ready:
                assert not w.recovery.isVisible(), 'Recovery panel stayed open after renderer startup'
                assert w.user_paused, 'Safe pause was lost during renderer retry'
                assert w.failure_code is None, 'Renderer retry did not clear the failure state'
                self.mark('real local renderer reload completes and returns from recovery with safe pause retained')
                w.preferences.close();w.set_paused(False);w.set_battery_saver(True)
                self.stage='frames';self.frame_start=None
                w.page.runJavaScript('window.desktopAvatar.renderInfo().frames',self.first_frame)
            elif self.stage=='frames' and self.frame_start is not None and time.monotonic()-self.since>1.3:
                self.stage='measure';w.page.runJavaScript('window.desktopAvatar.renderInfo().frames',self.last_frame)
        except Exception as error:self.finish(False,error)
    def first_frame(self,value):self.frame_start=value;self.since=time.monotonic()
    def last_frame(self,value):
        try:
            elapsed=time.monotonic()-self.since;frames=value-self.frame_start
            assert frames>0 and frames<=math.ceil(elapsed*35)+3,(frames,elapsed)
            self.report['battery_sample']={'seconds':round(elapsed,3),'frames':frames,'observed_fps':round(frames/elapsed,2),'target_fps':30}
            self.mark('actual renderer battery target produces frames within the bounded sample budget')
            self.finish(True)
        except Exception as error:self.finish(False,error)
