import json,unittest
from datetime import datetime,timedelta,timezone
from seneca_desktop.workspace_core import Workspace,parse_practice
from seneca_desktop.chat_history import ChatLibrary


class WorkspaceTests(unittest.TestCase):
    def test_topic_activity_xp_is_not_mastery_and_cannot_repeat_award(self):
        w=Workspace();subject=w.add_subject('Biology');topic=w.add_topic(subject['id'],'Cell division')
        w.mission(subject['id'],topic['id'],0,True);self.assertEqual(w.progress(subject['id']),33);self.assertEqual(w.xp,10)
        w.mission(subject['id'],topic['id'],0,False);w.mission(subject['id'],topic['id'],0,True)
        self.assertEqual(w.xp,10);self.assertEqual(topic['confidence'],0);self.assertNotIn('mastered',topic)
        restored=Workspace(w.data);self.assertEqual(restored.progress(subject['id']),33)
    def test_deadlines_and_budget_make_bounded_real_focus_blocks(self):
        w=Workspace();now=datetime.now(timezone.utc)
        later=w.add_task('Later',(now+timedelta(days=3)).isoformat(),100)
        sooner=w.add_task('Soon',(now+timedelta(days=1)).isoformat(),28)
        plan=w.daily_plan(51);self.assertEqual(plan[0]['task'],sooner['id']);self.assertEqual(sum(p['minutes'] for p in plan),51)
        self.assertEqual([p['minutes'] for p in plan[:2]],[25,3]);self.assertFalse(sooner['done'])
        sooner['done']=True;self.assertTrue(all(p['task']==later['id'] for p in w.daily_plan(50)))
        with self.assertRaises(ValueError):w.add_task('x','2026-11-17T12:00:00',60)
    def test_reviewed_and_unreviewed_practice_are_distinct(self):
        w=Workspace();s=w.add_subject('Algebra');t=w.add_topic(s['id'],'Powers')
        raw=json.dumps({'kind':'quiz','items':[{'question':'2²?','choices':['2','4'],'answer':1,'explanation':'2 times 2.'}]})
        kind,items=parse_practice(raw);deck=w.add_deck('Powers',kind,items,s['id'],t['id'],False)
        event=w.attempt(deck['id'],0,1);self.assertTrue(event['match']);self.assertFalse(event['key_reviewed']);self.assertEqual(event['topic'],t['id'])
        self.assertEqual(w.xp,10);w.attempt(deck['id'],0,0);self.assertEqual(w.xp,10)
        self.assertEqual(w.progress(s['id']),0);self.assertEqual(t['confidence'],0)
        with self.assertRaises(ValueError):parse_practice('{"kind":"quiz","items":[{"question":"x","choices":["a","b"],"answer":true}]}')
        with self.assertRaises(ValueError):parse_practice('```python\nrun_this()\n```')
    def test_named_library_migrates_without_copying_credentials(self):
        data={'study':{'provider':{'api_key':'FIXTURE-SECRET'},'draft':'Unsent','messages':[{'role':'user','content':'Q'},{'role':'assistant','content':'A'}],'entries':[['YOU','Q'],['SENECA','A']]}}
        library=ChatLibrary(data);original=library.active
        self.assertEqual(library.current['state']['draft'],'Unsent');self.assertNotIn('FIXTURE-SECRET',json.dumps(library.export()))
        second=library.create('Chemistry');library.save({'draft':'Different draft','provider':{'api_key':'NEVER-COPY'}})
        self.assertEqual(library.select(original)['draft'],'Unsent');library.rename(original,'History')
        self.assertNotIn('NEVER-COPY',json.dumps(library.export()))
        library.delete(original);self.assertEqual(library.active,second['id']);self.assertEqual(library.current['state']['draft'],'Different draft')

    def test_source_labels_survive_removal_and_restore_without_reuse(self):
        w=Workspace();first=w.add_document({'id':'one'});second=w.add_document({'id':'two'})
        w.data['documents'].remove(first);restored=Workspace(w.data)
        self.assertEqual(restored.data['documents'][0]['citation_id'],2)
        self.assertEqual(restored.add_document({'id':'three'})['citation_id'],3)
        repaired=Workspace({'documents':[{'citation_id':2},{'citation_id':2},{'citation_id':True},{}]})
        ids=[d['citation_id'] for d in repaired.data['documents']]
        self.assertEqual(len(ids),len(set(ids)));self.assertTrue(all(type(i) is int and i>0 for i in ids))
