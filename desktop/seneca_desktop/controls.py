"""A small launcher, grouped preferences and a separate support panel."""
from PySide6.QtCore import QSignalBlocker, Qt, QTime
from PySide6.QtWidgets import (QDialog,QVBoxLayout,QLabel,QCheckBox,QHBoxLayout,QPushButton,QComboBox,QGroupBox,QScrollArea,QWidget,QTabWidget,QLayout,QToolButton,QSpinBox,QTimeEdit,QFormLayout,QListWidget)
from .ui.components import panel_layout
from .theme import PanelHeader, role, WORK_WINDOW
from .strings import STARTUP_UNAVAILABLE


def button(layout,text,callback,primary=False):
    b=QPushButton(text);b.clicked.connect(callback);layout.addWidget(b)
    if primary:role(b,'primary')
    return b


def toggle(layout,text,action):
    box=QCheckBox(text);box.setChecked(action.isChecked());box.setEnabled(action.isEnabled())
    if not action.isEnabled() and action.toolTip():box.setToolTip(action.toolTip())
    action.toggled.connect(box.setChecked);action.changed.connect(lambda:box.setEnabled(action.isEnabled()))
    box.toggled.connect(lambda value:action.trigger() if action.isChecked()!=value else None);layout.addWidget(box);return box


