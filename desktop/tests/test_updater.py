import os,subprocess,sys,textwrap,unittest

class NativeUpdaterTests(unittest.TestCase):
    def test_download_hash_redirect_cancel_and_save_before_install(self):
        code=r'''
import hashlib,json,tempfile,time
from pathlib import Path
from unittest.mock import patch
from PySide6.QtCore import QObject,Signal,QUrl,QByteArray,QTimer
from PySide6.QtNetwork import QNetworkRequest,QNetworkReply
from PySide6.QtWidgets import QApplication,QWidget
from seneca_desktop.updater import Updater
from seneca_desktop.update_core import REPOSITORY,API_URL
app=QApplication([])
class Owner(QWidget):
    profile=None;study=None;last_interaction=0;quits=0;saved=False
    def save_all(self):return self.saved
    def request_quit(self):self.quits+=1
from types import SimpleNamespace
import seneca_desktop.updater as updater_module
updater_module.sys=SimpleNamespace(platform='win32')
owner=Owner();u=Updater(owner);u.enabled=False
fixture=b'EXPLICIT INSTALLER FIXTURE - NEVER EXECUTED'
digest=hashlib.sha256(fixture).hexdigest()
name='Seneca-99.0.0-Windows-x64-Setup.exe'
asseturl=f'https://github.com/{REPOSITORY}/releases/download/v99.0.0/{name}'
data={'tag_name':'v99.0.0','draft':False,'prerelease':False,'assets':[{'name':name,'browser_download_url':asseturl,'size':len(fixture),'digest':'sha256:'+digest}]}
class Reply(QObject):
    readyRead=Signal();finished=Signal()
    def __init__(self,url,body,status=200,redirect=None):
        super().__init__();self.target=url;self.body=body;self.status=status;self.redirect=redirect
    def readAll(self):value=self.body;self.body=b'';return QByteArray(value)
    def attribute(self,key):
        if key==QNetworkRequest.Attribute.HttpStatusCodeAttribute:return self.status
        if key==QNetworkRequest.Attribute.RedirectionTargetAttribute:return QUrl(self.redirect) if self.redirect else None
    def error(self):return QNetworkReply.NetworkError.NoError
    def url(self):return QUrl(self.target)
    def abort(self):pass
    def fire(self):self.readyRead.emit();self.finished.emit()
responses=[];seen=[]
def get(request):
    seen.append(request.url().toString())
    body,status,redirect=responses.pop(0)
    reply=Reply(seen[-1],body,status,redirect)
    QTimer.singleShot(0,reply.fire);return reply
def settle():
    for _ in range(12):app.processEvents()
with patch.object(u.manager,'get',side_effect=get):
    responses.append((json.dumps(data).encode(),200,None));u.check();settle()
    assert u.phase=='available' and seen==[API_URL]
    responses.extend([(b'',302,'https://release-assets.githubusercontent.com/fixture'),(fixture,200,None)])
    u.download();settle();assert u.phase=='ready' and u.installer.read_bytes()==fixture
    with patch.object(u,'install_directory',return_value=Path('/fixture/install')), patch('seneca_desktop.updater.QProcess.startDetached') as launch:
        u.install();assert 'could not be saved' in u.status and owner.quits==0;launch.assert_not_called()
    u.cancel();assert u.installer is None and u.phase=='idle'
    responses.append((b'',302,'https://untrusted.invalid/payload.exe'))
    u.download();settle();assert u.phase=='error' and u.installer is None
    responses.append((b'X'*len(fixture),200,None))
    u.download();settle();assert u.phase=='error' and 'checksum' in u.status and u.installer is None
    responses.append((fixture+b'oversized',200,None))
    u.download();settle();assert u.phase=='error' and u.installer is None
    responses.append((fixture,200,None))
    u.download();u.cancel();settle();assert u.phase=='idle' and u.installer is None
    responses.append((fixture,200,None))
    u.download();settle();assert u.phase=='ready'
    from types import SimpleNamespace as NS
    owner.study=NS(conversation=NS(pending=object()),focus=NS(clock=NS(started=None)),voice=None,tools=None)
    owner.last_interaction=time.monotonic()-200;u.enabled=True
    with patch.object(u,'install') as install, patch('seneca_desktop.updater.idle_seconds',return_value=200):
        u.auto_install();install.assert_not_called()
        owner.study.conversation.pending=None;owner.study.focus.clock.started=1
        u.auto_install();install.assert_not_called()
        owner.study.focus.clock.started=None
        owner.capture_strip=QWidget();owner.capture_strip.show()
        u.auto_install();install.assert_not_called()
        owner.capture_strip.close()
        u.auto_install();install.assert_called_once()
    with patch.object(u,'install') as install, patch('seneca_desktop.updater.idle_seconds',return_value=1):
        u.auto_install();install.assert_not_called()
    owner.study=None;u.enabled=False
    owner.saved=True
    with patch.object(u,'install_directory',return_value=Path('/fixture/install')), patch('ctypes.windll',create=True), patch('seneca_desktop.updater.QProcess.startDetached',return_value=(True,42)) as launch:
        u.install();assert owner.quits==1 and u.phase=='installing'
        program,args=launch.call_args.args
        assert program.endswith('.exe') and '/SENECAUPDATE=1' in args
    u.cleanup()
print('Native updater verified redirects, hashes, bounds, cancellation and save-before-install. No installer executed.')
'''
        r=subprocess.run([sys.executable,'-c',textwrap.dedent(code)],env={**os.environ,'QT_QPA_PLATFORM':'offscreen'},capture_output=True,text=True,timeout=25)
        self.assertEqual(r.returncode,0,r.stdout+r.stderr)

    def test_migration_and_install_checkpoint_show_saved_success_without_network(self):
        code=r'''
from types import SimpleNamespace
from unittest.mock import patch
from PySide6.QtWidgets import QApplication,QWidget
from seneca_desktop.updater import Updater
from seneca_desktop.update_window import UpdateWindow
from seneca_desktop import __version__
app=QApplication([])
class Profile:
    def __init__(self,data,schema=2):self.data=data;self.file=SimpleNamespace(loaded_schema=schema)
    def put(self,key,value):self.data[key]=value
    def flush(self):return True
for data,schema in [({},1),({'app_version':'0.7.2'},2),({'updates':{'last_checked':'2026-11-16T12:00:00+00:00','pending_install':{'version':__version__,'from_version':'0.7.2'}}},2)]:
    owner=QWidget();owner.profile=Profile(data,schema)
    with patch('seneca_desktop.updater.QNetworkAccessManager.get',side_effect=AssertionError('Unexpected network')):
        owner.updater=Updater(owner)
        assert owner.updater.just_updated and owner.updater.last_installed==__version__
        assert owner.profile.data['updates']['pending_install'] is None
        panel=UpdateWindow(owner)
        assert __version__ in panel.install_time.text() and 'saved data' in panel.status.text()
        if 'last_checked' in data['updates']:assert 'Never' not in panel.check_time.text()
        owner.updater.shutdown();panel.close()
'''
        r=subprocess.run([sys.executable,'-c',textwrap.dedent(code)],env={**os.environ,'QT_QPA_PLATFORM':'offscreen'},capture_output=True,text=True,timeout=15)
        self.assertEqual(r.returncode,0,r.stdout+r.stderr)
