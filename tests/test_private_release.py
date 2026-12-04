"""Publishing must stay private and use the exact successful Windows build."""
import hashlib
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from tools.publish_private_release import metadata, files


class PrivateReleaseTests(unittest.TestCase):
    def test_metadata_refuses_public_failed_or_wrong_draft_target(self):
        env = {'GH_REPO': 'owner/seneca', 'BUILD_RUN_ID': '123', 'RELEASE_TAG': 'v0.7.1'}
        build = {'conclusion': 'success', 'path': '.github/workflows/windows-package.yml', 'head_sha': 'abc'}
        release = {'isDraft': True, 'targetCommitish': 'abc'}
        with patch.dict(os.environ, env):
            for private, candidate, draft in [
                (False, build, release),
                (True, {**build, 'conclusion': 'failure'}, release),
                (True, build, {**release, 'targetCommitish': 'other'}),
                (True, build, {**release, 'isDraft': False}),
            ]:
                with patch('tools.publish_private_release.gh', side_effect=[json.dumps({'private': private}), json.dumps(candidate), json.dumps(draft)]):
                    with self.assertRaises(ValueError): metadata()
            with patch('tools.publish_private_release.gh', side_effect=[json.dumps({'private': True}), json.dumps(build), json.dumps(release)]):
                self.assertEqual(metadata()[2], 'v0.7.1')

    def test_invalid_dispatch_input_never_calls_github(self):
        with patch.dict(os.environ, {'GH_REPO': 'owner/repo', 'BUILD_RUN_ID': '123;bad', 'RELEASE_TAG': 'v0.7.1'}), patch('tools.publish_private_release.gh') as cli:
            with self.assertRaises(ValueError): metadata()
            cli.assert_not_called()

    def test_checksum_and_provenance_required_before_upload(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / 'release-download'
            (root / 'dist').mkdir(parents=True)
            (root / 'installer/output').mkdir(parents=True)
            info = {'version': '0.7.1', 'commit': 'abc'}
            (root / 'dist/build-info.json').write_text(json.dumps(info))
            names = [root / 'dist/Seneca-0.7.1-Windows-x64-Portable.zip', root / 'installer/output/Seneca-0.7.1-Windows-x64-Setup.exe']
            for p in names: p.write_bytes(b'FIXTURE ONLY')
            checksum = root / 'dist/SHA256SUMS.txt'
            checksum.write_text('\n'.join(f'{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.name}' for p in names))
            with patch('tools.publish_private_release.Path', side_effect=lambda p: Path(temp) / p):
                self.assertEqual(len(files('v0.7.1', {'head_sha': 'abc'})), 4)
                with self.assertRaises(ValueError): files('v0.7.1', {'head_sha': 'wrong'})
                names[0].write_bytes(b'TAMPERED FIXTURE')
                with self.assertRaises(ValueError): files('v0.7.1', {'head_sha': 'abc'})
