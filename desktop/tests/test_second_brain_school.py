import json,tempfile,unittest
from pathlib import Path
from copy import deepcopy
from datetime import datetime,timedelta,timezone
from seneca_desktop.workspace_core import Workspace,key
from seneca_desktop.brain_core import new_note,update_note,resolve_link,backlinks,add_relationship,graph_edges,clean_canvas,timeline
from seneca_desktop.school_core import manual_class,import_ics,meetings,catch_up_plan,apply_plan,aware
from seneca_desktop.backup_core import encode,decode,merge
from seneca_desktop.exchange_files import read_selected,write_new

class SecondBrainSchoolTests(unittest.TestCase):
    def fixture(self):
        w=Workspace();s=w.add_subject('Biology');t=w.add_topic(s['id'],'Cells');return w,s,t
    def test_wikilinks_backlinks_prefer_course_and_never_guess_ambiguous_titles(self):
        w,s,t=self.fixture();a=new_note(w.data,'Division','See [[Cells]]',s['id']);b=new_note(w.data,'Cells','Body',s['id']);other=w.add_subject('Chemistry');c=new_note(w.data,'Cells','Other course',other['id'])
        self.assertEqual(resolve_link(w.data['brain_notes'],'cells',s['id'])['id'],b['id']);self.assertIsNone(resolve_link(w.data['brain_notes'],'Cells'))
        self.assertEqual([n['id'] for n in backlinks(w.data,b['id'])],[a['id']]);self.assertEqual(backlinks(w.data,c['id']),[])
    def test_original_student_text_and_ai_interpretations_stay_separate(self):
        w,s,t=self.fixture();n=new_note(w.data,'Note','ORIGINAL',s['id']);n['interpretations']=[{'id':key(),'body':'AI INTERPRETATION','when':n['created_at'],'chat':key(),'label':'Tutor response'}]
        update_note(w.data,n,'Note','REVISED',['biology']);self.assertEqual(n['original']['body'],'ORIGINAL');self.assertEqual(n['revisions'][0]['body'],'ORIGINAL');self.assertNotIn('AI INTERPRETATION',n['body']);self.assertEqual(n['interpretations'][0]['body'],'AI INTERPRETATION')
        events=timeline(w.data);self.assertTrue(any(e[1]=='AI interpretation attached' for e in events));self.assertTrue(any(e[1]=='Your note' for e in events))
    def test_prerequisites_reject_cycles_and_self_links(self):
        w,s,t=self.fixture();a=new_note(w.data,'A',subject=s['id']);b=new_note(w.data,'B',subject=s['id']);add_relationship(w.data,a['id'],b['id'],'prerequisite')
        with self.assertRaises(ValueError):add_relationship(w.data,b['id'],a['id'],'prerequisite')
        with self.assertRaises(ValueError):add_relationship(w.data,a['id'],a['id'],'related')
        self.assertEqual(len(graph_edges(w.data)),1)
        w.data['knowledge_links'].append({'id':key(),'from_id':b['id'],'to_id':a['id'],'kind':'prerequisite'})
        with self.assertRaises(ValueError):encode({'workspace':w.data})
    def canvas(self):return {'nodes':[{'id':'a','type':'text','text':'[[Cells]]','x':0,'y':0,'width':240,'height':160},{'id':'b','type':'link','url':'https://example.invalid','x':300,'y':0,'width':240,'height':160}],'edges':[{'id':'edge','fromNode':'a','toNode':'b','label':'related','toEnd':'arrow'}]}
    def test_canvas_roundtrip_keeps_inert_references_and_rejects_invalid_edges_and_coordinates(self):
        c=clean_canvas(self.canvas());self.assertEqual(c['nodes'][1]['url'],'https://example.invalid');self.assertEqual(clean_canvas(json.loads(json.dumps(c))),c)
        bad=self.canvas();bad['edges'][0]['toNode']='missing'
        with self.assertRaises(ValueError):clean_canvas(bad)
        bad=self.canvas();bad['nodes'][0]['x']=float('nan')
        with self.assertRaises(ValueError):clean_canvas(bad)
        bad=self.canvas();bad['nodes'][0]['type']='script'
        with self.assertRaises(ValueError):clean_canvas(bad)
    def test_exchange_files_are_bounded_explicit_and_never_overwrite_or_follow_links(self):
        with tempfile.TemporaryDirectory() as root:
            p=Path(root)/'board.canvas';write_new(str(p),json.dumps(self.canvas()),{'.canvas'});self.assertEqual(clean_canvas(json.loads(read_selected(str(p),{'.canvas'}))),clean_canvas(self.canvas()))
            with self.assertRaises(ValueError):write_new(str(p),'replacement',{'.canvas'})
            with self.assertRaises(ValueError):read_selected(str(p),{'.canvas'},10)
            link=Path(root)/'linked.canvas'
            try:link.symlink_to(p)
            except OSError:return
            with self.assertRaises((ValueError,OSError)):read_selected(str(link),{'.canvas'})
    def ics(self,fields):return 'BEGIN:VCALENDAR\nVERSION:2.0\nBEGIN:VEVENT\n'+fields+'\nEND:VEVENT\nEND:VCALENDAR'
    def test_weekly_calendar_import_preserves_dst_and_excluded_dates(self):
        raw=self.ics('UID:class1\nSUMMARY:Biology\nDTSTART;TZID=America/New_York:20261026T090000\nDTEND;TZID=America/New_York:20261026T100000\nRRULE:FREQ=WEEKLY;BYDAY=MO;COUNT=3\nEXDATE;TZID=America/New_York:20261102T090000')
        rows,warnings=import_ics(raw,datetime(2026,10,25,tzinfo=timezone.utc),4);self.assertEqual(warnings,[]);self.assertEqual(len(rows[0]['meetings']),2)
        first,last=rows[0]['meetings'];self.assertEqual(aware(first['start']).astimezone(timezone.utc).hour,13);self.assertEqual(aware(last['start']).astimezone(timezone.utc).hour,14)
    def test_calendar_honors_week_start_and_daily_weekday_filters(self):
        raw=self.ics('SUMMARY:Biweekly\nDTSTART:20261115T090000Z\nDTEND:20261115T100000Z\nRRULE:FREQ=WEEKLY;INTERVAL=2;WKST=SU;BYDAY=SU,MO;COUNT=4')
        rows,warnings=import_ics(raw,datetime(2026,11,14,tzinfo=timezone.utc),4);self.assertEqual(warnings,[]);self.assertEqual([aware(m['start']).astimezone(timezone.utc).day for m in rows[0]['meetings']],[15,16,29,30])
        raw=self.ics('SUMMARY:Daily weekdays\nDTSTART:20261116T090000Z\nDTEND:20261116T100000Z\nRRULE:FREQ=DAILY;BYDAY=MO,WE,FR;COUNT=3')
        rows,warnings=import_ics(raw,datetime(2026,11,14,tzinfo=timezone.utc),2);self.assertEqual(warnings,[]);self.assertEqual([aware(m['start']).astimezone(timezone.utc).day for m in rows[0]['meetings']],[16,18,20])
    def test_unsupported_calendar_events_are_reported_without_invented_occurrences(self):
        rows,warnings=import_ics(self.ics('SUMMARY:Monthly\nDTSTART:20261117T090000Z\nDTEND:20261117T100000Z\nRRULE:FREQ=MONTHLY'),datetime(2026,11,16,tzinfo=timezone.utc));self.assertEqual(rows,[]);self.assertIn('daily/weekly',warnings[0])
        rows,warnings=import_ics(self.ics('SUMMARY:All day\nDTSTART;VALUE=DATE:20261117\nDTEND;VALUE=DATE:20261118'),datetime(2026,11,16,tzinfo=timezone.utc));self.assertEqual(rows,[]);self.assertIn('All-day',warnings[0])
    def test_manual_class_has_bounded_real_dates(self):
        c=manual_class('History',None,0,'09:00','10:00','2026-11-16','2026-11-30');self.assertEqual(len(c['meetings']),3)
        with self.assertRaises(ValueError):manual_class('History',None,0,'10:00','09:00','2026-11-16','2026-11-30')
    def test_catch_up_avoids_classes_and_deadlines_and_reports_capacity_without_mutating_tasks(self):
        w,s,t=self.fixture();now=datetime(2026,11,17,15,tzinfo=timezone.utc);task=w.add_task('Read',datetime(2026,11,17,18,tzinfo=timezone.utc).isoformat(),180,s['id'],t['id']);w.data['school_preferences']={'available_from':'16:00','available_until':'19:00'}
        # Construct device-local intervals to keep the test independent of host timezone.
        local=now.astimezone();start=local.replace(hour=16,minute=30);end=start+timedelta(hours=1);w.data['school_classes']=[{'id':key(),'name':'Class','subject':s['id'],'meetings':[{'start':start.isoformat(),'end':end.isoformat()}]}]
        task['due']=local.replace(hour=18,minute=0).isoformat();before=deepcopy(w.data['tasks']);plan=catch_up_plan(w.data,now,1,180)
        self.assertEqual(w.data['tasks'],before);self.assertTrue(plan['unplaced']);self.assertTrue(plan['blocks'])
        for b in plan['blocks']:
            a=aware(b['start']);z=aware(b['end']);self.assertTrue(z<=start-timedelta(minutes=10) or a>=end+timedelta(minutes=10));self.assertLessEqual(z,aware(task['due']))
        apply_plan(w.data,plan);self.assertEqual(w.data['tasks'],before)
    def test_changed_deadlines_invalidate_a_preview_and_late_work_is_labeled(self):
        w,s,t=self.fixture();now=datetime.now().astimezone().replace(hour=8,minute=0,second=0,microsecond=0);task=w.add_task('Work',(now+timedelta(days=1)).isoformat(),30);plan=catch_up_plan(w.data,now);task['due']=(now+timedelta(days=2)).isoformat()
        with self.assertRaises(ValueError):apply_plan(w.data,plan)
        task['due']=(now-timedelta(days=1)).isoformat();plan=catch_up_plan(w.data,now);self.assertTrue(plan['blocks']);self.assertTrue(all(b['late'] for b in plan['blocks']))
    def test_backup_merge_remaps_note_source_graph_board_calendar_and_task_links(self):
        w,s,t=self.fixture();a=new_note(w.data,'A','See [[B]]',s['id'],t['id']);b=new_note(w.data,'B','ORIGINAL',s['id']);add_relationship(w.data,a['id'],t['id'],'related');c=self.canvas();now=a['created_at'];w.data['brain_boards']=[{'id':key(),'title':'Board','subject':s['id'],'topic':None,'created_at':now,'updated_at':now,**c}]
        w.data['school_classes']=[manual_class('Biology',s['id'],0,'09:00','10:00','2026-11-16','2026-11-30')];task=w.add_task('Assignment','2027-01-01T12:00:00+00:00',30,s['id'],t['id']);w.data['school_preferences']={'available_from':'09:00','available_until':'18:00','daily_minutes':60,'quiet_during_class':True}
        w.data['school_captures']=[{'id':key(),'note':a['id'],'title':'Capture','when':now,'subject':s['id'],'topic':None,'clicked':'ORIGINAL','unclear':'?','next':'Review'}]
        original={'workspace':w.data,'connection':{'api_key':'SECRET-NOT-EXPORTED'}};raw=encode(original);self.assertNotIn(b'SECRET-NOT-EXPORTED',raw);copy=merge(original,decode(raw))['workspace']
        self.assertEqual(len(copy['brain_notes']),4);self.assertEqual(copy['brain_notes'][2]['body'],'See [[B]]');self.assertNotEqual(copy['brain_notes'][2]['subject'],s['id']);self.assertEqual(copy['knowledge_links'][-1]['from_id'],copy['brain_notes'][2]['id']);self.assertEqual(copy['school_captures'][-1]['note'],copy['brain_notes'][2]['id'])
        board=copy['brain_boards'][-1];self.assertNotEqual(board['nodes'][0]['id'],'a');self.assertEqual(board['edges'][0]['fromNode'],board['nodes'][0]['id']);self.assertEqual(copy['school_classes'][-1]['subject'],copy['subjects'][-1]['id'])
    def test_unfinished_drafts_survive_backup_and_merge_without_replacing_current_work(self):
        w,s,t=self.fixture();n=new_note(w.data,'Note','saved',s['id']);w.data['brain_editor_draft']={'note':n['id'],'title':'','body':'UNFINISHED','tags':'raw'};w.data['school_capture_draft']={'subject':s['id'],'topic':None,'clicked':'CAPTURE DRAFT','unclear':'','next':''}
        original={'workspace':w.data};restored=decode(encode(original));merged=merge(original,restored)['workspace'];self.assertEqual(merged['brain_editor_draft']['body'],'UNFINISHED');self.assertEqual(merged['school_capture_draft']['clicked'],'CAPTURE DRAFT');self.assertTrue(any(n['body']=='UNFINISHED' for n in merged['brain_notes']));self.assertTrue(any('CAPTURE DRAFT' in n['body'] for n in merged['brain_notes']))
