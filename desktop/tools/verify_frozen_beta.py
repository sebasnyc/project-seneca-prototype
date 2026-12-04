"""Verify the exact release executable and reject development modules in its archive."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from PyInstaller.archive.readers import CArchiveReader
from seneca_desktop import __version__


def forbidden(name):
    return any(piece in {'test', 'tests', 'smoke', 'soak', 'dev_main'} or piece.endswith('_smoke')
               for piece in name.replace('/', '.').replace('\\', '.').split('.'))


def verify(exe):
    exe = Path(exe).resolve()
    archive = CArchiveReader(str(exe))
    modules = set(archive.toc)
    for name in archive.toc:
        if name.lower().endswith('.pyz'):
            modules.update(archive.open_embedded_archive(name).toc)
    assert not any(forbidden(name) for name in modules), 'Development QA was found in the release executable.'
    with tempfile.TemporaryDirectory() as directory:
        output = Path(directory) / 'runtime.json'
        subprocess.run([str(exe), '--diagnostics-file', str(output)], timeout=60, check=True)
        report = json.loads(output.read_bytes())
    assert report['seneca'] == __version__
    assert report['packaged_avatar_present'] and report['packaged_icon_present']
    return {**report, 'status': 'passed', 'archive_modules': len(modules), 'development_modules': 0}


if __name__ == '__main__':
    result = verify(sys.argv[1])
    output = Path(sys.argv[2])
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2)+'\n', encoding='utf-8')
