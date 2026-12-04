"""Create a manifested source bundle, excluding environments, logs and caches."""
from pathlib import Path
import sys,zipfile
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from seneca_desktop import __version__
from seneca_desktop.release_core import create_manifest,package_files,MANIFEST,verify_manifest
OUTPUT=ROOT.parent/f'Seneca-Student-Prototype-v{__version__.rsplit(".",1)[0]}-Source.zip'
create_manifest(ROOT,__version__)
result=verify_manifest(ROOT)
if result['status']!='passed':raise RuntimeError('Source manifest failed verification.')
with zipfile.ZipFile(OUTPUT,'w',zipfile.ZIP_DEFLATED) as archive:
    for name,path in [*package_files(ROOT),(MANIFEST,ROOT/MANIFEST)]:archive.write(path,Path('Seneca-Student-Prototype-v'+__version__.rsplit('.',1)[0])/name)
print(OUTPUT)
