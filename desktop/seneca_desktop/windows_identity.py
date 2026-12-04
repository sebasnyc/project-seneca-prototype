"""Stable taskbar/shortcut identity across versions."""
import sys
APP_ID = 'SebastianCanales.Seneca.Desktop'


def set_app_id():
    if sys.platform == 'win32':
        import ctypes
        from ctypes import wintypes
        call = ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID
        call.argtypes = [wintypes.LPCWSTR]; call.restype = ctypes.c_long
        return call(APP_ID) == 0
    return False


def idle_seconds():
    """Elapsed time only; does not collect keys, text or window titles."""
    if sys.platform != 'win32': return 0.0
    import ctypes
    from ctypes import wintypes
    class LastInput(ctypes.Structure):
        _fields_ = [('size', wintypes.UINT), ('tick', wintypes.DWORD)]
    value = LastInput(); value.size = ctypes.sizeof(value)
    if not ctypes.windll.user32.GetLastInputInfo(ctypes.byref(value)): return 0.0
    ctypes.windll.kernel32.GetTickCount.restype = wintypes.DWORD
    return ((ctypes.windll.kernel32.GetTickCount()-value.tick) & 0xffffffff)/1000
