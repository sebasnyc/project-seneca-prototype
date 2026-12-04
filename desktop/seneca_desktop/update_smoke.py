"""Explicit read-only public updater QA; downloads and verifies, never installs."""
import json,platform
from pathlib import Path
import sys
import time
from PySide6.QtCore import QObject,QTimer
from . import __version__


class UpdateSmoke(QObject):
    def __init__(self,window,output):
        super().__init__(window)
        self.window=window;self.output=Path(output);self.started=time.monotonic();self.began=False
        self.service=window.updater;self.service.enabled=False
        self.report={'version':__version__,'frozen':bool(getattr(sys,'frozen',False)),
                     'comparison':'explicit older-version fixture; real public HTTPS metadata and installer bytes',
                     'platform':sys.platform,'machine':platform.machine(),'installer_execution':False,'checks':[]}
        self.timer=QTimer(self);self.timer.setInterval(150);self.timer.timeout.connect(self.poll)
    def start(self):self.timer.start()
    def poll(self):
        if time.monotonic()-self.started>140:self.finish(False,'Public updater QA timed out.');return
        if not self.window.ready:return
        if not self.began:
            # Simulate an older installed version without changing the actual
            # app version, launch flags or fixed public update destination.
            from . import updater as module
            module.__version__='0.0.0'
            self.began=True;self.service.check();return
        if self.service.phase=='available':
            self.report['checks'].append('actual public release metadata validated against fixed channel and version policy')
            self.service.download()
        elif self.service.phase=='ready':
            self.report.update(release_version=self.service.update.version,download_bytes=self.service.count,
                               sha256=self.service.update.sha256)
            self.report['checks']+=['actual release installer downloaded over allowed HTTPS redirect hosts',
                                   'complete downloaded bytes matched declared size and GitHub SHA-256',
                                   'no installation, provider request, credentials or user profile used']
            self.finish(True)
        elif self.service.phase=='error':self.finish(False,self.service.status)
        elif self.began and self.service.phase=='idle':self.finish(False,'No public stable release was found.')
    def finish(self,ok,error=None):
        self.timer.stop();self.report['status']='passed' if ok else 'failed'
        if error:self.report['error']=error
        self.output.parent.mkdir(parents=True,exist_ok=True)
        self.output.write_text(json.dumps(self.report,indent=2))
        self.window.request_quit(0 if ok else 1)
