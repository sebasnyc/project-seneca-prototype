"""Private local asset origin and a narrow avatar-only Qt WebChannel bridge."""
import json
import math
from pathlib import Path, PurePosixPath
from PySide6.QtCore import QCoreApplication, QBuffer, QByteArray, QIODevice, QObject, QUrl, Signal, Slot
from PySide6.QtGui import QColor
from PySide6.QtWebEngineCore import (
    QWebEnginePage, QWebEngineProfile, QWebEngineSettings,
    QWebEngineUrlRequestInterceptor, QWebEngineUrlRequestJob,
    QWebEngineUrlScheme, QWebEngineUrlSchemeHandler,
)
from PySide6.QtWebChannel import QWebChannel

WEB_ROOT = Path(__file__).resolve().parent / 'web'
ORIGIN = QUrl('seneca://avatar/index.html')
ASSETS = {
    '/index.html': 'text/html',
    '/desktop.css': 'text/css',
    '/desktop.bundle.js': 'application/javascript',
    '/models/seneca.glb': 'model/gltf-binary',
}


def register_scheme():
    scheme = QWebEngineUrlScheme(b'seneca')
    scheme.setSyntax(QWebEngineUrlScheme.Syntax.Host)
    scheme.setFlags(QWebEngineUrlScheme.Flag.SecureScheme
                    | QWebEngineUrlScheme.Flag.LocalScheme
                    | QWebEngineUrlScheme.Flag.LocalAccessAllowed
                    | QWebEngineUrlScheme.Flag.CorsEnabled
                    | QWebEngineUrlScheme.Flag.FetchApiAllowed)
    QWebEngineUrlScheme.registerScheme(scheme)


def asset_path(url: QUrl, root: Path = WEB_ROOT, *, host='avatar', assets=ASSETS) -> Path | None:
    if (url.scheme() != 'seneca' or url.host() != host or url.path() not in assets
            or url.userInfo() or url.port() != -1 or url.hasQuery() or url.hasFragment()):
        return None
    # Exact allowlist plus a resolved root check; never serve arbitrary local files.
    path = (root / str(PurePosixPath(url.path()).relative_to('/'))).resolve()
    return path if path.is_relative_to(root.resolve()) and path.is_file() else None


class LocalAssets(QWebEngineUrlSchemeHandler):
    def __init__(self, parent=None, *, host='avatar', root=WEB_ROOT, assets=ASSETS):
        super().__init__(parent)
        self.host, self.root, self.assets = host, root, assets

    def requestStarted(self, job):
        path = asset_path(job.requestUrl(), self.root, host=self.host, assets=self.assets)
        if path is None or job.requestMethod() not in [b'GET', b'HEAD']:
            job.fail(QWebEngineUrlRequestJob.Error.UrlNotFound)
            return
        try:
            buffer = QBuffer(job)
            buffer.setData(QByteArray(path.read_bytes()))
            buffer.open(QIODevice.OpenModeFlag.ReadOnly)
            job.reply(self.assets[job.requestUrl().path()].encode(), buffer)
        except OSError:
            job.fail(QWebEngineUrlRequestJob.Error.RequestFailed)


class LocalOnly(QWebEngineUrlRequestInterceptor):
    def __init__(self, parent=None, *, host='avatar', assets=ASSETS, embedded_data=False):
        super().__init__(parent)
        self.host, self.assets, self.embedded_data = host, assets, embedded_data

    def interceptRequest(self, info):
        url = info.requestUrl()
        allowed = (url.scheme() == 'seneca' and url.host() == self.host and url.path() in self.assets)
        allowed |= url.scheme() == 'qrc' and url.path() == '/qtwebchannel/qwebchannel.js'
        if self.embedded_data and url.scheme() == 'data':
            allowed = info.resourceType() in (info.ResourceType.ResourceTypeImage, info.ResourceType.ResourceTypeFont)
        # No remote URLs, file URLs, WebSockets or externally supplied documents.
        if not allowed:
            info.block(True)


class AvatarPage(QWebEnginePage):
    error = Signal(str)

    origin = ORIGIN

    def acceptNavigationRequest(self, url, kind, main_frame):
        return url == self.origin

    def createWindow(self, kind):
        return None

    def chooseFiles(self, mode, old_files, accepted_mime_types):
        return []

    def javaScriptConsoleMessage(self, level, message, line_number, source_id):
        if level == QWebEnginePage.JavaScriptConsoleMessageLevel.ErrorMessageLevel:
            self.error.emit(message[:200])


