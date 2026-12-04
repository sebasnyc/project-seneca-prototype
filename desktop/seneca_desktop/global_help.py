"""The explicit capture shortcut uses platform registration rather than a global key hook."""
import sys,ctypes
from PySide6.QtCore import QObject,QAbstractNativeEventFilter,Signal,Qt

HOTKEY_ID=0x5343
MODIFIERS=0x4003  # Ctrl + Alt + NOREPEAT
VIRTUAL_KEY=0x53  # S
KEYS = ('S', 'K')
MAC_KEYS = {'S': 1, 'K': 40}


def label(key='S'):
    return ('Cmd+Shift+' if sys.platform=='darwin' else 'Ctrl+Alt+')+key


class Filter(QAbstractNativeEventFilter):
    def __init__(self,owner):super().__init__();self.owner=owner
    def nativeEventFilter(self,event_type,message):
        if bytes(event_type) not in (b'windows_generic_MSG',b'windows_dispatcher_MSG'):return False,0
        from ctypes import wintypes
        msg=ctypes.cast(int(message),ctypes.POINTER(wintypes.MSG)).contents
        if msg.message==0x0312 and msg.wParam==HOTKEY_ID and self.owner.registered:
            self.owner.activated.emit();return True,0
        return False,0


class GlobalHelp(QObject):
    activated=Signal()
    def __init__(self,app,callback,api=None,key='S'):
        super().__init__(app);self.app=app;self.registered=False;self.api=api;self.filter=Filter(self)
        self.key = key if key in KEYS else 'S'
        self.mac = None
        self.activated.connect(callback)
        self.status='Global capture is available on Windows and macOS.'
    def set_enabled(self,enabled):
        if not enabled:self.close();self.status='Global shortcut off.';return True
        if self.registered:return True
        if self.api is None and sys.platform=='darwin':
            try:
                from .mac_hotkey import MacHotKey
                # Deliver only after returning from the Carbon event handler.
                self.mac = MacHotKey(lambda: self.invoke_queued())
                self.registered = self.mac.open(MAC_KEYS[self.key])
            except (OSError, AttributeError):
                self.registered = False
            self.status = label(self.key)+' opens Capture.' if self.registered else label(self.key)+' is unavailable.'
            return self.registered
        if self.api is None:
            if sys.platform!='win32':return False
            from ctypes import wintypes
            self.api=ctypes.WinDLL('user32',use_last_error=True)
            self.api.RegisterHotKey.argtypes=[wintypes.HWND,ctypes.c_int,wintypes.UINT,wintypes.UINT];self.api.RegisterHotKey.restype=wintypes.BOOL
            self.api.UnregisterHotKey.argtypes=[wintypes.HWND,ctypes.c_int];self.api.UnregisterHotKey.restype=wintypes.BOOL
        if not self.api.RegisterHotKey(None,HOTKEY_ID,MODIFIERS,ord(self.key)):
            self.status=label(self.key)+' is unavailable or used by another app.';return False
        self.registered=True;self.app.installNativeEventFilter(self.filter);self.status=label(self.key)+' opens Capture.';return True
    def invoke_queued(self):
        from PySide6.QtCore import QMetaObject
        QMetaObject.invokeMethod(self, 'activated', Qt.ConnectionType.QueuedConnection)

    def set_key(self, key):
        if key not in KEYS or key == self.key:
            return True
        previous = self.key
        active = self.registered
        if active:
            self.close()
        self.key = key
        if not active or self.set_enabled(True):
            return True
        error = self.status
        self.key = previous
        self.set_enabled(True)
        self.status = error
        return False

    def close(self):
        if self.mac is not None:
            self.mac.close()
            self.mac = None
            self.registered = False
        if self.registered:
            self.app.removeNativeEventFilter(self.filter);self.api.UnregisterHotKey(None,HOTKEY_ID);self.registered=False
