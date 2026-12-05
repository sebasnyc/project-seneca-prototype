"""Explicit workspace/quick-chat integration fixtures; no AI, Fish or audio device use."""
import hashlib,json,platform,sys,tempfile,time
from dataclasses import asdict
from datetime import datetime,timedelta,timezone
from pathlib import Path
from unittest.mock import patch
from PySide6.QtCore import QObject,QTimer
from PySide6.QtWidgets import QApplication,QDialog,QPlainTextEdit
from . import __version__
from .profile import WindowsProtection,CURRENT_SCHEMA
from .saved_state import SavedState
from .tutor_core import OPENROUTER_URL


class FixtureProtection:
    def encrypt(self,value):return b'WORKSPACE-QA:'+value[::-1]
    def decrypt(self,value):
        if not value.startswith(b'WORKSPACE-QA:'):raise ValueError('Fixture data mismatch')
        return value[13:][::-1]


class WorkspaceSmoke(QObject):
    def __init__(self,window,output):
        super().__init__(window);self.window=window;self.output=Path(output);self.started=time.monotonic();self.stage='load';self.busy=False;self.done=False
        self.report={'version':__version__,'platform':platform.system(),'frozen':bool(getattr(sys,'frozen',False)),
                     'backend':'Explicit local study/material/key fixtures; no real model, Fish Audio, microphone or speech playback','checks':[]}
        self.temporary=tempfile.TemporaryDirectory(prefix='SenecaWorkspaceQA-');self.root=Path(self.temporary.name)
        self.protection=WindowsProtection() if sys.platform=='win32' else FixtureProtection()
        self.guard=patch('PySide6.QtNetwork.QNetworkAccessManager.post',side_effect=AssertionError('Unexpected provider request during workspace QA'))
        self.guard.start()
        self.timer=QTimer(self);self.timer.setInterval(150);self.timer.timeout.connect(self.poll)
    def start(self):self.timer.start()
    def mark(self,text):self.report['checks'].append(text)
    def poll(self):
        if self.done or self.busy:return
        self.busy=True
        try:
            if time.monotonic()-self.started>100:raise AssertionError('Workspace QA timed out at '+self.stage)
            if not self.window.ready:return
            if self.stage=='load':self.prepare()
            elif self.stage=='avatar-click':
                if self.window.snapshot.get('action') == 'dance':
                    assert self.window.quick is None or not self.window.quick.isVisible()
                    self.mark('a single click sends a native dance command without opening Quick Chat')
                    self.window.hud.type.click()
                    self.stage='quick'
            elif self.stage=='quick':
                if self.window.quick is not None and self.window.quick.isVisible():self.prepare_quick()
            elif self.stage=='document':
                if self.reader.document is None:
                    if self.reader.process is None and time.monotonic()-self.document_started>1:raise AssertionError(self.reader.status.text())
                    return
                self.document_ready()
            elif self.stage=='hash':
                if not getattr(self,'hashed',False):return
                self.finish_checks()
        except Exception as error:
            import traceback
            frame=traceback.extract_tb(error.__traceback__)[-1]
            self.finish(False,type(error).__name__+': '+str(error)+' at '+Path(frame.filename).name+':'+str(frame.lineno))
        finally:self.busy=False
    def prepare(self):
        legacy={'study':{'provider':{'kind':'cloud','base_url':OPENROUTER_URL,'model':'openrouter/free','api_key':'WORKSPACE-TUTOR-QA-NOT-A-REAL-KEY','free_only':True},
                        'messages':[{'role':'user','content':'LEGACY QA question'},{'role':'assistant','content':'LEGACY QA answer'}],
                        'entries':[['YOU','LEGACY QA question'],['SENECA','LEGACY QA answer']],'draft':'Legacy unsent draft','mode':'Guide me','minutes':31,'focus_left':1200}}
        (self.root/'profile.dat').write_bytes(self.protection.encrypt(json.dumps({'schema':1,'data':legacy}).encode()))
        self.window.profile=SavedState(root=self.root,protection=self.protection)
        from .geometry import clamp_position, home_position
        self.window.reset_position()
        work=self.window._work_area()
        assert (self.window.x(),self.window.y())==home_position(self.window.width(),self.window.height(),work)
        saved=clamp_position(work.x+48,work.y+64,self.window.width(),self.window.height(),work)
        self.window.move(*saved)
        self.window.persist_preferences()
        assert self.window.profile.flush()
        self.window.reset_position()
        self.window.profile=SavedState(root=self.root,protection=self.protection)
        self.window.restore_preferences()
        assert (self.window.x(),self.window.y())==saved
        self.mark('a clean companion goes home above the taskbar and its moved position restores from the protected profile')
        self.study=self.window.ensure_study();assert self.study.config.api_key==legacy['study']['provider']['api_key']
        assert self.study.input.toPlainText()=='Legacy unsent draft' and len(self.study.conversation.messages)==2
        self.legacy_id=self.study.library.active;self.study.new_chat();self.study.library.rename(self.study.library.active,'BIO · Mitosis QA');self.study.refresh_history()
        assert len(self.study.library.records)==2 and self.study.library.select(self.legacy_id)['draft']=='Legacy unsent draft'
        self.study.library.select(self.study.library.records[-1]['id']);self.study.apply_chat(self.study.library.current['state'])
        self.mark('legacy schema-1 key/chat/draft migrated into a named library without copying credentials into chat records')
        model=self.window.workspace()
        self.window.open_study()
        assert self.study.class_picker.count()==1 and self.study.add_class_button.isVisible()
        assert self.study.course_card.minimumWidth()>=220
        assert self.study.source_choice.placeholderText() and not self.study.source_choice.isEnabled()
        home=self.window.home
        self.study.hide()
        self.window.open_today()
        assert self.window.home is home and home.section=='Today'
        assert ' · ' not in self.window.today.summary.text()
        assert self.window.today.resume_title.text() == 'Add your classes'
        assert self.window.today.resume.text() == 'Add a class'
        self.window.today.hide()
        self.window.open_preferences()
        panel=self.window.preferences
        panel.go_to('Companion')
        assert panel.movement.isCheckable() and not panel.movement_body.isVisible()
        from PySide6.QtWidgets import QCheckBox
        startup=next(box for box in panel.findChildren(QCheckBox) if 'when I sign in' in box.text())
        if not self.window.startup_action.isEnabled():
            assert not startup.isChecked() and not startup.isEnabled() and startup.toolTip()=='Available in the installed version'
        panel.movement.click();assert panel.movement_body.isVisible()
        panel.movement.click();assert not panel.movement_body.isVisible()
        area=panel.screen().availableGeometry()
        panel.resize(panel.minimumSize())
        panel.move(area.x()+24,area.y()+24)
        placed=panel.pos()
        panel.hide()
        self.window.open_preferences()
        assert panel.pos()==placed
        panel.hide()
        self.mark('empty dashboard and course states provide clear actions; settings movement controls open and close on demand')
        subject=model.add_subject('BIOLOGY · QA FIXTURE');topic=model.add_topic(subject['id'],'Mitosis · QA fixture')
        model.mission(subject['id'],topic['id'],0,True);model.mission(subject['id'],topic['id'],0,False);model.mission(subject['id'],topic['id'],0,True)
        topic['confidence']=3
        assert model.xp==10 and model.progress(subject['id'])==33
        model.add_task('QA fixture assignment',(datetime.now(timezone.utc)+timedelta(days=2)).isoformat(),60,subject['id'],topic['id'])
        model.add_deck('QA fixture quiz','quiz',[{'question':'LOCAL FIXTURE: 2²?','choices':['2','4'],'answer':1,'explanation':'Explicit local key fixture, not generated by an AI.'}],subject['id'],topic['id'],True)
        self.window.save_workspace();self.window.open_workspace();view=self.window.workspace_view
        view.tree.setCurrentItem(view.tree.topLevelItem(0).child(0));assert view.selected()==(subject['id'],topic['id'])
        assert view.rename_button.isEnabled() and view.delete_button.isEnabled() and view.study_button.isEnabled()
        view.tree.setCurrentItem(None)
        assert not view.rename_button.isEnabled() and not view.delete_button.isEnabled() and not view.study_button.isEnabled()
        view.tree.setCurrentItem(view.tree.topLevelItem(0).child(0))
        assert view.topic_progress.value()==33 and view.confidence.value()==3
        assert view.subject_progress.format()=='1 of 3 done' and view.topic_progress.format()=='1 of 3 done'
        view.plan();assert view.blocks.count()==3
        self.output.parent.mkdir(parents=True,exist_ok=True);app=QApplication.instance();app.processEvents()
        home=self.window.home
        home.resize(650,500);app.processEvents();scroll=view.tabs.widget(0)
        assert scroll.verticalScrollBar().maximum()>0
        scroll.ensureWidgetVisible(view.confidence);app.processEvents()
        assert view.grab().save(str(self.output.parent/(self.output.stem+'-small.png')))
        self.mark('small-window workspace scrolls to all topic controls instead of overlapping or clipping them')
        home.resize(900,760);app.processEvents();scroll.verticalScrollBar().setValue(0);app.processEvents()
        assert view.grab().save(str(self.output.parent/(self.output.stem+'-subjects.png')))
        view.tabs.setCurrentIndex(2);app.processEvents();assert view.grab().save(str(self.output.parent/(self.output.stem+'-planner.png')))
        view.tabs.setCurrentIndex(3);app.processEvents();assert view.grab().save(str(self.output.parent/(self.output.stem+'-practice.png')))
        view.hide();self.mark('native subject/topic activity, self-confidence, progress, deadline plan and reviewed quiz UI work with local fixtures')
        # Hosted desktop runners can enable reduced motion, which starts the avatar paused.
        self.window.show_companion()
        self.window.set_paused(False)
        self.window.page.runJavaScript("const c=document.querySelector('canvas');c.dispatchEvent(new PointerEvent('pointerdown',{button:0,buttons:1,clientX:120,clientY:150}));c.dispatchEvent(new PointerEvent('pointerup',{button:0,buttons:0,clientX:120,clientY:150}));")
        self.stage='avatar-click'
    def prepare_quick(self):
        quick=self.window.quick
        self.mark('the companion HUD Type button opens quick chat without opening Mainframe')
        assert not self.study.isVisible()
        app=QApplication.instance()
        from PySide6.QtWidgets import QToolButton
        actions=[action.text() for button in quick.findChildren(QToolButton) if button.menu() for action in button.menu().actions()]
        assert 'Voice and speakers' in actions
        quick.input.setPlainText('QUICK QA unsent draft');assert self.study.input.toPlainText()=='QUICK QA unsent draft'
        active=self.study.library.active
        self.window.workspace_view.study_topic()
        assert self.study.library.active==active and quick.input.toPlainText()=='QUICK QA unsent draft'
        quick.awaiting=True;quick.incoming('REQUEST FAILED','Fixture error')
        assert not quick.awaiting
        self.mark('studying a topic preserves an unsent draft, and request errors clear pending state')
        quick.display(r'**LOCAL UI QA — not an AI response.** $x^2$ and $\frac{1}{2x}$ render here.')
        app.processEvents();assert quick.grab().save(str(self.output.parent/(self.output.stem+'-quick.png')))
        assert quick.grab().save(str(self.output.parent/(self.output.stem+'-bubble.png')))
        self.window.open_study();app.processEvents()
        from PySide6.QtCore import Qt
        home=self.window.home
        home.resize(620,400)
        app.processEvents()
        assert not self.study.columns.isVisible() and self.study.transcript.height()>=150
        assert self.study.panel_scroll.verticalScrollBar().maximum()>0
        app.processEvents()
        assert self.study.send.visibleRegion().boundingRect()==self.study.send.rect()
        work=self.window._work_area()
        home.resize(min(1100,work.width),min(720,work.height-28))
        self.study.panel_scroll.verticalScrollBar().setValue(0)
        app.processEvents()
        assert home.grab().save(str(self.output.parent/(self.output.stem+'-chat.png')))
        self.study.hide()
        self.mark('compact native draft is shared with full chat; reply bubble renders offline mathematical notation without avatar chat data')
        source=self.root/'QA-study-notes.md';source.write_text('Mitosis produces two daughter cells.\nThis is explicit local QA study material, not a model answer.\n')
        from .document_window import DocumentImport
        self.reader=DocumentImport(str(source),quick);self.reader.first.setValue(1);self.reader.last.setValue(1);self.reader.show();self.reader.extract()
        self.document_started=time.monotonic();self.stage='document'
    def document_ready(self):
        document=self.reader.document;self.reader.accept();model=self.window.workspace();document=model.add_document(document)
        self.study.source_ids=[document['id']];self.window.save_workspace()
        self.study.refresh_source_chips()
        assert self.study.source_chips.itemAt(0).widget().toolTip()==document['name']
        from .document_core import retrieve
        self.study.latest_sources=retrieve(model.data['documents'],self.study.source_ids,'Mitosis daughter cells')
        assert self.study.latest_sources and 'two daughter' in self.study.latest_sources[0].text
        from .study_window import RequestPreview
        seen=[]
        def cancel_cloud():
            dialog=QApplication.activeModalWidget();assert isinstance(dialog,RequestPreview)
            body=dialog.findChild(QPlainTextEdit).toPlainText();assert 'WORKSPACE-TUTOR-QA-NOT-A-REAL-KEY' not in body and 'quoted-source' in body
            seen.append(True);dialog.reject()
        QTimer.singleShot(60,cancel_cloud);self.study.send_message();assert seen and self.study.transport.reply is None and self.study.conversation.pending is None
        self.mark('actual bounded document child process extracted a reviewed local snapshot; source excerpts appear in exact cloud preview and Cancel sends nothing')
        self.study.open_connections();manager=self.study.connection_manager
        manager.disconnect();assert self.study.config is None and self.study.saved_config.api_key
        manager.reconnect();assert self.study.config is not None
        def cancel_test():
            dialog=QApplication.activeModalWidget();assert isinstance(dialog,RequestPreview)
            body=dialog.findChild(QPlainTextEdit).toPlainText();assert 'Connection test only' in body and 'LEGACY QA question' not in body and 'quoted-source' not in body
            dialog.reject()
        QTimer.singleShot(60,cancel_test);manager.test();assert manager.transport.reply is None;manager.close()
        self.mark('connection manager disconnect/reconnect preserves the saved key; reviewed connection test contains no conversation or document history')
        voice=self.study.make_voice();voice.quick_host=self.window.quick
        from .fish_audio import FishConfig
        voice.speech.config=FishConfig('WORKSPACE-FISH-QA-NOT-A-REAL-KEY')
        self.window.profile.put('fish_audio',asdict(voice.speech.config));voice.speech_mode.setCurrentIndex(1)
        from .fish_window import SpeechReview
        def cancel_speech():
            dialog=QApplication.activeModalWidget();assert isinstance(dialog,SpeechReview)
            assert dialog.text.toPlainText()=='Approved speech-text review fixture.';dialog.reject()
        QTimer.singleShot(60,cancel_speech);voice.speech.say('Approved speech-text review fixture.')
        assert voice.speech.fish.reply is None and voice.speech.native.engine is None and voice.speech.player.player is None
        voice.show();QApplication.processEvents();assert voice.grab().save(str(self.output.parent/(self.output.stem+'-voice.png')));voice.close()
        self.mark('Fish Audio exact-text review Cancel makes no request or playback; speaker selector is populated without opening capture or a speech engine')
        self.window.open_security();security=self.window.security;security.run('security; unsupported-command');assert security.runner.process is None
        source=self.root/'hash-fixture.bin';source.write_bytes(b'LOCAL HASH FIXTURE')
        from .security_core import hash_plan
        def result(token,value):
            assert value['sha256']==hashlib.sha256(b'LOCAL HASH FIXTURE').hexdigest();self.hashed=True
        security.runner.result.connect(result);security.token=security.runner.hash(hash_plan(str(source)));self.stage='hash'
    def finish_checks(self):
        self.window.security.close();self.window.quick.close()
        assert self.window.save_all()
        raw=(self.root/'profile.dat').read_bytes()
        decoded=json.loads(self.protection.decrypt(raw));assert decoded['schema']==CURRENT_SCHEMA
        from .study_window import StudyWindow
        reopened=StudyWindow(profile=SavedState(root=self.root,protection=self.protection))
        assert len(reopened.library.records)==2 and reopened.config.api_key=='WORKSPACE-TUTOR-QA-NOT-A-REAL-KEY'
        assert reopened.source_ids and reopened.latest_sources and reopened.input.toPlainText()=='QUICK QA unsent draft'
        assert all('api_key' not in record['state'] for record in reopened.library.records)
        reopened.shutdown()
        self.mark('actual local SHA-256 succeeds; unsupported terminal commands never become process arguments')
        self.mark('named chats, source excerpts, draft and connections restore from schema-2 profile; Windows uses real DPAPI and Linux uses an explicit reversible fixture')
        if sys.platform=='win32':
            assert b'WORKSPACE-TUTOR-QA' not in raw and b'WORKSPACE-FISH-QA' not in raw
            self.mark('saved Windows bytes contain no plaintext tutor/Fish fixture keys')
        self.daily_checks()
        self.finish(True)
    def daily_checks(self):
        from .daily_core import parse_syllabus,import_syllabus,review_queue
        from datetime import datetime,timezone,timedelta
        self.window.open_today();today=self.window.today;app=QApplication.instance();app.processEvents()
        assert today.deadlines.count()>0 and today.review_count.text()
        today.resume_chat();assert self.window.home.section=='Chat' and self.study.isVisible()
        today.start_focus();assert self.study.focus.clock.started is not None and self.window.focus_task
        focus=self.study.focus.service
        chat=self.study.library.active
        previous=self.study.input.toPlainText()
        subject=self.window.workspace().classes[0]['id']
        self.study.select_class_context(subject)
        assert self.window.home.focus.service is focus and focus.running and self.study.library.active!=chat
        assert self.study.library.select(chat)['draft']==previous
        self.study.apply_chat(self.study.library.current['state'])
        self.study.focus.clock.pause();self.study.focus.refresh();self.window.focus_task=None;self.window.workspace_view.hide();self.window.quick.close()
        self.window.open_today();app.processEvents()
        assert self.window.home.grab().save(str(self.output.parent/(self.output.stem+'-today.png')))
        self.mark('Home links Today and Chat, preserves other class drafts, and keeps one running timer across context changes')
        self.window.open_syllabus();syllabus=self.window.syllabus
        assert self.window.home.section=='Calendar' and syllabus.isVisible() and not syllabus.isWindow()
        plan={'subject':'SYLLABUS QA FIXTURE','topics':['Review topic'],'assignments':[{'name':'Known deadline','due':(datetime.now(timezone.utc)+timedelta(days=3)).isoformat(),'minutes':40,'topic':'Review topic'},{'name':'Ambiguous deadline','due':None,'minutes':30,'topic':None}]}
        before=len(self.window.workspace().data['subjects'])
        from PySide6.QtCore import Qt
        syllabus.sources.item(0).setCheckState(Qt.CheckState.Checked);syllabus.generate();request=syllabus.request
        from .study_window import RequestPreview
        def cancel_syllabus_cloud():
            dialog=QApplication.activeModalWidget();assert isinstance(dialog,RequestPreview)
            body=dialog.findChild(QPlainTextEdit).toPlainText();assert 'No request' not in body and 'Mitosis produces' in body
            dialog.reject()
        QTimer.singleShot(50,cancel_syllabus_cloud);request.generate();assert request.transport.reply is None;request.close()
        self.mark('syllabus generation shows full selected source text in cloud preview; Cancel makes no request')
        def cancel_plan():
            dialog=QApplication.activeModalWidget();assert dialog.windowTitle()=='Approve syllabus plan';dialog.reject()
        QTimer.singleShot(50,cancel_plan);syllabus.review(json.dumps(plan));assert len(self.window.workspace().data['subjects'])==before
        def approve_plan():
            from PySide6.QtWidgets import QDialogButtonBox
            dialog=QApplication.activeModalWidget();dialog.grab().save(str(self.output.parent/(self.output.stem+'-syllabus-review.png')));buttons=dialog.findChild(QDialogButtonBox);buttons.button(QDialogButtonBox.StandardButton.Save).click()
        QTimer.singleShot(50,approve_plan);syllabus.review(json.dumps(plan));assert len(self.window.workspace().data['subjects'])==before+1
        subject=self.window.workspace().data['subjects'][-1];assert len(subject['unscheduled'])==1
        view=self.window.workspace_view;view.refresh();assert view.unscheduled.count()==1
        syllabus.close();self.mark('syllabus review Cancel adds nothing; explicit approval adds a new course and retains unknown dates as unscheduled')
        model=self.window.workspace();deck=model.data['decks'][0]
        from .workspace_window import PracticeSession
        practice=PracticeSession(model,deck,self.window.save_workspace,self.window,[0]);practice.group.button(1).setChecked(True);practice.respond();practice.close()
        assert model.data['reviews'][deck['id']+':0']['step']==1
        assert all(not (r['deck']==deck['id'] and r['index']==0) for r in review_queue(model.data))
        today.refresh();self.mark('native practice updates the saved schedule; a matched question leaves today’s due queue without changing topic activity')
        quick=self.window.quick;self.window.showMinimized()
        from PySide6.QtTest import QTest
        # Cocoa miniaturization completes asynchronously; await each transition.
        for _ in range(60):
            if self.window.isMinimized():break
            QTest.qWait(50)
        QTest.qWait(500);self.window.open_global_help()
        strip = self.window.capture_strip
        assert strip and strip.isVisible()
        started = time.monotonic()
        strip.field.setText('Typed capture from native fixture')
        strip.field.returnPressed.emit()
        assert time.monotonic()-started < 2
        assert strip.last and strip.last['body'] == 'Typed capture from native fixture'
        saved_capture = SavedState(root=self.root, protection=self.protection)
        assert any(note['id'] == strip.last['id'] for note in saved_capture.data['workspace']['brain_notes'])
        strip.undo_capture()
        assert strip.last is None
        strip.close()
        self.window.show_companion()
        self.window.open_quick_chat()
        self.mark('capture shortcut opens the strip, saves a typed capture within two seconds and undoes it')
        for _ in range(60):
            if not self.window.isMinimized() and quick.isVisible():break
            QTest.qWait(50)
        assert not self.window.isMinimized() and quick.isVisible()
        old=quick.input.toPlainText()
        from unittest.mock import patch
        with patch('PySide6.QtWidgets.QApplication.clipboard') as clipboard:
            quick.show();app.processEvents();clipboard.assert_not_called()
            clipboard.return_value.text.return_value='EXPLICIT CLIPBOARD QA';quick.paste_clipboard();assert 'EXPLICIT CLIPBOARD QA' in quick.input.toPlainText()
        active=self.study.library.active;self.study.switch_chat(self.legacy_id)
        with patch.object(self.study.voice.speech,'say') as speak:
            quick.read_aloud();assert speak.call_count==1 and speak.call_args.args[0]
        self.study.switch_chat(active);quick.input.setPlainText(old);quick.close();assert self.study.transport.reply is None
        self.mark('clipboard text is read only on the explicit Paste action and becomes an unsent editable draft')
        from .backup_core import encode,decode,write_backup,read_backup
        self.window.save_all();raw=encode(self.window.profile.data)
        assert b'WORKSPACE-TUTOR-QA-NOT-A-REAL-KEY' not in raw and b'WORKSPACE-FISH-QA-NOT-A-REAL-KEY' not in raw
        path=self.root/'study.seneca-backup';write_backup(str(path),raw);imported=read_backup(str(path))
        self.window.open_backup();backup=self.window.backups;count=len(model.data['subjects']);key=self.study.config.api_key
        saved=self.window.profile.file.save
        from .profile import ProfileError
        before_data=json.dumps(self.window.profile.data,sort_keys=True)
        with patch.object(self.window.profile.file,'save',side_effect=ProfileError('QA save failure')):
            try:backup.apply(imported)
            except (ValueError,ProfileError):pass
            else:raise AssertionError('Failed save was accepted')
        assert len(self.window.workspace().data['subjects'])==count
        backup.apply(imported);assert len(self.window.workspace().data['subjects'])==2*count and self.study.config.api_key==key
        assert self.window.save_all();reloaded=SavedState(root=self.root,protection=self.protection)
        assert len(reloaded.data['workspace']['subjects'])==2*count
        backup.close();today.close()
        self.mark('real backup file excludes tutor/Fish keys; failed protected save preserves current workspace; successful merge/reload retains original connection and separate records')
        if sys.platform in {'win32','darwin'}:
            from .global_help import GlobalHelp
            helper=GlobalHelp(app,lambda:None)
            assert helper.set_enabled(True),helper.status
            assert helper.registered;helper.close();assert not helper.registered
            self.mark('native hotkey registration succeeds and unregisters cleanly; cross-app physical keypress remains a manual check')

    def finish(self,ok,error=None):
        if self.done:return
        self.done=True;self.timer.stop();self.report.update(status='passed' if ok else 'failed',stage=self.stage,duration_seconds=round(time.monotonic()-self.started,2))
        if error:self.report['error']=error
        self.output.parent.mkdir(parents=True,exist_ok=True);self.output.write_text(json.dumps(self.report,indent=2))
        if hasattr(self,'reader'):self.reader.stop()
        self.guard.stop();self.window.request_quit(0 if ok else 1)
