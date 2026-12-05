"""Package-local integrity checks. Never reads user files or makes network calls."""
import hashlib,json,stat
from pathlib import Path,PurePosixPath

NOTICE="Required Notice: Copyright 2026 Sebastian Canales (https://github.com/sebasnyc)\nRequired Notice: Anyone who uses Seneca's code, art, animations or any of its other assets must credit the Seneca project (https://github.com/sebasnyc/project-seneca). Seneca's original art is by Sebastian Canales, who holds the rights to that artwork. Parts made by others keep their own licences, listed in THIRD_PARTY_LICENSES.\n"
REQUIRED={'seneca_desktop/update_smoke.py','seneca_desktop/profile_smoke.py','seneca_desktop/profile.py','seneca_desktop/saved_state.py','seneca_desktop/update_core.py','seneca_desktop/updater.py','seneca_desktop/windows_identity.py','seneca_desktop/update_window.py','.gitattributes','tools/collect_dependency_notices.py','scripts/windows/build-installer-windows.cmd','seneca_desktop/assets/seneca.png','seneca_desktop/assets/seneca.ico','seneca_desktop/package_smoke.py','installer/Seneca.iss','installer/version_info.txt','installer/INSTALLER_NOTICE.txt','docs/packaging/PACKAGED_RELEASE_NOTES.md','tools/portable_readme.py','tools/check_windows_package.ps1','tools/test_windows_installer.ps1','docs/packaging/WINDOWS_PACKAGING.md','seneca_desktop/math_render.py','THIRD_PARTY_LICENSES/Matplotlib-LICENSE.txt','THIRD_PARTY_LICENSES/DejaVu-LICENSE.txt','THIRD_PARTY_LICENSES/STIX-LICENSE.txt','seneca_desktop/response_format.py','seneca_desktop/conversation_view.py','THIRD_PARTY_LICENSES/Mistune-LICENSE.txt','THIRD_PARTY_LICENSES/pylatexenc-LICENSE.txt','docs/guides/OPENROUTER_GUIDE.md','websrc/cyber_details.js','seneca_desktop/theme.py','seneca_desktop/assets/interface/check.svg','seneca_desktop/assets/interface/up.svg','seneca_desktop/assets/interface/down.svg','seneca_desktop/assets/fonts/Oxanium.ttf','THIRD_PARTY_LICENSES/Oxanium-OFL.txt','seneca_desktop/assets/fonts/AtkinsonHyperlegibleNext.ttf','THIRD_PARTY_LICENSES/AtkinsonHyperlegibleNext-OFL.txt','seneca_desktop/assets/fonts/JetBrainsMono-Regular.ttf','seneca_desktop/assets/fonts/JetBrainsMono-SemiBold.ttf','THIRD_PARTY_LICENSES/JetBrainsMono-OFL.txt','seneca_desktop/ui/style.py','seneca_desktop/ui/tokens.py','seneca_desktop/ui/typography.py','seneca_desktop/ui/components.py','LICENSE.md','NOTICE.txt','seneca_desktop/web/index.html','seneca_desktop/web/desktop.bundle.js','seneca_desktop/web/models/seneca.glb','seneca_desktop/assets/seneca.svg'}
REQUIRED.update({'THIRD_PARTY_LICENSES/pypdf-LICENSE.txt', 'seneca_desktop/study_request.py', 'seneca_desktop/fish_window.py', 'seneca_desktop/system_wave.py', 'THIRD_PARTY_LICENSES/defusedxml-LICENSE.txt', 'seneca_desktop/audio_output.py', 'seneca_desktop/windows_tools.py', 'seneca_desktop/workspace_smoke.py', 'seneca_desktop/document_window.py', 'seneca_desktop/fish_audio.py', 'seneca_desktop/workspace_core.py', 'seneca_desktop/speech_router.py', 'seneca_desktop/workspace_window.py', 'seneca_desktop/document_core.py', 'seneca_desktop/security_core.py', 'seneca_desktop/startup.py', 'seneca_desktop/quick_chat.py', 'seneca_desktop/onboarding.py', 'seneca_desktop/connection_window.py', 'seneca_desktop/chat_history.py', 'seneca_desktop/security_window.py'})
REQUIRED.update({'seneca_desktop/daily_core.py','seneca_desktop/today_page.py','seneca_desktop/backup_core.py','seneca_desktop/backup_window.py','seneca_desktop/global_help.py','seneca_desktop/syllabus_window.py'})
REQUIRED.update({'seneca_desktop/'+n+'.py' for n in ['backup_crypto','course_core','classes_page','crash_core','crash_window','daily_extras','scratch_canvas','privacy','privacy_window','video_core','video_window','support_smoke']})
REQUIRED.update({'THIRD_PARTY_LICENSES/cryptography-LICENSE','THIRD_PARTY_LICENSES/cryptography-LICENSE.APACHE','THIRD_PARTY_LICENSES/cryptography-LICENSE.BSD','THIRD_PARTY_LICENSES/cffi-LICENSE','THIRD_PARTY_LICENSES/pycparser-LICENSE'})
REQUIRED.update({'seneca_desktop/'+n+'.py' for n in ['brain_core','notes_page','board_window','school_core','calendar_page','personal_window','exchange_files','school_smoke']})
REQUIRED.update({'THIRD_PARTY_LICENSES/JSON-Canvas-FORMAT-NOTICE.txt','THIRD_PARTY_LICENSES/tzdata-LICENSE','THIRD_PARTY_LICENSES/tzdata-LICENSE_APACHE'})
REQUIRED.update({'seneca_desktop/'+name+'.py' for name in (
    'app_commands','engineering_core','engineering_window','graph_layout','group_core','group_window','learning_core','learning_window',
    'open_practice','practice_review','screen_context','teach_window','document_ocr','pilot_core','pilot_window','map_view')})
