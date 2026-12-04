import unittest,json,tempfile
from pathlib import Path
from datetime import datetime,timezone
from seneca_desktop.workspace_core import Workspace
from seneca_desktop.chat_history import ChatLibrary
from seneca_desktop.backup_core import encode,decode,merge,read_backup,write_backup

class BackupTests(unittest.TestCase):
    def fixture(self):
        w=Workspace();s=w.add_subject('Biology');t=w.add_topic(s['id'],'Cells');w.mission(s['id'],t['id'],0,True)
        w.add_task('Lab','2026-12-03T17:00:00+00:00',60,s['id'],t['id'])
        d=w.add_document({'id':'d'*32,'name':'notes.md','kind':'md','sha256':'a'*64,'total_pages':1,'pages':[{'number':1,'label':'Page 1','text':'Cells divide.'}],'subject':s['id'],'topic':t['id']})
        deck=w.add_deck('Cells','flashcards',[{'front':'What divides?','back':'Cells [S1 p.1]'}],s['id'],t['id']);w.attempt(deck['id'],0,True)
        library=ChatLibrary();library.save({'messages':[{'role':'user','content':'Q'},{'role':'assistant','content':'A [S1 p.1]'}],'draft':'DRAFT','mode':'Explain','entries':[['YOU','Q'],['SENECA','A [S1 p.1]']],'source_ids':[d['id']],'provider':{'api_key':'NEVER-EXPORT'}})
        return {'workspace':w.data,'chat_library':library.export(),'note_draft':'NOTE','fish_audio':{'api_key':'FISH-SECRET'},'transcription':{'api_key':'VOICE-SECRET'},'connection':{'api_key':'TUTOR-SECRET'},'study':{'provider':{'api_key':'LEGACY-SECRET'}}}
    def test_excludes_credentials_and_roundtrip_merges_separate_ids_and_sources(self):
        original=self.fixture();raw=encode(original)
        for secret in (b'NEVER-EXPORT',b'FISH-SECRET',b'VOICE-SECRET',b'TUTOR-SECRET',b'LEGACY-SECRET'):self.assertNotIn(secret,raw)
        restored=decode(raw);merged=merge(original,restored)
        self.assertEqual(original['connection'],merged['connection']);self.assertEqual(len(original['workspace']['subjects']),1);self.assertEqual(len(merged['workspace']['subjects']),2)
        self.assertEqual([d['citation_id'] for d in merged['workspace']['documents']],[1,2])
        old,new=merged['workspace']['documents'];self.assertNotEqual(old['id'],new['id'])
        record=merged['chat_library']['records'][1];self.assertEqual(record['state']['source_ids'],[new['id']]);self.assertEqual(record['state']['messages'],original['chat_library']['records'][0]['state']['messages'])
        self.assertEqual(len(merged['workspace']['reviews']),2);self.assertEqual(merged['chat_library']['active'],original['chat_library']['active'])
    def test_invalid_shape_version_and_dates_do_not_mutate_original(self):
        original=self.fixture();before=json.dumps(original)
        for raw in (b'{}',b'{"format":"seneca-study-backup","schema":999}',b'['*2000):
            with self.assertRaises(ValueError):decode(raw)
        d=decode(encode(original));d['workspace']['tasks'][0]['due']='yesterday'
        with self.assertRaises(ValueError):merge(original,d)
        self.assertEqual(json.dumps(original),before)
    def test_no_clobber_links_bounded_read_and_valid_export(self):
        raw=encode(self.fixture())
        with tempfile.TemporaryDirectory() as temp:
            p=Path(temp)/'study.seneca-backup';write_backup(str(p),raw);self.assertEqual(read_backup(str(p)),decode(raw))
            with self.assertRaises(ValueError):write_backup(str(p),b'other')
            self.assertEqual(p.read_bytes(),raw)
            link=Path(temp)/'link.seneca-backup'
            try:link.symlink_to(p)
            except OSError:return
            with self.assertRaises((OSError,ValueError)):read_backup(str(link))

    def test_unscheduled_topic_ids_and_unsupported_citations_stay_distinct(self):
        from seneca_desktop.daily_core import parse_syllabus,import_syllabus
        original=self.fixture();w=Workspace(original['workspace'])
        course=import_syllabus(w,{'subject':'History','topics':['War'],'assignments':[{'name':'Essay','due':None,'minutes':60,'topic':'War'}]})
        course['topics'][0]['name']='Conflict';original['workspace']=w.data
        record=original['chat_library']['records'][0];record['state']['messages'][1]['content']+=' [S99 p.1]'
        imported=decode(encode(original));merged=merge(original,imported)
        restored_course=merged['workspace']['subjects'][-1]
        self.assertEqual(restored_course['unscheduled'][0]['topic'],restored_course['topics'][0]['id'])
        self.assertIn('[S99 p.1]',merged['chat_library']['records'][1]['state']['messages'][1]['content'])
        imported['chat_library']['records'][0]['title']=''
        with self.assertRaises(ValueError):merge(original,imported)

    def test_remapping_never_changes_checksums_or_plain_identifier_examples(self):
        original=self.fixture();original['workspace']['documents'][0]['id']='a'*32
        original['chat_library']['records'][0]['state']['source_ids']=['a'*32]
        original['chat_library']['records'][0]['state']['messages'][0]['content']='a'*32
        merged=merge(original,decode(encode(original)))
        self.assertEqual(merged['workspace']['documents'][-1]['sha256'],'a'*64)
        self.assertEqual(merged['chat_library']['records'][1]['state']['messages'][0]['content'],'a'*32)

    def test_source_snapshot_quotes_and_names_remain_exact_during_merge(self):
        original=self.fixture();document=original['workspace']['documents'][0]
        document['pages'][0]['text']='Original note mentions [S1 p.1] literally.'
        document['name']='S1 p.1 notes.md'
        merged=merge(original,decode(encode(original)))
        self.assertEqual(merged['workspace']['documents'][-1]['pages'],document['pages'])
        self.assertEqual(merged['workspace']['documents'][-1]['name'],document['name'])
