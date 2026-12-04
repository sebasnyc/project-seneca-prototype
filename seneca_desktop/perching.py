"""Original, read-only Windows attachment adapter and testable placement policy.

No enumeration, titles, hooks, screenshots or writes to another application's window.
Only the explicitly selected foreground handle is subsequently queried.
"""
from dataclasses import dataclass
import math
import os
import sys
from .geometry import Rect

@dataclass(frozen=True)
class WindowSurface:
    handle: int
    process: int
    bounds: Rect
    monitor: Rect
    device: str


def logical_bounds(surface, screen):
    """Physical Win32 coordinates -> Qt logical coordinates on the same monitor."""
    p, q = surface.monitor, screen
    if min(p.width, p.height, q.width, q.height) <= 0:
        raise ValueError('Invalid monitor geometry')
    b = surface.bounds
    sx, sy = q.width/p.width, q.height/p.height
    return Rect(q.x+(b.x-p.x)*sx, q.y+(b.y-p.y)*sy, b.width*sx, b.height*sy)


def screen_index(device,screens,monitor):
    """Match Qt/Win32 display aliases; fallback only when the display is unambiguous."""
    import re
    def key(value):return re.sub(r'[^A-Z0-9]','',value.upper()).removeprefix('MONITOR')
    matches=[i for i,screen in enumerate(screens) if key(screen[0])==key(device)]
    if len(matches)==1:return matches[0]
    if len(screens)==1:return 0
    # Some Qt drivers omit DISPLAY in the name. Do not guess across duplicate IDs.
    def number(value):
        m=re.search(r'(?:DISPLAY)?(\d+)$',key(value));return m.group(1) if m else None
    n=number(device)
    matches=[i for i,screen in enumerate(screens) if n is not None and number(screen[0])==n]
    return matches[0] if len(matches)==1 else None


def perch_position(bounds, work, size, support):
    """Seat at the top edge, staying fully recoverable within the work area.

    None means there is insufficient space. Never silently clamp the seat off its edge.
    """
    w, h = size
    x, y = support
    values = (bounds.x,bounds.y,bounds.width,bounds.height,work.x,work.y,work.width,work.height,w,h,x,y)
    if not all(type(v) in (int,float) and math.isfinite(v) for v in values):
        return None
    if min(w,h,bounds.width,bounds.height)<=0 or not (0<=x<=w and 0<=y<=h):
        return None
    left = max(work.x, bounds.x+20-x)
    right = min(work.x+work.width-w, bounds.x+bounds.width-20-x)
    top = bounds.y-y
    if left>right or top<work.y or top+h>work.y+work.height:
        return None
    return round(min(right,max(left,bounds.x+bounds.width*.72-x))), round(top)