REQUIRED.update({'docs/planning/RESEARCH_BASIS.md', 'seneca_desktop/tutor_guidance.py',
                 'seneca_desktop/tutor_cards.py', 'seneca_desktop/practice_learning.py',
                 'seneca_desktop/source_evidence.py'})
REQUIRED.update({'docs/guides/SECOND_BRAIN.md', 'THIRD_PARTY_LICENSES/Notebook-Web-LICENSES.txt',
                 'THIRD_PARTY_LICENSES/KaTeX-Fonts-OFL.txt',
                 'seneca_desktop/notebook_core.py', 'seneca_desktop/notebook_editor.py',
                 'seneca_desktop/notebook_sync.py', 'seneca_desktop/constellation.py',
                 'seneca_desktop/web/notebook/index.html', 'seneca_desktop/web/notebook/notebook.js',
                 'seneca_desktop/web/notebook/notebook.css'})
REQUIRED.update({'seneca_desktop/opportunity_core.py', 'seneca_desktop/opportunity_page.py',
                 'seneca_desktop/account_client.py', 'seneca_desktop/account_controller.py',
                 'seneca_desktop/sync_store.py', 'seneca_desktop/companion_hud.py',
                 'seneca_desktop/fsrs.py', 'seneca_desktop/phone_sync.py',
                 'seneca_desktop/citations_bib.py', 'seneca_desktop/quizzes_page.py'})
SKIP={'.venv','node_modules','__pycache__','.git','build','dist','.next','.vercel','.temp','.branches'}
MANIFEST='RELEASE_MANIFEST.json'

def package_files(root):
    for p in sorted(root.rglob('*')):
        rel=p.relative_to(root)
        if rel.parts[:2]==('installer','output'):continue
        if not p.is_file() or p.is_symlink() or any(c in SKIP for c in rel.parts):continue
        if p.name.startswith(('.env', 'profile.sqlite3', 'cloud.sqlite3')) and p.name != '.env.example':
            continue
        if p.name in {'profile.dat','profile.bak'} or p.suffix in {'.pem','.key'}:
            continue
        if p.name==MANIFEST or p.suffix in {'.pyc','.log'} or p.name=='core' or p.name.startswith('core.'):continue
        yield rel.as_posix(),p

def create_manifest(root,version):
    records={name:{'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for name,p in package_files(root)}
    if not REQUIRED.issubset(records):raise ValueError('Required release files are missing.')
    if (root/'NOTICE.txt').read_bytes()!=NOTICE.encode('utf-8'):raise ValueError('The required copyright notice must be preserved exactly.')
    data={'schema':1,'version':version,'purpose':'Unsigned local integrity inventory, not proof of publisher authenticity','files':records}
    (root/MANIFEST).write_text(json.dumps(data,indent=2)+'\n');return data

def verify_manifest(root):
    root=Path(root).resolve();issues=[]
    try:
        if (root/MANIFEST).is_symlink():raise ValueError()
        if (root/MANIFEST).stat().st_size>1024*1024:raise ValueError()
        raw=(root/MANIFEST).read_bytes()
        if len(raw)>1024*1024:raise ValueError()
        data=json.loads(raw);records=data['files']
        if data.get('schema')!=1 or not isinstance(records,dict) or not 1<=len(records)<=1000:raise ValueError()
    except (OSError,ValueError,KeyError,TypeError):return {'status':'unavailable','checked':0,'issues':['missing_or_invalid_manifest']}
    if not REQUIRED.issubset(records):issues.append('required_files_missing_from_manifest')
    checked=0;total=0
    for name,record in records.items():
        rel=PurePosixPath(name)
        if rel.is_absolute() or not rel.parts or any(p in {'..','.'} for p in rel.parts) or '\\' in name or ':' in name:
            issues.append('unsafe_manifest_path');continue
        p=root.joinpath(*rel.parts)
        if any(root.joinpath(*rel.parts[:i]).is_symlink() for i in range(1,len(rel.parts)+1)):
            issues.append('linked_package_file');continue
        try:
            if not p.resolve().is_relative_to(root):raise ValueError()
            info=p.stat()
            if not stat.S_ISREG(info.st_mode):issues.append('nonregular_package_file');continue
            size=info.st_size;total+=size
            if size>16*1024*1024 or total>64*1024*1024:issues.append('package_size_limit');break
            if not isinstance(record,dict) or size!=record.get('bytes') or hashlib.sha256(p.read_bytes()).hexdigest()!=record.get('sha256'):issues.append('changed_file:'+name)
            checked+=1
        except (OSError,ValueError):issues.append('missing_or_unreadable_file:'+name)
    try:
        if (root/'NOTICE.txt').is_symlink() or (root/'NOTICE.txt').stat().st_size!=len(NOTICE.encode()) or (root/'NOTICE.txt').read_bytes()!=NOTICE.encode():issues.append('copyright_notice_changed')
    except OSError:issues.append('copyright_notice_missing')
    return {'status':'passed' if not issues else 'failed','checked':checked,'issues':issues}
