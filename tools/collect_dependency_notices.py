"""Copy installed runtime dependency notices into a standalone distribution."""
from importlib.metadata import distribution,PackageNotFoundError
from pathlib import Path
import shutil,sys,json

PACKAGES=['PySide6','PySide6-Essentials','PySide6-Addons','shiboken6','matplotlib',
          'mistune','pylatexenc','numpy','pillow','contourpy','cycler','fonttools',
          'kiwisolver','packaging','pyparsing','python-dateutil','six','tzdata','pypdf','defusedxml','cryptography','cffi','pycparser']

def collect(target):
    target=Path(target);target.mkdir(parents=True,exist_ok=True);records=[]
    for name in PACKAGES:
        try:dist=distribution(name)
        except PackageNotFoundError:continue
        copied=[]
        for entry in dist.files or []:
            parts=entry.parts
            if '..' in parts or not any(p.endswith(('.dist-info','.egg-info')) for p in parts):continue
            if not any(word in entry.name.lower() for word in ['license','copying','notice']):continue
            source=Path(dist.locate_file(entry))
            if not source.is_file():continue
            # Preserve metadata-relative subdirectories to avoid license-name collisions.
            index=next(i for i,p in enumerate(parts) if p.endswith(('.dist-info','.egg-info')))
            relative=Path(*parts[index+1:]);destination=target/name/relative
            destination.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(source,destination);copied.append(relative.as_posix())
        records.append({'name':name,'version':dist.version,'notices':copied})
    if sys.platform=='darwin':
        import subprocess
        prefix=Path(subprocess.check_output(['/usr/bin/env','brew','--prefix','openssl@3'],text=True).strip())
        license=prefix/'LICENSE.txt'
        if not license.is_file():raise RuntimeError('OpenSSL license is required for the Mac distribution.')
        destination=target/'OpenSSL';destination.mkdir(exist_ok=True);shutil.copyfile(license,destination/'LICENSE.txt')
        records.append({'name':'OpenSSL','version':'3.x (build host dependency)','notices':['LICENSE.txt']})
    (target/'runtime-dependencies.json').write_text(json.dumps(records,indent=2)+'\n',encoding='utf-8')
    return records

if __name__=='__main__':
    if len(sys.argv)!=2:raise SystemExit('Usage: collect_dependency_notices.py OUTPUT_DIRECTORY')
    print('Collected notices for',len(collect(sys.argv[1])),'installed runtime packages.')
