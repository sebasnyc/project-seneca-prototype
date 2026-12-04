"""Declare the real minimum OS required by bundled Mach-O dependencies."""
from pathlib import Path
import plistlib,sys
from macholib.MachO import MachO

def audit(bundle):
    bundle=Path(bundle);highest=(14,0,0);count=0
    magic={b'\xcf\xfa\xed\xfe',b'\xfe\xed\xfa\xcf',b'\xce\xfa\xed\xfe',b'\xfe\xed\xfa\xce',b'\xca\xfe\xba\xbe',b'\xbe\xba\xfe\xca'}
    for p in bundle.rglob('*'):
        if p.is_symlink() or not p.is_file():continue
        with p.open('rb') as stream:prefix=stream.read(4)
        if prefix not in magic:continue
        count+=1
        for header in MachO(str(p)).headers:
            for command,detail,_ in header.commands:
                value=detail.minos if command.cmd==0x32 and detail.platform==1 else detail.version if command.cmd==0x24 else None
                if value is not None:highest=max(highest,(value>>16,(value>>8)&255,value&255))
    assert count>10,'Expected the complete bundled native runtime.'
    version='.'.join(str(n) for n in highest)
    path=bundle/'Contents/Info.plist';info=plistlib.loads(path.read_bytes());info['LSMinimumSystemVersion']=version;path.write_bytes(plistlib.dumps(info))
    print('Audited',count,'native files; minimum macOS:',version)
    return version

if __name__=='__main__':audit(sys.argv[1])
