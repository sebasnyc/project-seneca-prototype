"""Three native-only actions, immutable reviews and one-use approval capabilities."""
from dataclasses import dataclass,field
from pathlib import Path
import os,sys,time,uuid
from .tool_files import selected_path,parent_guard,identity,directory_identity,regular,MAX_FILE_BYTES

@dataclass(frozen=True)
class ReadPlan:
    path:str
    file_identity:tuple
    id:str=field(default_factory=lambda:uuid.uuid4().hex)
    action:str=field(default='Read selected text file',init=False)

@dataclass(frozen=True)
class SavePlan:
    path:str
    text:str=field(repr=False)
    parent_identity:tuple
    id:str=field(default_factory=lambda:uuid.uuid4().hex)
    action:str=field(default='Create new study note',init=False)

@dataclass(frozen=True)
class CalculatorPlan:
    program:str
    id:str=field(default_factory=lambda:uuid.uuid4().hex)
    action:str=field(default='Request Windows Calculator launch',init=False)


def prepare_read(value):
    path=selected_path(value)
    with parent_guard(path) as parent:
        info=parent.stat(path.name);regular(info)
        if info.st_size>MAX_FILE_BYTES:raise ValueError('Choose a text file up to 64 KiB.')
        return ReadPlan(str(path),identity(info))

def prepare_save(value,text):
    path=selected_path(value);data=text.encode('utf-8')
    if not text.strip() or len(data)>MAX_FILE_BYTES:raise ValueError('Write notes of up to 64 KiB before choosing a new filename.')
    with parent_guard(path) as parent:
        if parent.exists(path.name):raise FileExistsError('That file already exists. Choose a new filename; existing files are never overwritten.')
        info=os.fstat(parent.fd) if parent.fd is not None else os.stat(path.parent)
        return SavePlan(str(path),text,directory_identity(info))

def calculator_program():
    if sys.platform!='win32':raise ValueError('Calculator launch is available on Windows 11 only.')
    import ctypes as c
    from ctypes import wintypes as w
    api=c.WinDLL('kernel32',use_last_error=True)
    api.GetSystemDirectoryW.argtypes=[w.LPWSTR,w.UINT];api.GetSystemDirectoryW.restype=w.UINT
    buffer=c.create_unicode_buffer(32768);length=api.GetSystemDirectoryW(buffer,len(buffer))
    if not length or length>=len(buffer):raise OSError('Windows could not locate its system Calculator launcher.')
    program=Path(buffer.value)/'calc.exe'
    if not program.is_file() or program.is_symlink():raise ValueError('Windows Calculator launcher is unavailable.')
    return str(program)

def prepare_calculator():return CalculatorPlan(calculator_program())

def target(plan):return plan.program if isinstance(plan,CalculatorPlan) else plan.path

class ApprovalGate:
    def __init__(self):self.permits={}
    def approve(self,plan):
        if type(plan) not in (ReadPlan,SavePlan,CalculatorPlan):raise ValueError('That action is not on Seneca’s tool allowlist.')
        permit=uuid.uuid4().hex;self.permits[permit]=plan;return permit
    def consume(self,plan,permit):
        approved=self.permits.pop(permit,None)
        if approved is None or approved!=plan:raise ValueError('This exact action needs a fresh review and approval.')
        return approved
    def revoke(self):self.permits.clear()

@dataclass(frozen=True)
class AuditEvent:
    elapsed:str
    action:str
    outcome:str
    target:str
    detail:str

class AuditLog:
    def __init__(self):self.since=time.monotonic();self.entries=[]
    def record(self,action,outcome,path,detail=''):
        seconds=max(0,int(time.monotonic()-self.since));elapsed=f'{seconds//3600:02d}:{seconds//60%60:02d}:{seconds%60:02d}'
        self.entries.append(AuditEvent(elapsed,action,outcome,path,detail));self.entries=self.entries[-200:]
