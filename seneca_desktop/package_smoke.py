"""Explicit packaged-app QA; never contacts a real provider or opens audio."""
import json,platform,sys,time
from pathlib import Path
from PySide6.QtCore import QObject,QTimer,qVersion
from PySide6.QtGui import QFontInfo,QIcon
from PySide6.QtWidgets import QApplication,QPlainTextEdit
from . import __version__
from .study_window import ProviderDialog, RequestPreview

class PackageSmoke(QObject):
    def __init__(self,window,output):
        super().__init__(window)
        self.window=window;self.output=Path(output);self.started=time.monotonic();self.done=False
        self.report={'schema':1,'version':__version__,'platform':platform.system(),'qt':qVersion(),
                     'frozen':bool(getattr(sys,'frozen',False)),'backend':'Native packaged/source QA with local labeled text; no AI request, microphone or speech engine','checks':[]}
        self.timer=QTimer(self);self.timer.setInterval(150);self.timer.timeout.connect(self.poll)

    def start(self):self.timer.start()
    def mark(self,value):self.report['checks'].append(value)
    def finish(self,ok,error=None):
        if self.done:return
        self.done=True;self.timer.stop()
        self.report.update(status='passed' if ok else 'failed',duration_seconds=round(time.monotonic()-self.started,2))
        if error:self.report['error']=str(error)
        self.output.parent.mkdir(parents=True,exist_ok=True)
        self.output.write_text(json.dumps(self.report,indent=2),encoding='utf-8')
        if self.window.study:self.window.study.shutdown()
        self.window.bridge.send('dispose')
        QTimer.singleShot(150,lambda:QApplication.instance().exit(0 if ok else 1))

    def poll(self):
        if self.done:return
        if time.monotonic()-self.started>90:
            self.finish(False,'Packaged renderer startup timed out.');return
        if not self.window.ready:return
        self.timer.stop()
        try:
            app=QApplication.instance();root=Path(__file__).resolve().parent
            assert (root/'web/models/seneca.glb').is_file(),'Packaged avatar missing.'
            assert self.window.snapshot['maxFootError']<1e-6 and self.window.snapshot['maxLinkError']<1e-6
            from .notebook_core import NoteIndex
            index = NoteIndex()
            for asset in ('index.html', 'notebook.js', 'notebook.css'):
                assert (root/'web'/'notebook'/asset).is_file(), f'Packaged notebook asset missing: {asset}'
            assert index.search() == []
            self.mark('packaged offline notebook assets and SQLite FTS5 available')
            self.mark('application-local GLB, renderer bridge and rigid-link metrics loaded')
            from PySide6.QtCore import Qt
            assert self.window.windowType()==Qt.WindowType.Window,'Taskbar requires a normal top-level window.'
            if sys.platform=='win32' and app.platformName()=='windows':
                import ctypes
                from ctypes import wintypes
                from .windows_identity import APP_ID
                user=ctypes.windll.user32
                getter=user.GetWindowLongPtrW;getter.argtypes=[wintypes.HWND,ctypes.c_int];getter.restype=ctypes.c_ssize_t
                hwnd=int(self.window.winId());style=getter(hwnd,-20)
                assert not style & 0x80,'Native HWND still has WS_EX_TOOLWINDOW.'
                name=ctypes.c_wchar_p()
                shell=ctypes.windll.shell32
                shell.GetCurrentProcessExplicitAppUserModelID.argtypes=[ctypes.POINTER(ctypes.c_wchar_p)]
                shell.GetCurrentProcessExplicitAppUserModelID.restype=ctypes.c_long
                assert shell.GetCurrentProcessExplicitAppUserModelID(ctypes.byref(name))==0
                try:assert name.value==APP_ID
                finally:
                    ctypes.windll.ole32.CoTaskMemFree.argtypes=[ctypes.c_void_p]
                    ctypes.windll.ole32.CoTaskMemFree(name)
                self.mark('actual Windows HWND has no tool-window exclusion and uses stable taskbar AppUserModelID')
            else:self.mark('Qt top-level window type permits taskbar presence; native Windows HWND check requires qwindows')
            assert QFontInfo(app.font()).family()=='Atkinson Hyperlegible Next','Atkinson body font did not resolve.'
            assert app.property('senecaButtonFont')=='Atkinson Hyperlegible Next','Atkinson button font did not resolve.'
            assert app.property('senecaDisplayFont')=='Oxanium','Oxanium display font did not resolve.'
            assert not QIcon(str(root/'assets/seneca.png')).isNull(),'App logo PNG did not load.'
            assert not QIcon(str(root/'assets/seneca.ico')).isNull(),'Windows icon did not load.'
            self.mark('offline Atkinson/Oxanium fonts and approved PNG/ICO icon loaded')
            self.window.open_updates();updates=self.window.updates
            assert __version__ in updates.version.text()
            assert 'No update check' in updates.status.text()
            app.processEvents()
            self.output.parent.mkdir(parents=True,exist_ok=True)
            assert updates.grab().save(str(self.output.parent/(self.output.stem+'-updates.png')))
            updates.close()
            self.mark('public update panel opens without making a check during QA and shows the installed version')
            self.window.open_study();study=self.window.study
            app.processEvents()
            home=self.window.home
            heading=home.heading
            assert heading.text()=='Chat','Home did not open directly to Chat.'
            heading_font=QFontInfo(heading.font()).family()
            button_font=QFontInfo(study.send.font()).family()
            assert heading_font=='Oxanium',f'Mainframe title resolved to {heading_font!r}.'
            assert button_font=='Atkinson Hyperlegible Next',f'Mainframe button resolved to {button_font!r}.'
            self.mark('native Home heading and chat button use the two bundled font families')
            assert study.config is None and study.voice is None and study.transport.reply is None
            text=r'**PACKAGING EXAMPLE — not an AI response.** Plain x^2 and $\frac{1}{2x}$ with $\sqrt{x+1}$.'
            study.append('SENECA',text)
            assert len(study.transcript.math_images.assets)>=3,'Typeset math images unavailable.'
            assert 'x²' in study.transcript.toPlainText() and '(1)/(2x)' in study.transcript.toPlainText()
            self.mark('native transcript typesets real offline equations with readable copy text')
            dialog=ProviderDialog(parent=study);dialog.kind.setCurrentIndex(2)
            dialog.key.setText('PACKAGING-FIXTURE-NOT-A-REAL-KEY');dialog.save()
            config=dialog.config
            assert config.free_only and config.model=='openrouter/free'
            turn=study.conversation.prepare('PACKAGING PREVIEW ONLY','Explain')
            preview=RequestPreview(config,turn,study)
            raw=preview.findChild(QPlainTextEdit).toPlainText()
            assert 'PACKAGING-FIXTURE-NOT-A-REAL-KEY' not in raw
            assert json.loads(raw)['provider']['max_price']=={'prompt':0,'completion':0,'request':0}
            preview.reject();dialog.deleteLater();preview.deleteLater()
            assert study.transport.reply is None and study.config is None and study.voice is None
            self.mark('OpenRouter free preset and exact cloud preview work without sending or initializing audio')
            self.output.parent.mkdir(parents=True,exist_ok=True);app.processEvents()
            assert home.grab().save(str(self.output.parent/(self.output.stem+'-home.png')))
            self.window.set_paused(True);app.processEvents()
            assert self.window.web.grab().save(str(self.output.parent/(self.output.stem+'-avatar.png')))
            self.mark('native Home and avatar renders captured from this process')
            self.finish(True)
        except Exception as error:self.finish(False,error)
