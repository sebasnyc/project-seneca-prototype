"""Opt-in timed avatar-only endurance harness. No microphones, providers or tools."""
import json,time,platform
from pathlib import Path
from PySide6.QtCore import QObject,QTimer
from PySide6.QtWidgets import QApplication
from .diagnostics import health_report,ProcessSample

class Soak(QObject):
    def __init__(self,window,path,seconds):
        super().__init__(window);self.window=window;self.path=Path(path);self.seconds=seconds;self.created=time.monotonic();self.since=None;self.done=False;self.index=0;self.samples=[];self.process=ProcessSample()
        self.timer=QTimer(self);self.timer.setInterval(1000);self.timer.timeout.connect(self.poll)
    def start(self):self.window.set_roaming(False);self.window.set_attention(False);self.timer.start()
    def poll(self):
        if self.done:return
        try:
            if not self.window.ready:
                if time.monotonic()-self.created>30:raise ValueError('Renderer failed during timed run.')
                return
            if self.since is None:self.since=time.monotonic()
            elapsed=time.monotonic()-self.since
            snapshot=self.window.snapshot
            if snapshot.get('maxFootError',0)>1e-7 or snapshot.get('maxLinkError',0)>1e-7:raise ValueError('Contact/rig invariant exceeded the limit.')
            sample=health_report(self.window,self.process)
            self.samples.append({'elapsed_seconds':round(elapsed,2),'renderer':sample['renderer'],'process':sample['process']})
            if elapsed>=self.seconds:self.finish(True);return
            names=['idle','left','right','sit','hop','dance','glow']
            self.window.perform(names[self.index%len(names)]);self.index+=1
        except Exception as error:self.finish(False,str(error))
    def finish(self,ok,error=None):
        if self.done:return
        self.done=True;self.timer.stop()
        data={'platform':platform.system(),'status':'passed' if ok else 'failed','requested_seconds':self.seconds,'actual_seconds':round(time.monotonic()-(self.since or self.created),2),
              'scope':'Avatar-only elapsed-time run; current Python process CPU/RSS only, excluding WebEngine child/GPU memory. Not a study/voice/model/Windows certification.',
              'samples':self.samples}
        if error:data['error']=error
        self.path.parent.mkdir(parents=True,exist_ok=True);self.path.write_text(json.dumps(data,indent=2));print(json.dumps({k:v for k,v in data.items() if k!='samples'}),flush=True)
        self.window.request_quit(0 if ok else 1)
