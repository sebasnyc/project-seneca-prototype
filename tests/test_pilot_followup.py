import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from seneca_desktop.backup_core import decode, encode, read_backup
from seneca_desktop.pilot_core import (
    EMPTY_REVISION,apply_deadline,csl_references,deadline_changes,deadline_rows,
    exam_seed,fingerprint,grade_exam,publish_sync,sync_heads,
)
from seneca_desktop.workspace_core import Workspace, key


class PilotTests(unittest.TestCase):
    def test_exam_prioritizes_unattempted_questions_and_records_once(self):
        now=datetime(2026,11,18,18,tzinfo=timezone.utc)
        model=Workspace()
        section=model.add_subject('Biology')
        deck=model.add_deck('Cell cycle','quiz',[
            {'question':'One?','choices':['A','B'],'answer':0},
            {'question':'Two?','choices':['A','B'],'answer':1},
        ],section['id'],verified=True)
        model.attempt(deck['id'],0,0,now)
        exam=exam_seed(model.data,section['id'],15,2,now)
        self.assertEqual(exam['questions'][0]['item'],1)
        self.assertEqual(datetime.fromisoformat(exam['expires'])-now,timedelta(minutes=15))
        exam['questions'][0]['choice']=1
        self.assertEqual(grade_exam(exam,model,now)['key_matches'],1)
        self.assertEqual(grade_exam(exam,model,now)['items'],2)
        self.assertEqual(len(model.data['attempts']),2)
        model.data['mock_exams']=[exam]
        self.assertEqual(decode(encode({'workspace':model.data}))['workspace']['mock_exams'][0],exam)

    def test_deadline_inbox_previews_changes_by_uid_and_ignores_general_removal(self):
        model=Workspace()
        def snapshot(stamp='20261201T180000Z',status=''):
            return ('BEGIN:VCALENDAR\nBEGIN:VTODO\nUID:course-7\nSUMMARY:Read article\nDUE:'+stamp+'\n'+status
                    +'END:VTODO\nEND:VCALENDAR')
        rows,ignored=deadline_rows(snapshot(),'Biology Canvas')
        self.assertEqual(ignored,0)
        changes=deadline_changes(model.data,rows)
        self.assertEqual(changes[0]['change'],'New')
        apply_deadline(model,changes[0],None)
        self.assertFalse(deadline_changes(model.data,rows))
        rows,_=deadline_rows(snapshot('20261203T180000Z'),'Biology Canvas')
        changes=deadline_changes(model.data,rows)
        self.assertEqual(changes[0]['change'],'Updated')
        self.assertIn('12-01',model.data['tasks'][0]['due'])
        apply_deadline(model,changes[0],None)
        self.assertIn('12-03',model.data['tasks'][0]['due'])
        rows,_=deadline_rows(snapshot(status='STATUS:CANCELLED\n'),'Biology Canvas')
        apply_deadline(model,deadline_changes(model.data,rows)[0],None)
        self.assertFalse(model.daily_plan())
        self.assertEqual(len(model.data['tasks']),1)

    def test_reference_import_limits_metadata_and_validates_doi(self):
        value=csl_references(json.dumps([{'title':'A study','author':[{'given':'Ada','family':'Jones'}],
                    'issued':{'date-parts':[[2020]]},'DOI':'https://doi.org/10.1020/TEST'}, {'title':'Other','DOI':'https://untrusted.example'}]))
        self.assertEqual(value[0]['authors'],'Ada Jones')
        self.assertEqual(value[0]['doi'],'10.1020/TEST')
        self.assertEqual(value[0]['year'],2020)
        self.assertEqual(value[1]['doi'],'')

    def test_sync_revisions_keep_credentials_local_check_password_and_preserve_heads(self):
        password='Local private test only'
        with TemporaryDirectory() as directory:
            model=Workspace()
            model.add_subject('Study owned by student')
            profile={'workspace':model.data,'tutor':{'api_key':'TEST-NEVER-SHARED'}}
            first=publish_sync(directory,profile,password,EMPTY_REVISION)
            path=sync_heads(directory)[0][1]
            self.assertNotIn(b'Study owned by student',path.read_bytes())
            self.assertNotIn(b'TEST-NEVER-SHARED',path.read_bytes())
            self.assertEqual(read_backup(str(path),password)['workspace']['subjects'][0]['name'],'Study owned by student')
            with self.assertRaises(ValueError):
                publish_sync(directory,profile,'Wrong Password 1',first)
            other=key()
            sibling=path.parent/f'Seneca-sync-{other}-{EMPTY_REVISION}.seneca-backup'
            sibling.write_bytes(path.read_bytes())
            with self.assertRaises(ValueError):
                publish_sync(directory,profile,password,first)
            merged=publish_sync(directory,profile,password,first,[other])
            self.assertEqual([rev for rev,_ in sync_heads(directory)],[merged])
            self.assertEqual(len(tuple(Path(directory).glob('*.seneca-backup'))),3)

    def test_touching_chat_timestamp_does_not_create_sync_conflict(self):
        record={'id':key(),'title':'A chat','updated':'2026-11-18T18:00:00+00:00','state':{'draft':'Thinking'}}
        profile={'chat_library':{'active':record['id'],'records':[record]}}
        digest=fingerprint(profile)
        record['updated']='2026-11-18T18:03:00+00:00'
        self.assertEqual(fingerprint(profile),digest)
        record['state']['draft']='An important change'
        self.assertNotEqual(fingerprint(profile),digest)
