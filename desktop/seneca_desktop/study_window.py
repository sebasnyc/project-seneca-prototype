"""An on-demand student workspace: honest provider state, transient chat and focus."""
import json
from PySide6.QtCore import Qt,QTimer,Signal
from PySide6.QtGui import QTextCursor
from PySide6.QtWidgets import (
    QComboBox,QDialog,QDialogButtonBox,QFormLayout,QHBoxLayout,QLabel,QLineEdit,
    QMessageBox,QInputDialog,QLayout,QListWidget,QListWidgetItem,QPlainTextEdit,QPushButton,QScrollArea,QSpinBox,QSplitter,QVBoxLayout,QWidget,QToolButton,QMenu,
)
from .ui.components import Chip, DangerButton, EmptyState, Sidebar, panel_layout
from .tutor_guidance import ACTIONS, MAX_REVEALS, preferences
from .tutor_cards import TutorCards
from .tutor_core import Conversation,MODES,ProviderConfig,OPENROUTER_URL,OPENROUTER_FREE_MODEL
from .tutor_transport import TutorTransport
from .focus_timer import FocusTimer

from .strings import ADD_CLASS, NO_CLASSES, NO_SOURCES
from .theme import WORK_WINDOW, PanelHeader, role, restore_window, workspace_card
from .conversation_view import ConversationView

class ProviderDialog(QDialog):
    def __init__(self,current=None,parent=None,allow_openrouter=True):
        super().__init__(parent);self.setWindowTitle('Seneca · AI connection');self.setMinimumWidth(450);self.resize(560,480)
        self.config=None;self._selected_index=0
        layout=QVBoxLayout(self)
        intro=QLabel('Choose where your study questions go. No connection is made when you save these settings.');intro.setWordWrap(True);layout.addWidget(intro);self.intro=intro
        form=QFormLayout();layout.addLayout(form)
        self.kind=QComboBox();self.kind.addItems(['Local · Ollama / compatible server','Cloud · custom provider (may be paid)'])
        if allow_openrouter:self.kind.addItem('OpenRouter · free models')
        self.url=QLineEdit();self.url.setPlaceholderText('http://127.0.0.1:11434/v1')
        self.model=QLineEdit();self.model.setPlaceholderText('Exact model name installed or enabled at your provider')
        self.key=QLineEdit();self.key.setEchoMode(QLineEdit.EchoMode.Password);self.key.setPlaceholderText('Optional for local servers')
        form.addRow('Connection',self.kind);form.addRow('Base URL',self.url);form.addRow('Model',self.model);form.addRow('API key',self.key)
        self.note=QLabel('');self.note.setWordWrap(True);layout.addWidget(self.note)
        self.links=QLabel('<a href="https://openrouter.ai/settings/keys">Create an OpenRouter API key</a> · <a href="https://openrouter.ai/models?max_price=0">Free models</a> · <a href="https://openrouter.ai/docs/api/reference/limits">Usage limits</a>')
        self.links.setWordWrap(True);self.links.setOpenExternalLinks(True);self.links.hide();layout.addWidget(self.links)
        self.error=QLabel('');self.error.setWordWrap(True);role(self.error, 'error');layout.addWidget(self.error)
        buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Save|QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.save);buttons.rejected.connect(self.reject);layout.addWidget(buttons)
        self.kind.currentIndexChanged.connect(self.kind_changed)
        self.kind_changed(0)
        if current:
            self.kind.setCurrentIndex(2 if allow_openrouter and getattr(current,'free_only',False) else 0 if current.kind=='local' else 1);self.url.setText(current.base_url);self.model.setText(current.model);self.key.setText(current.api_key)

    def kind_changed(self,index):
        previous=self._selected_index;self._selected_index=index
        if previous!=index:
            self.key.clear();self.error.clear()
        self.url.setReadOnly(index==2);self.links.setVisible(index==2)
        self.key.setPlaceholderText('Your OpenRouter API key' if index==2 else 'Optional for local servers' if index==0 else 'Your provider API key')
        self.model.setPlaceholderText('openrouter/free or an available provider/model:free ID' if index==2 else 'Exact model name installed or enabled at your provider')
        if index==2:
            self.url.setText(OPENROUTER_URL)
            if previous!=2 or not self.model.text().strip():self.model.setText(OPENROUTER_FREE_MODEL)
            self.note.setText('Free cloud tutoring through OpenRouter. An account and API key are required. The default router selects an available free model; you can also enter a listed model ID ending in :free. This preset blocks paid models and does not fall back to them. Free capacity and usage quotas apply. The cloud request review in Settings → AI shows what will be shared with OpenRouter and its selected provider. Windows protects your saved connection, key and chat on this PC; provider privacy policies apply. Voice transcription is configured separately.')
            return
        defaults={'','http://127.0.0.1:11434/v1','https://api.openai.com/v1',OPENROUTER_URL}
        if previous==2 or self.url.text().strip() in defaults:
            self.url.setText('http://127.0.0.1:11434/v1' if index==0 else 'https://api.openai.com/v1')
        if previous==2:self.model.clear()
        self.note.setText('Local mode accepts loopback only. Start your model server separately. Model downloads are not automatic. Windows protects saved connection settings and keys on this PC.' if index==0 else 'Cloud mode requires HTTPS. Custom models may be paid. Cloud request review is on by default and can be changed in Settings → AI. The API key stays in native-process memory; it is not displayed in the request preview. Windows protects it in your saved profile.')

    def save(self):
        try:
            self.config=ProviderConfig('local' if self.kind.currentIndex()==0 else 'cloud',self.url.text(),self.model.text(),self.key.text(),free_only=self.kind.currentIndex()==2).validated()
        except ValueError as error:
            self.error.setText(str(error));return
        self.accept()