class PreferencesWindow(QDialog):
    def __init__(self,owner):
        super().__init__(owner,WORK_WINDOW);self.owner=owner
        self.setWindowTitle('Seneca · Settings');self.resize(730,570);self.setMinimumSize(470,360)
        layout=panel_layout(self);layout.addWidget(PanelHeader('Settings','Settings',''))
        self.tabs = QTabWidget()
        self.tabs.tabBar().hide()
        self.sections = QListWidget()
        self.sections.setAccessibleName('Settings sections')
        self.sections.setFixedWidth(158)
        row = QHBoxLayout()
        row.addWidget(self.sections)
        row.addWidget(self.tabs, 1)
        layout.addLayout(row, 1)
        self.sections.currentRowChanged.connect(self.tabs.setCurrentIndex)
        self.tabs.currentChanged.connect(self.sections.setCurrentRow)
        general = self.page('General')
        toggle(general, 'Launch Seneca when I sign in', owner.startup_action)
        if not owner.startup_action.isEnabled():
            general.addWidget(role(QLabel(STARTUP_UNAVAILABLE), 'muted'))
        from .daily_extras import apply_scale
        profile_data = owner.profile.data if owner.profile else {}
        self.scale = QSpinBox()
        self.scale.setAccessibleName('Text size')
        self.scale.setRange(90, 150)
        self.scale.setSuffix('%')
        account = getattr(owner.profile, 'account', None)
        self.scale.setValue(account.scale() if account else profile_data.get('interface_scale', 100))
        if account:
            def update_scale(value):
                with QSignalBlocker(self.scale):
                    self.scale.setValue(value)

            account.scale_changed.connect(update_scale)

        def scale_changed(value):
            apply_scale(value)
            if owner.profile:
                owner.profile.put('interface_scale', value)

        self.scale.valueChanged.connect(scale_changed)
        form = QFormLayout()
        form.addRow('Text size', self.scale)
        general.addLayout(form)
        from .global_help import KEYS, label
        global_capture = toggle(general, 'Enable capture hotkey', owner.global_help_action)
        keys = QComboBox()
        keys.setAccessibleName('Capture hotkey')
        keys.setEnabled(global_capture.isEnabled())
        for hotkey in KEYS:
            keys.addItem(label(hotkey), hotkey)
        keys.setCurrentIndex(max(0, keys.findData(profile_data.get('capture_key', 'S'))))
        capture_status = QLabel()
        capture_status.setWordWrap(True)

        def change_key(index):
            if owner.set_capture_key(keys.itemData(index)):
                capture_status.clear()
            else:
                capture_status.setText(owner.global_help.status)
                keys.setCurrentIndex(max(0, keys.findData(owner.global_help.key)))

        keys.activated.connect(change_key)
        form = QFormLayout()
        form.addRow('Capture hotkey', keys)
        general.addLayout(form)
        general.addWidget(capture_status)
        general.addStretch()
        from .appearance_page import AppearancePage
        self.appearance = AppearancePage(self.page('Appearance'), owner)
        companion=self.page('Companion')
        self.quiet_box=QCheckBox('Quiet Study');self.quiet_box.setToolTip('Temporarily mute companion sounds and reminders, and pause roaming and pointer tracking.');self.quiet_box.setChecked(owner.manual_quiet);self.quiet_box.toggled.connect(owner.set_quiet);companion.addWidget(self.quiet_box)
        for name,action in [('Gentle sounds',owner.sound_action),('Pause motion',owner.pause_action),('Always on top',owner.top_action)]:toggle(companion,name,action)
        self.movement=role(QToolButton(),'expander')
        self.movement.setText('Movement and advanced controls')
        self.movement.setCheckable(True)
        self.movement.setArrowType(Qt.ArrowType.RightArrow)
        self.movement.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.movement_body=QWidget()
        options=QVBoxLayout(self.movement_body)
        options.setContentsMargins(8,0,0,0)
        for name,action in [('Automatic expressions',owner.auto_action),('Teleport around the desktop',owner.roam_action),('Follow the pointer',owner.attention_action),('Battery saver · 30 FPS target',owner.battery_action)]:toggle(options,name,action)
        button(options,'Perch on a window…',owner.choose_perch).setEnabled(owner.surface_reader.supported)
        button(options,'Perch on the taskbar',owner.perch_taskbar).setEnabled(owner.taskbar_reader.supported)
        row=QHBoxLayout();button(row,'Leave perch',owner.detach_perch);button(row,'Return home',owner.reset_position);options.addLayout(row)
        button(options,'Teleport now',owner.teleport_random)
        preview=QComboBox();preview.setAccessibleName('Preview a movement');preview.addItem('Preview a movement…',None)
        for label,name in [('Stand','idle'),('Look left','left'),('Look right','right'),('Sit','sit'),('Hop','hop'),('Dance','dance'),('Bright eyes','glow')]:preview.addItem(label,name)
        def perform(index):
            if preview.itemData(index):owner.perform(preview.itemData(index));preview.setCurrentIndex(0)
        preview.activated.connect(perform);options.addWidget(preview)
        self.movement_body.hide()
        self.movement.toggled.connect(self.movement_body.setVisible)
        self.movement.toggled.connect(lambda opened:self.movement.setArrowType(Qt.ArrowType.DownArrow if opened else Qt.ArrowType.RightArrow))
        companion.addWidget(self.movement)
        companion.addWidget(self.movement_body)
        companion.addStretch()
        self.notifications = self.page('Notifications')
        toggle(self.notifications, 'Assignment reminders', owner.reminder_action)
        check_ins = QCheckBox('Occasional companion check-ins')
        check_ins.setChecked(profile_data.get('companion_check_ins') is not False)
        check_ins.setEnabled(owner.profile is not None)
        check_ins.toggled.connect(lambda value: owner.profile.put('companion_check_ins', value) if owner.profile else None)
        self.notifications.addWidget(check_ins)
        quiet_hours = QCheckBox('Quiet hours')
        quiet_hours.setChecked(profile_data.get('quiet_hours_enabled', False))
        start = QTimeEdit(QTime(profile_data.get('quiet_hours_start', 22), 0))
        end = QTimeEdit(QTime(profile_data.get('quiet_hours_end', 8), 0))
        start.setDisplayFormat('HH:00')
        end.setDisplayFormat('HH:00')

        def save_quiet_hours():
            if owner.profile:
                for key, value in [('quiet_hours_enabled', quiet_hours.isChecked()),
                                   ('quiet_hours_start', start.time().hour()), ('quiet_hours_end', end.time().hour())]:
                    owner.profile.put(key, value)

        quiet_hours.toggled.connect(save_quiet_hours)
        start.timeChanged.connect(save_quiet_hours)
        end.timeChanged.connect(save_quiet_hours)
        self.notifications.addWidget(quiet_hours)
        quiet_form = QFormLayout()
        quiet_form.addRow('Starts', start)
        quiet_form.addRow('Ends', end)
        self.notifications.addLayout(quiet_form)
        class_quiet = QCheckBox('Keep Seneca quiet during scheduled classes')
        class_quiet.setChecked(owner.workspace().data.get('school_preferences', {}).get('quiet_during_class', True))

        def save_class_quiet(enabled):
            owner.workspace().data.setdefault('school_preferences', {})['quiet_during_class'] = enabled
            owner.save_workspace()
            owner.refresh_class_quiet()

        class_quiet.toggled.connect(save_class_quiet)
        self.notifications.addWidget(class_quiet)
        from .nudge import MOMENTS, night_time
        for kind, title in MOMENTS.items():
            control = QCheckBox(title)
            control.setChecked(profile_data.get('nudge_moments', {}).get(kind, True))
            def change(enabled, kind=kind):
                if owner.profile:
                    previous = owner.profile.data.get('nudge_moments', {})
                    owner.profile.put('nudge_moments', {**previous, kind: enabled})
                    owner.check_reminders(announce=False)
            control.toggled.connect(change)
            self.notifications.addWidget(control)
        system = QCheckBox('Show desktop notifications')
        system.setChecked(profile_data.get('nudge_system_notifications', False))
        system.toggled.connect(lambda value: owner.profile.put('nudge_system_notifications', value) if owner.profile else None)
        self.notifications.addWidget(system)
        review_time = night_time(profile_data)
        night = QTimeEdit(QTime(review_time.hour, review_time.minute))
        night.timeChanged.connect(lambda value: owner.profile.put('night_review_time', value.toString('HH:mm')) if owner.profile else None)
        max_nudges = QSpinBox()
        max_nudges.setRange(0, 5)
        max_nudges.setValue(profile_data.get('nudge_max', 3))
        max_nudges.valueChanged.connect(lambda value: owner.profile.put('nudge_max', value) if owner.profile else None)
        options = QFormLayout()
        options.addRow('Night review time', night)
        options.addRow('Maximum nudges per day', max_nudges)
        self.notifications.addLayout(options)
        self.notifications.addStretch()

        self.study = self.page('Study')
        self.review_goal = QSpinBox()
        self.review_goal.setAccessibleName('Night review size')
        self.review_goal.setRange(5, 30)
        self.review_goal.setValue(owner.workspace().data.get('night_review_size', 10))

        def save_review_goal(value):
            owner.workspace().data['night_review_size'] = value
            owner.save_workspace()

        self.review_goal.valueChanged.connect(save_review_goal)
        goal = QFormLayout()
        goal.addRow('Night review size', self.review_goal)
        self.study.addLayout(goal)
        self.study.addStretch()
        ai = self.page('AI')
        button(ai, 'AI tutor connection', lambda: owner.ensure_study().open_connections())
        review_cloud = QCheckBox('Review each cloud chat request')
        review_cloud.setChecked(profile_data.get('review_cloud_chat') is not False)
        review_cloud.setEnabled(owner.profile is not None)
        review_cloud.toggled.connect(lambda value: owner.profile.put('review_cloud_chat', value) if owner.profile else None)
        ai.addWidget(review_cloud)
        explanation = QLabel('Turn this off to send regular chat requests directly to the configured cloud provider when you press Send. Requests can include recent chat history. Selected sources, memory, and detected private text still open a preview. Recordings keep their own review.')
        explanation.setWordWrap(True)
        ai.addWidget(explanation)
        button(ai, 'Local tutor training', lambda: owner.ensure_study().review_training_examples())
        from .tutor_guidance import LANGUAGES, preferences
        reply_preferences = preferences(owner.workspace().data.get('tutor_preferences'))
        self.reply_language = QComboBox()
        self.reply_language.setAccessibleName('Tutor reply language')
        self.reply_language.addItems(LANGUAGES)
        self.reply_language.setCurrentText(reply_preferences['reply_language'])
        self.english_terms = QCheckBox('Include English technical terms')
        self.english_terms.setChecked(reply_preferences['english_terms'])

        def save_reply_preferences(*_):
            data = owner.workspace().data
            saved = preferences(data.get('tutor_preferences'))
            saved.update(reply_language=self.reply_language.currentText(),
                         english_terms=self.english_terms.isChecked())
            data['tutor_preferences'] = saved
            owner.save_workspace()

        self.reply_language.currentTextChanged.connect(save_reply_preferences)
        self.english_terms.toggled.connect(save_reply_preferences)
        tutor_form = QFormLayout()
        tutor_form.addRow('Tutor reply language', self.reply_language)
        tutor_form.addRow(self.english_terms)
        ai.addLayout(tutor_form)
        ai.addStretch()
        from .packs_page import PacksPage
        self.textbooks = PacksPage(owner)
        self.page('Textbooks').addWidget(self.textbooks)
        voice = self.page('Voice')
        button(voice, 'Microphone, transcription and speakers', lambda: owner.ensure_study().open_voice())
        voice.addStretch()

        if account:
            account.add_controls(self.page('Account'), owner)
        self.privacy = self.page('Privacy && backup')
        note = QLabel('Your study data is saved on this device. Review the text shared with your cloud tutor before sending.')
        note.setWordWrap(True)
        self.privacy.addWidget(note)
        button(self.privacy, 'Cloud-sharing controls', owner.open_privacy)
        button(self.privacy, 'Backup && restore', owner.open_backup)
        self.usage_preview = QLabel()
        self.usage_preview.setTextFormat(Qt.TextFormat.PlainText)
        self.usage_preview.setWordWrap(True)
        self.privacy.addWidget(self.usage_preview)
        self.start_usage = button(self.privacy, 'Share anonymous usage counts', self.start_counts)
        self.stop_usage = button(self.privacy, 'Stop and delete local usage counts', self.stop_counts)
        self.refresh_counts()
        self.privacy.addStretch()

        updates = self.page('Updates')
        from .update_window import UpdateWindow
        owner.updates = UpdateWindow(owner, embedded=True)
        updates.addWidget(owner.updates)
        self.help = self.page('About && help')
        from . import __version__
        about = QLabel(f'Seneca {__version__}\nBy Sebastian Canales, Seneca’s artist and art rights holder.')
        about.setWordWrap(True)
        self.help.addWidget(about)
        for name, action in [('Report a problem', owner.open_reports), ('Diagnostics', owner.open_health),
                             ('Setup guide', owner.open_setup), ('Retry avatar', owner.retry)]:
            button(self.help, name, action)
        from .feedback import Feedback
        self.feedback = Feedback(owner, self.help)
        self.help.addStretch()
        self.tabs.currentChanged.connect(self.remember)
        self.tabs.currentChanged.connect(lambda *_: self.refresh_counts())
        self.sections.setCurrentRow(0)
        if owner.profile:
            self.go_to(owner.profile.data.get('settings_section', 'General'))

    def refresh_counts(self):
        import json
        if not hasattr(self, 'usage_preview'):
            return
        payload = self.owner.usage.last()
        self.usage_preview.setText(json.dumps(payload, indent=2) if payload else 'No usage counts saved.')
        from .usage import ENDPOINT
        self.start_usage.setVisible(bool(ENDPOINT and self.owner.profile and not self.owner.usage.enabled))
        self.stop_usage.setEnabled(self.owner.usage.enabled)

    def start_counts(self):
        profile = self.owner.profile
        if profile is not None:
            profile.put('usage_opt_in', True)
            if profile.flush():
                self.owner.usage.record()
                self.refresh_counts()
            else:
                profile.put('usage_opt_in', False)
                self.usage_preview.setText('Could not save your choice. '+profile.message)

    def stop_counts(self):
        ok = self.owner.usage.delete()
        self.refresh_counts()
        if not ok:
            self.usage_preview.setText('Sharing stopped, but Seneca could not save the change or remove the local counts file.')

    def go_to(self, title):
        for index in range(self.tabs.count()):
            if self.tabs.tabText(index).replace('&&', '&') == title:
                self.tabs.setCurrentIndex(index)
                break

    def page(self,title):
        scroll=QScrollArea();scroll.setWidgetResizable(True);body=QWidget();body.setObjectName('settingsContent');scroll.setWidget(body);layout=QVBoxLayout(body);layout.setSpacing(12);layout.setSizeConstraint(QLayout.SizeConstraint.SetMinimumSize);self.sections.addItem(title.replace('&&', '&'));self.tabs.addTab(scroll,title);return layout
    def remember(self,index):
        if self.owner.profile:self.owner.profile.put('settings_section',self.tabs.tabText(index).replace('&&','&'))


class AboutWindow(QDialog):
    def __init__(self,owner):
        super().__init__(owner,WORK_WINDOW);self.setWindowTitle('Seneca · Help & About');self.resize(470,590);self.setMinimumSize(380,360)
        outer=QVBoxLayout(self);scroll=QScrollArea();scroll.setWidgetResizable(True);outer.addWidget(scroll);body=QWidget();scroll.setWidget(body);layout=QVBoxLayout(body)
        from . import __version__
        layout.addWidget(PanelHeader('Support and updates','Help & About','Seneca '+__version__))
        note=QLabel('By Sebastian Canales, Seneca’s original artist and art rights holder.\n\nCtrl+K opens quick actions. F1 opens diagnostics.');note.setWordWrap(True);layout.addWidget(note)
        for name,callback in [('Updates',owner.open_updates),('Report a problem',owner.open_reports),('Help && diagnostics',owner.open_health),('Setup guide',owner.open_setup),('Study tools && local security',lambda:owner.ensure_study().open_tools()),('Retry avatar',owner.retry)]:button(layout,name,callback)
        layout.addStretch();button(layout,'Back',self.close)
