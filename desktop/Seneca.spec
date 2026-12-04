# Build on Windows 11. Standard PyInstaller hooks include Qt WebEngine's process,
# resources and locales. This source package does not include a Windows executable.
from pathlib import Path
import json
import os
import sys
from PyInstaller.utils.hooks import copy_metadata,collect_data_files,collect_submodules
base = Path(SPECPATH)
mac = sys.platform == 'darwin'
project_config = json.loads((base / 'production-cloud.json').read_text(encoding='utf-8'))
public_config = {
    'url': os.environ.get('SENECA_SUPABASE_URL') or project_config['url'],
    'key': os.environ.get('SENECA_SUPABASE_PUBLISHABLE_KEY') or project_config['key'],
    'client_id': os.environ.get('SENECA_OAUTH_CLIENT_ID') or project_config['client_id'],
    'site': os.environ.get('SENECA_SITE_URL') or project_config['site'],
}
if not all(public_config.values()) or not public_config['key'].startswith('sb_publishable_'):
    raise ValueError('Set the four SENECA cloud values and use a Supabase publishable key.')
output = Path(workpath) / 'seneca-cloud-public.json'
output.parent.mkdir(parents=True, exist_ok=True)
output.write_text(json.dumps(public_config), encoding='utf-8')
cloud_data = [(str(output), '.')]
a = Analysis(
    [str(base / 'native_entry.py')], pathex=[str(base)],
    binaries=[],
    datas=[(str(base / 'seneca_desktop' / 'web'), 'seneca_desktop/web'),
           (str(base / 'seneca_desktop' / 'assets'), 'seneca_desktop/assets'),
           (str(base / 'LICENSE.md'), '.'),(str(base / 'NOTICE.txt'), '.'),
           (str(base / 'THIRD_PARTY_LICENSES'), 'THIRD_PARTY_LICENSES')] +
          cloud_data + copy_metadata('keyring') + copy_metadata('PySide6') + copy_metadata('matplotlib') +
          copy_metadata('mistune') + copy_metadata('pylatexenc') + copy_metadata('pypdf') + copy_metadata('defusedxml') + copy_metadata('cryptography') + copy_metadata('cffi') + copy_metadata('pycparser') + copy_metadata('tzdata') + collect_data_files('tzdata'),
    hiddenimports=collect_submodules('tzdata'), hookspath=[], hooksconfig={"matplotlib": {"backends": ["Agg"]}}, runtime_hooks=[],
    excludes=['seneca_desktop.dev_main', 'seneca_desktop.smoke', 'seneca_desktop.soak',
              'unittest', 'pytest', 'tkinter', 'IPython', 'PySide6.QtCharts', 'PySide6.QtDataVisualization',
              'PySide6.QtVirtualKeyboard', 'PySide6.QtBluetooth', 'PySide6.QtPositioning',
              'PySide6.QtPdf', 'PySide6.QtPdfWidgets', 'PySide6.QtSensors', 'PySide6.QtSql',
              'PySide6.QtTest', 'PySide6.QtWebEngineQuick', 'PySide6.QtWebSockets'],
    noarchive=False,
)
def tests_only(name):
    pieces = name.replace('\\','/').replace('/', '.').split('.')
    return any(piece in {'tests', 'test', 'smoke', 'soak', 'dev_main'}
               or piece.endswith('_smoke') for piece in pieces)


def locale_allowed(name):
    path = name.replace('\\', '/')
    file = path.rsplit('/', 1)[-1]
    if '/qtwebengine_locales/' in path.lower():
        return file in {'en-US.pak', 'en-GB.pak'}
    if '/translations/' in path.lower() and file.endswith('.qm'):
        return file.endswith(('_en.qm', '_en_US.qm', '_en_GB.qm'))
    return True


a.pure = [row for row in a.pure if not tests_only(row[0])]
a.datas = [row for row in a.datas if not tests_only(row[0]) and locale_allowed(row[0])]
a.binaries = [row for row in a.binaries if locale_allowed(row[0])]
assert not any(tests_only(row[0]) for row in a.pure + a.datas), 'Developer tests reached the release.'
telemetry = os.environ.get('SENECA_TELEMETRY_URL', '')
if telemetry:
    from urllib.parse import urlsplit
    endpoint = urlsplit(telemetry)
    assert endpoint.scheme == 'https' and endpoint.hostname and not endpoint.username and not endpoint.password
    assert endpoint.port in (None, 443) and not endpoint.query and not endpoint.fragment
    config = Path(workpath) / 'release_config.json'
    import json
    config.write_text(json.dumps({'telemetry_url': telemetry}), encoding='utf-8')
    a.datas.append(('seneca_desktop/release_config.json', str(config), 'DATA'))

pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name='Seneca',
          debug=False, bootloader_ignore_signals=False, strip=False, upx=False,
          console=False, disable_windowed_traceback=False,
          icon=str(base / ('installer/Seneca.icns' if mac else 'seneca_desktop/assets/seneca.ico')),
          version=None if mac else str(base / 'installer' / 'version_info.txt'))
coll = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, name='Seneca')
if mac:
    from seneca_desktop import __version__
    app = BUNDLE(coll, name='Seneca.app', icon=str(base/'installer/Seneca.icns'),
        bundle_identifier='org.senecaproject.Seneca',
        info_plist={'CFBundleShortVersionString':__version__.split('-')[0], 'CFBundleVersion':__version__.split('-')[0],
            'SenecaReleaseVersion':__version__,
            'CFBundleURLTypes':[{'CFBundleURLName':'Seneca sign-in','CFBundleURLSchemes':['seneca-study']}],
            'NSHighResolutionCapable':True, 'LSMinimumSystemVersion':'14.0',
            'NSMicrophoneUsageDescription':'Seneca records only while you hold the microphone button. You review recordings before transcription.',
            'NSPrincipalClass':'NSApplication'})