class WindowsSurfaceReader:
    supported = sys.platform == 'win32'

    def __init__(self):
        self.last_error="Click an ordinary application window to select its top edge."
        if not self.supported:
            return
        import ctypes as c
        from ctypes import wintypes as w
        self.c, self.w = c, w
        self.user = c.WinDLL('user32', use_last_error=True)
        self.dwm = c.WinDLL('dwmapi')
        class MONITORINFOEX(c.Structure):
            _fields_=[('cbSize',w.DWORD),('rcMonitor',w.RECT),('rcWork',w.RECT),('dwFlags',w.DWORD),('szDevice',w.WCHAR*32)]
        self.monitor_type=MONITORINFOEX
        for name,args,result in [
            ('GetForegroundWindow',[],w.HWND),('IsWindow',[w.HWND],w.BOOL),
            ('IsWindowVisible',[w.HWND],w.BOOL),('IsIconic',[w.HWND],w.BOOL),
            ('GetWindowRect',[w.HWND,c.POINTER(w.RECT)],w.BOOL),
            ('GetWindowThreadProcessId',[w.HWND,c.POINTER(w.DWORD)],w.DWORD),
            ('MonitorFromWindow',[w.HWND,w.DWORD],w.HANDLE),
            ('GetMonitorInfoW',[w.HANDLE,c.POINTER(MONITORINFOEX)],w.BOOL),
            ('GetClassNameW',[w.HWND,w.LPWSTR,c.c_int],c.c_int)]:
            fn=getattr(self.user,name);fn.argtypes=args;fn.restype=result
        self.dwm.DwmGetWindowAttribute.argtypes=[w.HWND,w.DWORD,c.c_void_p,w.DWORD]
        self.dwm.DwmGetWindowAttribute.restype=c.c_long

    def foreground(self):
        return self.read(self.user.GetForegroundWindow()) if self.supported else None

    def read(self, handle, process=None):
        if not self.supported or not handle:
            return None
        c,w,u=self.c,self.w,self.user
        if not u.IsWindow(handle):
            self.last_error='The selected window closed.';return None
        if not u.IsWindowVisible(handle) or u.IsIconic(handle):
            self.last_error='The selected window is hidden or minimized.';return None
        pid=w.DWORD();u.GetWindowThreadProcessId(handle,c.byref(pid))
        if not pid.value or pid.value==os.getpid() or (process is not None and process!=pid.value):
            self.last_error='Click a window belonging to another application.';return None
        kind=c.create_unicode_buffer(256);u.GetClassNameW(handle,kind,256)
        if kind.value in {'Progman','WorkerW','Shell_TrayWnd','Shell_SecondaryTrayWnd'}:
            self.last_error='Choose an application window, rather than the desktop or taskbar.';return None
        cloaked=w.DWORD()
        if self.dwm.DwmGetWindowAttribute(handle,14,c.byref(cloaked),c.sizeof(cloaked))==0 and cloaked.value:
            self.last_error='That window is on a hidden desktop.';return None
        rect=w.RECT()
        if self.dwm.DwmGetWindowAttribute(handle,9,c.byref(rect),c.sizeof(rect))!=0:
            if not u.GetWindowRect(handle,c.byref(rect)):
                self.last_error='Windows could not read that window’s bounds.';return None
        monitor=self.monitor_type();monitor.cbSize=c.sizeof(monitor)
        if not u.GetMonitorInfoW(u.MonitorFromWindow(handle,2),c.byref(monitor)):
            self.last_error='Windows could not read that window’s display.';return None
        def box(r):return Rect(r.left,r.top,r.right-r.left,r.bottom-r.top)
        bounds=box(rect)
        if min(bounds.width,bounds.height)<100:return None
        return WindowSurface(int(handle),pid.value,bounds,box(monitor.rcMonitor),monitor.szDevice)


class TaskbarReader(WindowsSurfaceReader):
    """Read only fixed Windows shell taskbar classes; no hooks or window contents."""
    def __init__(self):
        super().__init__()
        if not self.supported:return
        c,w=self.c,self.w
        self.user.FindWindowW.argtypes=[w.LPCWSTR,w.LPCWSTR];self.user.FindWindowW.restype=w.HWND
        self.user.FindWindowExW.argtypes=[w.HWND,w.HWND,w.LPCWSTR,w.LPCWSTR];self.user.FindWindowExW.restype=w.HWND
    def bars(self):
        if not self.supported:return []
        handles=[];primary=self.user.FindWindowW('Shell_TrayWnd',None)
        if primary:handles.append(primary)
        previous=None
        for _ in range(16):
            handle=self.user.FindWindowExW(None,previous,'Shell_SecondaryTrayWnd',None)
            if not handle:break
            handles.append(handle);previous=handle
        return [surface for h in handles if (surface:=self.read(h)) is not None]
    def read(self,handle,process=None):
        if not self.supported or not handle:return None
        c,w,u=self.c,self.w,self.user
        name=c.create_unicode_buffer(100);u.GetClassNameW(handle,name,100)
        if name.value not in {'Shell_TrayWnd','Shell_SecondaryTrayWnd'}:return None
        pid=w.DWORD();u.GetWindowThreadProcessId(handle,c.byref(pid))
        if process is not None and pid.value!=process:return None
        r=w.RECT();m=self.monitor_type();m.cbSize=c.sizeof(m)
        if not u.IsWindowVisible(handle) or not u.GetWindowRect(handle,c.byref(r)) or not u.GetMonitorInfoW(u.MonitorFromWindow(handle,2),c.byref(m)):
            self.last_error='Windows taskbar geometry is unavailable.';return None
        top=max(r.top,m.rcMonitor.top);bottom=min(r.bottom,m.rcMonitor.bottom)
        if r.right-r.left<=bottom-top or abs(bottom-m.rcMonitor.bottom)>3 or bottom-top<4:
            self.last_error='Use a visible bottom taskbar. Auto-hide and side/top taskbars are not supported for this perch.';return None
        box=lambda q:Rect(q.left,q.top,q.right-q.left,q.bottom-q.top)
        return WindowSurface(int(handle),pid.value,Rect(max(r.left,m.rcMonitor.left),top,min(r.right,m.rcMonitor.right)-max(r.left,m.rcMonitor.left),bottom-top),box(m.rcMonitor),m.szDevice)
