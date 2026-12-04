"""Local text files only, anchored parents, bounded reads and no-clobber publication."""
from contextlib import contextmanager
from dataclasses import dataclass,field
from pathlib import Path
import os,stat,sys,uuid

MAX_FILE_BYTES=65536
MAX_IMPORT_CHARS=8000

class ToolCancelled(Exception):pass

def check_cancel(cancel):
    if cancel is not None and cancel.is_set():raise ToolCancelled('Cancelled before completion.')

def identity(info):return (info.st_dev,info.st_ino,info.st_size,info.st_mtime_ns)
def directory_identity(info):return (info.st_dev,info.st_ino)

def selected_path(value,extensions=frozenset({'.txt','.md'}),allow_system=False):
    p=Path(value)
    if not p.is_absolute() or '..' in p.parts:raise ValueError('Choose an absolute local path without parent traversal.')
    if any(ord(c)<32 for c in str(p)):raise ValueError('Control characters are not allowed in file paths.')
    if str(p).startswith(('\\\\','//')):raise ValueError('Network and device paths are not supported by these local study tools.')
    if extensions is not None and p.suffix.lower() not in extensions:raise ValueError('Choose a supported local document type.')
    name=p.name
    if any(c in name for c in '<>:"|?*') or name.endswith((' ','.')):raise ValueError('Choose a regular text filename without device or stream syntax.')
    if name.split('.')[0].upper() in {'CON','PRN','AUX','NUL',*(f'COM{i}' for i in range(1,10)),*(f'LPT{i}' for i in range(1,10))}:
        raise ValueError('Windows device names are not allowed.')
    if sys.platform=='win32':
        import ctypes
        from ctypes import wintypes
        api=ctypes.WinDLL('kernel32',use_last_error=True)
        api.GetDriveTypeW.argtypes=[wintypes.LPCWSTR];api.GetDriveTypeW.restype=wintypes.UINT
        drive=api.GetDriveTypeW(str(p.anchor))
        if drive not in {2,3,5,6}:raise ValueError('Choose a local drive; mapped network drives are not supported.')
        # These are study-file tools, not system configuration tools.
        if not allow_system and len(p.parts)>1 and p.parts[1].casefold() in {'windows','program files','program files (x86)','programdata','$recycle.bin','system volume information'}:
            raise ValueError('Choose a personal study folder rather than a system folder.')
    return p

class WindowsPaths:
    """Hold ancestor directories without delete-sharing; reject reparse/offline objects."""
    def __init__(self):
        import ctypes as c
        from ctypes import wintypes as w
        self.c,self.w=c,w;self.k=c.WinDLL('kernel32',use_last_error=True)
        self.k.CreateFileW.argtypes=[w.LPCWSTR,w.DWORD,w.DWORD,c.c_void_p,w.DWORD,w.DWORD,w.HANDLE];self.k.CreateFileW.restype=w.HANDLE
        self.k.CloseHandle.argtypes=[w.HANDLE];self.k.CloseHandle.restype=w.BOOL
        self.k.GetFileInformationByHandleEx.argtypes=[w.HANDLE,c.c_int,c.c_void_p,w.DWORD];self.k.GetFileInformationByHandleEx.restype=w.BOOL
        class Attributes(c.Structure):_fields_=[('attributes',w.DWORD),('tag',w.DWORD)]
        self.attributes=Attributes
    def open(self,path,directory=False):
        c=self.c
        # Opening the reparse object itself prevents a last-component symlink escape.
        access=0x80 if directory else 0x80000000
        sharing=3 if directory else 1
        flags=0x00200000 | (0x02000000 if directory else 0x08000000)
        h=self.k.CreateFileW(str(path),access,sharing,None,3,flags,None)
        if h==c.c_void_p(-1).value:raise c.WinError(c.get_last_error())
        try:
            data=self.attributes()
            if not self.k.GetFileInformationByHandleEx(h,9,c.byref(data),c.sizeof(data)):raise c.WinError(c.get_last_error())
            if data.attributes & (0x400|0x1000|0x40000|0x400000):raise ValueError('Links, junctions and offline/cloud-placeholder files are not supported. Choose an ordinary local file.')
            if bool(data.attributes&0x10)!=directory:raise ValueError('The selected path has an unsupported file type.')
            return h
        except BaseException:self.k.CloseHandle(h);raise

