"""Combined second-brain/school-day QA. All student/provider data are explicit fixtures."""
import json,sys,tempfile,time,traceback
from pathlib import Path
from datetime import datetime,timedelta,timezone
from unittest.mock import patch
from PySide6.QtCore import QObject,QPoint,QPointF,QTimer,Qt
from PySide6.QtWidgets import QApplication,QDialog,QDialogButtonBox,QInputDialog,QLineEdit,QPlainTextEdit
from . import __version__
from .saved_state import SavedState
from .profile import WindowsProtection
from .workspace_smoke import FixtureProtection

class SchoolSmoke(QObject):
    def __init__(self,window,output):
        super().__init__(window);self.window=window;self.output=Path(output);self.started=time.monotonic();self.timer=QTimer(self);self.timer.setInterval(150);self.timer.timeout.connect(self.poll);self.done=False
        self.report={'version':__version__,'frozen':bool(getattr(sys,'frozen',False)),'checks':[],'backend':'Disposable local school/note/calendar/provider fixtures; no real API, account, microphone or measured study time'}
    def start(self):self.timer.start()
    def mark(self,text):self.report['checks'].append(text)
    def poll(self):
        if self.done:return
        if not self.window.ready and time.monotonic()-self.started<90:return
        self.done=True;self.timer.stop();w=self.window
        try:
            assert w.ready
            with tempfile.TemporaryDirectory(prefix='SenecaSchoolQA-') as temp,patch('PySide6.QtNetwork.QNetworkAccessManager.post',side_effect=AssertionError('Unexpected provider call')),patch('PySide6.QtNetwork.QNetworkAccessManager.get',side_effect=AssertionError('Unexpected internet lookup')):
                protection=WindowsProtection() if sys.platform=='win32' else FixtureProtection();w.profile=SavedState(root=temp,protection=protection);w.workspace_model=None;model=w.workspace();s=model.add_subject('Biology · LOCAL QA');t=model.add_topic(s['id'],'Cell cycle')
                from .workspace_core import key
                from .brain_core import new_note,backlinks,clean_canvas,stamp
                a=new_note(model.data,'Division','ORIGINAL STUDENT FIXTURE: see [[Cells]]',s['id']);b=new_note(model.data,'Cells','A local idea.',s['id'],t['id']);w.open_brain(s['id']);brain=w.brain;brain.open_note(b['id']);assert any('Division' in brain.links.item(i).text() for i in range(brain.links.count()))
                brain.body.setPlainText('REVISED STUDENT FIXTURE');assert brain.save();assert b['original']['body']=='A local idea.'
                brain.title.clear();brain.body.setPlainText('UNFINISHED NOTE DRAFT');assert not brain.save();assert w.save_all();reload=SavedState(root=temp,protection=protection);assert reload.data['workspace']['brain_note_drafts'][b['id']]['body']=='UNFINISHED NOTE DRAFT';brain.title.setText('Cells');assert brain.save()
                self.mark('native linked notes/backlinks preserve original words and an invalid-title unfinished draft through actual protected reload')
                study=w.ensure_study();study.input.setPlainText('EXISTING UNSENT DRAFT');old_chat=study.library.active;brain.ask();assert study.library.select(old_chat)['draft']=='EXISTING UNSENT DRAFT';study.library.select(next(r['id'] for r in study.library.records if r['state'].get('brain_note_id')==b['id']));assert 'UNFINISHED NOTE DRAFT' in study.input.toPlainText() and study.transport.reply is None
                turn=study.conversation.prepare('LOCAL PROTOCOL FIXTURE','Explain');study.conversation.begin(turn);study.success(turn.token,'AI INTERPRETATION FIXTURE · not a real model response')
                def approve():
                    dialog=QApplication.activeModalWidget();buttons=dialog.findChild(QDialogButtonBox);buttons.button(QDialogButtonBox.StandardButton.Save).click()
                QTimer.singleShot(30,approve);brain.attach_ai();assert b['body']=='UNFINISHED NOTE DRAFT' and b['interpretations'][0]['body'].startswith('AI INTERPRETATION')
                self.mark('Ask opens an unsent note-scoped conversation and keeps the previous draft without a provider request; reviewed tutor interpretations are stored separately from student notes')
                now=stamp();board={'id':key(),'title':'Local study board','subject':s['id'],'topic':None,'created_at':now,'updated_at':now,'nodes':[],'edges':[]};model.data.setdefault('brain_boards',[]).append(board);brain.show_board(board);bw=brain.board_window
                with patch.object(QInputDialog,'getMultiLineText',return_value=('First idea',True)):bw.add()
                with patch.object(QInputDialog,'getMultiLineText',return_value=('Second idea',True)):bw.add()
                for card in bw.cards.values():card.setSelected(True)
                QTimer.singleShot(30,approve);bw.connect_cards();assert len(board['nodes'])==2 and len(board['edges'])==1
                bw.undo();assert not board['edges'];canvas=clean_canvas(board)
                from .exchange_files import write_new,read_selected
                path=Path(temp)/'study.canvas';write_new(str(path),json.dumps(canvas),{'.canvas'});assert clean_canvas(json.loads(read_selected(str(path),{'.canvas'})))==canvas
                from PySide6.QtWidgets import QGraphicsTextItem
                labels=[item for item in bw.scene.items() if isinstance(item,QGraphicsTextItem)]
                assert len(labels)==2 and all(item.defaultTextColor().name()=='#49391e' for item in labels)
                brain.tabs.setCurrentIndex(2)
                assert a['id'] in brain.map.position and b['id'] in brain.map.adjacent[a['id']]
                self.mark('native board card creation, directional connection and Undo work; actual JSON Canvas file roundtrips without opening links')
                from .school_core import import_ics,catch_up_plan,apply_plan
                ics='BEGIN:VCALENDAR\nBEGIN:VEVENT\nSUMMARY:DST FIXTURE\nDTSTART;TZID=America/New_York:20261026T090000\nDTEND;TZID=America/New_York:20261026T100000\nRRULE:FREQ=WEEKLY;COUNT=3\nEND:VEVENT\nEND:VCALENDAR'
                rows,warnings=import_ics(ics,datetime(2026,10,25,tzinfo=timezone.utc),4);assert not warnings and len(rows[0]['meetings'])==3
                self.mark('frozen/source timezone database resolves a weekly New York calendar across daylight saving; dates are explicit local fixtures')
                now_dt=datetime.now().astimezone();model.data['school_classes']=[{'id':key(),'name':'CURRENT CLASS FIXTURE','subject':s['id'],'topic':None,'meetings':[{'start':(now_dt-timedelta(minutes=1)).isoformat(),'end':(now_dt+timedelta(minutes=20)).isoformat()}]}];model.data['school_preferences']={'available_from':'00:00','available_until':'23:55','daily_minutes':90,'quiet_during_class':True};w.refresh_class_quiet();assert w.class_quiet
                model.data['school_classes'][0]['meetings'][0]['end']=(now_dt-timedelta(seconds=1)).isoformat();model.data['school_classes'][0]['meetings'][0]['start']=(now_dt-timedelta(minutes=20)).isoformat();w.refresh_class_quiet();assert not w.class_quiet
                w.open_school();school=w.school;school.capture_course.setCurrentIndex(school.capture_course.findData(s['id']));school.clicked.setPlainText('WHAT CLICKED FIXTURE');school.unclear.setPlainText('A question');school.next.setPlainText('Review the diagram');school.save_capture();assert model.data['school_captures'] and any('WHAT CLICKED FIXTURE' in n['body'] for n in model.data['brain_notes'])
                task=model.add_task('LOCAL DEADLINE FIXTURE',(now_dt+timedelta(days=2)).isoformat(),30,s['id'],t['id']);school.refresh();school.set_stage(task['id'],'Working');assert task['stage']=='Working';other=model.add_task('OTHER BOARD SELECTION FIXTURE',(now_dt+timedelta(days=3)).isoformat(),10,s['id']);school.refresh();school.mode.setCurrentIndex(1)
                first=school.columns[0].item(0);school.columns[0].setCurrentItem(first);school.choose_assignment(first,school.columns[0]);working=school.columns[1].item(0);school.columns[1].setCurrentItem(working);school.choose_assignment(working,school.columns[1]);assert school.selected_task()==task['id']
                school.mode.setCurrentIndex(2);school.calendar_day();original_due=task['due']
                plan=catch_up_plan(model.data,days=2,daily_minutes=90);apply_plan(model.data,plan);assert task['due']==original_due;school.refresh();school.blocks.setCurrentRow(0);school.start_block();assert w.focus_task and w.focus_task.get('school_block');study.focus.clock.started=None;study.focus.clock.left=0;w.record_focus();assert model.data['school_blocks'][0]['done']
                self.mark('native check-in becomes a dated note; assignment checklist/board/calendar share status; reviewed plan preserves deadlines; synthetic completion updates the assigned block; class quiet boundaries work')
                # Verify the redesigned entry points with today’s synthetic timetable.
                noon=now_dt.replace(hour=12,minute=0,second=0,microsecond=0)
                model.data['school_classes'].append({
                    'id':key(),'name':'Biology seminar','subject':s['id'],'topic':t['id'],
                    'meetings':[{'start':noon.isoformat(),'end':(noon+timedelta(minutes=50)).isoformat()}],
                })
                school.refresh()
                at_noon=next(row for row in range(school.week_table.rowCount()) if school.week_table.verticalHeaderItem(row).text()=='12:00')
                assert 'Biology seminar' in school.week_table.item(at_noon,noon.weekday()).text()
                assert school.week_table.horizontalHeaderItem(noon.weekday()).text().startswith('Today')
                assert school.week_table.today==now_dt.date()
                free_column=(noon.weekday()+1)%7
                with patch.object(QInputDialog,'getItem',return_value=('Class',True)) as chooser,patch.object(school,'add_class') as add_class,patch.object(school,'meeting_menu') as meeting_menu:
                    school.week_table.cellClicked.emit(at_noon,noon.weekday())
                    chooser.assert_not_called()
                    meeting_menu.assert_called_once()
                    school.week_table.cellClicked.emit(at_noon,free_column)
                    assert chooser.call_args.args[1]=='Add class or study block'
                    slot=add_class.call_args.kwargs['slot']
                    assert slot.hour==12 and slot.weekday()==free_column
                with patch.object(QInputDialog,'getItem',return_value=('Study block',True)),patch.object(school,'add_study_block') as add_block:
                    school.week_table.cellClicked.emit(at_noon,free_column)
                    add_block.assert_called_once_with(slot)
                self.mark('the current calendar column is marked Today; a click routes empty slots to the selected form with the exact date and hour')
                first_week=school.week_title.text()
                school.move_week(1)
                assert school.week_title.text()!=first_week
                assert school.week_table.today is None
                school.move_week(0)
                assert school.week_title.text()==first_week
                brain.tabs.setCurrentIndex(2)
                brain.refresh_views()
                brain.map_focus.setCurrentIndex(brain.map_focus.findData(a['id']))
                brain.map_depth.setCurrentIndex(1)
                assert b['id'] in brain.map.position
                w.open_brain(s['id'])
                brain.tabs.setCurrentIndex(0)
                assert brain.current==b['id']
                brain.map_focus.setCurrentIndex(brain.map_focus.findData(a['id']))
                brain.tabs.setCurrentIndex(2)
                assert brain.map_focus.currentData()==a['id']
                from PySide6.QtTest import QTest
                QTest.qWait(70)
                brain.map.fit_nodes()
                point=brain.map.canvas_point(b['id']).toPoint()
                assert brain.map.rect().contains(point)
                QTest.mouseClick(brain.map,Qt.MouseButton.LeftButton,pos=point)
                QTest.qWait(70)
                assert brain.map_focus.currentData()==b['id']
                brain.open_map_selection()
                assert brain.current==b['id'] and brain.tabs.currentIndex()==0
                brain.open_note(a['id'])
                previous_epoch = brain.body.epoch
                brain.open_note_graph()
                assert brain.map_depth.currentData() == 1 and brain.map.chosen == a['id']
                assert b['id'] in brain.map.position
                brain.open_map_selection()
                assert brain.body.epoch == previous_epoch

                def choose_note():
                    dialog = QApplication.activeModalWidget()
                    query = dialog.findChild(QLineEdit)
                    query.setText('cells biology')
                    QTest.keyClick(query, Qt.Key.Key_Return)

                QTimer.singleShot(45, choose_note)
                brain.quick_switch()
                assert brain.current == b['id']
                brain.note_back.click()
                assert brain.current == a['id']
                brain.note_forward.click()
                assert brain.current == b['id']
                self.mark('local graph opens for the current note, and the title switcher and history navigate notes without resetting the current editor on a roundtrip')

                brain.tabs.setCurrentIndex(2)
                brain.map_depth.setCurrentIndex(0)
                graph = brain.map
                graph.fit_nodes()
                star = graph.canvas_point(b['id']).toPoint()
                target = star + QPoint(35, 32)
                original_camera = graph.offset
                QTest.mousePress(graph, Qt.MouseButton.LeftButton, pos=star)
                QTest.mouseMove(graph, target, 20)
                QTest.mouseRelease(graph, Qt.MouseButton.LeftButton, pos=target)
                assert graph.offset == original_camera and graph.hit(target) == b['id']
                assert w.profile.flush()
                reloaded = SavedState(root=temp, protection=protection)
                position = list(graph.manual_positions[b['id']])
                assert reloaded.data['notebook_graph_positions'][s['id']][b['id']] == position
                brain.tabs.setCurrentIndex(0)
                brain.tabs.setCurrentIndex(2)
                assert graph.manual_positions[b['id']] == position
                QTest.qWait(60)
                center = graph.rect().center()
                delta = QPoint(30, 22)
                pan_origin = graph.offset
                QTest.mousePress(graph, Qt.MouseButton.MiddleButton, pos=center)
                QTest.mouseMove(graph, center + delta, 30)
                QTest.qWait(40)
                QTest.mouseRelease(graph, Qt.MouseButton.MiddleButton, pos=center + delta)
                assert graph.offset == pan_origin + QPointF(delta)
                assert graph.manual_positions[b['id']] == position
                graph.restore_positions(b['id'])
                assert s['id'] not in w.profile.data['notebook_graph_positions']
                self.mark('dragging individual stars updates their links and saved positions; panning and restoring positions do not edit notes')
                brain.open_note(b['id'])
                brain.title.setText('Cell Foundations')
                assert brain.save()
                brain.open_note(a['id'])
                assert any(brain.links.item(i).text()=='→ Cell Foundations' for i in range(brain.links.count()))
                brain.title.clear();brain.body.setPlainText('UNFINISHED FIRST')
                brain.open_note(b['id'])
                brain.title.clear();brain.body.setPlainText('UNFINISHED SECOND')
                brain.open_note(a['id'])
                assert brain.body.toPlainText()=='UNFINISHED FIRST'
                drafts=model.data['brain_note_drafts']
                assert drafts[a['id']]['body']=='UNFINISHED FIRST' and drafts[b['id']]['body']=='UNFINISHED SECOND'
                assert w.save_all()
                draft_reload=SavedState(root=temp,protection=protection).data['workspace']['brain_note_drafts']
                assert draft_reload[a['id']]['body']=='UNFINISHED FIRST' and draft_reload[b['id']]['body']=='UNFINISHED SECOND'
                brain.title.setText('Division');brain.body.setPlainText(a['body']);assert brain.save()
                brain.open_note(b['id'])
                brain.title.setText('Cell Foundations');brain.body.setPlainText(b['body']);assert brain.save()
                with patch.object(QInputDialog,'getItem',side_effect=lambda parent,title,prompt,choices,**_: (next(c for c in choices if 'Division' in c),True)):
                    brain.link_note()
                assert '[[Division]]' in b['body'] and b in backlinks(model.data,a['id'])
                self.mark('clicking the graph opens the actual note, renamed notes keep incoming links, and multiple unfinished drafts survive switching')
                self.mark('weekly timetable shows dated classes and navigates weeks; focused note map shows the connected note')

                from .practice_review import PracticeSources,PracticeReview
                sources=PracticeSources(model.data,s['id'],t['id'],'Cell cycle',set(),b['id'],brain)
                sources.passage.setPlainText('LOCAL WEB EXCERPT FIXTURE. Cell division follows DNA replication.')
                sources.confirm()
                assert len(sources.excerpts)==2 and sources.excerpts[1].document==b['id']
                review=PracticeReview('quiz',[{'question':'LOCAL FIXTURE','choices':['Choice A','Choice B'],'answer':0,'explanation':'Fixture'}],sources.excerpts,brain)
                review.entries[0][2].setCurrentIndex(1)
                review.checked.setChecked(True)
                review.confirm()
                title,questions,checked=review.validated
                assert checked and questions[0]['answer']==1
                from dataclasses import asdict
                model.add_deck(title,'quiz',questions,s['id'],t['id'],checked,[asdict(e) for e in sources.excerpts])
                self.mark('practice accepts an explicitly selected note and a pasted web excerpt; the corrected answer and source snapshots save locally')

                from .screen_context import ScreenContext
                from PySide6.QtGui import QColor,QPixmap
                class TestDisplay:
                    def grabWindow(self,_):
                        pixmap=QPixmap(80,40)
                        pixmap.fill(QColor('#73ab91'))
                        return pixmap
                capture=ScreenContext(brain)
                capture.screens=[TestDisplay()]
                QTimer.singleShot(50,capture.snapshot)
                def review_capture():
                    if capture.preview.image:
                        capture.extracted.setPlainText('Reviewed screen fixture')
                        capture.finish()
                    else:
                        capture.reject()
                QTimer.singleShot(900,review_capture)
                assert capture.exec()==QDialog.DialogCode.Accepted
                assert capture.result_text=='Reviewed screen fixture' and capture.preview.image is None
                self.mark('one-time modal screen context stays open for review and discards its snapshot after accepting text')


                w.open_teach()
                teach=w.teach
                teach.course.setCurrentIndex(teach.course.findData(s['id']))
                teach.topic.setCurrentIndex(teach.topic.findData(t['id']))
                teach.question.setText('Why do chromosomes get copied before division?')
                teach.explanation.setPlainText('ORIGINAL EXPLANATION FIXTURE')
                teach.save_revision()
                note=teach.saved_note()
                assert note and 'ORIGINAL EXPLANATION FIXTURE' in note['original']['body']
                teach.explanation.setPlainText('REVISED EXPLANATION FIXTURE')
                teach.save_revision()
                assert teach.saved_note()['id']==note['id'] and note['revisions']
                from PySide6.QtTest import QTest
                home=w.home
                assert home.windowFlags() & Qt.WindowType.WindowMinimizeButtonHint
                home.showMinimized()
                QTest.qWait(450 if sys.platform=='darwin' else 60)
                w.open_teach()
                for _ in range(30):
                    if not home.isMinimized() and teach.isVisible():break
                    QTest.qWait(50)
                assert w.home is home and not home.isMinimized() and teach.isVisible()
                assert teach.explanation.toPlainText()=='REVISED EXPLANATION FIXTURE'
                self.mark('Teach Seneca saves original and revised student explanations to Second Brain; minimizing and reopening retains the editor')
                w.open_learning('ask',s['id'],t['id'])
                learning=w.learning
                aid=Qt.ItemDataRole.UserRole
                topic2=model.add_topic(s['id'],'Mitosis')
                from .brain_core import add_relationship
                add_relationship(model.data,t['id'],topic2['id'],'prerequisite')
                physics=model.add_subject('Physics · LOCAL QA')
                pnote=new_note(model.data,'Reproduction patterns','Replication checkpoints and division fidelity matter in both models.',physics['id'])
                brain.open_note(b['id'])
                brain.body.setPlainText('Replication checkpoints keep division fidelity high.')
                assert brain.save()
                learning.refresh_courses(s['id'],t['id'])
                item=next(learning.source_list.item(i) for i in range(learning.source_list.count()) if learning.source_list.item(i).data(aid)==b['id'])
                item.setCheckState(Qt.CheckState.Checked)
                learning.query.setText('replication checkpoints')
                learning.find_passages()
                assert learning.matches and learning.matches[0].document==b['id'] and 'division fidelity' in learning.passage_text.toPlainText()
                learning.query.setText('unmatched moon landing')
                learning.find_passages()
                assert not learning.matches and 'No matching evidence' in learning.status.text()
                deck=model.data['decks'][-1]
                model.attempt(deck['id'],0,0)
                model.attempt(deck['id'],0,0)
                learning.activate('gaps',s['id'],t['id'])
                assert '2/2 recent misses' in learning.gap_list.item(0).text()
                assert learning.mastery_button.isEnabled() and learning.mastery_meter.value() > 0
                assert 'reviewed attempts' in learning.mastery_label.text()
                inspected = {}
                def inspect_mastery_evidence():
                    panel = QApplication.activeModalWidget()
                    if panel is None:
                        return
                    evidence = panel.findChild(QPlainTextEdit)
                    inspected.update(title=panel.windowTitle(), read_only=evidence and evidence.isReadOnly(),
                                     attempts=evidence.toPlainText() if evidence else '')
                    panel.accept()
                QTimer.singleShot(30, inspect_mastery_evidence)
                learning.mastery_button.click()
                assert inspected['title'] == 'Topic mastery evidence'
                assert inspected['read_only'] and inspected['attempts'].count('Missed') == 2
                self.mark('selected passages open locally, unmatched queries report insufficient evidence and two reviewed-key errors surface as a gap')

                learning.activate('inbox',s['id'],t['id'])
                learning.capture.setPlainText('Preserve this complete inbox quote.')
                learning.capture_source.setText('Class handout page 2')
                learning.capture_quote()
                learning.inbox.setCurrentRow(0)
                learning.file_capture()
                assert any(n['topic']==t['id'] and 'Class handout page 2' in n['body'] for n in model.data['brain_notes'])
                learning.activate('writing',s['id'],t['id'])
                learning.writing_title.setText('A writing project')
                learning.writing.setPlainText('# Claim without support')
                learning.check_writing()
                assert 'Claim without support' in learning.writing_review.toPlainText()
                learning.save_writing()
                learning.writing.appendPlainText('A second version')
                learning.compare_writing()
                assert '+A second version' in learning.writing_review.toPlainText()
                learning.save_writing()
                assert learning.writing_original()['revisions']
                self.mark('capture keeps its reference when filed, and Writing studio flags missing citations and saves revisions')

                memory={'id':key(),'kind':'Goal','body':'Improve explanations','subject':s['id'],'topic':None,'provenance':'Entered by you'}
                model.data['student_memory']=[memory]
                learning.activate('memory',s['id'])
                assert 'Improve explanations' in learning.memory.item(0).text()
                learning.activate('path',s['id'],t['id'])
                learning.path_budget.setCurrentIndex(1)
                # Clear timed fixture classes for the offline session and path.
                timed_classes=model.data['school_classes'];model.data['school_classes']=[]
                learning.refresh_path()
                assert [learning.path_list.item(i).data(aid) for i in range(2)]==[t['id'],topic2['id']]
                learning.activate('session',s['id'],t['id'])
                assert not learning.pause_button.isEnabled() and not learning.status.isVisible()
                learning.plan_session()
                assert learning.session['deck']==deck['id'] and learning.session['left']==900
                learning.start_session()
                assert learning.running_session and learning.pause_button.isEnabled() and w.updater.busy()
                assert w.focused and 'while you work' in learning.session_company.text()
                assert w.home.focus.service is learning.focus_timer and w.home.focus.service is study.focus.service
                learning.pause_session()
                assert not learning.pause_button.isEnabled() and not w.focused
                learning.start_session()
                learning.focus_timer.clock.started -= 901
                learning.focus_timer.refresh()
                assert 'What clicked' in learning.session_company.text() and not w.focused
                learning.session_next.setPlainText('Practice the next stage.')
                learning.finish_session()
                assert model.topic(s['id'],t['id'])['checkpoint']=='Practice the next stage.' and not learning.session
                model.data['school_classes']=timed_classes
                self.mark('course paths respect prerequisites, guided sessions pause and save a checkpoint, and memories show editable provenance')

                learning.activate('lab',s['id'],t['id'])
                learning.prediction.setText('Seven')
                assert learning.run_lab()=='y = 7'
                assert learning.lab_result.text()=='You predicted Seven. Result: y = 7'
                assert learning.lab_point.scene() is learning.lab_scene and learning.lab_point.toolTip()=='y = 7'
                learning.save_lab()
                learning.activate('connections')
                learning.find_connections()
                idx=next(i for i,(_,_,_,pair) in enumerate(learning.connection_rows) if set(pair)=={b['id'],pnote['id']})
                learning.connections.setCurrentRow(idx)
                assert 'division fidelity' in learning.connection_evidence.toPlainText()
                learning.resolve_connection(True)
                assert any({e['from_id'],e['to_id']}=={b['id'],pnote['id']} for e in model.data['knowledge_links'])
                w.open_group()
                group=w.group
                from .group_core import Room,request
                from dataclasses import replace
                room=Room('127.0.0.1','LOCAL QA ROOM','Host')
                try:
                    invite=room.issue()
                    joined=request(invite,'join',alias='Student')
                    guest=replace(invite,token=joined['session'])
                    room.act(None,'share',{'material':{'type':'note','title':'Review together','body':'No profile data here.'}})
                    peer=request(guest,'message',body='Reviewed the note.')
                    group.render(peer)
                    group.materials.setCurrentRow(0)
                    assert 'No profile data here.' in group.content.toPlainText()
                    room.remove(joined['members'][0]['id'])
                    try:
                        request(guest,'state')
                    except PermissionError:
                        pass
                    else:
                        raise AssertionError('Removed guest still had room access')
                finally:
                    room.close()
                self.mark('three concept lab options include a plotted offline function, inspected cross-course evidence creates a graph link, and a local TLS room restricts selected content to active guests')
                from PySide6.QtWidgets import QFileDialog,QMessageBox
                w.open_pilot(s['id'])
                pilot=w.pilot
                with patch.object(QMessageBox,'question',return_value=QMessageBox.StandardButton.Yes):
                    pilot.start_exam()
                    assert pilot.exam() and not pilot.exam()['finished'] and w.updater.busy()
                    pilot.choices.setCurrentRow(1)
                    pilot.submit()
                assert pilot.exam()['finished']['key_matches']==1 and not w.updater.busy()
                self.mark('native mock exam stores reviewed answers and releases the active-study gate after grading')
                csl=Path(temp)/'references.json'
                csl.write_text(json.dumps([{'title':'Study methods','author':[{'family':'Fixture'}],'DOI':'10.1212/study'}]))
                with patch.object(QFileDialog,'getOpenFileName',return_value=(str(csl),'JSON')),patch.object(QMessageBox,'question',return_value=QMessageBox.StandardButton.Yes):
                    pilot.import_references()
                assert pilot.references.count()==1 and model.data['research_references'][0]['doi']=='10.1212/study'
                ics=Path(temp)/'course-deadlines.ics'
                ics.write_text('BEGIN:VCALENDAR\nBEGIN:VTODO\nUID:deadline-qa\nSUMMARY:Review articles\nDUE:20261231T173000Z\nEND:VTODO\nEND:VCALENDAR')
                with patch.object(QFileDialog,'getOpenFileName',return_value=(str(ics),'iCalendar')),patch.object(QInputDialog,'getText',return_value=('QA course',True)):
                    pilot.read_deadlines()
                pilot.deadlines.setCurrentRow(0)
                assert 'Review articles' in pilot.deadline_preview.toPlainText()
                with patch.object(QMessageBox,'question',return_value=QMessageBox.StandardButton.Yes):
                    pilot.apply_deadline()
                assert any(row.get('deadline_source') and row['name']=='Review articles' for row in model.data['tasks'])
                self.mark('native reference and calendar files are explicitly read, reviewed and connected to the workspace')
                w.open_personal();w.personal.accent.setCurrentText('Solar gold');w.personal.pose.setCurrentIndex(1);w.personal.rewards.setChecked(True);w.personal.save();assert w.profile.data['personal_touches']['accent']=='Solar gold';assert w.profile.data['personal_touches']['earned']
                from .backup_core import encode,decode,read_backup,write_backup
                from .backup_crypto import encrypt
                w.save_all();backup=encode(w.profile.data);backup_path=Path(temp)/'school.seneca-backup';write_backup(str(backup_path),encrypt(backup,'SCHOOL QA password'));assert read_backup(str(backup_path),'SCHOOL QA password')==decode(backup)
                again=SavedState(root=temp,protection=protection);assert again.data['workspace']['brain_notes'][0]['body']==a['body'] and again.data['workspace']['school_captures'];assert again.data['workspace']['brain_boards'];assert decode(backup)['workspace']['student_memory'][0]['id']==memory['id'];assert again.data['personal_touches']['pose']=='sit'
                self.mark('new note/board/timetable/capture/plan data roundtrip through a real password backup and protected reload; cosmetic preferences and earned effort milestones persist')
                self.output.parent.mkdir(parents=True,exist_ok=True)
                home=w.home
                for section in home.destinations:
                    w.open_home(section)
                    if section=='Classes':
                        w.course_view.courses.setCurrentIndex(w.course_view.courses.findData(s['id']))
                        w.course_view.choose_section('Overview')
                    if section=='Calendar':
                        school.tabs.setCurrentIndex(0)
                    QApplication.processEvents()
                    assert w.home is home and home.section==section and home.isVisible()
                    if section=='Classes':
                        overview=w.course_view.overview_scroll
                        assert overview.widget().height()>=overview.widget().layout().minimumSize().height()
                    if section=='Chat':
                        assert study.send.visibleRegion().boundingRect()==study.send.rect()
                    assert home.grab().save(str(self.output.with_name(f'{self.output.stem}-home-{section.lower()}.png')))
                w.open_brain(s['id'])
                brain.open_note(b['id'])
                QApplication.processEvents()
                assert w.home is home and home.section=='Classes' and brain.isVisible() and not brain.isWindow()
                assert w.course_view.tabs.tabText(w.course_view.tabs.currentIndex())=='Notes'
                assert brain.title.text()==b['title']
                assert home.grab().save(str(self.output.with_name(self.output.stem+'-home-notes.png')))
                self.mark('all Home destinations reuse one Home; linked notes are visible inside their class')
                assert all(not page.isWindow() for page in (w.today, w.course_view, w.study, school, brain))
                w.open_quick_chat()
                assert w.quick.isWindow()
                w.quick.hide()
                w.open_preferences()
                assert w.preferences.isWindow()
                assert not w.updates.isWindow()
                w.preferences.hide()
                self.mark('Home routes attach pages as child widgets; bubble and Settings keep their own windows')
                w.save_all();w.study.shutdown();w.study.profile=None;w.profile.timer.stop();w.profile=None
            self.report['status']='passed'
        except Exception as error:self.report.update(status='failed',error=type(error).__name__+': '+str(error),trace=traceback.format_exc())
        self.output.parent.mkdir(parents=True,exist_ok=True);self.output.write_text(json.dumps(self.report,indent=2)+'\n',encoding='utf-8');w.request_quit(0 if self.report['status']=='passed' else 1)
