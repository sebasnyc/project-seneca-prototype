import unittest,json
from datetime import datetime,timezone,timedelta
from seneca_desktop.workspace_core import Workspace
from seneca_desktop.daily_core import review_queue,parse_syllabus,import_syllabus

class DailyTests(unittest.TestCase):
    def test_due_dates_miss_relearning_daily_goal_and_restore(self):
        w=Workspace();d=w.add_deck('Powers','quiz',[{'question':'2²?','choices':['2','4'],'answer':1}]*3)
        now=datetime(2026,11,17,12,tzinfo=timezone.utc)
        self.assertEqual(len(review_queue(w.data,now,2)),2)
        w.attempt(d['id'],0,1,now);w.attempt(d['id'],1,0,now)
        self.assertEqual(review_queue(w.data,now,2),[])
        self.assertEqual(review_queue(w.data,now+timedelta(minutes=11),2),[])
        self.assertFalse(review_queue(w.data,now+timedelta(days=1),2)[0]['new'])
        self.assertEqual(review_queue(w.data,now+timedelta(hours=1),2),[])
        restored=Workspace(w.data);next_day=review_queue(restored.data,now+timedelta(days=1,minutes=12),2)
        self.assertEqual({r['index'] for r in next_day},{0,1})
        self.assertEqual(w.xp,20)
        w.attempt(d['id'],0,1,now+timedelta(days=1))
        self.assertEqual(datetime.fromisoformat(w.data['reviews'][d['id']+':0']['due']),now+timedelta(days=4))
    def test_legacy_attempts_schedule_without_creating_activity(self):
        w=Workspace();d=w.add_deck('Cards','flashcards',[{'front':'Q','back':'A'}]);now=datetime(2026,11,17,tzinfo=timezone.utc)
        w.data['attempts']=[{'deck':d['id'],'item':0,'when':now.isoformat(),'match':False}]
        self.assertEqual(review_queue(w.data,now),[])
        self.assertEqual(len(review_queue(w.data,now+timedelta(days=1))),1);self.assertEqual(w.xp,0)
    def test_syllabus_ambiguous_dates_stay_unscheduled_and_validation_is_atomic(self):
        raw=json.dumps({'subject':'Biology','topics':['Cells'],'assignments':[{'name':'Essay','due':None,'minutes':60,'topic':'Cells'},{'name':'Lab','due':'2026-12-02T17:00:00-05:00','minutes':30,'topic':None}]})
        plan=parse_syllabus(raw);w=Workspace();s=import_syllabus(w,plan)
        self.assertEqual(len(w.data['tasks']),1);self.assertEqual(len(s['unscheduled']),1);self.assertEqual(w.xp,0);self.assertEqual(w.progress(s['id']),0)
        old=json.dumps(w.data)
        for bad in ['2026-12-02','next week',True]:
            plan['assignments'][0]['due']=bad
            with self.assertRaises(ValueError):import_syllabus(w,plan)
            self.assertEqual(json.dumps(w.data),old)