@dataclass
class Parent:
    path:Path
    fd:int|None=None
    windows:object=None
    def stat(self,name):return os.stat(name,dir_fd=self.fd,follow_symlinks=False) if self.fd is not None else os.lstat(self.path/name)
    def exists(self,name):
        try:self.stat(name);return True
        except FileNotFoundError:return False
    def read_fd(self,name):
        if self.fd is not None:return os.open(name,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=self.fd)
        import msvcrt
        handle=self.windows.open(self.path/name)
        try:return msvcrt.open_osfhandle(handle,os.O_RDONLY|os.O_BINARY)
        except BaseException:self.windows.k.CloseHandle(handle);raise
    def create_fd(self,name):
        flags=os.O_WRONLY|os.O_CREAT|os.O_EXCL|getattr(os,'O_BINARY',0)
        return os.open(name,flags|os.O_NOFOLLOW,0o600,dir_fd=self.fd) if self.fd is not None else os.open(self.path/name,flags,0o600)
    def unlink(self,name):
        if self.fd is not None:os.unlink(name,dir_fd=self.fd)
        else:os.unlink(self.path/name)
    def publish(self,temp,name):
        if self.fd is not None:
            # A hard-link create is atomic and fails if any object already occupies name.
            os.link(temp,name,src_dir_fd=self.fd,dst_dir_fd=self.fd,follow_symlinks=False)
        else:
            # Windows rename does not replace an existing destination.
            os.rename(self.path/temp,self.path/name)

@contextmanager
def parent_guard(path):
    p=path.parent
    if sys.platform=='win32':
        api=WindowsPaths();handles=[]
        try:
            current=Path(p.anchor)
            handles.append(api.open(current,True))
            for part in p.parts[1:]:current=current/part;handles.append(api.open(current,True))
            yield Parent(p,windows=api)
        finally:
            for h in reversed(handles):api.k.CloseHandle(h)
    else:
        fd=os.open(p.anchor,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
        try:
            for part in p.parts[1:]:
                following=os.open(part,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=fd);os.close(fd);fd=following
            yield Parent(p,fd=fd)
        finally:os.close(fd)

def regular(info):
    if not stat.S_ISREG(info.st_mode):raise ValueError('Choose an ordinary file, not a link, directory or device.')

@dataclass(frozen=True)
class FileSnapshot:
    path:str
    text:str=field(repr=False)
    size:int

def read_snapshot(plan,cancel=None):
    check_cancel(cancel);p=selected_path(plan.path)
    with parent_guard(p) as parent:
        fd=parent.read_fd(p.name)
        with os.fdopen(fd,'rb') as source:
            before=os.fstat(source.fileno());regular(before)
            if identity(before)!=plan.file_identity:raise ValueError('The file changed after review. Select it again.')
            if before.st_size>MAX_FILE_BYTES:raise ValueError('The file exceeds the 64 KiB text-file limit.')
            data=bytearray()
            while True:
                check_cancel(cancel);chunk=source.read(min(4096,MAX_FILE_BYTES+1-len(data)))
                if not chunk:break
                data.extend(chunk)
                if len(data)>MAX_FILE_BYTES:raise ValueError('The file exceeds the 64 KiB text-file limit.')
            if identity(os.fstat(source.fileno()))!=identity(before):raise ValueError('The file changed while being read. Select it again.')
    check_cancel(cancel)
    try:text=bytes(data).decode('utf-8-sig')
    except UnicodeDecodeError as error:raise ValueError('Choose a UTF-8 text or Markdown file.') from error
    if any(ord(c)<32 and c not in '\n\r\t' for c in text):raise ValueError('The selected file contains binary/control data, not supported plain text.')
    if not text.strip() or len(text)>MAX_IMPORT_CHARS:raise ValueError('Choose nonempty study text of up to 8,000 characters. Nothing is silently truncated.')
    return FileSnapshot(str(p),text,len(data))

def save_new(plan,cancel=None):
    check_cancel(cancel);p=selected_path(plan.path);data=plan.text.encode('utf-8')
    if not data or len(data)>MAX_FILE_BYTES:raise ValueError('Notes must contain 1 to 65,536 UTF-8 bytes.')
    temp='.seneca-'+uuid.uuid4().hex+'.tmp';created=False
    with parent_guard(p) as parent:
        current=os.fstat(parent.fd) if parent.fd is not None else os.stat(p.parent)
        if directory_identity(current)!=plan.parent_identity:raise ValueError('The destination folder changed after review. Choose it again.')
        if parent.exists(p.name):raise FileExistsError('That file already exists. Choose a new filename; Seneca never overwrites notes.')
        try:
            fd=parent.create_fd(temp);created=True
            with os.fdopen(fd,'wb') as output:
                for start in range(0,len(data),4096):check_cancel(cancel);output.write(data[start:start+4096])
                output.flush();os.fsync(output.fileno())
            check_cancel(cancel);parent.publish(temp,p.name)
            return str(p)
        finally:
            if created:
                try:parent.unlink(temp)
                except FileNotFoundError:pass
