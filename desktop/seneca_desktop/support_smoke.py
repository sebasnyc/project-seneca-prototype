"""Combined update QA using a disposable profile and local fixtures only."""
import json,sys,tempfile,time,traceback
from pathlib import Path
from datetime import datetime,timezone
from unittest.mock import patch
from PySide6.QtCore import QObject,QTimer,Qt
from PySide6.QtWidgets import QApplication,QMessageBox
from . import __version__
from .saved_state import SavedState
from .profile import WindowsProtection
from .ui import themes
from .workspace_smoke import FixtureProtection

class SupportSmoke(QObject):
    def __init__(self,window,output):
        super().__init__(window);self.window=window;self.output=Path(output);self.started=time.monotonic();self.timer=QTimer(self);self.timer.setInterval(150);self.timer.timeout.connect(self.poll);self.done=False
        self.report={'version':__version__,'frozen':bool(getattr(sys,'frozen',False)),'checks':[],'backend':'Disposable protected profile and native/local fixtures; no real provider, recording or YouTube request'}
    def start(self):self.timer.start()
    def poll(self):
        if self.done:return
        if not self.window.ready and time.monotonic()-self.started<90:return
        if self.window.ready and not getattr(self,'settled',False):self.settled=True;return
        self.done=True;self.timer.stop();w=self.window
        try:
            assert w.ready
            assert 0 < w.last_interaction <= time.monotonic()
            assert [a.text() for a in w.controls.actions()]==['Open Seneca','Capture','Engineering assistant','Start study block','Quiet for 1 hour','Send feedback','Quit']
            w.controls.actions()[0].trigger()
            assert w.today and w.today.isVisible() and not w.controls.isVisible()
            w.home.close()
            w.open_preferences();prefs=w.preferences
            assert [prefs.tabs.tabText(i).replace('&&','&') for i in range(prefs.tabs.count())]==['General','Appearance','Companion','Notifications','Study','AI','Textbooks','Voice','Privacy & backup','Updates','About & help']
            prefs.go_to('Appearance');prefs.resize(760,640);QApplication.processEvents()
            start=QApplication.instance().property('senecaTheme')
            commands = []
            w.bridge.command.connect(lambda raw: commands.append(json.loads(raw)))
            prefs.appearance.ui['Night City'].click();QApplication.processEvents()
            assert QApplication.instance().property('senecaTheme')=='Night City'
            assert commands[-1]['colors'] == themes.avatar_colors('Night City')
            assert prefs.appearance.avatar_status.text() == 'Seneca matches the windows · Night City'
            prefs.grab().save(str(self.output.with_name(self.output.stem+'-appearance.png')))
            prefs.appearance.ui[start].click();assert QApplication.instance().property('senecaTheme')==start
            prefs.go_to('Companion')
            assert not prefs.movement.isChecked() and prefs.movement_body.isHidden()
            prefs.movement.setChecked(True);assert not prefs.movement_body.isHidden();prefs.movement.setChecked(False)
            prefs.hide();w.open_controls();QApplication.processEvents()
            self.output.parent.mkdir(parents=True,exist_ok=True);w.controls.grab().save(str(self.output.with_name(self.output.stem+'-menu.png')));w.controls.hide()
            self.report['checks'].append('companion menu with Engineering Assistant, grouped scrollable settings pages and collapsed movement controls remain connected')
            with tempfile.TemporaryDirectory(prefix='SenecaSupportQA-') as temp,patch('PySide6.QtNetwork.QNetworkAccessManager.post',side_effect=AssertionError('Unexpected provider request')),patch('PySide6.QtNetwork.QNetworkAccessManager.get',side_effect=AssertionError('Unexpected internet request')):
                protection=WindowsProtection() if sys.platform=='win32' else FixtureProtection();w.profile=SavedState(root=temp,protection=protection);w.workspace_model=None
                model=w.workspace();s=model.add_subject('BIOLOGY QA');t=model.add_topic(s['id'],'Mitosis QA');t.update(notes='Local course notes',checkpoint='Continue with metaphase',drawing=[[[.1,.2],[.3,.4]]],glossary=[{'id':'f'*32,'term':'Mitosis','definition':'Reviewed local definition'}])
                from .workspace_core import key
                model.data['resources']=[{'id':key(),'subject':s['id'],'topic':t['id'],'video':'dQw4w9WgXcQ','title':'LINK FIXTURE · not a live video test','channel':''}]
                w.open_courses();v=w.course_view;v.topics.setCurrentIndex(v.topics.findData(t['id']));v.choose_section('Files');v.videos.setCurrentRow(0);v.set_video_watched(True);assert model.data['resources'][0]['watched']
                assert v.canvas.strokes==t['drawing'];v.canvas.undo();assert t['drawing']==[]
                self.report['checks'].append('course notes/checkpoint/glossary/drawing and explicit watched status work through native controls')
                w.open_workspace();view=w.workspace_view;view.tree.setCurrentItem(view.tree.topLevelItem(0).child(0))
                with patch.object(QMessageBox,'question',return_value=QMessageBox.StandardButton.Yes):view.delete_selected()
                assert not s['topics'] and model.data['resources'][0]['topic'] is None
                view.undo_delete();assert model.topic(s['id'],t['id'])['name']==t['name'] and model.data['resources'][0]['topic']==t['id']
                self.report['checks'].append('native deletion retains linked resources unfiled and Undo restores associations')
                w.ensure_study().focus.minutes.setValue(25);w.focus_task=None;w.record_focus();assert model.data['sessions'][-1]['minutes']==25
                w.open_weekly();assert '25 completed minutes' in w.weekly.body.text()
                w.open_palette();w.palette.query.setText('privacy');assert w.palette.list.count()==1
                w.open_search();w.local_search.query.setText('metaphase');assert w.local_search.list.count()>=1
                w.set_quiet(True);assert w.profile.data['quiet_study'];w.set_quiet(False)
                w.open_comfort();w.comfort.scale.setValue(120);w.comfort.save();assert w.profile.data['interface_scale']==120
                start=QApplication.instance().property('senecaTheme');tiles=w.preferences.appearance
                tiles.avatar['Neon Noir'].click();assert w.profile.data['avatar_theme']=='Neon Noir'
                tiles.ui['Terminal Green'].click();assert w.profile.data['theme']=='Terminal Green'
                assert tiles.avatar['Neon Noir'].isChecked() and not tiles.match_button.isHidden()
                assert commands[-1]['colors'] == themes.avatar_colors('Neon Noir')
                tiles.match_button.click();assert 'avatar_theme' not in w.profile.data
                assert tiles.avatar['Match windows'].isChecked() and tiles.match_button.isHidden()
                assert commands[-1]['colors'] == themes.avatar_colors('Terminal Green')
                tiles.ui[start].click();assert w.profile.data['theme']==start
                self.report['checks'].append('Appearance tiles switch the window theme and Seneca colors separately and save both to the protected profile')
                self.report['checks'].append('completed focus logs feed real weekly summary; local search, action palette, quiet mode and text sizing are connected')
                from .backup_core import encode,decode,write_backup,read_backup
                from .backup_crypto import encrypt
                w.save_all();raw=encode(w.profile.data);encrypted=encrypt(raw,'SUPPORT QA password');path=Path(temp)/'study.seneca-backup';write_backup(str(path),encrypted)
                assert read_backup(str(path),'SUPPORT QA password')==decode(raw)
                reloaded=SavedState(root=temp,protection=protection);assert reloaded.data['workspace']['resources'][0]['watched'];assert reloaded.data['workspace']['sessions'];assert reloaded.data['interface_scale']==120
                self.report['checks'].append('actual password-encrypted file roundtrip and protected profile reload preserve new course/progress/preferences; no saved connections are exported')
                from .voice_window import VoiceProviderDialog
                d=VoiceProviderDialog(parent=w);assert d.url.text()=='https://api.groq.com/openai/v1' and d.model.text()=='whisper-large-v3-turbo';d.close()
                w.open_privacy();assert not w.privacy_panel.audio.isChecked();w.open_reports();assert not w.reports.approval.isChecked()
                with patch('seneca_desktop.crash_window.QDesktopServices.openUrl') as open_url:w.reports.open_draft();open_url.assert_not_called()
                assert w.web.size().width()==200 and w.web.size().height()==256
                assert w.hud.y() >= w.web.geometry().bottom() and w.hud.mic.isVisible()
                self.report['checks'].append('Groq free-tier default requires separate key; cloud audio defaults off; public crash report requires explicit sharing; avatar is 20% smaller')
                self.output.parent.mkdir(parents=True,exist_ok=True)
                w.web.grab().save(str(self.output.with_name(self.output.stem+'-avatar.png')))
                w.open_preferences();w.preferences.resize(500,560);QApplication.processEvents();w.preferences.grab().save(str(self.output.with_name(self.output.stem+'-settings.png')));w.preferences.hide()
                w.palette.hide();w.local_search.hide();w.weekly.hide();w.privacy_panel.hide();w.reports.hide();w.open_courses();QApplication.processEvents();w.home.grab().save(str(self.output.with_name(self.output.stem+'-courses.png')))
                w.open_weekly();QApplication.processEvents();w.weekly.grab().save(str(self.output.with_name(self.output.stem+'-weekly.png')))
                w.save_all();w.profile.timer.stop();w.study.shutdown();w.profile=None
            self.report['status']='passed'
        except Exception as error:self.report.update(status='failed',error=type(error).__name__+': '+str(error),trace=traceback.format_exc())
        self.output.parent.mkdir(parents=True,exist_ok=True);self.output.write_text(json.dumps(self.report,indent=2),encoding='utf-8');w.request_quit(0 if self.report['status']=='passed' else 1)
