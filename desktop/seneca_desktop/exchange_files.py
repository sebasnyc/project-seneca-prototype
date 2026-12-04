"""Explicit, bounded local imports and non-overwriting exports."""
import os,uuid
from .tool_files import selected_path,parent_guard,regular,identity


def read_selected(value,extensions,limit=512*1024):
    p=selected_path(value,extensions=frozenset(extensions))
    with parent_guard(p) as parent:
        with os.fdopen(parent.read_fd(p.name),'rb') as f:
            before=os.fstat(f.fileno());regular(before)
            if before.st_size>limit:raise ValueError('Choose a file up to '+str(limit//1024)+' KiB.')
            raw=f.read(limit+1);after=os.fstat(f.fileno())
            if len(raw)>limit or identity(before)!=identity(after):raise ValueError('The selected file changed or exceeded its limit.')
    try:return raw.decode('utf-8-sig')
    except UnicodeError:raise ValueError('Choose a UTF-8 text file.') from None


def write_new(value,text,extensions,limit=512*1024):
    write_new_bytes(value,text.encode('utf-8'),extensions,limit)


def write_new_bytes(value,raw,extensions,limit):
    p=selected_path(value,extensions=frozenset(extensions))
    if not raw or len(raw)>limit:raise ValueError('Export exceeds its size limit.')
    temp='.seneca-'+uuid.uuid4().hex+'.tmp';created=False
    with parent_guard(p) as parent:
        if parent.exists(p.name):raise ValueError('Choose a new filename. Existing files are never overwritten.')
        try:
            fd=parent.create_fd(temp);created=True
            with os.fdopen(fd,'wb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
            parent.publish(temp,p.name)
        finally:
            if created:
                try:parent.unlink(temp)
                except FileNotFoundError:pass
