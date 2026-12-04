import os,subprocess,sys,textwrap,unittest

class GlobalHelpTests(unittest.TestCase):
    def test_registration_conflict_filter_and_cleanup_without_hooks(self):
        code=r'''
import ctypes
from ctypes import wintypes
from PySide6.QtWidgets import QApplication
from seneca_desktop.global_help import GlobalHelp,HOTKEY_ID,MODIFIERS,VIRTUAL_KEY
app=QApplication([])
class API:
 def __init__(self):self.calls=[];self.allowed=False
 def RegisterHotKey(self,*args):self.calls.append(('register',args));return self.allowed
 def UnregisterHotKey(self,*args):self.calls.append(('unregister',args));return True
api=API();seen=[];helper=GlobalHelp(app,lambda:seen.append(True),api)
assert not helper.set_enabled(True) and not helper.registered and 'unavailable' in helper.status
api.allowed=True;assert helper.set_enabled(True)
assert api.calls[-1]==('register',(None,HOTKEY_ID,MODIFIERS,VIRTUAL_KEY))
msg=wintypes.MSG();msg.message=0x312;msg.wParam=HOTKEY_ID
assert helper.filter.nativeEventFilter(b'windows_dispatcher_MSG',ctypes.addressof(msg))==(True,0)
assert seen==[True]
msg.wParam=HOTKEY_ID+1;assert helper.filter.nativeEventFilter(b'windows_dispatcher_MSG',ctypes.addressof(msg))==(False,0)
helper.close();helper.close();assert [c[0] for c in api.calls].count('unregister')==1
assert not helper.registered
'''
        r=subprocess.run([sys.executable,'-c',textwrap.dedent(code)],env={**os.environ,'QT_QPA_PLATFORM':'offscreen'},capture_output=True,text=True,timeout=15)
        self.assertEqual(r.returncode,0,r.stdout+r.stderr)
