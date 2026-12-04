"""Explicit maintainer dispatch only. Publish a verified build to a private repo."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys


def gh(*args):
    return subprocess.check_output(['gh', *args], text=True)


def metadata():
    repo = os.environ['GH_REPO']
    run = os.environ['BUILD_RUN_ID']
    tag = os.environ['RELEASE_TAG']
    if not re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+', repo):
        raise ValueError('Invalid repository.')
    if not re.fullmatch(r'\d+', run) or not re.fullmatch(r'v\d+\.\d+\.\d+', tag):
        raise ValueError('Invalid run or version.')
    if json.loads(gh('api', f'repos/{repo}'))['private'] is not True:
        raise ValueError('This workflow publishes only to a private repository.')
    build = json.loads(gh('api', f'repos/{repo}/actions/runs/{run}'))
    if build['conclusion'] != 'success' or build['path'] != '.github/workflows/windows-package.yml':
        raise ValueError('Only a successful Windows package run can be published.')
    release = json.loads(gh('release', 'view', tag, '--json', 'isDraft,targetCommitish'))
    if not release['isDraft'] or release['targetCommitish'] != build['head_sha']:
        raise ValueError('Draft must target the exact verified build commit.')
    return repo, run, tag, build


def files(tag, build):
    root = Path('release-download')
    version = tag[1:]
    info = json.loads((root / 'dist/build-info.json').read_text())
    if info['version'] != version or info['commit'] != build['head_sha']:
        raise ValueError('Build provenance does not match the draft release.')
    targets = [
        root / f'installer/output/Seneca-{version}-Windows-x64-Setup.exe',
        root / f'dist/Seneca-{version}-Windows-x64-Portable.zip',
    ]
    lines = (root / 'dist/SHA256SUMS.txt').read_text().splitlines()
    expected = {}
    for line in lines:
        digest, name = line.split()
        if not re.fullmatch(r'[0-9a-f]{64}', digest) or name in expected:
            raise ValueError('Invalid checksum list.')
        expected[name] = digest
    if set(expected) != {p.name for p in targets}:
        raise ValueError('Checksums must cover exactly the installer and portable ZIP.')
    for p in targets:
        with p.open('rb') as source:
            digest = hashlib.file_digest(source, 'sha256').hexdigest()
        if digest != expected[p.name]:
            raise ValueError('Artifact checksum mismatch.')
    return targets + [root / 'dist/SHA256SUMS.txt', root / 'dist/build-info.json']


def main():
    repo, run, tag, build = metadata()
    if sys.argv[1:] == ['prepare']:
        gh('run', 'download', run, '--name', 'Seneca-Windows-x64', '--dir', 'release-download')
        files(tag, build)
        print('Private destination, successful build, source provenance and hashes verified.')
    elif sys.argv[1:] == ['publish']:
        targets = files(tag, build)
        gh('release', 'upload', tag, '--clobber', *(str(p) for p in targets))
        # Re-check privacy and the still-draft destination immediately before publishing.
        metadata()
        assets = json.loads(gh('release', 'view', tag, '--json', 'assets'))['assets']
        if {(a['name'], a['size']) for a in assets} != {(p.name, p.stat().st_size) for p in targets}:
            raise ValueError('Release assets do not match the verified files.')
        gh('release', 'edit', tag, '--draft=false', '--latest')
        latest = json.loads(gh('api', f'repos/{repo}/releases/latest'))
        if latest['tag_name'] != tag or latest['draft']:
            raise ValueError('Latest release does not match the published version.')
        print(latest['html_url'])
    else:
        raise ValueError('Choose prepare or publish.')


if __name__ == '__main__':
    main()
