"""Fixed Windows runtime paths; callers never provide executable or script text."""
import sys
from pathlib import Path


def powershell():
    if sys.platform!='win32':raise OSError('This feature requires Windows.')
    import ctypes
    buffer=ctypes.create_unicode_buffer(32768)
    if not ctypes.windll.kernel32.GetSystemDirectoryW(buffer,len(buffer)):raise OSError('Windows system directory is unavailable.')
    result=Path(buffer.value)/'WindowsPowerShell/v1.0/powershell.exe'
    if not result.is_file():raise OSError('Windows PowerShell is unavailable.')
    return str(result)
