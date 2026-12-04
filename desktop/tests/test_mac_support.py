import copy
from pathlib import Path,PurePosixPath
import plistlib
import sys
import tempfile
import unittest
from unittest.mock import patch
from seneca_desktop.profile import ProfileError,ProfileFile
from seneca_desktop.mac_protection import MacProtection,MacKeychain
from seneca_desktop.update_core import latest_update,REPOSITORY
from seneca_desktop import mac_platform


class MemoryKeychain:
    def __init__(self):self.value=None;self.creates=0
    def read(self):return self.value
    def create(self,value):self.value=value;self.creates+=1;return value


class MacSupportTests(unittest.TestCase):
    def test_authenticated_encryption_and_missing_key_never_overwrites(self):
        keychain=MemoryKeychain()
        with tempfile.TemporaryDirectory() as root:
            file=ProfileFile(root,MacProtection(keychain));file.save({'key':'MAC QA SECRET','draft':'unfinished'});raw=file.path.read_bytes()
            self.assertNotIn(b'MAC QA SECRET',raw)
            self.assertEqual(ProfileFile(root,MacProtection(keychain)).load()['draft'],'unfinished')
            file.save({'key':'new'});self.assertEqual(keychain.creates,1)
            other=ProfileFile(root,MacProtection(MemoryKeychain()))
            with self.assertRaises(ProfileError):other.load()
            with self.assertRaises(ProfileError):other.save({'overwrite':True})
            self.assertNotEqual(raw,file.path.read_bytes())
            encrypted=MacProtection(keychain).encrypt(b'secret')
            with self.assertRaises(ProfileError):MacProtection(keychain).decrypt(encrypted[:-1]+bytes([encrypted[-1]^1]))
    def test_platform_and_processor_updates_never_cross(self):
        data={'tag_name':'v99.0.0','draft':False,'prerelease':False,'assets':[]}
        names=['Seneca-99.0.0-Windows-x64-Setup.exe','Seneca-99.0.0-macOS-arm64.zip','Seneca-99.0.0-macOS-x86_64.zip']
        for name in names:data['assets'].append({'name':name,'browser_download_url':f'https://github.com/{REPOSITORY}/releases/download/v99.0.0/{name}','size':100,'digest':'sha256:'+'a'*64})
        for system,machine,name in [('win32','AMD64',names[0]),('darwin','arm64',names[1]),('darwin','x86_64',names[2])]:
            self.assertTrue(latest_update(data,'0.11.0',system,machine).url.endswith(name))
            wrong=copy.deepcopy(data);wrong['assets']=[a for a in wrong['assets'] if a['name']!=name]
            with self.assertRaises(ValueError):latest_update(wrong,'0.11.0',system,machine)
        poisoned=copy.deepcopy(data);poisoned['assets'][1]['browser_download_url']=poisoned['assets'][0]['browser_download_url']
        with self.assertRaises(ValueError):latest_update(poisoned,'0.11.0','darwin','arm64')
        with self.assertRaises(ValueError):latest_update(data,'0.11.0','darwin','unknown')
    def test_login_agent_uses_fixed_label_and_no_shell_and_only_own_file(self):
        with tempfile.TemporaryDirectory() as home,patch.object(mac_platform,'startup_supported',return_value=True),patch.object(mac_platform,'app_bundle',return_value=PurePosixPath('/Applications/Seneca.app')),patch.object(Path,'home',return_value=Path(home)):
            root=Path(home)/'Library/LaunchAgents';root.mkdir(parents=True);other=root/'other.app.plist';other.write_bytes(b'keep')
            mac_platform.set_startup(True);p=root/(mac_platform.AGENT_ID+'.plist');d=plistlib.loads(p.read_bytes())
            self.assertEqual(d['ProgramArguments'],['/usr/bin/open','-a','/Applications/Seneca.app'])
            self.assertTrue(d['RunAtLoad']);self.assertNotIn('KeepAlive',d)
            mac_platform.set_startup(False);self.assertFalse(p.exists());self.assertEqual(other.read_bytes(),b'keep')
    @unittest.skipUnless(sys.platform=='darwin','Real macOS Keychain only')
    def test_actual_keychain_roundtrip_and_cleanup(self):
        import uuid
        keychain=MacKeychain('SenecaProfileQA-'+uuid.uuid4().hex)
        try:
            with tempfile.TemporaryDirectory() as root:
                file=ProfileFile(root,MacProtection(keychain));file.save({'api_key':'MAC-KEYCHAIN-QA-NOT-REAL'})
                self.assertNotIn(b'MAC-KEYCHAIN',file.path.read_bytes())
                other=MacProtection(MacKeychain(keychain.account.decode()))
                self.assertEqual(ProfileFile(root,other).load()['api_key'],'MAC-KEYCHAIN-QA-NOT-REAL')
        finally:keychain.delete_qa()
