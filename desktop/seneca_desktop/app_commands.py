"""Literal, reviewed commands for a small set of known desktop apps."""
from dataclasses import dataclass
from pathlib import Path
import os
import re
import sys


@dataclass(frozen=True)
class DesktopCommand:
    verb: str
    label: str
    target: str
    kind: str


def parse_command(transcript, platform=None):
    platform = platform or sys.platform
    match = re.fullmatch(r'(open|close|quit) (calculator|notepad|textedit|text edit)[.!]?',
                         ' '.join(transcript.casefold().split()))
    if not match:
        return None
    verb, name = match.groups()
    apps = {'win32':{'calculator':('Calculator','calc.exe'),'notepad':('Notepad','notepad.exe')},
            'darwin':{'calculator':('Calculator','com.apple.calculator'),
                      'textedit':('TextEdit','com.apple.TextEdit'),'text edit':('TextEdit','com.apple.TextEdit')}}
    app = apps.get(platform,{}).get(name)
    if not app:
        return None
    return DesktopCommand('Open' if verb=='open' else 'Close',*app,platform)


def execute(command):
    if type(command) is not DesktopCommand or parse_command(command.verb+' '+command.label)!=command:
        raise ValueError('Choose an available app command.')
    from PySide6.QtCore import QProcess
    if command.kind=='darwin':
        if command.verb=='Open':
            ok,_ = QProcess.startDetached('/usr/bin/open',['-b',command.target])
        else:
            # Constant app IDs only. Checking running prevents Quit from opening a closed app.
            script = 'if application id "'+command.target+'" is running then tell application id "'+command.target+'" to quit'
            ok,_ = QProcess.startDetached('/usr/bin/osascript',['-e',script])
        if not ok:
            raise OSError('macOS did not accept the app request.')
    elif command.verb=='Open':
        root = Path(os.environ.get('SystemRoot',r'C:\Windows'))
        ok,_ = QProcess.startDetached(str(root/'System32'/command.target),[])
        if not ok:
            raise OSError('Windows did not accept the app request.')
    else:
        if not close_windows(command.target):
            raise ValueError('No matching app window was found.')
    return f'{command.verb} requested for {command.label}. The app may ask about unsaved changes.'


def close_windows(target):
    import ctypes as c
    from ctypes import wintypes as w
    user, kernel = c.WinDLL('user32',use_last_error=True), c.WinDLL('kernel32',use_last_error=True)
    callback_type = c.WINFUNCTYPE(w.BOOL,w.HWND,w.LPARAM)
    for fn,types,restype in [
        (user.EnumWindows,(callback_type,w.LPARAM),w.BOOL),
        (user.IsWindowVisible,(w.HWND,),w.BOOL),
        (user.GetWindowThreadProcessId,(w.HWND,c.POINTER(w.DWORD)),w.DWORD),
        (user.GetClassNameW,(w.HWND,w.LPWSTR,c.c_int),c.c_int),
        (user.PostMessageW,(w.HWND,w.UINT,w.WPARAM,w.LPARAM),w.BOOL),
        (kernel.OpenProcess,(w.DWORD,w.BOOL,w.DWORD),w.HANDLE),
        (kernel.QueryFullProcessImageNameW,(w.HANDLE,w.DWORD,w.LPWSTR,c.POINTER(w.DWORD)),w.BOOL),
        (kernel.CloseHandle,(w.HANDLE,),w.BOOL),
    ]:
        fn.argtypes,fn.restype = types,restype
    targets = {
        'calc.exe':('calc.exe','calculatorapp.exe','calculator.exe'),
        'notepad.exe':('notepad.exe',),
    }
    if target not in targets:
        return 0
    system = Path(os.environ.get('SystemRoot',r'C:\Windows')).resolve()
    store = Path(os.environ.get('ProgramFiles',r'C:\Program Files')).resolve()/'WindowsApps'
    matched = []

    def is_app(hwnd):
        pid = w.DWORD()
        user.GetWindowThreadProcessId(hwnd,c.byref(pid))
        process = kernel.OpenProcess(0x1000,False,pid)
        if not process:
            return False
        try:
            dest = c.create_unicode_buffer(32768)
            size = w.DWORD(len(dest))
            if not kernel.QueryFullProcessImageNameW(process,0,dest,c.byref(size)):
                return False
            path = Path(dest.value)
            family = 'microsoft.windowscalculator_' if target=='calc.exe' else 'microsoft.windowsnotepad_'
            packaged = path.is_relative_to(store) and path.relative_to(store).parts[0].casefold().startswith(family)
            return path.name.casefold() in targets[target] and (path.is_relative_to(system) or packaged)
        finally:
            kernel.CloseHandle(process)

    user.EnumChildWindows.argtypes,user.EnumChildWindows.restype = (w.HWND,callback_type,w.LPARAM),w.BOOL
    # EnumChildWindows returns an unspecified value. Track child matches independently.
    @callback_type
    def visit_checked(hwnd,_):
        if not user.IsWindowVisible(hwnd):
            return True
        app = is_app(hwnd)
        window_class = c.create_unicode_buffer(128)
        user.GetClassNameW(hwnd,window_class,len(window_class))
        if not app and window_class.value=='ApplicationFrameWindow':
            found = []
            @callback_type
            def verify_child(child_hwnd,_):
                if is_app(child_hwnd):
                    found.append(child_hwnd)
                    return False
                return True
            user.EnumChildWindows(hwnd,verify_child,0)
            app = bool(found)
        if app and user.PostMessageW(hwnd,0x0010,0,0):
            matched.append(hwnd)
        return True

    user.EnumWindows(visit_checked,0)
    return len(matched)
