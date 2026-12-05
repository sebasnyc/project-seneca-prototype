"""Recoverable native companion with optional read-only selected-window attachment."""
import time
import random
from datetime import datetime, timedelta
from .nudge import NudgeEngine, in_quiet_hours
from .companion_hud import CompanionHud, CompanionMessage
from PySide6.QtNetwork import QNetworkInformation
from pathlib import Path
from .ui.components import role
from .perching import WindowsSurfaceReader, logical_bounds, perch_position, screen_index
from .teleport import destination
from PySide6.QtCore import QEvent, QPoint, Qt, QTimer
from PySide6.QtGui import QAction, QCursor, QGuiApplication, QIcon, QShortcut, QKeySequence
from PySide6.QtWidgets import (
    QApplication, QHBoxLayout, QLabel, QMenu, QSystemTrayIcon,
    QToolButton, QVBoxLayout, QWidget,
)
from PySide6.QtWebEngineWidgets import QWebEngineView
from .geometry import Rect, clamp_position, home_position
from .theme import restore_window
from .strings import STARTUP_UNAVAILABLE, STUDY_MATERIAL
from .web_runtime import AvatarBridge, ORIGIN, configure_web

ASSETS = Path(__file__).resolve().parent / 'assets'


class CompanionWindow(QWidget):
    def __init__(self,started_at=None,profile=None,crash_recorder=None):
        super().__init__()
        self.last_interaction = time.monotonic()
        self.avatar_theme_override = None
        self.profile=profile;self.crash_recorder=crash_recorder;self.reports=None;self.privacy_panel=None;self.course_view=None;self.palette=None
        self.taskbar_perched=False
        saved = profile.data if profile else {}
        self.manual_quiet = saved.get('quiet_study') is True
        self.quiet_until = saved.get('quiet_until', 0)
        if type(self.quiet_until) not in (int, float):
            self.quiet_until = 0
        self.quiet = self.manual_quiet or time.time() < self.quiet_until
        self.suggestion = None
        self.ambient_expression = 'idle'
        self.nudge_history = saved.get('nudge_state', {})
        from .usage import Usage
        self.usage = Usage(self)
        self.block_origin = 'manual'
        self.setAccessibleName('Seneca desktop companion')
        self.web_accessible_name = 'Seneca avatar. Click to dance.'
        self.nudge_dot = QLabel('●', self)
        self.nudge_dot.setAccessibleName('Study suggestion waiting')
        self.nudge_dot.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.nudge_dot.setStyleSheet('color: #a87921; background: #fff7de; border-radius: 7px; padding: 0 3px')
        self.nudge_dot.move(172, 27)
        self.nudge_dot.hide()
        self.local_search=None;self.weekly=None;self.comfort=None;self.preferences=None;self.about=None;self.brain=None;self.school=None;self.personal=None;self.class_quiet=False
        from .perching import TaskbarReader
        self.taskbar_reader=TaskbarReader()
        self.today=None;self.quizzes=None;self.opportunities=None;self.engineering=None;self.syllabus=None;self.backups=None;self.global_help=None;self.teach=None;self.learning=None;self.group=None;self.pilot=None
        self.home=None;self.quick=None;self.capture_strip=None;self.workspace_view=None;self.workspace_model=None;self.security=None;self.setup=None;self.focus_task=None;self.focus_context=None;self.setup_prompted=False
        self._restoring_profile=True
        self.ready = False
        self.started_at=time.monotonic() if started_at is None else started_at
        self.startup_seconds=None
        self.failure_code=None
        self.last_failure_code=None
        self.failure_count=0
        self.safe_mode=False
        self.battery_saver=False
        self.software_rendering=False
        self.health=None
        self.updates=None
        self.recovery=None
        self.surface_reader = WindowsSurfaceReader()
        self.perch = None
        self.perch_pending = False
        self.perch_lost_at = None
        self.roaming = False
        self.teleport_target = None
        self.next_teleport = time.monotonic()+30
        self.controls = None
        self.notice_until = 0
        self.notice_text = ''
        self.automatic = True
        self.focused = False
        self.study = None
        self.student_activity = 'idle'
        self.user_paused = False
        self.snapshot = {}
        self.follow_cursor = False
        self.last_cursor = None
        self._quitting = False
        self._screen_connections = set()
        self.setWindowTitle('Seneca Desktop Companion')
        self.setWindowIcon(QIcon(str(ASSETS / 'seneca.png')))
        self.setWindowFlags(Qt.WindowType.Window | Qt.WindowType.FramelessWindowHint
                            | Qt.WindowType.WindowStaysOnTopHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setFixedSize(200, 296)
        layout=QVBoxLayout(self);layout.setContentsMargins(0,0,0,0);layout.setSpacing(0)
        self.web=QWebEngineView();self.setAcceptDrops(True);self.web.setAcceptDrops(False)
        role(self.web, 'avatarRenderer')
        self.web.setAccessibleName(self.web_accessible_name)
        self.web.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.web.installEventFilter(self)
        self.web.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.web.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.web.customContextMenuRequested.connect(lambda point:self.open_controls(self.web.mapToGlobal(point)))
        layout.addWidget(self.web, 1)
        self.hud = CompanionHud(self)
        layout.addWidget(self.hud)
        self.companion_message = CompanionMessage(self)
        self.message_timeout = QTimer(self, singleShot=True, interval=9000)
        self.message_timeout.timeout.connect(self.companion_message.hide)
        self.check_in_due = time.monotonic() + 45 * 60
        self.greeted = saved.get('companion_online_greeting') is True
        self.connectivity = None
        if profile and not self.greeted and QNetworkInformation.loadDefaultBackend():
            self.connectivity = QNetworkInformation.instance()
            if self.connectivity:
                self.connectivity.reachabilityChanged.connect(lambda _: self.maybe_companion_message())
        self.hud_voice = None
        self.hud_voice_timer = QTimer(self, interval=150)
        self.hud_voice_timer.timeout.connect(self.update_hud_mic)
        self.presence_timer = QTimer(self, interval=30000)
        self.presence_timer.timeout.connect(self.maybe_companion_message)
        if profile:
            self.presence_timer.start()
        self.state=QLabel('Waking up…')
        self.state.setTextFormat(Qt.TextFormat.PlainText)
        self.state.setAccessibleName('Companion status')
        self.state.setWordWrap(True)
        self.bridge = AvatarBridge(self)
        self.bridge.loaded.connect(self._loaded)
        self.bridge.updated.connect(self._updated)
        self.bridge.failure.connect(self._failed)
        self.bridge.drag.connect(self._start_drag)
        self.bridge.settings.connect(self.open_controls)
        self.bridge.avatar_clicked.connect(self.dance_on_click)
        self.page = configure_web(self.web, self.bridge)
        self.page.error.connect(self._failed)
        self.page.renderProcessTerminated.connect(lambda *_: self._failed('The avatar renderer stopped.', 'renderer_stopped'))
        self.page.loadFinished.connect(lambda ok: None if ok else self._failed('The avatar page could not load.','page_load_failed'))
        self._create_menu()
        self.controls = QMenu(self)
        for title, action in [
            ('Open Seneca', self.open_home), ('Capture', self.open_capture),
            ('Engineering assistant', self.open_engineering),
            ('Start study block', self.start_study_block), ('Quiet for 1 hour', self.quiet_for_hour),
            ('Send feedback', self.open_feedback), ('Quit', self.request_quit),
        ]:
            self.controls.addAction(title, action)
        self.controls.triggered.connect(lambda _:self.controls.hide())
        self.nudge_dot.raise_()
        self._create_tray()
        self.gaze_timer = QTimer(self)
        self.gaze_timer.setInterval(100)
        self.gaze_timer.timeout.connect(self._cursor_attention)
        self.perch_pick_timer = QTimer(self)
        self.perch_pick_timer.setInterval(100)
        self.perch_pick_timer.timeout.connect(self._select_perch)
        self.perch_timer = QTimer(self)
        self.perch_timer.setInterval(100)
        self.perch_timer.timeout.connect(self._track_perch)
        self.perch_timer.start()
        self.roam_timer=QTimer(self)
        self.roam_timer.setInterval(1000)
        self.roam_timer.timeout.connect(self._roam)
        self.roam_timer.start()
        QGuiApplication.instance().screenAdded.connect(self._watch_screen)
        QGuiApplication.instance().screenRemoved.connect(lambda *_: QTimer.singleShot(0, self.clamp_to_screen))
        for screen in QGuiApplication.screens():
            self._watch_screen(screen)
        self.reset_position()
        self.load_timer=QTimer(self);self.load_timer.setSingleShot(True)
        self.load_timer.timeout.connect(lambda:self._failed('Avatar startup timed out.','startup_timeout'))
        self.shortcuts=[]
        for keys,callback in [('Ctrl+K',self.open_home),('F1',self.open_health),('Ctrl+,',self.open_preferences),('Ctrl+Shift+P',lambda:self.set_paused(not self.user_paused)),('Ctrl+Shift+H',self.reset_position)]:
            shortcut=QShortcut(QKeySequence(keys),self);shortcut.setContext(Qt.ShortcutContext.ApplicationShortcut);shortcut.activated.connect(callback);self.shortcuts.append(shortcut)
        from .updater import Updater
        self.updater=Updater(self,automatic=profile is not None)
        self.restore_preferences()
        self._restoring_profile=False
        for action in [self.auto_action,self.roam_action,self.attention_action,self.top_action,self.sound_action,self.pause_action,self.battery_action]:
            action.triggered.connect(self.persist_preferences)
        self.save_timer=QTimer(self);self.save_timer.setInterval(30000)
        self.save_timer.timeout.connect(self.save_all);self.save_timer.start()
        self.reminder_timer=QTimer(self);self.reminder_timer.setInterval(30000);self.reminder_timer.timeout.connect(self.check_reminders)
        self.school_timer=QTimer(self);self.school_timer.setInterval(30000);self.school_timer.timeout.connect(self.refresh_class_quiet);self.school_timer.start()
        if self.profile:
            self.reminder_timer.start()
            from .startup import supported
            if supported():self.set_startup(self.profile.data.get('startup_enabled',True) is not False)
        from .global_help import GlobalHelp
        self.global_help=GlobalHelp(QApplication.instance(),self.open_global_help, key=self.profile.data.get('capture_key', 'S') if self.profile else 'S')
        if self.profile and self.profile.data.get('global_help_enabled',True) is not False:self.set_global_help(True)
        self.page.setUrl(ORIGIN);self.load_timer.start(25000)

    def restore_preferences(self):
        if self.profile is None:return
        values=self.profile.data.get('companion',{})
        if not isinstance(values,dict):return
        for key,action,callback in [('automatic',self.auto_action,self.set_automatic),('roaming',self.roam_action,self.set_roaming),('attention',self.attention_action,self.set_attention),('on_top',self.top_action,self.set_on_top),('battery',self.battery_action,self.set_battery_saver)]:
            value=values.get(key)
            if type(value) is bool:action.setChecked(value);callback(value)
        self._saved_pause=values.get('paused',False) is True
        self._saved_sound=values.get('sound',True) is True
        position=values.get('position')
        if isinstance(position,list) and len(position)==2 and all(type(v) is int and abs(v)<100000 for v in position):
            self.move(*position);self.clamp_to_screen()

    def persist_preferences(self,*_):
        if self.profile is None or self._restoring_profile or self.safe_mode:return
        previous=self.profile.data.get('companion',{})
        values=dict(previous) if isinstance(previous,dict) else {}
        values.update(automatic=self.automatic,roaming=self.roaming,attention=self.follow_cursor,
                      on_top=self.top_action.isChecked(),battery=self.battery_saver,paused=self.user_paused,
                      sound=self.sound_action.isChecked(),position=[self.x(),self.y()])
        self.profile.put('companion',values)

    def save_all(self):
        if self.learning:self.learning.refresh_clock();self.learning.save_session()
        if self.brain:self.brain.save()
        if self.opportunities:self.opportunities.commit(quiet=True)
        self.persist_preferences()
        self.save_workspace()
        if self.study:self.study.persist()
        if self.home:self.home.save_geometry()
        return self.profile.flush() if self.profile else True

    def eventFilter(self, watched, event):
        if watched is getattr(self, 'web', None) and event.type() == QEvent.Type.KeyPress:
            if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space):
                self.dance_on_click()
                return True
            if event.key() == Qt.Key.Key_Menu:
                self.open_controls()
                return True
        return super().eventFilter(watched, event)

    def moveEvent(self,event):
        super().moveEvent(event)
        if getattr(self,'ready',False):
            self.persist_preferences()
            if self.quick:self.quick.reposition()
            if self.companion_message.isVisible():self.companion_message.reposition()

    def changeEvent(self,event):
        super().changeEvent(event)
        if event.type()==QEvent.Type.WindowStateChange and getattr(self,'ready',False):
            if self.isMinimized():
                self.companion_message.hide()
                self.cancel_hud_capture()
            self.bridge.send('visible',value=not self.isMinimized())
            self.bridge.send('pause',value=self.user_paused or self.isMinimized())

    def _create_menu(self):
        self.menu=QMenu(self)
        self.menu.addAction('Today',self.open_today)
        self.menu.addAction('Open chat',self.open_study)
        self.menu.addAction('Classes',self.open_courses)
        self.menu.addAction('Calendar',self.open_school)
        self.menu.addAction('Opportunities',self.open_opportunities)
        self.menu.addAction('Ask Seneca',self.open_quick_chat)
        self.menu.addAction('Settings',self.open_preferences)
        self.menu.addSeparator()
        self.menu.addAction('Help && About',self.open_about)
        self.menu.addAction('Send feedback',self.open_feedback)
        self.hide_action=self.menu.addAction('Hide to tray',self.hide_companion)
        self.menu.addAction('Quit Seneca',self.request_quit)
        def toggle(text,callback,checked=False,enabled=True):
            action=QAction(text,self,checkable=True,checked=checked)
            action.triggered.connect(callback);action.setEnabled(enabled);return action
        self.auto_action=toggle('Automatic expressions',self.set_automatic,True)
        self.roam_action=toggle('Teleport around the desktop',self.set_roaming)
        self.pause_action=toggle('Pause',self.set_paused,enabled=False)
        self.sound_action=toggle('Sound off',self.set_sound,enabled=False)
        self.attention_action=toggle('Follow pointer',self.set_attention)
        self.top_action=toggle('Always on top',self.set_on_top,True)
        self.battery_action=toggle('Battery saver · 30 FPS target',self.set_battery_saver)
        from .startup import supported
        self.startup_action=toggle('Launch Seneca when I sign in',self.set_startup,checked=bool(supported() and self.profile and self.profile.data.get('startup_enabled',True) is not False),enabled=supported())
        if not self.startup_action.isEnabled():self.startup_action.setToolTip(STARTUP_UNAVAILABLE)
        self.reminder_action=toggle('Assignment reminders',self.set_reminders,checked=self.profile.data.get('reminders_enabled',True) is not False if self.profile else True)
        self.global_help_action=toggle('Enable capture hotkey',self.set_global_help,checked=False,enabled=__import__('sys').platform in {'win32','darwin'})
        self.pose_actions=[]

    def open_global_help(self):
        self.open_capture()

    def set_capture_key(self, key):
        if self.global_help.set_key(key):
            if self.profile:
                self.profile.put('capture_key', key)
            return True
        return False

    def set_global_help(self,value):
        if self.global_help is None:return
        success=self.global_help.set_enabled(value)
        self.global_help_action.setChecked(bool(value and success))
        self.global_help_action.setToolTip(self.global_help.status)
        if self.profile:self.profile.put('global_help_enabled',bool(value))
        if not success and self.profile:self.profile.changed.emit(self.global_help.status)

    def home_window(self):
        from .home_window import HomeWindow
        if self.home is None:
            self.home = HomeWindow(self)
        return self.home

    def open_home(self, section=None):
        home = self.home_window()
        section = section if section in home.destinations else home.section
        if section == 'Classes':
            self.open_courses()
        elif section == 'Quizzes':
            self.open_quizzes()
        elif section == 'Chat':
            self.open_study()
        elif section == 'Calendar':
            self.open_school()
        elif section == 'Opportunities':
            self.open_opportunities()
        elif section == 'Projects':
            self.open_engineering()
        else:
            self.open_today()

    def open_today(self):
        from .today_page import TodayPage
        if self.today is None:self.today=TodayPage(self)
        self.home_window().show_page('Today', self.today)

    def open_quizzes(self):
        from .quizzes_page import QuizzesPage
        if self.quizzes is None:
            self.quizzes = QuizzesPage(self)
        self.quizzes.refresh()
        self.home_window().show_page('Quizzes', self.quizzes)

    def open_opportunities(self):
        from .opportunity_page import OpportunitiesPage
        if self.opportunities is None:self.opportunities=OpportunitiesPage(self)
        self.opportunities.refresh()
        self.home_window().show_page('Opportunities', self.opportunities)

    def open_engineering(self, blueprint_id=None):
        from .engineering_window import EngineeringPage
        if self.engineering is None:
            self.engineering = EngineeringPage(self)
        self.engineering.refresh_connection()
        self.engineering.refresh_projects()
        if blueprint_id:
            self.engineering.select_blueprint(blueprint_id)
        self.home_window().show_page('Projects', self.engineering)

    def open_engineering_chat(self, prompt_text=''):
        study = self.ensure_study()
        study.mode.setCurrentText('Engineering assistant')
        if prompt_text:
            study.input.setPlainText(prompt_text)
        self.open_study()
        study.input.setFocus()

    def open_teach(self):
        from .teach_window import TeachWindow
        if self.teach is None:
            self.teach = TeachWindow(self, embedded=True)
        self.home_window().show_page('Chat', self.teach, detail='Teach Seneca')

    def open_learning(self,page='ask',subject=None,topic=None):
        from .learning_window import LearningWindow
        if self.learning is None:
            self.learning=LearningWindow(self, embedded=True)
        self.learning.activate(page,subject,topic)
        section = {'ask':'Chat','coach':'Chat','gaps':'Classes','memory':'Chat','path':'Classes','lab':'Classes',
                   'connections':'Classes','writing':'Classes'}.get(page,'Today')
        self.home_window().show_page(section, self.learning, detail='Study tools')

    def open_pilot(self,subject=None,page=0):
        from .pilot_window import PilotWindow
        if self.pilot is None:
            self.pilot=PilotWindow(self)
        self.pilot.refresh(subject,page)
        self.show_menu_panel(self.pilot)

    def open_group(self):
        from .group_window import GroupWindow
        if self.group is None:
            self.group=GroupWindow(self)
        self.home_window().show_page('Classes', self.group, detail='Study together')

    def open_syllabus(self):
        from .syllabus_window import SyllabusWindow
        if self.syllabus is None:self.syllabus=SyllabusWindow(self, embedded=True)
        self.home_window().show_page('Calendar', self.syllabus, detail='Syllabus to plan')

    def open_backup(self):
        from .backup_window import BackupWindow
        if self.backups is None:self.backups=BackupWindow(self)
        restore_window(self.backups)

    def set_startup(self,value):
        from .startup import set_enabled
        try:set_enabled(value)
        except OSError:
            self.startup_action.setChecked(False)
            if self.profile:self.profile.changed.emit('Could not change sign-in startup. Install Seneca in Applications on Mac or use the installed Windows app, then check Settings.')
            return
        self.startup_action.setChecked(bool(value))
        if self.profile:self.profile.put('startup_enabled',bool(value))

    def set_reminders(self,value):
        if self.profile:self.profile.put('reminders_enabled',bool(value))

    def workspace(self):
        from .workspace_core import Workspace
        if self.workspace_model is None:self.workspace_model=Workspace(self.profile.data.get('workspace',{}) if self.profile else {})
        return self.workspace_model

    def save_workspace(self):
        if self.profile and self.workspace_model:
            self.profile.put('workspace',self.workspace_model.data)

    def ensure_brain(self):
        from .notes_page import NotesPane
        if self.brain is None:self.brain=NotesPane(self, embedded=True)
        return self.brain

    def open_brain(self,subject=None):
        self.open_courses()
        self.course_view.open_linked_notes(subject)

    def ensure_school(self):
        from .calendar_page import CalendarPage
        if self.school is None:self.school=CalendarPage(self)
        return self.school

    def open_school(self):
        self.home_window().show_page('Calendar', self.ensure_school())

    def open_personal(self):
        from .personal_window import PersonalWindow
        if self.personal is None:
            self.personal = PersonalWindow(self)
        self.home_window().show_page('Today', self.personal, detail='Companion appearance')

    def set_theme(self,name):
        from PySide6.QtWidgets import QApplication
        from .ui.typography import apply_theme
        name=apply_theme(QApplication.instance(),name)
        if self.brain:self.brain.apply_theme(name)
        if self.engineering:self.engineering.apply_theme(name)
        if self.profile:self.profile.put('theme',name)
        self.apply_avatar_palette()
        return name

    def avatar_theme_selection(self):
        from .ui import themes
        override = self.profile.data.get('avatar_theme') if self.profile else self.avatar_theme_override
        return override if isinstance(override, str) and override in themes.THEMES else None

    def set_avatar_theme(self, name):
        from .ui import themes
        self.avatar_theme_override = name if name in themes.THEMES else None
        if self.profile:
            if self.avatar_theme_override is None:
                self.profile.data.pop('avatar_theme', None)
                self.profile.timer.start()
            else:
                self.profile.put('avatar_theme', self.avatar_theme_override)
        self.apply_avatar_palette()

    def apply_avatar_palette(self, touches=None):
        from .brain_core import ACCENTS
        from .ui import themes
        if touches is None:
            touches = self.profile.data.get('personal_touches', {}) if self.profile else {}
        colors = themes.avatar_colors(self.avatar_theme_selection() or themes.current)
        accent = touches.get('accent')
        if accent in ACCENTS:
            colors['accent'] = f'#{ACCENTS[accent]:06x}'
        self.bridge.send('theme', colors=colors)

    def apply_personal_touches(self, value):
        self.apply_avatar_palette(value)
        if value.get('pose') in {'idle','sit','left','right'} and not self.perch and not self.perch_pending and self.teleport_target is None:
            self.bridge.send('pose', value=value['pose'])

    def refresh_class_quiet(self):
        from .school_core import meetings
        from datetime import datetime,timedelta
        now=datetime.now().astimezone();active=self.workspace().data.get('school_preferences',{}).get('quiet_during_class',True) and any(m['start']<=now<m['end'] for m in meetings(self.workspace().data,now,now+timedelta(seconds=1)))
        if self.class_quiet!=bool(active):
            self.class_quiet=bool(active)
            if active:self.cancel_teleport();self.bridge.send('gaze',x=0,y=0)
            self.set_sound(self.sound_action.isChecked())

    def continue_studying(self):
        data=self.profile.data if self.profile else {}
        if data.get('last_study_place')=='courses' or ('last_study_place' not in data and data.get('active_course')):self.open_courses()
        else:self.open_quick_chat()

    def open_preferences(self):
        from .controls import PreferencesWindow
        if self.preferences is None:self.preferences=PreferencesWindow(self)
        self.preferences.appearance.refresh_selection()
        self.show_menu_panel(self.preferences)

    def open_about(self):
        self.open_preferences()
        self.preferences.go_to('About & help')

    def add_class(self):
        view=self.ensure_workspace()
        before=set(record['id'] for record in self.workspace().classes)
        view.add_subject()
        added=next((record for record in self.workspace().classes if record['id'] not in before),None)
        if added:
            self.open_courses()
            self.course_view.courses.setCurrentIndex(self.course_view.courses.findData(added['id']))
            self.course_view.choose_section('Overview')
        if self.study:
            self.study.refresh_mainframe_sidebar()

    def show_menu_panel(self,panel):
        restore_window(panel)

    def open_palette(self):
        from .daily_extras import ActionPalette
        if self.palette is None:self.palette=ActionPalette(self)
        self.home_window().show_page('Today', self.palette, detail='Find an action')

    def open_search(self):
        from .daily_extras import LocalSearch
        if self.local_search is None:self.local_search=LocalSearch(self)
        self.local_search.show();self.local_search.raise_();self.local_search.activateWindow()

    def open_weekly(self):
        from .daily_extras import WeeklyWindow
        if self.weekly is None:self.weekly=WeeklyWindow(self)
        self.weekly.refresh()
        self.home_window().show_page('Today', self.weekly, detail='Study summary')

    def open_comfort(self):
        from .daily_extras import ComfortWindow
        self.comfort=ComfortWindow(self);self.comfort.show()

    def set_quiet(self, value):
        self.manual_quiet = bool(value)
        if self.profile:
            self.profile.put('quiet_study', self.manual_quiet)
        self.check_reminders(announce=False)

    def quiet_for_hour(self):
        self.quiet_until = time.time() + 3600
        if self.profile:
            self.profile.put('quiet_until', self.quiet_until)
        self.check_reminders(announce=False)

    def apply_quiet(self, now):
        self.quiet = self.manual_quiet or now.timestamp() < self.quiet_until
        if self.preferences:
            box = self.preferences.quiet_box
            box.blockSignals(True)
            box.setChecked(self.manual_quiet)
            box.blockSignals(False)
        if self.quiet:
            self.companion_message.hide()
            self.cancel_teleport()
            self.bridge.send('gaze', x=0, y=0)
            self.suggestion = None
        self.set_sound(self.sound_action.isChecked())

    def dragEnterEvent(self,event):
        urls=event.mimeData().urls()
        if len(urls)==1 and urls[0].isLocalFile() and Path(urls[0].toLocalFile()).suffix.lower() in {'.pdf','.pptx','.txt','.md'}:event.acceptProposedAction()

    def dropEvent(self,event):
        urls=event.mimeData().urls()
        if len(urls)!=1 or not urls[0].isLocalFile():return
        path=urls[0].toLocalFile()
        if Path(path).suffix.lower() not in {'.pdf','.pptx','.txt','.md'}:return
        event.acceptProposedAction();self.open_courses()
        self.course_view.choose_section('Files')
        QTimer.singleShot(0,lambda:self.course_view.import_file(path))

    def ensure_workspace(self):
        from .workspace_window import WorkspaceWindow
        if self.workspace_view is None:self.workspace_view=WorkspaceWindow(self)
        return self.workspace_view

    def open_workspace(self, page=None, *, class_scope=None):
        view = self.ensure_workspace()
        view.document_scope=class_scope
        view.refresh()
        if type(page) is int:view.tabs.setCurrentIndex(page)
        self.home_window().show_page('Classes', view, detail=STUDY_MATERIAL)

    def open_courses(self):
        if self.profile:self.profile.put('last_study_place','courses')
        from .classes_page import ClassesPage
        if self.course_view is None:self.course_view=ClassesPage(self)
        self.course_view.refresh()
        self.home_window().show_page('Classes', self.course_view)

    def open_security(self):
        from .security_window import SecurityWindow
        if self.security is None:self.security=SecurityWindow(self)
        self.home_window().show_page('Chat', self.security, detail='Local device checks')

    def open_setup(self):
        from .onboarding import SetupPage
        if self.setup is None:
            self.setup = SetupPage(self)
        self.home_window().show_page('Today', self.setup, detail='Set up Seneca')

    def finish_setup(self):
        setup, self.setup = self.setup, None
        self.open_today()
        if setup:
            setup.deleteLater()
        self.usage.record()
        self.check_reminders()
        self.open_quick_chat()
        if self.suggestion is None:
            from .nudge import Nudge
            from .today_page import next_up
            title, button, action = next_up(self.workspace().data, datetime.now().astimezone())
            self.suggestion = Nudge('first', 'morning', title, button, action)
        self.quick.show_suggestion()

    def open_feedback(self):
        self.open_about()
        self.preferences.feedback.editor.setFocus()

    def open_quick_chat(self):
        self.companion_message.hide()
        if self.profile:
            self.profile.put('last_study_place', 'conversation')
        self.check_reminders(announce=False)
        if not self.suggestion:
            self.suggestion = self.nudge_engine().top(datetime.now().astimezone())
        from .quick_chat import QuickChat
        if self.quick is None:
            self.quick = QuickChat(self, self.ensure_study())
        self.quick.refresh_context()
        self.quick.show()
        self.quick.raise_()
        self.quick.activateWindow()
        self.quick.input.setFocus()

    def open_capture(self):
        from .capture_strip import CaptureStrip, selected_text
        selected = selected_text()
        if self.quick and self.quick.isVisible():
            self.quick.hide()
        if self.capture_strip is None:
            self.capture_strip = CaptureStrip(self)
        self.capture_strip.open_at_cursor(selected)

    def open_inbox(self):
        self.open_brain()
        if self.brain:
            self.brain.refresh_scope(None, exact=True)
            self.brain.refresh_list()

    def open_capture_note(self, identity):
        note = next((row for row in self.workspace().data.get('brain_notes', []) if row['id'] == identity), None)
        if note:
            self.open_brain(note.get('subject'))
            self.brain.open_note(identity)

    def dance_on_click(self):
        if self.ready and not self.user_paused and not self.safe_mode and not self.teleport_target:
            self.last_interaction = time.monotonic()
            self.perform('dance')

    def maybe_companion_message(self):
        if (not self.profile or not self.ready or self._quitting or not self.isVisible()
                or self.isMinimized() or self.user_paused or self.safe_mode or self.quiet
                or self.class_quiet or self.focused or self.perch or self.teleport_target
                or self.student_activity in {'thinking', 'listening', 'speaking'}
                or in_quiet_hours(self.profile.data, datetime.now().astimezone().hour)
                or QApplication.activeModalWidget()
                or any(panel and panel.isVisible() for panel in (self.home, self.quick, self.preferences, self.setup))):
            return

        if not self.greeted:
            if not self.connectivity or self.connectivity.reachability() != QNetworkInformation.Reachability.Online:
                return
            self.greeted = True
            self.profile.put('companion_online_greeting', True)
            self.companion_message.speak('Hi, I’m Seneca! Type a question or hold the mic when you’re ready to study.')
            self.dance_on_click()
        elif (self.profile.data.get('companion_check_ins') is False
              or time.monotonic() < self.check_in_due):
            return
        else:
            self.companion_message.speak(random.choice((
                'Quick check-in. Want to pick one small thing to work on?',
                'Time for a breather? Stretch for a moment if you need it.',
                'Want to jot down one thing you learned?',
            )))
        self.check_in_due = time.monotonic() + 45 * 60
        self.message_timeout.start()

    def hold_hud_mic(self):
        study = self.ensure_study()
        if study.conversation.pending:
            return
        voice = study.make_voice()
        if voice.config is None:
            self.open_quick_chat()
            self.quick.show_status('Set up transcription in More → Voice and speakers, then hold the mic.')
            return
        if voice.busy:
            return
        if voice.devices.count() == 0:
            voice.refresh_devices()
        if voice.devices.currentData() is None:
            self.open_quick_chat()
            self.quick.show_status('Choose a microphone in More → Voice and speakers, then hold the mic.')
            return
        self.activateWindow()
        if self.hud_voice is not voice:
            self.hud_voice = voice
            voice.draftReady.connect(self.show_hud_transcript)
        voice.quick_host = self.hud
        voice.enabled.setChecked(True)
        voice.press()
        self.hud_voice_timer.start()

    def release_hud_mic(self):
        if self.hud_voice and self.hud_voice.quick_host is self.hud:
            self.hud_voice.release()
            if not self.hud_voice.busy and self.hud_voice.status.text():
                self.companion_message.speak(self.hud_voice.status.text())
                self.message_timeout.start()

    def show_hud_transcript(self, _text):
        if self.hud_voice and self.hud_voice.quick_host is self.hud:
            self.open_quick_chat()

    def cancel_hud_capture(self):
        voice = self.hud_voice
        if voice and voice.quick_host is self.hud and (voice.held or voice.capture.recording or voice.queued_clip):
            voice.cancel()

    def update_hud_mic(self):
        voice = self.hud_voice
        if voice.quick_host is self.hud and voice.capture.recording and not self.hud.isActiveWindow():
            self.cancel_hud_capture()
        recording = voice.quick_host is self.hud and voice.capture.recording
        self.hud.mic.setText('Recording' if recording else 'Hold mic')
        self.hud.mic.setToolTip(voice.indicator.text() if recording else voice.status.text())
        if not voice.busy:
            self.hud_voice_timer.stop()
            if voice.quick_host is self.hud:
                voice.quick_host = None
                voice.enabled.setChecked(False)

    def notify_local(self,title,message):
        if self.tray.isVisible():self.tray.showMessage(title,message,QSystemTrayIcon.MessageIcon.Information,7000)
        else:
            from PySide6.QtWidgets import QDialog,QPushButton
            popup=QDialog(self,Qt.WindowType.Tool|Qt.WindowType.WindowStaysOnTopHint);popup.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
            popup.setWindowTitle(title);popup.resize(380,170)
            layout=QVBoxLayout(popup);label=QLabel(message);label.setTextFormat(Qt.TextFormat.PlainText);label.setWordWrap(True);layout.addWidget(label)
            close=QPushButton('Dismiss');close.clicked.connect(popup.close);layout.addWidget(close);self.notification=popup;popup.show()

    def nudge_engine(self):
        return NudgeEngine(self.workspace().data, self.profile.data if self.profile else {},
                           self.nudge_history, focus=self.focused,
                           quiet=self.quiet or self.safe_mode)

    def check_reminders(self, *, announce=True):
        now = datetime.now().astimezone()
        quiet = self.manual_quiet or now.timestamp() < self.quiet_until
        if quiet != self.quiet:
            self.apply_quiet(now)
        engine = self.nudge_engine()
        choices = engine.available(now)
        current = self.suggestion.key if self.suggestion else None
        self.suggestion = next((nudge for nudge in choices if nudge.key == current), None)
        if (announce and self.profile and self.ready and self.isVisible() and not self.isMinimized()
                and self.student_activity not in {'listening', 'thinking', 'speaking'}):
            candidate = engine.due(now)
            if candidate and (not self.suggestion or choices.index(candidate) < choices.index(self.suggestion)):
                self.suggestion = candidate
                engine.shown(candidate, now)
                self.usage.record(candidate.kind+'_shown')
                if (engine.settings.get('nudge_system_notifications', False) and self.tray.isVisible()
                        and not (self.home and self.home.isVisible())
                        and not (self.quick and self.quick.isVisible())):
                    self.tray.showMessage('Seneca', self.suggestion.text, QSystemTrayIcon.MessageIcon.Information, 6000)
        self.save_nudge_state(engine)
        self.nudge_dot.setVisible(self.suggestion is not None)
        expression = 'nudge' if self.suggestion else 'sleepy' if now.hour >= 23 or now.hour < 6 else 'idle'
        if expression != self.ambient_expression:
            self.ambient_expression = expression
            if self.ready:
                self.bridge.send('ambient_expression', value=expression)
        if self.quick and self.quick.isVisible():
            self.quick.refresh_context()

    def save_nudge_state(self, engine):
        if engine.state != self.nudge_history:
            self.nudge_history = engine.state
            if self.profile:
                self.profile.put('nudge_state', self.nudge_history)

    def respond_to_nudge(self, dismiss=False):
        suggestion = self.suggestion
        if suggestion is None:
            if not dismiss:
                self.open_home()
            return
        engine = self.nudge_engine()
        engine.respond(suggestion, datetime.now().astimezone(), dismiss)
        self.save_nudge_state(engine)
        if dismiss:
            self.usage.record(suggestion.kind+'_dismissed')
        self.suggestion = None
        self.check_reminders(announce=False)
        if not dismiss:
            self.open_nudge_target(suggestion)

    def open_nudge_target(self, suggestion):
        self.usage.record(suggestion.kind+'_accepted')
        if suggestion.action == 'assignment':
            self.open_today()
            self.today.open_assignment(suggestion.ref)
            return
        if suggestion.action == 'review':
            self.open_today()
            self.today.start_review()
            return
        if suggestion.action == 'focus':
            self.start_study_block(from_nudge=True)
            return
        if suggestion.action == 'calendar' and suggestion.class_id:
            self.open_courses()
            view = self.course_view
            view.courses.setCurrentIndex(max(0, view.courses.findData(suggestion.class_id)))
            view.choose_section('Overview')
            return
        if suggestion.action in {'today', 'weekly'}:
            self.open_today()
            self.today.show_recap(weekly=suggestion.action=='weekly')
            return
        actions = {'calendar': self.open_school, 'capture': self.open_capture, 'class': self.add_class}
        actions.get(suggestion.action, self.open_today)()

    def start_study_block(self, _checked=False, *, from_nudge=False):
        study = self.ensure_study()
        home_visible = bool(self.home and self.home.isVisible())
        if study.focus.clock.started is not None:
            if not home_visible:
                self.open_today()
            study.focus.show()
            if self.today is not None:
                self.today.refresh()
            return
        plan = self.workspace().daily_plan(25)
        block = plan[0] if plan else None
        from .workspace_core import key
        study.focus.service.configure(block['minutes'] if block else 25)
        if block:
            self.focus_task = {**block, 'id': key()}
        self.block_origin = 'nudge' if from_nudge else 'manual'
        study.focus.toggle()
        if not home_visible:
            self.open_today()
        study.focus.show()
        if self.today is not None:
            self.today.refresh()

    def record_focus(self):
        if not self.study:return
        from datetime import datetime,timezone
        from .workspace_core import key
        model=self.workspace();block=self.focus_task;self.focus_task=None
        subject,topic=self.focus_context or (self.study.subject_id,self.study.topic_id)
        self.focus_context=None
        minutes=round(self.study.focus.clock.duration/60)
        model.data.setdefault('sessions',[]).append({'id':key(),'when':datetime.now(timezone.utc).isoformat(),'minutes':minutes,'subject':block.get('subject',subject) if block else subject,'topic':block.get('topic',topic) if block else topic})
        self.save_workspace()
        if self.ready and self.student_activity not in {'thinking', 'listening', 'speaking'}:
            self.bridge.send('student_activity', value='success')
        if not block:return
        if not self.study or self.study.focus.clock.duration!=block['minutes']*60:return
        model=self.workspace()
        task=next((t for t in model.data['tasks'] if t['id']==block['task']),None)
        if task:task['minutes']=max(0,task['minutes']-block['minutes'])
        if block.get('school_block'):
            planned=next((b for b in model.data.get('school_blocks',[]) if b['id']==block['school_block']),None)
            if planned:planned.update(done=True,completed_at=datetime.now(timezone.utc).isoformat())
        award='focus:'+block['id']
        if award not in model.data['earned']:model.data['earned'].append(award)
        self.save_workspace()
        if self.workspace_view:self.workspace_view.refresh()
        if not self.quiet and not self.class_quiet:self.notify_local('Seneca · Focus complete',str(block['minutes'])+' minutes completed. Take a short break.')

    def open_controls(self, position=None):
        if self.controls is not None:
            work = self._work_area()
            size = self.controls.sizeHint()
            anchor = Rect(self.x(), self.y(), self.width(), self.height())
            from .geometry import companion_bubble_position
            point = companion_bubble_position(anchor, work, size.width(), size.height())
            self.controls.popup(QPoint(*point))

    def open_updates(self):
        self.open_preferences()
        self.preferences.go_to('Updates')

    def open_health(self):
        from .health_window import HealthWindow
        if self.health is None:self.health=HealthWindow(self)
        self.health.refresh();restore_window(self.health)

    def enter_safe_mode(self):
        self.safe_mode=True
        self.companion_message.hide()
        for panel in (self.workspace_view,self.syllabus):
            request=getattr(panel,'request',None)
            if request:request.cancel()
        if self.study:
            self.study.stop_all()
            if self.study.voice:self.study.voice.disable()
        if self.engineering:
            self.engineering.cancel_work()
        self.reset_position()
        self.roam_action.setChecked(False);self.set_roaming(False)
        self.auto_action.setChecked(False);self.set_automatic(False)
        self.attention_action.setChecked(False);self.set_attention(False)
        self.battery_action.setChecked(True);self.set_battery_saver(True)
        self.sound_action.setChecked(False);self.set_sound(False);self.set_paused(True)
        self.check_reminders(announce=False)
        self.open_preferences()
        self._notice('Safe mode: paused, roaming/sounds off. Resume manually when ready. For software graphics, quit and use safe-mode-windows.cmd.',30)

    def set_battery_saver(self,value):
        self.battery_saver=bool(value);self.bridge.send('battery',value=self.battery_saver)

    def _create_tray(self):
        self.tray = QSystemTrayIcon(self.windowIcon(), self)
        self.tray.setToolTip('Seneca · illustrated desktop companion')
        self.tray.setContextMenu(self.menu)
        self.tray.activated.connect(lambda reason: self.open_controls()
                                   if reason == QSystemTrayIcon.ActivationReason.Trigger else None)
        if QSystemTrayIcon.isSystemTrayAvailable():
            self.tray.show()
        self.hide_action.setEnabled(self.tray.isVisible())

    def _loaded(self, snapshot):
        self.ready = True
        self.load_timer.stop();self.failure_code=None
        if self.startup_seconds is None:self.startup_seconds=time.monotonic()-self.started_at
        if self.recovery:self.recovery.hide()
        self.snapshot = snapshot
        self.user_paused = self.safe_mode or getattr(self,'_saved_pause',False) or bool(snapshot.get('paused', False))
        for action in self.pose_actions + [self.pause_action, self.sound_action]:
            action.setEnabled(True)
        self._updated(snapshot)
        self.usage.record()
        self.usage.record_crashes()
        self.bridge.send('pause',value=self.user_paused)
        self.bridge.send('battery',value=self.battery_saver)
        self.refresh_class_quiet()
        self.sound_action.setChecked(False if self.safe_mode else getattr(self,'_saved_sound',self.profile is not None))
        self.bridge.send('sound',value=self.sound_action.isChecked() and not self.quiet and not self.class_quiet)
        self.bridge.send('automatic', value=self.automatic)
        self.bridge.send('focused', value=self.focused)
        self.bridge.send('student_activity', value=self.student_activity)
        self.bridge.send('ambient_expression', value=self.ambient_expression)
        self.bridge.send('visible', value=self.isVisible())
        if not self.safe_mode:
            self.apply_personal_touches(self.profile.data.get('personal_touches', {}) if self.profile else {})
        self.refresh_class_quiet()
        self.gaze_timer.start()
        if self.profile:
            QTimer.singleShot(350, self.maybe_companion_message)
        if self.profile and not self.setup_prompted:
            self.setup_prompted=True
            if self.updater.just_updated:self.notify_local('Seneca updated',self.updater.status)
            if not self.profile.data.get('onboarding_complete',False):QTimer.singleShot(700,self.open_setup)

    def _updated(self, snapshot):
        self.snapshot = snapshot
        if not self.ready:return
        if self.teleport_target is not None and snapshot.get('teleport')=='out-done':
            self.move(*self.teleport_target)
            self.teleport_target=None
            self.bridge.send('teleport',value='in')
        labels = {'idle': 'Keeping company', 'left': 'Looking left', 'right': 'Looking right',
                  'sit': 'Taking a rest', 'hop': 'A little hop', 'dance': 'Tiny victory', 'glow': 'Bright eyes'}
        self.state.setText(self.notice_text if time.monotonic() < self.notice_until else 'Paused' if self.user_paused else 'Thinking…' if self.student_activity == 'thinking' else 'Perched' if self.perch else {'listening':'Listening · microphone on','speaking':'Speaking','resting':'Resting quietly','glance':'Looking around','focused':'Quiet company','welcome':'Welcome back'}.get(snapshot.get('expression'),labels.get(snapshot.get('action'), 'Ready')))
        self.pause_action.setText('Resume' if self.user_paused else 'Pause')
        self.pause_action.setChecked(self.user_paused)
        sound = bool(snapshot.get('sound', False))
        self.sound_action.setText('Sound on' if sound else 'Sound off')
        self.sound_action.setChecked(sound)

    def _failed(self,message,code='renderer_unavailable'):
        if self._quitting:return
        allowed={'renderer_unavailable','renderer_stopped','page_load_failed','startup_timeout'}
        if self.ready or self.failure_code is None:self.failure_count+=1
        self.failure_code=code if code in allowed else 'renderer_unavailable'
        self.last_failure_code=self.failure_code
        if self.crash_recorder:self.crash_recorder.capture('renderer',code=self.failure_code)
        self.state.setText('Avatar unavailable')
        self.state.setToolTip('Use Retry, Safe mode or Quit in the native recovery window.')
        self.ready=False
        if hasattr(self,'load_timer'):self.load_timer.stop()
        if self.perch is not None:self.reset_position()
        if hasattr(self,'gaze_timer'):self.gaze_timer.stop()
        for action in self.pose_actions+[self.pause_action,self.sound_action]:action.setEnabled(False)
        from .health_window import RecoveryWindow
        if self.recovery is None:self.recovery=RecoveryWindow(self)
        work=self._work_area()
        self.recovery.move(*clamp_position(self.x(),self.y(),self.recovery.width(),self.recovery.height(),work))
        self.recovery.show() # WA_ShowWithoutActivating: native fallback without grabbing typing focus.

    def ensure_study(self):
        if self.study is None:
            from .study_window import StudyWindow
            self.study=StudyWindow(self,profile=self.profile,embedded=True)
            self.study.activity.connect(self.set_student_activity)
            self.study.focus.runningChanged.connect(self.focus_changed)
            self.study.focus.service.configured.connect(self.clear_focus_context)
            self.study.focus.completed.connect(self.record_focus)
            self.study.input.textChanged.connect(lambda:self.bridge.send('attention'))
        return self.study

    def focus_changed(self, running):
        if running and self.study.focus.service.origin=='focus' and self.focus_context is None:
            self.focus_context=(self.study.subject_id,self.study.topic_id)
        self.set_focused(running)
        if running:
            if self.study.focus.clock.left == self.study.focus.clock.duration:
                self.usage.record('blocks_from_nudge' if self.block_origin == 'nudge' else 'blocks_manual')
            self.block_origin = 'manual'
        self.check_reminders(announce=False)

    def clear_focus_context(self):
        self.focus_task=None
        self.focus_context=None

    def open_study(self):
        if self.profile:self.profile.put('last_study_place','conversation')
        self.home_window().show_page('Chat', self.ensure_study())

    def set_student_activity(self, value):
        if value not in {'idle','thinking','success','error','listening','speaking'}:
            return
        self.student_activity = value
        if self.ready:
            self.bridge.send('student_activity', value=value)

    def perform(self, name):
        if not self.ready:
            return
        self.cancel_teleport()
        self.detach_perch()
        self.set_paused(False)
        self.bridge.send('play' if name in {'hop', 'dance', 'glow'} else 'pose', value=name)

    def set_automatic(self, value):
        self.automatic = bool(value)
        self.bridge.send('automatic', value=self.automatic)

    def set_focused(self, value):
        self.focused = bool(value)
        panel = self.home
        offset = (panel.frameGeometry().center().x() - self.frameGeometry().center().x()
                  if self.focused and panel and panel.isVisible() else 0)
        self.bridge.send('gaze', x=max(-0.38, min(0.38, offset / 700)), y=-0.07 if self.focused else 0)
        self.last_cursor = None
        self.bridge.send('focused', value=self.focused)

    def set_paused(self, value):
        self.user_paused = bool(value)
        if not value:self.safe_mode=False
        self.pause_action.setChecked(self.user_paused)
        self.pause_action.setText('Resume' if self.user_paused else 'Pause')
        self.bridge.send('pause', value=self.user_paused or not self.isVisible())

    def set_sound(self, value):
        self.bridge.send('sound', value=bool(value) and not self.quiet and not self.class_quiet)

    def set_attention(self, value):
        self.follow_cursor = bool(value)
        if not value:
            self.bridge.send('gaze', x=0, y=0)

    def _cursor_attention(self):
        if self.focused or self.quiet or self.class_quiet or not self.ready or not self.follow_cursor or not self.isVisible() or self.user_paused:
            return
        point = QCursor.pos()
        if point == self.last_cursor:
            return
        self.last_cursor = point
        center = self.web.mapToGlobal(self.web.rect().center())
        self.bridge.send('gaze', x=max(-1, min(1, (point.x()-center.x())/500)),
                         y=max(-1, min(1, (center.y()-point.y())/400)))

    def _start_drag(self):
        self.cancel_teleport()
        self.next_teleport=time.monotonic()+45
        self.detach_perch()
        if self.windowHandle():
            self.windowHandle().startSystemMove()

    def _notice(self, text, seconds=4):
        self.notice_text = text
        self.notice_until = time.monotonic()+seconds
        self.state.setText(text)

    def perch_taskbar(self):
        if not self.ready:return
        bars=self.taskbar_reader.bars()
        if not bars:self._notice(getattr(self.taskbar_reader,'last_error','No visible Windows taskbar was found.'),12);return
        candidate=next((b for b in bars if b.device.replace('\\','').casefold().endswith(self.screen().name().replace('\\','').casefold())),bars[0])
        self.cancel_teleport();self.detach_perch();self.taskbar_perched=True;self.perch=candidate;self.perch_lost_at=None
        self.bridge.send('perched',value=True);self.set_paused(False);self.bridge.send('pose',value='sit');self._track_perch()
        self._notice('Settling on the taskbar. Drag Seneca or choose Leave perch to detach.',5)

    def open_reports(self):
        from .crash_window import CrashWindow
        if self.reports is None:self.reports=CrashWindow(self)
        self.reports.refresh();restore_window(self.reports)

    def open_privacy(self):
        from .privacy_window import PrivacyWindow
        if self.privacy_panel is None:self.privacy_panel=PrivacyWindow(self)
        restore_window(self.privacy_panel)

    def choose_perch(self):
        if not self.ready:return
        if not self.surface_reader.supported:
            self._notice('Window perching needs Windows 11.',15);return
        self.cancel_teleport();self.detach_perch()
        # A selection waits for your actual external-window click, rather than a 3s race.
        self.perch_pending=True
        self.perch_deadline=time.monotonic()+15
        self._notice('Click the window you want Seneca to sit on. Waiting up to 15 seconds…',15)
        self.perch_pick_timer.start()

    def _select_perch(self):
        if not self.perch_pending or self._quitting or not self.ready:return
        candidate=self.surface_reader.foreground()
        if candidate is None:
            if time.monotonic()>getattr(self,'perch_deadline',float('inf')):
                self.perch_pick_timer.stop();self.perch_pending=False
                self._notice(getattr(self.surface_reader,'last_error','No external window selected. Try again, then click its title bar.'),12)
            return
        self.perch_pick_timer.stop();self.perch_pending=False
        self.perch=candidate;self.perch_lost_at=None
        self.bridge.send('perched',value=True)
        # Selecting a perch is an explicit movement request, like choosing Sit.
        self.set_paused(False)
        self.bridge.send('pose',value='sit')
        self._notice('Settling onto the selected window…',2)
        self._track_perch()

    def detach_perch(self):
        self.perch_pick_timer.stop()
        self.perch_pending = False
        attached = self.perch is not None
        self.taskbar_perched=False;self.clearMask()
        self.perch = None
        self.perch_lost_at=None
        if attached and self.ready:
            self.bridge.send('perched',value=False)
            self.bridge.send('pose', value='idle')

    def _track_perch(self):
        if self.perch is None or not self.ready or not self.isVisible():
            return
        reader=self.taskbar_reader if getattr(self,'taskbar_perched',False) else self.surface_reader
        surface = reader.read(self.perch.handle, self.perch.process)
        available=QGuiApplication.screens()
        index=screen_index(surface.device,[(s.name(),s.geometry().width(),s.geometry().height(),s.devicePixelRatio()) for s in available],surface.monitor) if surface else None
        if surface is None or index is None:
            if self.perch_lost_at is None:self.perch_lost_at=time.monotonic()
            if time.monotonic()-self.perch_lost_at<1:return # tolerate transient resize/DPI queries
            reason=getattr(self.surface_reader,'last_error','The selected window is unavailable.') if surface is None else 'Could not match the selected window’s display.'
            self.reset_position();self._notice(reason+' Returned Seneca home.',12)
            return
        self.perch_lost_at=None
        screen = available[index]
        g = screen.geometry()
        bounds = logical_bounds(surface, Rect(g.x(),g.y(),g.width(),g.height()))
        # Use only the part of a spanning window's top edge on this screen.
        left=max(bounds.x,g.x());right=min(bounds.x+bounds.width,g.x()+g.width())
        bounds=Rect(left,bounds.y,max(0,right-left),bounds.height)
        if self.snapshot.get('pose',{}).get('sit',0)<.92:return
        support = self.snapshot.get('feet' if getattr(self,'taskbar_perched',False) else 'support', {})
        import math
        values = [support.get(k) for k in ('x','y','width','height')]
        if (any(type(v) not in (int,float) or not math.isfinite(v) for v in values)
                or values[2:] != [self.web.width(),self.web.height()]
                or not 0 <= values[0] <= values[2] or not 0 <= values[1] <= values[3]):
            return  # Wait for a matching renderer resize/status, never guess a seat.
        local = self.web.mapTo(self, QPoint(round(values[0]),round(values[1])))
        area=Rect(g.x(),g.y(),g.width(),g.height()) if getattr(self,'taskbar_perched',False) else self._work_area(screen)
        position = perch_position(bounds,area,
                                  (self.width(),self.height()),(local.x(),local.y()))
        if position is None:
            self.reset_position()
            self._notice('That edge is too close to the screen boundary. Move the window lower, then try Perch again.',12)
            return
        self.move(*position)
        if getattr(self,'taskbar_perched',False):
            from PySide6.QtGui import QRegion
            self.setMask(QRegion(0,0,self.width(),max(1,min(self.height(),round(bounds.y-self.y())))))

    def set_roaming(self,value):
        self.roaming=bool(value);self.next_teleport=time.monotonic()+30

    def _roam(self):
        if time.monotonic()<self.next_teleport:return
        self.next_teleport=time.monotonic()+random.uniform(25,50)
        if (self.quiet or getattr(self,'class_quiet',False) or not self.roaming or not self.ready or self.user_paused or self.focused
                or self.student_activity in {'thinking','listening','speaking'} or self.perch or self.perch_pending
                or any(panel and panel.isVisible() and not panel.isMinimized() for panel in (getattr(self,'home',None),getattr(self,'teach',None),getattr(self,'today',None),getattr(self,'syllabus',None),getattr(self,'backups',None),getattr(self,'course_view',None),getattr(self,'palette',None),getattr(self,'local_search',None),getattr(self,'preferences',None),getattr(self,'about',None),getattr(self,'brain',None),getattr(self,'school',None),getattr(self,'personal',None),getattr(self,'engineering',None)))
                or (self.controls.isVisible()) or (self.study and self.study.isVisible() and not self.study.isMinimized()) or (self.quick and self.quick.isVisible()) or (self.workspace_view and self.workspace_view.isVisible() and not self.workspace_view.isMinimized()) or (self.security and self.security.isVisible() and not self.security.isMinimized())
                or self.menu.isVisible() or not self.isVisible()):return
        self.teleport_random()

    def teleport_random(self):
        if not self.ready or self.user_paused:
            self._notice('Resume motion before teleporting.');return
        if self.teleport_target is not None or self.snapshot.get('teleport','none') not in {'none','in-done'}:return
        works=[self._work_area(s) for s in QGuiApplication.screens()]
        target=destination(works,(self.width(),self.height()),(self.x(),self.y()),random.random)
        if target is None:return
        self.detach_perch();self.teleport_target=target
        self.bridge.send('pose',value='idle')
        self.bridge.send('teleport',value='out')
        self.next_teleport=time.monotonic()+random.uniform(25,50)

    def cancel_teleport(self):
        self.teleport_target=None
        if self.ready:self.bridge.send('teleport',value='cancel')

    def _work_area(self, screen=None):
        screen = screen or QGuiApplication.screenAt(self.frameGeometry().center()) or QGuiApplication.primaryScreen()
        geometry = screen.availableGeometry()
        return Rect(geometry.x(), geometry.y(), geometry.width(), geometry.height())

    def reset_position(self):
        self.cancel_teleport()
        self.detach_perch()
        self.move(*home_position(self.width(), self.height(), self._work_area()))

    def clamp_to_screen(self):
        self.move(*clamp_position(self.x(), self.y(), self.width(), self.height(), self._work_area()))

    def _watch_screen(self, screen):
        if screen in self._screen_connections:
            return
        self._screen_connections.add(screen)
        screen.availableGeometryChanged.connect(lambda *_: self.clamp_to_screen())

    def set_on_top(self, value):
        visible = self.isVisible()
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, bool(value))
        if visible:
            self.show()

    def show_companion(self):
        self.showNormal()
        self.clamp_to_screen()
        if self.ready:
            self.bridge.send('visible', value=True)
            self.bridge.send('pause', value=self.user_paused)
        if hasattr(self, 'gaze_timer'):
            self.gaze_timer.start()

    def hide_companion(self):
        if not self.tray.isVisible():
            return
        self.bridge.send('pause', value=True)
        self.bridge.send('visible', value=False)
        self.gaze_timer.stop()
        self.cancel_teleport()
        if self.quick:self.quick.hide()
        self.companion_message.hide()
        self.cancel_hud_capture()
        self.hide()

    def retry(self):
        if self.recovery:self.recovery.hide()
        self.reset_position()
        self.ready = False
        self.state.setText('Waking up…')
        self.web.reload();self.load_timer.start(25000)

    def request_quit(self,exit_code=0):
        if self._quitting:
            return
        self.save_all()
        self.updater.shutdown()
        if self.global_help:self.global_help.close()
        if self.capture_strip:
            if self.capture_strip.ocr_job:
                self.capture_strip.ocr_job.kill()
            self.capture_strip.close()
        for panel in (self.today,self.syllabus,self.backups,self.reports,self.privacy_panel,self.course_view,self.palette,self.local_search,self.weekly,self.comfort,self.preferences,self.about,self.brain,self.school,self.personal,self.teach,self.learning,self.group,self.pilot,self.engineering):
            if panel:panel.close()
        self._quitting = True
        self.save_timer.stop();self.reminder_timer.stop();self.school_timer.stop()
        self.presence_timer.stop()
        self.message_timeout.stop()
        self.hud_voice_timer.stop()
        self.companion_message.hide()
        if self.quick:self.quick.close()
        if self.workspace_view:self.workspace_view.close()
        if self.security:self.security.close()
        if self.setup:self.setup.close()
        self.load_timer.stop()
        if self.health:self.health.hide()
        if self.updates:self.updates.hide()
        if self.recovery:self.recovery.hide()
        self.roam_timer.stop()
        if self.controls:self.controls.hide()
        self.perch_timer.stop()
        self.perch_pick_timer.stop()
        if self.study is not None:
            self.study.shutdown()
        self.gaze_timer.stop()
        self.bridge.send('dispose')
        self.tray.hide()
        # Let the local renderer dispose audio before closing the process.
        def exit_app():
            QApplication.instance().exit(1 if exit_code else 0)
        if self.usage.flush(on_finished=exit_app):
            QTimer.singleShot(2000, exit_app)
        else:
            QTimer.singleShot(80, exit_app)

    def closeEvent(self, event):
        self.request_quit()
        event.accept()