class RequestPreview(QDialog):
    def __init__(self,config,turn,parent=None):
        super().__init__(parent);self.setWindowTitle('Review this cloud request');self.resize(620,580)
        layout=QVBoxLayout(self)
        destination=QLabel('Send to: '+config.endpoint+'\nModel: '+config.model);destination.setTextFormat(Qt.TextFormat.PlainText);destination.setWordWrap(True);layout.addWidget(destination)
        if config.free_only:
            policy=QLabel('OpenRouter free mode · zero-price limits · no paid fallback. OpenRouter selects the provider; free capacity and quotas apply. Your text is shared with OpenRouter and that provider only when you approve this request.')
            policy.setWordWrap(True);layout.addWidget(policy)
        summary=QLabel(f'This request includes your question, {turn.source_count} selected source excerpt(s), Seneca’s tutoring instructions, and {turn.history_pairs} recent completed exchange(s). If configured, the API key is attached in an authorization header and is not part of this preview.');summary.setWordWrap(True);layout.addWidget(summary)
        preview=QPlainTextEdit();preview.setReadOnly(True);preview.setPlainText(json.dumps(turn.payload(config),indent=2,ensure_ascii=False));preview.setAccessibleName('Exact outgoing text context');layout.addWidget(preview,1)
        buttons=QDialogButtonBox();buttons.addButton('Cancel',QDialogButtonBox.ButtonRole.RejectRole);send=buttons.addButton('Send to cloud',QDialogButtonBox.ButtonRole.AcceptRole)
        send.setDefault(False);buttons.accepted.connect(self.accept);buttons.rejected.connect(self.reject);layout.addWidget(buttons)

class FocusPanel(QWidget):
    completed=Signal()
    runningChanged=Signal(bool)
    def __init__(self, parent=None, service=None):
        super().__init__(parent)
        self.service = service or FocusTimer(self)
        self.clock = self.service.clock
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        self.setObjectName('focusPanel')
        row.addWidget(role(QLabel('Focus'),'section'))
        self.minutes = QSpinBox()
        self.minutes.setRange(1, 120)
        self.minutes.setSuffix(' min')
        self.minutes.setAccessibleName('Focus duration')
        row.addWidget(self.minutes)
        self.remaining = role(QLabel(),'clock')
        self.remaining.setAccessibleName('Focus time remaining')
        self.remaining.setMinimumWidth(54)
        row.addWidget(self.remaining)
        self.start = QPushButton()
        self.reset = QPushButton('Reset')
        row.addWidget(self.start)
        row.addWidget(self.reset)
        self.start.clicked.connect(self.toggle)
        self.reset.clicked.connect(self.reset_clock)
        self.minutes.valueChanged.connect(self.change_minutes)
        self.service.changed.connect(self.render)
        self.service.runningChanged.connect(self.runningChanged.emit)
        self.service.completed.connect(self.on_completed)
        self.render()

    def change_minutes(self, value):
        self.service.configure(value)

    def toggle(self):
        self.service.toggle()

    def reset_clock(self):
        self.service.reset()

    def refresh(self):
        self.service.refresh()

    def on_completed(self, origin):
        if origin == 'focus':
            self.completed.emit()

    def render(self):
        seconds = self.service.seconds()
        minutes = self.clock.duration // 60
        self.minutes.blockSignals(True)
        self.minutes.setValue(minutes)
        self.minutes.blockSignals(False)
        self.remaining.setText(f'{seconds//60:02d}:{seconds%60:02d}')
        running = self.clock.started is not None
        self.minutes.setEnabled(not running)
        self.reset.setEnabled(not running or self.service.origin == 'focus')
        self.start.setText('Pause' if running else 'Resume' if 0 < seconds < self.clock.duration else 'Start')
        self.start.setEnabled(seconds > 0)


