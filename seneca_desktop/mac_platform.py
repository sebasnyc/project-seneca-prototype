"""Fixed macOS app identity, per-user launch agent and no shell commands."""
import os
from pathlib import Path
import plistlib
import sys
import tempfile

BUNDLE_ID='org.senecaproject.Seneca'
AGENT_ID=BUNDLE_ID+'.login'


def app_bundle():
    if sys.platform!='darwin' or not getattr(sys,'frozen',False):return None
    executable=Path(sys.executable).resolve()
    bundle=executable.parent.parent.parent
    if executable.parent.name!='MacOS' or executable.parent.parent.name!='Contents' or bundle.name!='Seneca.app':return None
    return bundle if (bundle/'Contents/Info.plist').is_file() else None


def startup_supported():
    bundle=app_bundle()
    if bundle is None:return False
    # Never retain startup references to a mounted installer or translocated copy.
    return bundle.parent in (Path('/Applications'),Path.home()/'Applications')


def set_startup(enabled):
    if not startup_supported():raise OSError('Move Seneca.app to Applications before enabling login startup.')
    root=Path.home()/'Library/LaunchAgents';path=root/(AGENT_ID+'.plist')
    if root.is_symlink() or path.is_symlink():raise OSError('Login startup path is unavailable.')
    if not enabled:
        try:path.unlink()
        except FileNotFoundError:pass
        return
    root.mkdir(parents=True,exist_ok=True)
    data=plistlib.dumps({'Label':AGENT_ID,'ProgramArguments':['/usr/bin/open','-a',str(app_bundle())], 'RunAtLoad':True})
    fd,name=tempfile.mkstemp(prefix='.seneca-login-',dir=root)
    try:
        with os.fdopen(fd,'wb') as stream:stream.write(data);stream.flush();os.fsync(stream.fileno())
        os.replace(name,path)
    finally:
        if os.path.exists(name):os.unlink(name)
