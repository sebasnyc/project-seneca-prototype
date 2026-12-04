"""Register one named macOS event using Carbon. No keyboard monitoring."""
import ctypes as c


class EventType(c.Structure):
    _fields_ = [('event_class', c.c_uint32), ('kind', c.c_uint32)]


class HotKeyID(c.Structure):
    _fields_ = [('signature', c.c_uint32), ('number', c.c_uint32)]


def fourcc(value):
    return int.from_bytes(value, 'big')


CALLBACK = c.CFUNCTYPE(c.c_int32, c.c_void_p, c.c_void_p, c.c_void_p)


class MacHotKey:
    def __init__(self, emit):
        self.api = c.CDLL('/System/Library/Frameworks/Carbon.framework/Carbon')
        self.hotkey = c.c_void_p()
        self.handler = c.c_void_p()
        self.callback = CALLBACK(self.receive)
        self.emit = emit
        self.id = HotKeyID(fourcc(b'Snca'), 1)
        p, u, s = c.c_void_p, c.c_uint32, c.c_int32
        signatures = [
            ('GetApplicationEventTarget', [], p),
            ('InstallEventHandler', [p, CALLBACK, u, c.POINTER(EventType), p, c.POINTER(p)], s),
            ('RegisterEventHotKey', [u, u, HotKeyID, p, u, c.POINTER(p)], s),
            ('GetEventParameter', [p, u, u, c.POINTER(u), u, c.POINTER(u), p], s),
            ('RemoveEventHandler', [p], s),
            ('UnregisterEventHotKey', [p], s),
        ]
        for name, args, result in signatures:
            method = getattr(self.api, name)
            method.argtypes = args
            method.restype = result

    def open(self, key):
        target = self.api.GetApplicationEventTarget()
        event = EventType(fourcc(b'keyb'), 6)
        if self.api.InstallEventHandler(target, self.callback, 1, c.byref(event), None, c.byref(self.handler)):
            return False
        if self.api.RegisterEventHotKey(key, (1 << 8) | (1 << 9), self.id, target, 0, c.byref(self.hotkey)):
            self.close()
            return False
        return True

    def receive(self, _, event, __):
        key = HotKeyID()
        status = self.api.GetEventParameter(event, fourcc(b'----'), fourcc(b'hkid'), None,
                                            c.sizeof(key), None, c.byref(key))
        if status or (key.signature, key.number) != (self.id.signature, self.id.number):
            return -9874
        self.emit()
        return 0

    def close(self):
        if self.hotkey:
            self.api.UnregisterEventHotKey(self.hotkey)
            self.hotkey = c.c_void_p()
        if self.handler:
            self.api.RemoveEventHandler(self.handler)
            self.handler = c.c_void_p()