class AvatarBridge(QObject):
    command = Signal(str)
    loaded = Signal(dict)
    updated = Signal(dict)
    failure = Signal(str)
    drag = Signal()
    settings = Signal()
    avatar_clicked = Signal()

    @Slot(str)
    def ready(self, payload):
        data = self._parse(payload)
        if data is not None:
            self.loaded.emit(data)

    @Slot(str)
    def status(self, payload):
        data = self._parse(payload)
        if data is not None:
            self.updated.emit(data)

    @Slot(str)
    def failed(self, message):
        self.failure.emit(message[:200])

    @Slot()
    def startDrag(self):
        self.drag.emit()

    @Slot()
    def openSettings(self):
        self.settings.emit()

    @Slot()
    def avatarClicked(self):
        self.avatar_clicked.emit()

    @staticmethod
    def _parse(payload):
        if len(payload) > 16_384:
            return None
        try:
            data = json.loads(payload)
        except (ValueError, TypeError):
            return None
        if (not isinstance(data, dict) or data.get('action') not in {
                'idle', 'left', 'right', 'sit', 'hop', 'dance', 'glow'}
                or type(data.get('paused')) is not bool or type(data.get('sound')) is not bool
                or not isinstance(data.get('pose'), dict)):
            return None
        if any(type(value) not in (int, float) or not math.isfinite(value)
               for value in data['pose'].values()):
            return None
        return data

    def send(self, kind, **values):
        self.command.emit(json.dumps({'type': kind, **values}, separators=(',', ':')))


def configure_web(view, bridge, *, page_class=AvatarPage, bridge_name='nativeHost',
                  host='avatar', root=WEB_ROOT, assets=ASSETS, embedded_data=False):
    # An unnamed profile is off-the-record; no saved history, cookies or cache files.
    profile = QWebEngineProfile(QCoreApplication.instance())
    profile.setHttpCacheType(QWebEngineProfile.HttpCacheType.MemoryHttpCache)
    profile.setPersistentCookiesPolicy(QWebEngineProfile.PersistentCookiesPolicy.NoPersistentCookies)
    handler = LocalAssets(profile, host=host, root=root, assets=assets)
    interceptor = LocalOnly(profile, host=host, assets=assets, embedded_data=embedded_data)
    profile.installUrlSchemeHandler(b'seneca', handler)
    profile.setUrlRequestInterceptor(interceptor)
    profile.downloadRequested.connect(lambda download: download.cancel())
    page = page_class(profile, view)
    page.setBackgroundColor(QColor(0, 0, 0, 0))
    settings = page.settings()
    settings.setAttribute(QWebEngineSettings.WebAttribute.LocalStorageEnabled, False)
    settings.setAttribute(QWebEngineSettings.WebAttribute.JavascriptCanAccessClipboard, False)
    settings.setAttribute(QWebEngineSettings.WebAttribute.JavascriptCanOpenWindows, False)
    settings.setAttribute(QWebEngineSettings.WebAttribute.LocalContentCanAccessRemoteUrls, False)
    settings.setAttribute(QWebEngineSettings.WebAttribute.LocalContentCanAccessFileUrls, False)
    settings.setAttribute(QWebEngineSettings.WebAttribute.PluginsEnabled, False)
    settings.setAttribute(QWebEngineSettings.WebAttribute.ScreenCaptureEnabled, False)
    # Native Sound action is the explicit opt-in; the runtime starts muted.
    settings.setAttribute(QWebEngineSettings.WebAttribute.PlaybackRequiresUserGesture, False)
    page.featurePermissionRequested.connect(
        lambda origin, feature: page.setFeaturePermission(
            origin, feature, QWebEnginePage.PermissionPolicy.PermissionDeniedByUser))
    channel = QWebChannel(page)
    channel.registerObject(bridge_name, bridge)
    page.setWebChannel(channel)
    view.setPage(page)
    # Keep wrappers alive for the complete page/profile lifetime.
    view.runtime_objects = (profile, handler, interceptor, channel, page)
    return page
