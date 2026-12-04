import hashlib,tempfile,threading,unittest
from pathlib import Path
from seneca_desktop.security_core import hash_plan,hash_file,SCRIPTS
from seneca_desktop.tool_files import ToolCancelled


class SecurityTests(unittest.TestCase):
    def test_regular_file_hash_review_identity_and_cancellation(self):
        with tempfile.TemporaryDirectory() as root:
            path=Path(root)/'download.exe';path.write_bytes(b'LOCAL HASH FIXTURE')
            plan=hash_plan(str(path));result=hash_file(plan);self.assertEqual(result['sha256'],hashlib.sha256(path.read_bytes()).hexdigest())
            event=threading.Event();event.set()
            with self.assertRaises(ToolCancelled):hash_file(plan,event)
            path.write_bytes(b'CHANGED AFTER REVIEW')
            with self.assertRaises(ValueError):hash_file(plan)
            link=Path(root)/'link.exe'
            try:link.symlink_to(path)
            except OSError:return
            with self.assertRaises(ValueError):hash_plan(str(link))
    def test_fixed_read_only_commands_and_no_arbitrary_shell(self):
        self.assertEqual(set(SCRIPTS),{'security','connections'})
        for script in SCRIPTS.values():
            self.assertNotIn('Set-MpPreference',script);self.assertNotIn('Invoke-Expression',script);self.assertNotIn('Start-Process',script)
        from seneca_desktop.security_window import SecurityRunner
        from unittest.mock import patch
        with patch('seneca_desktop.security_window.powershell') as program:
            with self.assertRaises(ValueError):SecurityRunner().query('security; arbitrary-command')
            program.assert_not_called()
