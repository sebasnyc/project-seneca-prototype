"""Bounded, allowlisted local error reports. Never saves raw exceptions or locals."""
import hashlib,json,os,platform,re,sys,tempfile,threading,uuid
from datetime import datetime,timezone
from pathlib import Path
from urllib.parse import urlencode
from . import __version__

ISSUES='https://github.com/sebasnyc/project-seneca-prototype/issues/new'
MAX_REPORTS=6
MODULES=set('audio_output backup_core backup_window chat_history connection_window controls conversation_view crash_core crash_window daily_core diagnostics document_core document_window engineering_core engineering_window fish_audio fish_window geometry global_help health_window math_render onboarding package_smoke perching profile quick_chat response_format saved_state security_core security_window speech_router startup study_request study_window syllabus_window system_wave today_page tool_core tool_files tools_window tutor_core tutor_transport typography update_core update_window updater voice_core voice_devices voice_transport voice_window web_runtime window workspace_core workspace_window command_palette weekly_core weekly_window backup_crypto'.split())|{'__main__','course_core','classes_page','daily_extras','scratch_canvas','video_core','video_window','privacy','privacy_window','brain_core','notes_page','board_window','school_core','calendar_page','personal_window','exchange_files'}
ERRORS=set('AssertionError AttributeError EOFError ImportError IndexError KeyError LookupError MemoryError NotImplementedError OSError OverflowError PermissionError RecursionError RuntimeError StopIteration SyntaxError SystemError TimeoutError TypeError UnicodeError ValueError ZeroDivisionError'.split())
KINDS={'python_main','python_worker','renderer','previous_session_ended','manual'}
CODES={'renderer_unavailable','renderer_stopped','page_load_failed','startup_timeout'}


def stamp():return datetime.now(timezone.utc).isoformat(timespec='seconds')


def version(value):return value if isinstance(value,str) and len(value)<=20 and re.fullmatch(r'[0-9]+(?:\.[0-9]+){1,3}(?:-beta\.[0-9]+)?',value) else 'unknown'


def report(kind='manual',exc_type=None,tb=None,code=None):
    kind=kind if kind in KINDS else 'manual';frames=[]
    while tb is not None:
        c=tb.tb_frame.f_code;p=c.co_filename.replace('\\','/').split('/')
        stem=p[-1].removesuffix('.py')
        if len(p)>1 and p[-2]=='seneca_desktop' and stem in MODULES:
            function=c.co_name if re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]{0,59}',c.co_name) else 'callback'
            frames.append({'module':stem,'function':function,'line':max(0,min(100000,int(tb.tb_lineno)))})
        tb=tb.tb_next
    error=exc_type.__name__ if exc_type in tuple(getattr(__import__('builtins'),n) for n in ERRORS if hasattr(__import__('builtins'),n)) else 'ApplicationError' if exc_type else None
    result={'schema':1,'id':uuid.uuid4().hex,'time':stamp(),'version':__version__,'kind':kind,
            'system':platform.system() if platform.system() in {'Windows','Linux','Darwin'} else 'Other','python':version(platform.python_version()),
            'error':error,'code':code if code in CODES else None,'frames':frames[-12:]}
    result['fingerprint']=hashlib.sha256(json.dumps({k:result[k] for k in ('kind','error','code','frames')},sort_keys=True).encode()).hexdigest()[:16]
    return result


def validate(value):
    if not isinstance(value,dict) or value.get('schema')!=1:raise ValueError('Unsupported report.')
    if not re.fullmatch(r'[0-9a-f]{32}',str(value.get('id',''))):raise ValueError('Invalid report ID.')
    try:
        time=datetime.fromisoformat(value.get('time','')).isoformat(timespec='seconds')
        if len(time)>30:raise ValueError()
    except (ValueError,TypeError):time=stamp()
    clean=report(value.get('kind'));clean.update(id=value['id'],time=time,version=version(value.get('version')),python=version(value.get('python')))
    clean['system']=value.get('system') if value.get('system') in {'Windows','Linux','Darwin','Other'} else 'Other'
    clean['error']=value.get('error') if value.get('error') in ERRORS|{'ApplicationError',None} else 'ApplicationError'
    clean['code']=value.get('code') if value.get('code') in CODES else None;clean['frames']=[]
    for f in value.get('frames',[])[:12] if isinstance(value.get('frames'),list) else []:
        if not isinstance(f,dict) or f.get('module') not in MODULES:continue
        if not isinstance(f.get('function'),str) or not re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]{0,59}',f['function']):continue
        if type(f.get('line')) is not int or not 0<=f['line']<=100000:continue
        clean['frames'].append({k:f[k] for k in ('module','function','line')})
    clean['fingerprint']=hashlib.sha256(json.dumps({k:clean[k] for k in ('kind','error','code','frames')},sort_keys=True).encode()).hexdigest()[:16]
    return clean


