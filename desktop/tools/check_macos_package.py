"""Run real frozen macOS fixtures with bounded child-process lifetimes."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import plistlib
import platform
import shutil
import subprocess
import sys
import tempfile


def run(executable, mode, report, env=None):
    result=subprocess.run([str(executable),mode,str(report),'--software-rendering'],env=env or os.environ.copy(),capture_output=True,text=True,timeout=180)
    if result.returncode or not report.is_file():
        print(result.stdout[-3000:]);print(result.stderr[-5000:]);raise RuntimeError(f'{mode} failed: {result.returncode}')
    data=json.loads(report.read_text());assert data['status']=='passed',data
    if 'frozen' in data:assert data['frozen']
    return data


def main():
    parser=argparse.ArgumentParser();parser.add_argument('app');parser.add_argument('--output',default='qa/macos');parser.add_argument('--updater',action='store_true');args=parser.parse_args()
    assert sys.platform=='darwin'
    app=Path(args.app).resolve();out=Path(args.output).resolve();out.mkdir(parents=True,exist_ok=True)
    executable=app/'Contents/MacOS/Seneca'
    if args.updater:run(executable,'--update-smoke',out/'macos-public-updater.json');return
    info=plistlib.loads((app/'Contents/Info.plist').read_bytes())
    assert info['CFBundleIdentifier']=='org.senecaproject.Seneca' and info['NSMicrophoneUsageDescription']
    from seneca_desktop import __version__
    assert info['CFBundleShortVersionString']==__version__
    subprocess.run(['/usr/bin/codesign','--verify','--deep','--strict',str(app)],check=True)
    if platform.machine()=='x86_64':
        binding=next((app/'Contents/Frameworks/cryptography').rglob('_rust*.so'))
        dependencies=subprocess.check_output(['/usr/bin/otool','-L',str(binding)],text=True)
        assert '/libcrypto.' not in dependencies and '/libssl.' not in dependencies,'Intel cryptography must link OpenSSL statically.'
    for mode in ['package-smoke','student-smoke','voice-smoke','workspace-smoke','smoke-test','support-smoke','school-smoke']:
        run(executable,'--'+mode,out/('macos-'+mode+'.json'))
    # Repeat an encrypted session through separate launches and an app replacement.
    with tempfile.TemporaryDirectory(prefix='SenecaProfileQA-') as directory:
        root=Path(directory).resolve();env={**os.environ,'SENECA_QA_PROFILE_DIR':str(root),'SENECA_QA_PROFILE_PHASE':'seed'}
        try:
            run(executable,'--profile-smoke',out/'macos-profile-seed.json',env)
            before=(root/'profile.dat').read_bytes();assert b'PROFILE-QA-FIXTURE-KEY' not in before
            env['SENECA_QA_PROFILE_PHASE']='verify'
            run(executable,'--profile-smoke',out/'macos-profile-relaunch.json',env)
            replacement=root/'Replacement/Seneca.app';replacement.parent.mkdir()
            subprocess.run(['/usr/bin/ditto',str(app),str(replacement)],check=True)
            run(replacement/'Contents/MacOS/Seneca','--profile-smoke',out/'macos-profile-replacement.json',env)
        finally:
            from seneca_desktop.mac_protection import MacKeychain
            MacKeychain(root.name).delete_qa()
    (out/'macos-bundle.json').write_text(json.dumps({'status':'passed','version':info['CFBundleShortVersionString'],'bundle_id':info['CFBundleIdentifier'],'signature':'ad-hoc integrity only; not Developer ID or notarized','separate_launch_and_replacement':True},indent=2)+'\n')


if __name__=='__main__':main()
