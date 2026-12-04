"""Explicit frozen Windows QA in a disposable directory; fixture keys only."""
import json
import os
from pathlib import Path
import sys
import time
from PySide6.QtCore import QObject,QTimer
from PySide6.QtWidgets import QApplication
from . import __version__
from .saved_state import SavedState
from .tutor_core import ProviderConfig,OPENROUTER_URL


class ProfileSmoke(QObject):
    def __init__(self,window,output):
        super().__init__(window)
        self.window=window;self.output=Path(output);self.started=time.monotonic()
        self.timer=QTimer(self);self.timer.setInterval(150);self.timer.timeout.connect(self.poll)
    def start(self):self.timer.start()
    def poll(self):
        if not self.window.ready and time.monotonic()-self.started<90:return
        self.timer.stop()
        report={'version':__version__,'frozen':bool(getattr(sys,'frozen',False)),'checks':[]}
        try:
            assert sys.platform in {'win32','darwin'},'This QA requires real Windows DPAPI or macOS Keychain.'
            assert self.window.ready,'Avatar did not start.'
            root=Path(os.environ['SENECA_QA_PROFILE_DIR']).resolve()
            assert root.name.startswith('SenecaProfileQA-'),'QA requires a disposable profile directory.'
            phase=os.environ['SENECA_QA_PROFILE_PHASE'];assert phase in {'seed','verify'}
            protection=None
            if sys.platform=='darwin':
                from .mac_protection import MacProtection,MacKeychain
                protection=MacProtection(MacKeychain(root.name))
            self.window.profile=SavedState(root=root,protection=protection);self.window.workspace_model=None
            report['loaded_schema']=self.window.profile.file.loaded_schema
            self.window.restore_preferences()
            self.window.open_study();study=self.window.study
            if phase=='seed':
                study.set_config(ProviderConfig('cloud',OPENROUTER_URL,'openrouter/free','PROFILE-QA-FIXTURE-KEY-NOT-REAL',True))
                turn=study.conversation.prepare('PROFILE QA question','Explain');study.conversation.begin(turn)
                study.success(turn.token,'PROFILE QA answer x^2')
                study.input.setPlainText('PROFILE QA unsent draft');study.mode.setCurrentText('Guide me')
                study.focus.minutes.setValue(31)
                self.window.roam_action.setChecked(False);self.window.set_roaming(False)
                self.window.battery_action.setChecked(True);self.window.set_battery_saver(True)
                from .brain_core import new_note
                from .school_core import manual_class
                from datetime import datetime,timedelta
                model=self.window.workspace();course=model.add_subject('PROFILE QA COURSE');new_note(model.data,'PROFILE QA NOTE','PROFILE QA SECOND BRAIN',course['id'])
                model.data['school_classes']=[manual_class('PROFILE QA CLASS',course['id'],0,'09:00','10:00',datetime.now().date().isoformat(),(datetime.now()+timedelta(days=30)).date().isoformat())];self.window.profile.put('school_update_fixture',True)
                self.window.profile.put('support_update_fixture',{'notes':'New course data fixture','watched':True,'checkpoint':'Next topic','drawing':[[[.2,.3]]]})
            else:
                assert study.config.api_key=='PROFILE-QA-FIXTURE-KEY-NOT-REAL' and study.config.free_only
                assert study.input.toPlainText()=='PROFILE QA unsent draft'
                assert study.mode.currentText()=='Guide me' and study.focus.minutes.value()==31
                assert len(study.conversation.messages)==2 and 'PROFILE QA answer' in study.transcript.toPlainText()
                assert not self.window.roaming and self.window.battery_saver
                if self.window.profile.data.get('school_update_fixture'):
                    model=self.window.workspace();assert any(n['body']=='PROFILE QA SECOND BRAIN' for n in model.data['brain_notes']);assert model.data['school_classes'][0]['name']=='PROFILE QA CLASS'
                extra=self.window.profile.data.get('support_update_fixture')
                if extra:assert extra=={'notes':'New course data fixture','watched':True,'checkpoint':'Next topic','drawing':[[[.2,.3]]]}
                report['checks'].append('separate EXE launch restored provider key, completed chat, draft, mode, focus duration and companion preferences')
            assert self.window.save_all(),'Encrypted save failed.'
            raw=(root/'profile.dat').read_bytes()
            from .profile import CURRENT_SCHEMA
            report['saved_schema']=json.loads(self.window.profile.file.protection.decrypt(raw))['schema']
            assert report['saved_schema']==CURRENT_SCHEMA
            for plaintext in [b'PROFILE-QA-FIXTURE-KEY',b'PROFILE QA answer',b'unsent draft']:assert plaintext not in raw
            assert study.transport.reply is None and study.voice is None
            report['checks']+=[('real macOS Keychain/AES-GCM protected profile outside app bundle' if sys.platform=='darwin' else 'real Windows DPAPI protected profile outside install directory'),'no plaintext fixture key/chat/draft in saved bytes','no provider request, microphone or speech initialization']
            report['status']='passed';report['phase']=phase
        except Exception as error:report.update(status='failed',error=str(error))
        self.output.parent.mkdir(parents=True,exist_ok=True);self.output.write_text(json.dumps(report,indent=2))
        self.window.request_quit(0 if report['status']=='passed' else 1)
