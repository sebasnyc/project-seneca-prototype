"""Allowlisted, local-only diagnostics. No prompts, keys, paths, device IDs or raw errors."""
import importlib.metadata,json,math,os,platform,sys,time
from pathlib import Path
from . import __version__

ROOT=Path(__file__).resolve().parents[1]

def finite(value,maximum=1e12):return round(value,3) if type(value) in (int,float) and math.isfinite(value) and 0<=value<=maximum else None

def rss_bytes():
    try:
        if sys.platform=='win32':
            import ctypes as c
            from ctypes import wintypes as w
            class Memory(c.Structure):
                _fields_=[('cb',w.DWORD),('faults',w.DWORD)]+[(n,c.c_size_t) for n in ['peak_working','working','peak_pool','pool','peak_nonpaged','nonpaged','pagefile','peak_pagefile','private']]
            k=c.WinDLL('kernel32');k.GetCurrentProcess.restype=w.HANDLE
            api=c.WinDLL('psapi');api.GetProcessMemoryInfo.argtypes=[w.HANDLE,c.c_void_p,w.DWORD];api.GetProcessMemoryInfo.restype=w.BOOL
            data=Memory();data.cb=c.sizeof(data)
            return int(data.working) if api.GetProcessMemoryInfo(k.GetCurrentProcess(),c.byref(data),data.cb) else None
        if sys.platform.startswith('linux'):
            # Only the current process's own memory counter, never other processes.
            pages=int(Path('/proc/self/statm').read_text().split()[1]);return pages*os.sysconf('SC_PAGE_SIZE')
    except (OSError,ValueError,IndexError,AttributeError,TypeError):pass
    return None

class ProcessSample:
    def __init__(self):self.wall=time.monotonic();self.cpu=time.process_time();self.frames=None
    def read(self,frames=None):
        wall,cpu=time.monotonic(),time.process_time();elapsed=wall-self.wall
        result=finite((cpu-self.cpu)/elapsed*100) if elapsed>0 else None
        fps=finite((frames-self.frames)/elapsed) if type(frames) in (int,float) and type(self.frames) in (int,float) and elapsed>0 and frames>=self.frames else None
        self.wall,self.cpu,self.frames=wall,cpu,frames
        return {'renderer_fps':fps,'python_process_cpu_percent':result,'python_process_rss_bytes':rss_bytes(),'scope':'Current Python process only; excludes WebEngine children and GPU memory.'}

def runtime_report():
    try:qt=importlib.metadata.version('PySide6')
    except importlib.metadata.PackageNotFoundError:qt=None
    assets=Path(__file__).resolve().parent
    return {'schema':1,'seneca':__version__,'system':platform.system(),'python':platform.python_version(),'pyside':qt,
            'packaged_icon_present':all((assets/p).is_file() for p in ['assets/seneca.png','assets/seneca.ico']),
            'packaged_avatar_present':all((assets/p).is_file() for p in ['web/index.html','web/desktop.bundle.js','web/models/seneca.glb','assets/seneca.svg']),
            'privacy':'Local report only. No chats, transcripts, file paths, endpoints, model IDs, API keys, audio or raw error messages.'}

def health_report(owner,process=None):
    from PySide6.QtCore import qVersion
    from PySide6.QtGui import QGuiApplication
    d=runtime_report();d['qt']=qVersion();d['graphics_mode']='software' if owner.software_rendering else 'automatic'
    d['safe_mode']=bool(owner.safe_mode);d['battery_saver']=bool(owner.battery_saver)
    runtime=owner.snapshot.get('runtime',{});runtime=runtime if isinstance(runtime,dict) else {}
    d['renderer']={'ready':bool(owner.ready),'failure_code':owner.failure_code,'startup_seconds':finite(owner.startup_seconds),'failures':owner.failure_count,'last_failure_code':owner.last_failure_code,
                   'frames':finite(runtime.get('frames')),'reported_target_fps':30 if owner.battery_saver else 60}
    d['companion']={'paused':bool(owner.user_paused),'visible':bool(owner.isVisible()),'perched':owner.perch is not None,'tray_available':bool(owner.tray.isVisible())}
    d['displays']={'count':len(QGuiApplication.screens()),'scale_factors':[finite(s.devicePixelRatio(),8) for s in QGuiApplication.screens()]}
    study=owner.study;voice=study.voice if study else None;tools=study.tools if study else None
    d['services']={'chat_configured':bool(study and study.config),'chat_pending':bool(study and study.conversation.pending),
                   'voice_configured':bool(voice and voice.config),'microphone_recording':bool(voice and voice.capture.recording),
                   'speech_active':bool(voice and voice.speech.reading),'transcription_pending':bool(voice and voice.pending),'tool_pending':bool(tools and tools.runner.busy)}
    if process:
        sample=process.read(finite(runtime.get('frames')));d['renderer']['observed_fps']=sample.pop('renderer_fps');d['process']=sample
    return d

def report_text(data):return json.dumps(data,indent=2,ensure_ascii=False)