class CrashStore:
    def __init__(self,root):self.root=Path(root);self.path=self.root/'reports.json';self.lock=threading.RLock()
    def load(self):
        with self.lock:
            try:
                if self.path.is_symlink() or self.path.stat().st_size>65536:return []
                values=json.loads(self.path.read_text(encoding='utf-8'))
                return [validate(v) for v in values[:MAX_REPORTS]] if isinstance(values,list) else []
            except (OSError,ValueError,TypeError,AttributeError,RecursionError):return []
    def save(self,values):
        with self.lock:
            raw=json.dumps([validate(v) for v in values[:MAX_REPORTS]],indent=2).encode('utf-8');self.root.mkdir(parents=True,exist_ok=True)
            if self.root.is_symlink() or self.path.is_symlink():raise OSError('Report storage is unavailable.')
            fd,name=tempfile.mkstemp(prefix='.report-',dir=self.root)
            try:
                with os.fdopen(fd,'wb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
                os.replace(name,self.path)
            finally:
                if os.path.exists(name):os.unlink(name)
    def add(self,value):
        with self.lock:
            value=validate(value);values=self.load()
            self.save([value]+[v for v in values if v['fingerprint']!=value['fingerprint']])
            return value
    def delete(self,identity):self.save([v for v in self.load() if v['id']!=identity])


def default_root():
    if sys.platform=='win32':
        import ctypes
        from ctypes import wintypes
        shell=ctypes.WinDLL('shell32');shell.SHGetFolderPathW.argtypes=[wintypes.HWND,ctypes.c_int,wintypes.HANDLE,wintypes.DWORD,wintypes.LPWSTR];shell.SHGetFolderPathW.restype=ctypes.c_long
        path=ctypes.create_unicode_buffer(32768)
        if shell.SHGetFolderPathW(None,0x1c,None,0,path)!=0:raise OSError('Report storage unavailable.')
        return Path(path.value)/'Seneca'/'CrashReports'
    return Path.home()/'.local'/'share'/'Seneca'/'CrashReports'


class CrashRecorder:
    def __init__(self,store):self.store=store;self.generation=0;self.active=False;self.session_id=None
    def capture(self,kind,exc_type=None,tb=None,code=None):
        try:self.store.add(report(kind,exc_type,tb,code));self.generation+=1
        except Exception:pass  # Error handling must never leak the original failure.
    def install(self):
        if self.active:return
        self.old_sys=sys.excepthook;self.old_thread=threading.excepthook;self.active=True
        def system(kind,value,tb):
            if issubclass(kind,(KeyboardInterrupt,SystemExit)):return self.old_sys(kind,value,tb)
            self.capture('python_main',kind,tb)
            if sys.stderr:
                try:sys.stderr.write('Seneca encountered an error. Reopen Seneca and review Reports in Settings.\n')
                except Exception:pass
        def thread(args):self.capture('python_worker',args.exc_type,args.exc_traceback)
        self.sys_hook=system;self.thread_hook=thread;sys.excepthook=system;threading.excepthook=thread
    def uninstall(self):
        if not self.active:return
        if sys.excepthook is self.sys_hook:sys.excepthook=self.old_sys
        if threading.excepthook is self.thread_hook:threading.excepthook=self.old_thread
        self.active=False
    def start_session(self):
        marker=self.store.root/'session.json'
        try:
            self.store.root.mkdir(parents=True,exist_ok=True)
            if marker.is_symlink():return
            if marker.exists() and marker.stat().st_size<1024:self.capture('previous_session_ended')
            self.session_id=uuid.uuid4().hex
            marker.write_text(json.dumps({'session':self.session_id}),encoding='utf-8')
        except OSError:pass
    def clean_session(self):
        marker=self.store.root/'session.json'
        try:
            if marker.is_symlink() or marker.stat().st_size>1024:return
            if json.loads(marker.read_text()).get('session')==self.session_id:marker.unlink()
        except (OSError,ValueError,AttributeError):pass


def issue_body(value,notes=''):
    value=validate(value)
    if not isinstance(notes,str) or len(notes)>600:raise ValueError('Use up to 600 characters of optional reproduction steps.')
    from .privacy import scrub
    notes=scrub(notes)[0]
    return 'Seneca error report\n\n'+('User-provided steps:\n'+notes+'\n\n' if notes else '')+'```json\n'+json.dumps(value,indent=2)+'\n```\n\nGenerated metadata excludes exception messages, file paths, source lines, locals, chat, documents, audio, endpoints and API keys. User-written steps were reviewed separately.\n'


def issue_url(value,notes=''):
    body=issue_body(value,notes);url=ISSUES+'?'+urlencode({'title':'Seneca '+version(value.get('version'))+' report · '+validate(value)['kind'],'body':body})
    if len(url)>7500:raise ValueError('This report is too long for a browser draft. Copy it and paste it into a new GitHub issue.')
    return url
