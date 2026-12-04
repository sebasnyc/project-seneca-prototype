"""Meaningful boundaries for the combined student update; no real providers."""
import json,tempfile,unittest
from pathlib import Path
from datetime import datetime,timezone
from types import SimpleNamespace
from seneca_desktop.backup_crypto import encrypt,decrypt
from seneca_desktop.course_core import delete_scope,undo_delete,weekly_summary,study_pack
from seneca_desktop.workspace_core import Workspace,key
from seneca_desktop.privacy import scrub,protect_turn,enforce_text,enforce_audio
from seneca_desktop.tutor_core import ProviderConfig,Conversation
from seneca_desktop.crash_core import CrashStore,report,issue_body
from seneca_desktop.daily_extras import search_local,quiet_hours
from seneca_desktop.scratch_canvas import clean_strokes

class StudentUpdateTests(unittest.TestCase):
    def test_study_template_preserves_an_existing_unsent_draft(self):
        from seneca_desktop.classes_page import ClassesPage
        drafts=['My unfinished reasoning'];editor=SimpleNamespace(toPlainText=lambda:drafts[-1],setPlainText=drafts.append)
        study=SimpleNamespace(input=editor,conversation=SimpleNamespace(pending=None))
        owner=SimpleNamespace(workspace_view=SimpleNamespace(study_topic=lambda:True),ensure_study=lambda:study,open_quick_chat=lambda:None)
        view=SimpleNamespace(record=lambda:{'name':'Algebra'},sync_workspace=lambda:None,owner=owner,embedded=False)
        ClassesPage.template(view,'Quiz me');self.assertIn('My unfinished reasoning',drafts[-1]);self.assertIn('Quiz me about Algebra',drafts[-1])
    def test_cancelled_practice_preview_preserves_selected_sources(self):
        from unittest.mock import patch
        from seneca_desktop.study_request import StudyRequest
        from seneca_desktop.study_window import RequestPreview
        from seneca_desktop.document_core import Excerpt
        from PySide6.QtWidgets import QDialog
        excerpts=[Excerpt('S1 p.1','a'*32,'notes.txt',1,'Page 1','Email person@example.org')]
        config=ProviderConfig('cloud','https://example.com/v1','fixture','fixture-secret-key')
        messages=[]
        class Preview:
            def __init__(self,config,turn,parent):messages.extend(turn.messages)
            def exec(self):return QDialog.DialogCode.Rejected
        owner=SimpleNamespace(profile=None,study=SimpleNamespace(config=config),transport=SimpleNamespace(reply=None),prompt=SimpleNamespace(toPlainText=lambda:'Create practice'),excerpts=excerpts,mode='Explain',submitted_excerpts=[],status=SimpleNamespace(setText=lambda _:None))
        with patch('seneca_desktop.study_window.RequestPreview',Preview):StudyRequest.generate(owner)
        self.assertIn('person@example.org',excerpts[0].text)
        self.assertNotIn('person@example.org',' '.join(m['content'] for m in messages))
        self.assertEqual(owner.submitted_excerpts,[])
    def test_authenticated_backups_randomized_and_refuse_wrong_password_tampering_kdf(self):
        raw=b'PRIVATE STUDY CONTENT';password='A long private password'
        a=encrypt(raw,password);b=encrypt(raw,password);self.assertNotEqual(a,b);self.assertNotIn(raw,a);self.assertEqual(decrypt(a,password),raw)
        with self.assertRaises(ValueError):decrypt(a,'different password')
        d=json.loads(a);d['ciphertext']=d['ciphertext'][:-4]+'AAAA'
        with self.assertRaises(ValueError):decrypt(json.dumps(d).encode(),password)
        d=json.loads(a);d['kdf']='scrypt-n999999999-r8-p1'
        with self.assertRaises(ValueError):decrypt(json.dumps(d).encode(),password)
        with self.assertRaises(ValueError):encrypt(raw,'short')
    def test_privacy_redaction_preserves_raw_history_and_blocks_actual_cloud_payload(self):
        key='gsk_SecretFixtureKey12345';profile=SimpleNamespace(data={'private_terms':['Private Student'],'youtube_key':'YoutubeSecretKeyFixture'})
        owner=SimpleNamespace(profile=profile);config=ProviderConfig('cloud','https://example.com/v1','fixture',key)
        c=Conversation();turn=c.prepare('Private Student email person@example.org password=abcdef '+key,'Explain');safe,kinds=protect_turn(config,turn,owner)
        self.assertIn('person@example.org',turn.prompt);self.assertNotIn('person@example.org',safe.messages[-1]['content']);self.assertNotIn(key,safe.messages[-1]['content'])
        enforce_text(config,safe.messages[-1]['content'],owner)
        with self.assertRaises(ValueError):enforce_text(config,turn.prompt,owner)
        with self.assertRaises(ValueError):enforce_audio(config,owner)
        profile.data['cloud_audio_allowed']=True;enforce_audio(config,owner)
        profile.data['local_only_ai']=True
        with self.assertRaises(ValueError):protect_turn(config,turn,owner)
        with self.assertRaises(ValueError):enforce_audio(config,owner)
    def test_course_deletion_keeps_unfiled_material_and_undo_preserves_new_work(self):
        w=Workspace();s=w.add_subject('Algebra');t=w.add_topic(s['id'],'Powers');w.data['resources']=[{'id':key(),'subject':s['id'],'topic':t['id'],'video':'dQw4w9WgXcQ','title':'Example'}]
        operation=delete_scope(w,s['id'],t['id']);self.assertFalse(s['topics']);self.assertIsNone(w.data['resources'][0]['topic'])
        w.add_topic(s['id'],'Fractions');undo_delete(w,operation);self.assertEqual(len(s['topics']),2);self.assertEqual(w.data['resources'][0]['topic'],t['id'])
        operation=delete_scope(w,s['id']);self.assertFalse(w.data['subjects']);self.assertIsNone(w.data['resources'][0]['subject']);undo_delete(w,operation);self.assertEqual(w.data['resources'][0]['subject'],s['id'])
    def test_weekly_summary_uses_real_dates_and_separates_activity_from_mastery(self):
        now=datetime(2026,11,17,12,tzinfo=timezone.utc)
        data={'sessions':[{'when':now.isoformat(),'minutes':25},{'when':'2025-01-01T12:00:00+00:00','minutes':90}], 'tasks':[{'done':True},{'done':True,'completed_at':now.isoformat()}]}
        summary=weekly_summary(data,now);self.assertEqual(summary['focus_minutes'],25);self.assertEqual(summary['assignments_completed'],1);self.assertIn('separate from mastery',summary['note'])
    def test_shared_pack_omits_private_notes_and_progress_and_local_search_ignores_keys(self):
        w=Workspace();s=w.add_subject('Physics');t=w.add_topic(s['id'],'Waves');s['scratchpad']='PRIVATE';t.update(notes='PRIVATE',checkpoint='PRIVATE',drawing=[[[.1,.2]]],done=[0],confidence=4)
        data=study_pack(w,s['id']);self.assertNotIn('PRIVATE',json.dumps(data));self.assertFalse(data['workspace']['subjects'][0]['topics'][0]['done']);self.assertNotIn('drawing',data['workspace']['subjects'][0]['topics'][0])
        self.assertEqual(search_local({'workspace':w.data,'connection':{'api_key':'UNIQUE SECRET'}},'UNIQUE'),[])
        self.assertEqual(len(search_local({'workspace':w.data},'PRIVATE')),2)
    def test_quiet_hours_and_drawing_bounds(self):
        data={'quiet_hours_enabled':True,'quiet_hours_start':22,'quiet_hours_end':8}
        self.assertTrue(quiet_hours(data,23));self.assertTrue(quiet_hours(data,7));self.assertFalse(quiet_hours(data,12))
        self.assertEqual(clean_strokes([[[.1,.2],[1,0]]]),[[[.1,.2],[1,0]]])
        with self.assertRaises(ValueError):clean_strokes([[[float('nan'),.2]]])
        with self.assertRaises(ValueError):clean_strokes([[[2,0]]])
    def test_crash_reports_never_store_exception_values_and_keep_only_bounded_allowlisted_fields(self):
        with tempfile.TemporaryDirectory() as d:
            try:raise ValueError('PRIVATE error person@example.org password=secret')
            except ValueError as e:r=report('python_main',type(e),e.__traceback__)
            store=CrashStore(Path(d));store.save([r]);raw=store.path.read_text();self.assertNotIn('PRIVATE',raw);self.assertNotIn('person@example.org',raw);self.assertNotIn(str(Path(d)),raw)
            self.assertEqual(store.load()[0]['error'],'ValueError')
            body=issue_body(r,'Email person@example.org');self.assertNotIn('person@example.org',body)
