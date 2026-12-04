"""Archive an already-tested app; include binary provenance without source."""
import hashlib,json,os,platform,shutil,subprocess,plistlib
from pathlib import Path
from seneca_desktop import __version__
from tools.portable_readme import write_readme

def main():
    assert platform.system()=='Darwin'
    arch=platform.machine();assert arch in {'arm64','x86_64'}
    minimum=plistlib.loads(Path('dist/Seneca.app/Contents/Info.plist').read_bytes())['LSMinimumSystemVersion']
    dist=Path('dist');stage=dist/'mac-release';stage.mkdir(exist_ok=True)
    subprocess.run(['/usr/bin/ditto','dist/Seneca.app',str(stage/'Seneca.app')],check=True)
    for name in ['LICENSE.md','NOTICE.txt']:shutil.copy(name,stage/name)
    write_readme(stage/'README.txt', 'macos', arch=arch, minimum=minimum)
    info={'version':__version__,'commit':os.environ['GITHUB_SHA'],'platform':'macOS','minimum_macos':minimum,'architecture':arch,'bundle_id':'org.senecaproject.Seneca','developer_id_signed':False,'notarized':False,'manual_replacement':True,'physical_mac_acceptance':'pending'}
    (stage/'build-info.json').write_text(json.dumps(info,indent=2)+'\n')
    name=f'Seneca-{__version__}-macOS-{arch}.zip'
    subprocess.run(['/usr/bin/ditto','-c','-k','--sequesterRsrc',str(stage),str(dist/name)],check=True)
    digest=hashlib.file_digest((dist/name).open('rb'),'sha256').hexdigest()
    print(name,digest)

if __name__=='__main__':main()
