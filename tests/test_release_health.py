import json,tempfile,unittest
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import patch
from seneca_desktop.release_core import create_manifest,verify_manifest,REQUIRED,NOTICE
from seneca_desktop.diagnostics import runtime_report,report_text,finite,ProcessSample,health_report

class ReleaseHealthTests(unittest.TestCase):
    def setUp(self):self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name)
    def tearDown(self):self.temp.cleanup()
    def files(self):
        for name in REQUIRED:
            p=self.root/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes((NOTICE if name=='NOTICE.txt' else 'fixture').encode('utf-8'))
    def test_manifest_detects_missing_changed_and_preserves_license_notice(self):
        self.files();create_manifest(self.root,'fixture');self.assertEqual(verify_manifest(self.root)['status'],'passed')
        (self.root/'LICENSE.md').write_text('changed');self.assertEqual(verify_manifest(self.root)['status'],'failed')
        (self.root/'LICENSE.md').unlink();self.assertEqual(verify_manifest(self.root)['status'],'failed')
        (self.root/'NOTICE.txt').write_bytes(NOTICE.replace('\n','\r\n').encode('utf-8'))
        with self.assertRaises(ValueError):create_manifest(self.root,'fixture')
        (self.root/'NOTICE.txt').write_text('wrong')
        with self.assertRaises(ValueError):create_manifest(self.root,'fixture')
    def test_malicious_manifest_cannot_follow_outside_path_or_link(self):
        self.files();data=create_manifest(self.root,'fixture');data['files']['../private.txt']={'bytes':1,'sha256':'x'}
        (self.root/'RELEASE_MANIFEST.json').write_text(json.dumps(data));self.assertIn('unsafe_manifest_path',verify_manifest(self.root)['issues'])
        (self.root/'LICENSE.md').unlink()
        try:(self.root/'LICENSE.md').symlink_to(self.root/'NOTICE.txt')
        except (OSError,NotImplementedError):return # Windows may forbid unprivileged symlink creation.
        self.assertIn('linked_package_file',verify_manifest(self.root)['issues'])
    def test_headless_report_has_no_environment_paths_or_account_data(self):
        report=runtime_report();text=report_text(report)
        for private in (str(Path.home()),'/workspace','api_key','hostname','username'):self.assertNotIn(private,text)
        self.assertEqual(report['schema'],1);self.assertIsNone(finite(float('nan')));self.assertIsNone(finite(True))
    def test_metrics_reject_invalid_and_do_not_include_webengine_children(self):
        with patch('seneca_desktop.diagnostics.time.monotonic',side_effect=[1,3]),patch('seneca_desktop.diagnostics.time.process_time',side_effect=[1,1.5]),patch('seneca_desktop.diagnostics.rss_bytes',return_value=123):
            sampler=ProcessSample();result=sampler.read(60)
        self.assertEqual(result['python_process_cpu_percent'],25);self.assertEqual(result['python_process_rss_bytes'],123);self.assertIn('excludes WebEngine',result['scope'])
