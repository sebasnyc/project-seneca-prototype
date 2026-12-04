"""Native public-release checks and hash-verified, idle-only installed-app updates."""
from datetime import datetime,timezone
import hashlib
import json
import platform
from pathlib import Path
import shutil
import sys
import tempfile
import time
from PySide6.QtCore import QObject, QTimer, QUrl, Signal, QProcess, Qt
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkRequest, QNetworkReply
from PySide6.QtWidgets import QApplication
from . import __version__
from .windows_identity import idle_seconds
from .update_core import API_URL, latest_update, download_url_allowed, MAX_INSTALLER


class Updater(QObject):
    changed = Signal()

    def __init__(self, owner, automatic=False):
        super().__init__(owner)
        self.owner = owner
        self.manager = QNetworkAccessManager(self)
        self.reply = None; self.update = None; self.phase = 'idle'
        self.status = 'No update check has been made.'
        saved=owner.profile.data.get('updates',{}) if owner.profile else {}
        saved=saved if isinstance(saved,dict) else {}
        self.last_checked=saved.get('last_checked','');self.last_installed=saved.get('last_installed','')
        self.progress=None;self.just_updated=False
        pending=saved.get('pending_install')
        if isinstance(pending,dict):
            from .update_core import version
            try:
                if version(__version__)>=version(pending.get('version')) and pending.get('from_version')!=__version__:
                    self.last_installed=__version__;self.just_updated=True
                    self.status=f'Updated successfully to Seneca {__version__}. Your saved data is ready.'
                    saved.update(last_installed=__version__,pending_install=None,last_result=self.status)
                    owner.profile.put('updates',saved);owner.profile.flush()
                else:self.status='The previous update has not completed. You can check again or use the release downloads.'
            except (ValueError,TypeError):pass
        if owner.profile:
            previous=owner.profile.data.get('app_version')
            from .update_core import version
            try:
                migrated=previous is None and getattr(owner.profile.file,'loaded_schema',None)==1
                advanced=previous is not None and version(__version__)>version(previous)
                if not self.just_updated and (migrated or advanced):
                    self.just_updated=True;self.last_installed=__version__
                    self.status=f'Seneca {__version__} is ready with your existing saved data.'
                    saved.update(last_installed=__version__,last_result=self.status,pending_install=None)
                    owner.profile.put('updates',saved)
            except (ValueError,TypeError):pass
            owner.profile.put('app_version',__version__)
        self.enabled = True
        if owner.profile:
            self.enabled = owner.profile.data.get('automatic_updates', True) is not False
        self.directory = None; self.installer = None; self.stream = None
        self.count = 0; self.digest = None; self.body = bytearray()
        self.timeout = QTimer(self); self.timeout.setSingleShot(True)
        self.timeout.timeout.connect(lambda: self.fail('Update request timed out. Try checking again later.'))
        self.periodic = QTimer(self); self.periodic.setInterval(6*60*60*1000)
        self.periodic.timeout.connect(self.auto_check)
        self.idle_timer = QTimer(self); self.idle_timer.setInterval(10000)
        self.idle_timer.timeout.connect(self.auto_install)
        if automatic:
            self.periodic.start(); self.idle_timer.start()
            QTimer.singleShot(10000, self.auto_check)

    def save_update_state(self,**values):
        if self.owner.profile:
            saved=self.owner.profile.data.get('updates',{})
            saved=dict(saved) if isinstance(saved,dict) else {}
            saved.update(values);self.owner.profile.put('updates',saved)

    def notify(self, status, phase=None):
        self.status = status
        if phase: self.phase = phase
        self.changed.emit()

    def set_enabled(self, value):
        self.enabled = bool(value)
        if self.owner.profile:
            self.owner.profile.put('automatic_updates', self.enabled); self.owner.profile.flush()
        if not self.enabled and self.reply is not None: self.cancel()
        self.changed.emit()
        if self.enabled: self.auto_check()

    def auto_check(self):
        if self.enabled and self.reply is None and self.phase not in {'ready', 'installing'}: self.check()

    def check(self):
        if self.reply is not None or self.phase == 'installing': return
        if self.phase == 'ready': return
        self.update = None;self.progress=None
        self.last_checked=datetime.now(timezone.utc).isoformat()
        self.save_update_state(last_checked=self.last_checked)
        self.notify('Checking the official Seneca downloads…', 'checking')
        self.timeout.start(30000)
        self.request(API_URL, 'metadata')

    def request(self, url, kind, redirects=0):
        request = QNetworkRequest(QUrl(url))
        request.setAttribute(QNetworkRequest.Attribute.RedirectPolicyAttribute, QNetworkRequest.RedirectPolicy.ManualRedirectPolicy)
        request.setTransferTimeout(30000)
        request.setRawHeader(b'User-Agent', b'Seneca-Updater')
        request.setRawHeader(b'Accept', b'application/vnd.github+json' if kind=='metadata' else b'application/octet-stream')
        self.body = bytearray()
        reply = self.manager.get(request); self.reply = reply
        reply.readyRead.connect(lambda: self.read(reply, kind))
        reply.finished.connect(lambda: self.finished(reply, kind, redirects))

    def read(self, reply, kind):
        if reply is not self.reply: return
        data = bytes(reply.readAll())
        if reply.attribute(QNetworkRequest.Attribute.HttpStatusCodeAttribute) != 200: return
        if kind == 'metadata':
            self.body.extend(data)
            if len(self.body) > 1024*1024: self.fail('Update information was too large.')
        elif data:
            try:
                self.count += len(data)
                if self.count > self.update.size or self.count > MAX_INSTALLER:
                    self.fail('Update download exceeded its expected size.'); return
                self.stream.write(data); self.digest.update(data)
                self.progress=self.count*100//self.update.size
                self.notify(f'Downloading Seneca {self.update.version} · {self.count*100//self.update.size}%')
            except OSError: self.fail('Could not save the update download. Your installed app is unchanged.')

    def finished(self, reply, kind, redirects):
        if reply is not self.reply:
            reply.deleteLater(); return
        self.read(reply, kind)
        if reply is not self.reply: return
        redirect = reply.attribute(QNetworkRequest.Attribute.RedirectionTargetAttribute)
        status = reply.attribute(QNetworkRequest.Attribute.HttpStatusCodeAttribute)
        error = reply.error()
        self.reply = None; reply.deleteLater()
        if redirect:
            target = reply.url().resolved(redirect).toString()
            if kind != 'installer' or redirects >= 5 or not download_url_allowed(target):
                self.fail('Update download redirected outside the trusted release hosts.'); return
            self.request(target, kind, redirects+1); return
        if kind == 'metadata' and status == 404:
            self.timeout.stop(); self.notify('No published update is available yet.', 'idle'); return
        if error != QNetworkReply.NetworkError.NoError or status != 200:
            self.fail('Could not reach Seneca updates. Your current app and saved data are unchanged.'); return
        if kind == 'metadata':
            self.timeout.stop()
            try: self.update = latest_update(json.loads(self.body), __version__, sys.platform, platform.machine())
            except (ValueError, TypeError, KeyError):
                self.fail('The release information could not be verified.'); return
            if self.update is None:
                self.notify(f'Seneca {__version__} is up to date.', 'idle'); self.save_update_state(last_result=self.status); return
            self.notify(f'Seneca {self.update.version} is available.', 'available')
            if self.enabled and self.install_directory(): self.download()
        else:
            self.timeout.stop()
            try:self.stream.close()
            except OSError:
                self.fail('Could not finish saving the update download.'); return
            self.stream = None
            if self.count != self.update.size or self.digest.hexdigest() != self.update.sha256:
                self.fail('The update checksum did not match. The download was discarded.'); return
            self.notify(f'Seneca {self.update.version} is verified and ready. '+('Save and open the Mac download to replace the app manually.' if sys.platform=='darwin' else 'Automatic installation waits until you are idle.'), 'ready')
            self.auto_install()

    def install_directory(self):
        if sys.platform != 'win32' or not getattr(sys, 'frozen', False): return None
        directory = Path(sys.executable).resolve().parent
        return directory if (directory/'unins000.exe').is_file() else None

    def download(self):
        if self.update is None or self.reply is not None or self.phase == 'ready': return
        self.cleanup()
        try:
            self.directory = Path(tempfile.mkdtemp(prefix='seneca-update-'))
            self.installer = self.directory/('Seneca-macOS.zip' if sys.platform=='darwin' else 'Seneca-Setup.exe')
            self.stream = self.installer.open('xb')
        except OSError:
            self.fail('Could not create the update download.'); return
        self.count = 0; self.progress=0;self.digest = hashlib.sha256()
        self.notify(f'Downloading Seneca {self.update.version}…', 'downloading')
        self.timeout.start(15*60*1000)
        self.request(self.update.url, 'installer')

    def busy(self):
        today = getattr(self.owner, 'today', None)
        windows = (getattr(self.owner, 'capture_strip', None),
                   getattr(self.owner, 'setup', None), getattr(today, 'night_review', None))
        if any(window is not None and window.isVisible() for window in windows):
            return True
        pilot=getattr(self.owner,'pilot',None)
        if pilot and pilot.exam() and not pilot.exam()['finished']:return True
        group=getattr(self.owner,'group',None)
        if group and (group.room or group.remote or group.pending):return True
        for panel in (getattr(self.owner,'workspace_view',None),getattr(self.owner,'syllabus',None),
                      getattr(self.owner,'teach',None),getattr(self.owner,'course_view',None)):
            request=getattr(panel,'request',None)
            if request and request.transport.reply is not None:return True
        course=getattr(self.owner,'course_view',None)
        lookup=getattr(course,'lookup',None) if course else None
        if lookup and lookup.reply is not None:return True
        security=getattr(self.owner,'security',None)
        if security and security.busy:return True
        study = self.owner.study
        manager=getattr(study,'connection_manager',None) if study else None
        if manager and manager.transport.reply is not None:return True
        return bool(study and (study.conversation.pending or study.focus.clock.started is not None
                    or (study.voice and (study.voice.busy or study.voice.speech.reading))
                    or (study.tools and study.tools.runner.busy)))

    def auto_install(self):
        if (self.enabled and self.phase == 'ready' and not self.busy()
                and QApplication.activeModalWidget() is None
                and QApplication.mouseButtons() == Qt.MouseButton.NoButton
                and idle_seconds() >= 120 and time.monotonic()-self.owner.last_interaction >= 120):
            self.install()

    def install(self):
        directory = self.install_directory()
        if self.phase != 'ready' or directory is None: return
        if self.busy() or QApplication.activeModalWidget() is not None:
            self.notify('Finish your tutoring, focus, voice or file operation before installing.'); return
        if not self.owner.save_all():
            self.notify('Update paused because your latest data could not be saved.'); return
        self.save_update_state(pending_install={'version':self.update.version,'from_version':__version__,'started':datetime.now(timezone.utc).isoformat()})
        if self.owner.profile and not self.owner.profile.flush():
            self.notify('Update paused because the restart checkpoint could not be saved.');return
        # Recheck the exact downloaded bytes immediately before launching them.
        try:
            with self.installer.open('rb') as source: actual = hashlib.file_digest(source, 'sha256').hexdigest()
            if actual != self.update.sha256: raise ValueError()
            import ctypes
            ctypes.windll.kernel32.SetDllDirectoryW(None)
            try:
                started, _ = QProcess.startDetached(str(self.installer), ['/VERYSILENT','/SUPPRESSMSGBOXES','/NORESTART','/SP-',f'/DIR={directory}','/SENECAUPDATE=1'])
            finally:
                ctypes.windll.kernel32.SetDllDirectoryW(getattr(sys, '_MEIPASS', None))
            if not started: raise OSError()
        except (OSError, ValueError):
            self.fail('Windows could not launch the verified installer. Your current app is unchanged.'); return
        self.notify('Installing the update. Seneca will restart with your saved data.', 'installing')
        self.owner.request_quit()

    def cancel(self):
        self.timeout.stop()
        reply = self.reply; self.reply = None
        if reply is not None: reply.abort(); reply.deleteLater()
        self.cleanup()
        self.notify('Update cancelled. Your installed app is unchanged.', 'idle')

    def fail(self, message):
        self.cancel(); self.notify(message, 'error');self.save_update_state(last_result=message)

    def cleanup(self):
        if self.stream:
            try:self.stream.close()
            except OSError:pass
            self.stream = None
        if self.directory:
            shutil.rmtree(self.directory, ignore_errors=True)
        self.directory = None; self.installer = None

    def shutdown(self):
        self.periodic.stop(); self.idle_timer.stop(); self.timeout.stop()
        if self.phase != 'installing': self.cancel()