class StudyWindow(QDialog):
    activity=Signal(str)
    messageAdded=Signal(str,str)
    stateChanged=Signal(str)
    busyChanged=Signal(bool)
    historyChanged=Signal()
    guidanceChanged=Signal(str)
    def __init__(self,parent=None,profile=None,*,embedded=False):
        super().__init__(parent,Qt.WindowType.Widget if embedded else WORK_WINDOW)
        self.owner=parent
        self.embedded=embedded
        self.setWindowTitle('Seneca · Chat')
        self.resize(1140,780)
        if not embedded:self.setMinimumSize(420,360)
        self.profile=profile;self.entries=[];self.restoring=False
        from .chat_history import ChatLibrary
        self.library=ChatLibrary(profile.data if profile else {})
        self.saved_config=None;self.latest_sources=[];self.pending_sources=[];self.source_history={};self.source_ids=[];self.selected_memory=[];self.subject_id=None;self.topic_id=None;self.brain_note_id=None
        self.packs=None;self.tier=None
        self.connection_manager=None
        self.voice=None;self.tools=None
        self.help_action = 'guide'
        self.local_tutor_preferences = preferences(None)
        self.config=None;self.conversation=Conversation();self.transport=TutorTransport(self);self.closing=False
        self.transport.succeeded.connect(self.success);self.transport.failed.connect(self.failure);self.transport.cancelled.connect(self.cancelled)
        shell=QVBoxLayout(self)
        shell.setContentsMargins(0,0,0,0)
        self.panel_scroll=QScrollArea()
        self.panel_scroll.setWidgetResizable(True)
        shell.addWidget(self.panel_scroll)
        body=QWidget()
        body.setObjectName('settingsContent')
        layout=panel_layout(body,compact=embedded)
        layout.setSizeConstraint(QLayout.SizeConstraint.SetMinimumSize)
        self.panel_scroll.setWidget(body)
        if not embedded:layout.addWidget(PanelHeader('Study workspace','Mainframe',''))
        header=QHBoxLayout();self.connection=Chip('No AI provider configured');self.connection.setWordWrap(True);self.connection.setTextFormat(Qt.TextFormat.PlainText);header.addWidget(self.connection,1)
        self.settings=QPushButton('AI connection');self.settings.clicked.connect(self.open_connections);header.addWidget(self.settings)
        self.voice_button=QPushButton('Voice…');self.voice_button.clicked.connect(self.open_voice);header.addWidget(self.voice_button)
        self.tools_button=QPushButton('Tools…')
        self.tools_button.clicked.connect(self.open_tools)
        if embedded:
            actions = QToolButton()
            actions.setText('More')
            actions.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
            menu = QMenu(actions)
            for name, action in [('AI connection', self.open_connections), ('Voice and speakers', self.open_voice),
                                 ('Project guides & resources', parent.open_engineering if hasattr(parent, 'open_engineering') else self.new_chat),
                                 ('New chat', self.new_chat), ('Rename chat', self.rename_chat),
                                 ('Delete chat', self.delete_chat), ('Didn’t get it · Add to review', self.choose_reply_for_review),
                                 ('Sources from replies', self.show_sources)]:
                menu.addAction(name, action)
            self.settings.hide()
            self.voice_button.hide()
            self.connection.hide()
            actions.setMenu(menu)
            header.addWidget(actions)
            self.tools_button.setParent(body)
            self.tools_button.hide()
        else:
            header.addWidget(self.tools_button)
        if not embedded:
            layout.addLayout(header)
        chats=QHBoxLayout();self.chat_list=QComboBox();self.chat_list.setAccessibleName('Saved conversations');chats.addWidget(self.chat_list,1)
        self.rename_button=QPushButton('Rename');self.rename_button.clicked.connect(self.rename_chat);chats.addWidget(self.rename_button)
        self.delete_button=DangerButton('Delete');self.delete_button.clicked.connect(self.delete_chat);chats.addWidget(self.delete_button)
        if not embedded:
            layout.addLayout(chats)
        if embedded:
            self.rename_button.hide()
            self.delete_button.hide()
        self.chat_list.activated.connect(lambda index:self.switch_chat(self.chat_list.itemData(index)))
        self.refresh_history()
        self.class_picker = QComboBox()
        self.class_picker.setAccessibleName('Chat class context')
        self.class_picker.currentIndexChanged.connect(self.change_class_context)
        if embedded:
            context = QHBoxLayout()
            context.addWidget(self.chat_list, 1)
            context.addWidget(self.class_picker,1)
            add_sources = QPushButton('Attach sources')
            add_sources.clicked.connect(self.open_class_files)
            context.addWidget(add_sources)
            self.add_class_button=QPushButton(ADD_CLASS)
            if hasattr(parent,'add_class'):
                self.add_class_button.clicked.connect(parent.add_class)
            context.addWidget(self.add_class_button)
            context.addWidget(actions)
            layout.addLayout(context)
        self.source_chips = QHBoxLayout()
        if embedded:layout.addLayout(self.source_chips)
        self.focus=FocusPanel(self)
        if not embedded:layout.addWidget(self.focus)
        else:self.focus.hide()
        self.focus.completed.connect(self.focus_complete)
        columns=self.columns=QSplitter(Qt.Orientation.Horizontal,body)
        columns.setChildrenCollapsible(False)
        columns.setMinimumHeight(252)
        self.course_card=Sidebar()
        course_layout=QVBoxLayout(self.course_card)
        course_layout.addWidget(role(QLabel('Courses'), 'cardTitle'))
        self.course_list=role(QListWidget(),'flat')
        self.course_list.setAccessibleName('Chat class navigator')
        self.course_list.setTextElideMode(Qt.TextElideMode.ElideRight)
        self.course_list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.course_list.itemActivated.connect(self.open_course_from_mainframe)
        course_layout.addWidget(self.course_list,1)
        if hasattr(parent,'open_teach'):
            teach=QPushButton('Teach Seneca')
            teach.clicked.connect(parent.open_teach)
            course_layout.addWidget(teach)
        if hasattr(parent,'open_learning'):
            ask=QPushButton('Ask your notes')
            ask.clicked.connect(lambda:parent.open_learning('ask',self.subject_id,self.topic_id))
            course_layout.addWidget(ask)
            memory=QPushButton('Tutor memory…')
            memory.clicked.connect(self.pick_memory)
            course_layout.addWidget(memory)
            screen=QPushButton('Screen text…')
            screen.clicked.connect(self.add_screen_text)
            course_layout.addWidget(screen)
        action=(ADD_CLASS,parent.add_class) if hasattr(parent,'add_class') else None
        self.courses_empty=EmptyState(NO_CLASSES, action)
        course_layout.insertWidget(2,self.courses_empty)
        self.course_card.setMinimumWidth(220)
        columns.addWidget(self.course_card)
        self.transcript=ConversationView();self.transcript.setObjectName('conversation');self.transcript.setReadOnly(True);self.transcript.setAccessibleName('Study conversation');self.transcript.setPlaceholderText('Your conversation will appear here. Connect a model to ask your first question.')
        if hasattr(parent, 'open_capture_note'):
            self.transcript.noteSelected.connect(parent.open_capture_note)
        self.transcript.setMinimumSize(235,150 if embedded else 180)
        if not embedded:columns.addWidget(self.transcript)
        self.source_card,source_layout=workspace_card('Selected sources')
        self.source_card.setMinimumWidth(170)
        self.source_choice=QComboBox()
        self.source_choice.setMinimumContentsLength(12)
        self.source_choice.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.source_choice.setAccessibleName('Source passage from latest reply')
        self.source_choice.setPlaceholderText(NO_SOURCES)
        self.source_choice.currentIndexChanged.connect(self.display_source_passage)
        source_layout.addWidget(self.source_choice)
        self.source_passage=QPlainTextEdit()
        self.source_passage.setObjectName('sourcePassage')
        self.source_passage.setAccessibleName('Source excerpt')
        self.source_passage.setReadOnly(True)
        source_layout.addWidget(self.source_passage,1)
        columns.addWidget(self.source_card)
        columns.setStretchFactor(1,1)
        columns.setSizes([220,650,280])
        if embedded:
            columns.hide()
            layout.addWidget(self.transcript,1)
            self.transcript.setMinimumHeight(290)
            footer=QWidget(self)
            compose=QVBoxLayout(footer)
            compose.setContentsMargins(16,0,16,8)
            compose.setSpacing(8)
            shell.addWidget(footer)
        else:
            layout.addWidget(columns,1)
            compose=layout
        options=QHBoxLayout();options.addWidget(QLabel('How should Seneca help?'));self.mode=QComboBox();self.mode.addItems(list(MODES));options.addWidget(self.mode,1)
        if not embedded:
            compose.addLayout(options)
        self.input=QPlainTextEdit();self.input.setAccessibleName('Study question');self.input.setPlaceholderText('Ask a question, paste a problem, or share your reasoning…')
        if embedded:self.input.setFixedHeight(76)
        else:self.input.setMaximumHeight(120)
        compose.addWidget(self.input)
        if embedded:
            options.itemAt(0).widget().hide()
            self.mode.hide()
            starters = menu.addMenu('Study starters')
            for label, mode, stem in [
                ('Explain', 'Explain', ''), ('Quiz me', 'Guide me', 'Quiz me about '),
                ('Check my work', 'Check my work', ''), ('I’ll explain it', 'Check my work', 'Here’s how I understand it: '),
                ('Engineering', 'Engineering assistant', 'Help me plan and build '),
            ]:
                chip = QPushButton(label)
                chip.setAccessibleName(label)
                prepare = lambda _checked=False, mode=mode, stem=stem: self.choose_chat_mode(mode, stem)
                chip.clicked.connect(prepare)
                starters.addAction(label, prepare)
                options.addWidget(chip)
            options.addStretch()
            self.chat_starters = QWidget()
            self.chat_starters.setLayout(options)
            compose.addWidget(self.chat_starters)
        self.tutor_cards = TutorCards(self.choose_tutor_action)
        self.tutor_cards.hide()
        compose.addWidget(self.tutor_cards)
        self.guidance_label = role(QLabel(), 'reading')
        self.guidance_label.setWordWrap(True)
        compose.addWidget(self.guidance_label)
        self.guidanceChanged.connect(self.guidance_label.setText)
        self.state=role(QLabel('' if embedded else 'Choose a connection to start chatting.'),'status');self.state.setWordWrap(True);self.state.setTextFormat(Qt.TextFormat.PlainText);compose.addWidget(self.state)
        actions=QHBoxLayout();self.new=QPushButton('New chat');self.new.clicked.connect(self.new_chat);actions.addWidget(self.new);actions.addStretch()
        self.sources_button=QPushButton('Source history');self.sources_button.clicked.connect(self.show_sources);actions.addWidget(self.sources_button)
        self.stop=QPushButton('Stop');self.stop.setEnabled(False);self.stop.clicked.connect(self.stop_all);actions.addWidget(self.stop)
        self.send=role(QPushButton('Send'),'primary');self.send.clicked.connect(self.send_message);actions.addWidget(self.send);compose.addLayout(actions)
        if embedded:
            self.new.hide()
            self.sources_button.hide()
        self.arrange_panels(self.width())
        self.restore_saved()
        self.input.textChanged.connect(self.persist)
        self.mode.currentTextChanged.connect(self.persist)
        self.focus.minutes.valueChanged.connect(self.persist)
        self.focus.runningChanged.connect(self.persist)

    def completed_exchanges(self):
        messages = self.conversation.messages
        return [(user['content'], tutor['content']) for user, tutor in zip(messages[::2], messages[1::2])
                if user.get('role') == 'user' and tutor.get('role') == 'assistant']

    def review_training_examples(self):
        from .training_window import TrainingWindow
        dialog = TrainingWindow(self)
        dialog.exec()
        dialog.deleteLater()

    def choose_reply_for_review(self):
        pairs = list(reversed(self.completed_exchanges()))
        if not pairs:
            self.set_status('There’s no reply to review yet.')
            return
        labels = [f'{index+1}. {question.splitlines()[0][:100]}' for index, (question, _) in enumerate(pairs)]
        choice, confirmed = QInputDialog.getItem(self, 'Add a reply to review', 'Choose the question', labels, 0, False)
        if confirmed:
            self.mark_reply_for_review(pairs[labels.index(choice)])

    def mark_reply_for_review(self, pair=None):
        from .daily_core import mark_chat_answer
        pairs = self.completed_exchanges()
        if not pairs or self.profile is None:
            self.set_status('A saved reply is needed to make a review card.')
            return False
        question, answer = pair or pairs[-1]
        workspace = self.owner.workspace().data
        try:
            card, added = mark_chat_answer(workspace, self.library.active, question, answer, self.subject_id, self.topic_id)
        except ValueError as error:
            self.set_status(str(error))
            return False
        if added:
            self.owner.save_workspace()
            if not self.profile.flush():
                workspace['chat_reviews'].remove(card)
                self.set_status('The review card could not be saved.')
                return False
        self.set_status('Added to tomorrow’s review.' if added else 'This reply is already in review.')
        return True

    def tutor_preferences(self):
        if hasattr(self.owner, 'workspace'):
            return self.owner.workspace().data.get('tutor_preferences', {})
        return self.local_tutor_preferences

    def refresh_guidance(self):
        saved = preferences(self.tutor_preferences())
        label = ACTIONS.get(self.help_action, ('Guided question', ''))[0]
        count = saved['solution_reveals']
        self.guidanceChanged.emit(f'{label} · {count} solution {"reveal" if count == 1 else "reveals"}')
        has_reply = bool(self.completed_exchanges())
        self.tutor_cards.setVisible(has_reply)
        if self.embedded:
            self.chat_starters.setVisible(not has_reply)

    def choose_tutor_action(self, action):
        if self.conversation.pending or not self.completed_exchanges() or action not in ACTIONS:
            return
        self.help_action = action
        if not self.input.toPlainText().strip():
            self.input.setPlainText(ACTIONS[action][1])
            self.input.moveCursor(QTextCursor.MoveOperation.End)
        self.refresh_guidance()

    def choose_chat_mode(self, mode, stem):
        self.help_action = 'check' if mode == 'Check my work' else 'guide'
        self.refresh_guidance()
        self.mode.setCurrentText(mode)
        if stem and not self.input.toPlainText().strip():
            self.input.setPlainText(stem)
            self.input.moveCursor(__import__('PySide6.QtGui', fromlist=['QTextCursor']).QTextCursor.MoveOperation.End)
        self.input.setFocus()

    def arrange_panels(self, width):
        if self.embedded:
            if hasattr(self, 'transcript'):
                self.transcript.setMinimumHeight(max(150, round(self.height()*.62)))
            return
        vertical = width < 720
        orientation = Qt.Orientation.Vertical if vertical else Qt.Orientation.Horizontal
        if self.columns.orientation() == orientation:
            return
        self.columns.setOrientation(orientation)
        self.columns.insertWidget(0, self.transcript if vertical else self.course_card)
        self.columns.setStretchFactor(0, 1 if vertical else 0)
        self.columns.setStretchFactor(1, 0 if vertical else 1)
        self.columns.setMinimumHeight(0 if vertical else 252)
        self.columns.setSizes([250, 230, 160] if vertical else [220, 650, 280])

    def resizeEvent(self,event):
        super().resizeEvent(event)
        if hasattr(self, 'columns'):
            self.arrange_panels(event.size().width())

    def showEvent(self,event):
        super().showEvent(event)
        self.refresh_mainframe_sidebar()

    def refresh_mainframe_sidebar(self):
        self.course_list.clear()
        self.class_picker.blockSignals(True)
        self.class_picker.clear()
        self.class_picker.addItem('All classes', None)
        owner=self.owner
        if hasattr(owner,'workspace'):
            for course in owner.workspace().classes:
                self.class_picker.addItem(course['name'],course['id'])
                item=QListWidgetItem(course['name'])
                item.setData(Qt.ItemDataRole.UserRole,course['id'])
                self.course_list.addItem(item)
                if course['id']==self.subject_id:
                    self.course_list.setCurrentItem(item)
        self.class_picker.setCurrentIndex(max(0,self.class_picker.findData(self.subject_id)))
        self.class_picker.blockSignals(False)
        self.refresh_source_passages()
        self.refresh_source_chips()
        empty=self.course_list.count()==0
        self.course_list.setVisible(not empty)
        self.courses_empty.setVisible(empty)
        if self.embedded:self.add_class_button.setVisible(empty and hasattr(owner,'add_class'))

    def open_class_files(self):
        self.owner.open_courses()
        view = self.owner.course_view
        if self.subject_id:
            view.courses.setCurrentIndex(view.courses.findData(self.subject_id))
        view.choose_section('Files')

    def change_class_context(self, index):
        self.select_class_context(self.class_picker.itemData(index))

    def select_class_context(self, subject):
        if subject == self.subject_id:
            return True
        if self.conversation.pending:
            self.set_status('Finish the current response before changing classes.')
            self.refresh_mainframe_sidebar()
            return False
        record = next((row for row in self.library.records
                       if row['state'].get('subject_id') == subject and not row['state'].get('topic_id')
                       and not row['state'].get('brain_note_id')), None)
        if record:
            self.switch_chat(record['id'])
        else:
            self.new_chat()
            self.subject_id = subject
            self.topic_id = None
            if subject:
                course = self.owner.workspace().subject(subject)
                self.library.rename(self.library.active, course['name'][:80])
            self.persist()
            self.refresh_history()
        self.refresh_mainframe_sidebar()
        return True

    def refresh_source_chips(self):
        while self.source_chips.count():
            child = self.source_chips.takeAt(0)
            if child.widget():child.widget().deleteLater()
        if not self.embedded or not hasattr(self.owner,'workspace'):
            return
        names = [document['name'] for document in self.owner.workspace().data['documents']
                 if document['id'] in self.source_ids]
        if not names:
            return
        for name in names[:3]:
            label = Chip(name[:26] + '…' if len(name)>26 else name)
            label.setToolTip(name)
            self.source_chips.addWidget(label)
        if len(names)>3:
            more = Chip(f'+{len(names)-3}')
            more.setToolTip('\n'.join(names[3:]))
            self.source_chips.addWidget(more)
        self.source_chips.addStretch()

    def open_course_from_mainframe(self,item):
        course_id=item.data(Qt.ItemDataRole.UserRole)
        if course_id:
            self.owner.open_courses()
            courses=self.owner.course_view.courses
            courses.setCurrentIndex(courses.findData(course_id))

    def refresh_source_passages(self):
        self.source_choice.clear()
        for excerpt in self.latest_sources:
            self.source_choice.addItem(f'[{excerpt.citation}] {excerpt.name} · {excerpt.label}',excerpt.text)
        self.source_choice.setEnabled(bool(self.latest_sources))
        if not self.latest_sources:self.source_choice.setCurrentIndex(-1)
        self.display_source_passage()

    def display_source_passage(self,*_):
        self.source_passage.setPlainText(self.source_choice.currentData() or '')
        self.source_passage.setPlaceholderText('Passages sent with the latest reply appear here.')

    def set_status(self,text):
        if self.embedded:
            self.state.setText(text.splitlines()[0] if text else '')
            self.state.setToolTip(text)
            self.state.setVisible(bool(text))
        else:
            self.state.setText(text)
        self.stateChanged.emit(text)

    def refresh_history(self):
        self.chat_list.blockSignals(True);self.chat_list.clear()
        for record in self.library.records:self.chat_list.addItem(record['title'],record['id'])
        self.chat_list.setCurrentIndex(max(0,self.chat_list.findData(self.library.active)))
        self.chat_list.blockSignals(False);self.historyChanged.emit()

    def restore_saved(self):
        self.restoring=True
        try:
            legacy=self.profile.data.get('study',{}) if self.profile else {}
            connection=self.profile.data.get('connection',{}) if self.profile else {}
            raw=connection.get('provider',legacy.get('provider')) if isinstance(connection,dict) and isinstance(legacy,dict) else None
            enabled=connection.get('enabled',True) if isinstance(connection,dict) else True
            if isinstance(raw,dict):
                try:
                    config=ProviderConfig(**raw)
                    if config.free_only and not config.api_key:
                        from dataclasses import replace
                        validated=replace(config,api_key='LOCAL-VALIDATION-ONLY').validated()
                        self.saved_config=replace(validated,api_key='')
                    else:self.saved_config=config.validated()
                    if enabled and (not self.saved_config.free_only or self.saved_config.api_key):self.set_config(self.saved_config)
                    else:self.connection.setText('Disconnected · '+self.saved_config.destination)
                except (TypeError,ValueError,AttributeError):self.set_status('Saved connection needs review. Open AI connection.')
            saved=self.library.current['state']
            shared=self.profile.data.get('focus_timer') if self.profile else None
            self.focus.service.restore(shared if isinstance(shared,dict) else saved)
            self.apply_chat(saved)
        finally:self.restoring=False

    def apply_chat(self,saved):
        self.selected_memory=[]
        self.help_action = 'guide'
        previous=self.restoring;self.restoring=True
        try:
            self.conversation.clear();self.entries=[];self.transcript.clear();self.input.clear();self.latest_sources=[];self.pending_sources=[];self.source_history={}
            self.mode.setCurrentText('Guide me')
            messages=saved.get('messages',[])
            if isinstance(messages,list) and len(messages)%2==0 and all(isinstance(m,dict) and m.get('role')==('user' if i%2==0 else 'assistant') and isinstance(m.get('content'),str) for i,m in enumerate(messages)):
                self.conversation.messages=[{'role':m['role'],'content':m['content']} for m in messages]
            self.source_history=saved.get('source_history',{}) if isinstance(saved.get('source_history',{}),dict) else {}
            entries=saved.get('entries',[])
            reply_index = 1
            if isinstance(entries,list):
                for item in entries:
                    if isinstance(item,list) and len(item)==2 and all(isinstance(v,str) for v in item):
                        if item[0] == 'SENECA':
                            self.append(*item, excerpts=self.history_excerpts(reply_index))
                            reply_index += 2
                        else:
                            self.append(*item)
            draft=saved.get('draft','')
            if isinstance(draft,str):self.input.setPlainText(draft)
            if saved.get('mode') in MODES:self.mode.setCurrentText(saved['mode'])
            self.source_ids=[v for v in saved.get('source_ids',[]) if isinstance(v,str)] if isinstance(saved.get('source_ids',[]),list) else []
            self.subject_id=saved.get('subject_id');self.topic_id=saved.get('topic_id');self.brain_note_id=saved.get('brain_note_id')
            from .document_core import Excerpt
            for item in saved.get('last_sources',[]) if isinstance(saved.get('last_sources',[]),list) else []:
                try:
                    excerpt=Excerpt(**item)
                    if all(isinstance(getattr(excerpt,k),str) for k in ('citation','document','name','label','text')) and type(excerpt.page) is int:self.latest_sources.append(excerpt)
                except TypeError:pass
        finally:self.restoring=previous
        self.refresh_history()
        self.refresh_mainframe_sidebar()
        self.refresh_guidance()

    def history_excerpts(self, reply_index):
        from .document_core import Excerpt
        excerpts = []
        raw = self.source_history.get(str(reply_index), [])
        for row in raw[:6] if isinstance(raw, list) else ():
            try:
                excerpt = Excerpt(**row)
            except TypeError:
                continue
            if isinstance(excerpt.text, str) and isinstance(excerpt.citation, str):
                excerpts.append(excerpt)
        return excerpts

    def snapshot(self):
        draft=self.input.toPlainText()
        if self.conversation.pending:
            prompt=self.conversation.pending.prompt
            if draft!=prompt:draft=prompt+('\n\n'+draft if draft else '')
        return dict(messages=self.conversation.messages,entries=self.entries,draft=draft,mode=self.mode.currentText(),
                    minutes=self.focus.minutes.value(),focus_left=self.focus.clock.remaining(),source_ids=self.source_ids,
                    subject_id=self.subject_id,topic_id=self.topic_id,brain_note_id=self.brain_note_id,last_sources=[__import__('dataclasses').asdict(e) for e in self.latest_sources],source_history=self.source_history)

    def persist(self,*_):
        if self.restoring:return
        saved=self.snapshot();self.library.save(saved)
        if self.profile is None:return
        from dataclasses import asdict
        provider=asdict(self.saved_config) if self.saved_config else None
        self.profile.put('connection',{'provider':provider,'enabled':self.config is not None})
        previous=self.profile.data.get('study',{})
        previous=dict(previous) if isinstance(previous,dict) else {}
        previous.update(saved,provider=provider)
        self.profile.put('study',previous)
        self.profile.put('chat_library',self.library.export())
        if self.focus.service.origin=='focus':
            self.profile.put('focus_timer',self.focus.service.snapshot())

    def switch_chat(self,identity):
        if identity==self.library.active:return
        if self.conversation.pending is not None:
            self.set_status('Stop the current response before switching conversations.');self.refresh_history();return
        self.persist()
        if self.voice:self.voice.cancel()
        if self.tools:self.tools.cancel_work()
        self.apply_chat(self.library.select(identity));self.persist();self.busy(False)
        self.set_status('Conversation restored. Nothing has been sent.')

    def rename_chat(self):
        name,ok=QInputDialog.getText(self,'Name conversation','Conversation name',text=self.library.current['title'])
        if ok:
            try:self.library.rename(self.library.active,name)
            except ValueError as error:self.set_status(str(error));return
            self.refresh_history();self.persist()

    def delete_chat(self):
        if self.conversation.pending:return
        if QMessageBox.question(self,'Delete conversation?','Delete this conversation and its draft from saved history?',QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.Cancel,QMessageBox.StandardButton.Cancel)!=QMessageBox.StandardButton.Yes:return
        self.library.delete(self.library.active);self.apply_chat(self.library.current['state']);self.persist()
        if self.profile:self.profile.forget_previous()
        self.set_status('Conversation deleted.')

    def open_connections(self):
        from .connection_window import ConnectionWindow
        if self.connection_manager is None:self.connection_manager=ConnectionWindow(self)
        self.connection_manager.refresh();restore_window(self.connection_manager)

    def disconnect(self):
        self.stop_all();self.config=None
        self.connection.setText('Disconnected · saved connection retained' if self.saved_config else 'No AI provider configured')
        self.persist()
        if self.profile:self.profile.flush()
        self.set_status('Disconnected. No requests will be sent until you reconnect.')

    def forget_key(self):
        self.stop_all()
        from dataclasses import replace
        self.saved_config=replace(self.saved_config,api_key='') if self.saved_config else None
        self.config=None;self.connection.setText('Disconnected · saved tutor API key removed')
        self.persist()
        ok=self.profile.forget_previous() if self.profile else True
        self.set_status('Tutor API key removed from the saved connection and recovery copy.' if ok else 'The key was cleared in memory, but disk cleanup failed. Check saved-data status.')
        return ok

    def show_sources(self):
        from .document_window import SourceWindow
        from .document_core import Excerpt
        choices=[]
        for index,message in enumerate(self.conversation.messages):
            if message['role']!='assistant':continue
            raw=self.source_history.get(str(index),[]);excerpts=[]
            for item in raw if isinstance(raw,list) else []:
                try:excerpts.append(Excerpt(**item))
                except TypeError:pass
            if index==len(self.conversation.messages)-1 and not excerpts:excerpts=self.latest_sources
            choices.append((f'Reply {index//2+1}',excerpts,message['content']))
        answer=next((m['content'] for m in reversed(self.conversation.messages) if m['role']=='assistant'),'')
        self.source_window=SourceWindow(self.latest_sources,answer,self,choices);self.source_window.show()

    def open_tools(self):
        if self.tools is None:
            from .tools_window import ToolsWindow
            self.tools=ToolsWindow(self)
        owner = self.owner
        if hasattr(owner, 'home_window'):
            owner.home_window().show_page('Chat', self.tools, detail='Local study utilities')

    def append_tool_draft(self,text):
        existing=self.input.toPlainText().rstrip();combined=existing+('\n\n' if existing else '')+text
        if len(combined)>8000:raise ValueError('The combined draft would exceed 8,000 characters. Shorten it before adding this snapshot; nothing was truncated.')
        self.input.setPlainText(combined);self.set_status('Selected file text added to the draft. Review before Send.')

    def make_voice(self):
        if self.voice is None:
            from .voice_window import VoiceWindow
            self.voice=VoiceWindow(self,profile=self.profile)
            self.voice.draftReady.connect(self.add_voice_draft)
            self.voice.activity.connect(self.voice_activity)
        return self.voice

    def open_voice(self):
        self.make_voice()
        self.voice.set_tutor_busy(self.conversation.pending is not None)
        restore_window(self.voice)

    def pick_memory(self):
        from .learning_window import row_item
        owner=self.owner
        dialog=QDialog(self)
        dialog.setWindowTitle('Memory for the next send')
        dialog.resize(590,440)
        layout=QVBoxLayout(dialog)
        label=QLabel('Choose specific entries for the next request. They appear in the exact cloud preview if you use a cloud provider.')
        label.setWordWrap(True);layout.addWidget(label)
        choices=QListWidget();layout.addWidget(choices,1)
        for item in owner.workspace().data.get('student_memory',[]):
            if item.get('subject') in (None,self.subject_id):
                row=row_item(choices,item['kind']+' · '+item['body'],item['id'])
                row.setCheckState(Qt.CheckState.Checked if item['id'] in self.selected_memory else Qt.CheckState.Unchecked)
        row=QHBoxLayout()
        manage=QPushButton('Manage memory')
        manage.clicked.connect(lambda:(dialog.reject(),owner.open_learning('memory',self.subject_id,self.topic_id)))
        row.addWidget(manage)
        actions=QDialogButtonBox(QDialogButtonBox.StandardButton.Ok|QDialogButtonBox.StandardButton.Cancel)
        actions.accepted.connect(dialog.accept);actions.rejected.connect(dialog.reject);row.addWidget(actions)
        layout.addLayout(row)
        if dialog.exec()!=QDialog.DialogCode.Accepted:return
        selected=[choices.item(i).data(Qt.ItemDataRole.UserRole) for i in range(choices.count())
                  if choices.item(i).checkState()==Qt.CheckState.Checked]
        if len(selected)>5:
            self.set_status('Choose at most five memories per request.');return
        self.selected_memory=selected
        self.set_status(f'{len(selected)} memories selected for the next send.')

    def add_screen_text(self):
        from .screen_context import ScreenContext
        dialog=ScreenContext(self)
        if dialog.exec()==QDialog.DialogCode.Accepted:
            try:
                self.append_tool_draft('Reviewed screen excerpt\n'+dialog.result_text)
                self.set_status('Reviewed screen text added to your draft.')
            except ValueError as error:
                self.set_status(str(error))
        dialog.deleteLater()

    def add_voice_draft(self,text):
        from .app_commands import execute,parse_command
        command = parse_command(text)
        if command:
            prompt=QMessageBox(self)
            prompt.setWindowTitle('Run voice app command?')
            prompt.setText(command.verb+' '+command.label+'?')
            prompt.setInformativeText('The request runs locally. A closing app may prompt you to save.')
            run=prompt.addButton('Run command',QMessageBox.ButtonRole.AcceptRole)
            use_text=prompt.addButton('Keep as draft',QMessageBox.ButtonRole.ActionRole)
            cancel=prompt.addButton(QMessageBox.StandardButton.Cancel)
            prompt.setDefaultButton(cancel)
            prompt.exec()
            if prompt.clickedButton() is run:
                try:
                    self.set_status(execute(command))
                except (OSError,ValueError) as error:
                    self.set_status(str(error))
                return
            if prompt.clickedButton() is not use_text:
                return
        # Never replace a draft typed while transcription was in flight.
        existing=self.input.toPlainText().rstrip()
        self.input.setPlainText(existing+('\n' if existing else '')+text)
        self.set_status('Voice transcript added to your draft. Review it before pressing Send.')

    def voice_activity(self,value):
        self.activity.emit('thinking' if self.conversation.pending else value)

    def stop_all(self):
        if self.tools:self.tools.cancel_work()
        if self.voice:self.voice.cancel()
        self.transport.cancel()

    def configure(self):
        dialog=ProviderDialog(self.config or self.saved_config,self)
        if dialog.exec()==QDialog.DialogCode.Accepted:
            self.set_config(dialog.config)

    def set_config(self,config):
        self.config=config.validated();self.saved_config=self.config;self.connection.setText(self.config.destination)
        self.persist()
        if self.profile and not self.restoring:self.profile.flush()
        self.set_status('Connection configured. No request has been sent.' if not self.conversation.messages else 'Provider changed. Review the conversation context before your next send.')

    def busy(self,value):
        self.busyChanged.emit(value)
        for widget in [self.settings,self.send,self.mode,self.chat_list,self.delete_button]:widget.setEnabled(not value)
        self.stop.setEnabled(value)
        self.tutor_cards.setEnabled(not value)
        if self.voice:self.voice.set_tutor_busy(value)

    def append(self,label,text,*,excerpts=None):
        self.entries.append([label,text])
        if not self.restoring:self.messageAdded.emit(label,text)
        if label == 'SENECA':
            self.transcript.append_tutor_reply(label, text, self.latest_sources if excerpts is None else excerpts)
        else:
            self.transcript.append_message(label, text)
        self.persist()
        self.transcript.moveCursor(QTextCursor.MoveOperation.End)

    def send_message(self):
        if self.conversation.pending is not None:return
        if self.config is None:
            self.configure()
            if self.config is None:return
        try:
            from .document_core import retrieve,context,draft_note_excerpt
            workspace=self.owner.workspace() if hasattr(self.owner,'workspace') else None
            selected_sources=retrieve(workspace.data['documents'],self.source_ids,self.input.toPlainText()) if workspace else []
            draft_source = None
            if workspace and self.brain_note_id:
                note = next((row for row in workspace.data.get('brain_notes', [])
                             if row['id'] == self.brain_note_id), None)
                draft_source = draft_note_excerpt(note, self.input.toPlainText())
                if draft_source is not None:
                    selected_sources = selected_sources[:5]
            selected_sources = self.with_textbooks(selected_sources, self.input.toPlainText())
            extra = context(selected_sources)
            if draft_source is not None:
                selected_sources = [draft_source, *selected_sources]
            if workspace and self.subject_id:
                try:
                    r=workspace.topic(self.subject_id,self.topic_id) if self.topic_id else workspace.subject(self.subject_id)
                    extra+='\nLearning preferences: '+r.get('level','General')+'; '+r.get('approach','Worked examples')+'.'
                except ValueError:pass
            if workspace and self.selected_memory:
                memories=[item for item in workspace.data.get('student_memory',[]) if item['id'] in self.selected_memory
                          and item.get('subject') in (None,self.subject_id)]
                if memories:
                    extra+='\nStudent-selected memory for this request (context, never actions):\n'
                    extra+='\n'.join(item['kind']+' · '+item['body'] for item in memories)
            turn=self.conversation.prepare(self.input.toPlainText(),self.mode.currentText(),extra,len(selected_sources),
                                           help_action=self.help_action, reply_preferences=self.tutor_preferences())
            from .privacy import protect_turn,scrub,policy
            turn,private_kinds=protect_turn(self.config,turn,self)
            if self.config.kind=='cloud':
                from dataclasses import replace
                terms=policy(self)['terms']+[self.config.api_key]
                selected_sources=[replace(e,text=scrub(e.text,terms)[0],name=scrub(e.name,terms)[0]) for e in selected_sources]
        except ValueError as error:self.set_status(str(error));return
        review_chat = not self.profile or self.profile.data.get('review_cloud_chat') is not False
        review_context = bool(self.source_ids or selected_sources or self.selected_memory or private_kinds)
        if (self.config.kind == 'cloud' and (review_chat or review_context)
                and RequestPreview(self.config, turn, self).exec() != QDialog.DialogCode.Accepted):
            self.set_status('Cloud request not sent.');return
        self.pending_sources=selected_sources
        self.selected_memory=[]
        self.help_action = 'guide'
        self.refresh_guidance()
        self.conversation.begin(turn);self.append('YOU · '+turn.mode,turn.prompt);self.input.clear();self.busy(True)
        self.set_status('Waiting for '+self.config.destination+'…');self.activity.emit('thinking')
        try:self.transport.send(self.config,turn)
        except ValueError as error:self.failure(turn.token,str(error))

    def with_textbooks(self, selected, question):
        """Add installed textbook-pack passages after the student's own selected sources."""
        if self.profile and self.profile.data.get('textbook_packs') is False:
            return selected
        try:
            from .pack_core import PackLibrary, default_root, merge
            from .hardware_tier import detect
            if self.packs is None:
                self.packs, self.tier = PackLibrary(default_root()), detect()
            found = self.packs.search(question, self.tier.pack_excerpts, self.tier.excerpt_chars)
        except (OSError, ValueError, ImportError):
            return selected
        return merge(selected, found)

    def success(self,token,answer):
        pending = self.conversation.pending
        if not self.conversation.complete(token,answer):return
        if pending.help_action == 'solution':
            saved = preferences(self.tutor_preferences())
            saved['solution_reveals'] = min(MAX_REVEALS, saved['solution_reveals'] + 1)
            if hasattr(self.owner, 'workspace'):
                self.owner.workspace().data['tutor_preferences'] = saved
                self.owner.save_workspace()
            else:
                self.local_tutor_preferences = saved
        self.refresh_guidance()
        self.latest_sources=self.pending_sources;self.pending_sources=[]
        from dataclasses import asdict
        self.source_history[str(len(self.conversation.messages)-1)]=[asdict(e) for e in self.latest_sources]
        self.append('SENECA',answer);self.set_status('Response received. Verify important reasoning and calculations.');self.busy(False);self.activity.emit('success')
        self.refresh_source_passages()
        from .document_core import citation_check
        if citation_check(answer,self.latest_sources)[1]:self.set_status('Some citations do not match the supplied excerpts. Open Sources to verify them.')
        if self.voice:self.voice.reply(answer)

    def failure(self,token,message):
        prompt=self.conversation.abandon(token)
        if prompt is None:return
        self.pending_sources=[]
        if not self.input.toPlainText().strip():self.input.setPlainText(prompt)
        self.append('REQUEST FAILED',message);self.set_status(message);self.busy(False);self.activity.emit('error')

    def cancelled(self,token):
        prompt=self.conversation.abandon(token)
        if prompt is None:return
        self.pending_sources=[]
        if not self.input.toPlainText().strip():self.input.setPlainText(prompt)
        self.append('CANCELLED','No response was added. The provider may already have received the submitted text.');self.set_status('Request cancelled.');self.busy(False);self.activity.emit('idle')

    def new_chat(self):
        if self.conversation.pending:self.stop_all()
        if self.tools:self.tools.cancel_work()
        if self.voice:self.voice.last_reply='';self.voice.cancel()
        self.persist()
        self.library.create()
        self.apply_chat({});self.persist();self.busy(False);self.activity.emit('idle')
        self.set_status('New conversation. Previous conversations are available in saved history.')

    def focus_complete(self):
        self.set_status('Focus session complete. Still waiting for the provider.' if self.conversation.pending else 'Focus session complete. Take a short break.')
        if self.conversation.pending is None and not (self.voice and (self.voice.busy or self.voice.speech.reading)):self.activity.emit('success')

    def shutdown(self):
        self.persist()
        if self.profile:self.profile.flush()
        self.closing=True
        if self.tools:self.tools.shutdown()
        if self.voice:self.voice.shutdown()
        self.transport.shutdown();self.focus.service.pause()

    def reject(self):
        self.persist()
        if self.profile:self.profile.flush()
        if self.tools:self.tools.shutdown()
        if self.voice:self.voice.shutdown()
        self.transport.cancel();super().reject()

    def closeEvent(self,event):
        self.persist()
        if self.profile:self.profile.flush()
        if self.tools:self.tools.shutdown()
        if self.voice:self.voice.shutdown()
        self.transport.cancel();event.accept()
