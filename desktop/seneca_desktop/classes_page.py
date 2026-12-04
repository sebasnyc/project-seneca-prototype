"""A student-facing home for persistent courses and original study workflows."""
from datetime import datetime
from copy import deepcopy
from PySide6.QtCore import Qt,QDateTime,QSignalBlocker
from PySide6.QtWidgets import (QDialog,QVBoxLayout,QHBoxLayout,QLabel,QComboBox,QPushButton,QTabWidget,QWidget,QPlainTextEdit,QListWidget,QListWidgetItem,QInputDialog,QMessageBox,QFileDialog,QDateTimeEdit,QSpinBox,QFormLayout,QDialogButtonBox,QCheckBox,QScrollArea,QLayout,QToolButton,QMenu,QLineEdit)
from .ui.components import Toast, EmptyState, SecondaryButton, Sidebar, panel_layout
from .strings import ADD_CLASS, NO_CLASSES, NO_TOPICS
from .theme import PanelHeader, role, WORK_WINDOW, workspace_card
from .workspace_core import key,text
from .course_core import LEVELS,APPROACHES,make_revision,study_pack


class ClassesPage(QWidget):
    def __init__(self, owner, *, embedded=True):
        super().__init__();self.owner=owner;self.loading=False;self.player=None;self.lookup=None
        self.embedded=embedded
        if embedded:
            columns=QHBoxLayout(self)
            columns.setContentsMargins(8,8,8,8)
            self.class_sidebar=Sidebar()
            self.class_sidebar.setMinimumWidth(130)
            self.class_sidebar.setMaximumWidth(178)
            picker=panel_layout(self.class_sidebar,compact=True)
            picker.addWidget(role(QLabel('Your classes'),'section'))
            self.class_list=role(QListWidget(),'flat')
            self.class_list.setAccessibleName('Your classes')
            self.class_list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
            picker.addWidget(self.class_list,1)
            self.sidebar_add=self.button('+ Add a class',owner.add_class,picker)
            columns.addWidget(self.class_sidebar)
            content=QWidget()
            layout=QVBoxLayout(content)
            layout.setContentsMargins(0,0,0,0)
            columns.addWidget(content,1)
        else:
            layout=panel_layout(self)
            layout.addWidget(PanelHeader('A place for your learning','Courses','Continue at your own pace.'))
        row=QHBoxLayout();self.courses=QComboBox();self.courses.setAccessibleName('Saved classes');self.courses.currentIndexChanged.connect(self.select_course);row.addWidget(self.courses,1)
        self.topics=QComboBox();self.topics.setAccessibleName('Class topic');self.topics.currentIndexChanged.connect(self.select_topic);row.addWidget(self.topics,1);layout.addLayout(row)
        if embedded:
            self.add_class_toolbar=self.button('Add class', owner.add_class, row)
        else:
            row=QHBoxLayout();self.button('Today',owner.open_today,row);self.button('Ask Seneca',lambda:self.template('Help me understand'),row);self.button('Continue studying',self.continue_study,row);self.button('Review',self.review,row);layout.addLayout(row)
        self.courses.setPlaceholderText(NO_CLASSES)
        self.topics.setPlaceholderText(NO_TOPICS)
        self.empty_class=EmptyState('Add your first class', (ADD_CLASS, owner.add_class))
        layout.addWidget(self.empty_class)
        self.tabs=QTabWidget();layout.addWidget(self.tabs,1)
        if embedded:self.build_class_sections()
        self.build_notes();self.build_videos();self.build_practice();self.build_plan();self.build_scratch();self.build_terms()
        if embedded:
            self.class_list.currentRowChanged.connect(self.courses.setCurrentIndex)
            self.tabs.currentChanged.connect(lambda _index:self.refresh_linked_notes())
        self.tabs.currentChanged.connect(self.remember_tab)
        self.status=Toast('');self.status.setWordWrap(True);self.status.setTextFormat(Qt.TextFormat.PlainText);layout.addWidget(self.status);self.status.setVisible(False)
    def button(self,name,callback,layout):
        b=SecondaryButton(name);b.clicked.connect(callback);layout.addWidget(b);return b
    def page(self, title):
        page = QWidget()
        layout = panel_layout(page, compact=True)
        section = {'Notes': 'Notes', 'Videos': 'Files', 'Practice': 'Practice',
                   'Plan': 'Practice', 'Scratchpad': 'Notes', 'Glossary': 'Notes'}[title]
        holder = self.section_pages[section]
        if title in {'Notes', 'Glossary', 'Scratchpad'}:
            if not hasattr(self, 'class_note_tools'):
                toggle = QToolButton()
                toggle.setText('Class note tools')
                toggle.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
                self.class_note_tools = QMenu(toggle)
                toggle.setMenu(self.class_note_tools)
                holder.addWidget(toggle, alignment=Qt.AlignmentFlag.AlignLeft)
            action = self.class_note_tools.addAction('Earlier class notes' if title == 'Notes' else title)
            action.setCheckable(True)
            action.toggled.connect(page.setVisible)
            page.hide()
        elif title == 'Plan':
            toggle = QToolButton()
            toggle.setText('Study plan')
            toggle.setCheckable(True)
            toggle.toggled.connect(page.setVisible)
            holder.addWidget(toggle)
            page.hide()
        holder.addWidget(page, 1 if title == 'Practice' else 0)
        return layout

    def build_class_sections(self):
        self.section_pages = {}
        self.linked_notes_page = QWidget()
        self.linked_notes_layout = QVBoxLayout(self.linked_notes_page)
        self.linked_notes_layout.setContentsMargins(0,0,0,0)
        for name in ('Overview','Notes','Files','Assignments','Practice'):
            content = QWidget()
            content.setObjectName('settingsContent')
            layout = panel_layout(content, compact=True)
            self.section_pages[name] = layout
            if name == 'Notes':
                self.tabs.addTab(content, name)
                layout.addWidget(self.linked_notes_page, 1)
            else:
                scroll = QScrollArea()
                scroll.setWidgetResizable(True)
                scroll.setWidget(content)
                self.tabs.addTab(scroll, name)
                if name == 'Overview':
                    self.overview_scroll = scroll

        layout = self.section_pages['Overview']
        self.meeting_times = QLabel()
        self.meeting_times.setTextFormat(Qt.TextFormat.PlainText)
        self.class_summary = role(QLabel(), 'title')
        self.class_summary.setWordWrap(True)
        self.class_summary.setTextFormat(Qt.TextFormat.PlainText)
        layout.addWidget(self.class_summary)
        layout.addWidget(self.meeting_times)
        actions = QHBoxLayout()
        self.ask_class_button=self.button('Ask about this class', lambda:self.template('Help me understand'), actions)
        self.resume_class_button=self.button('Practice 5 problems',self.practice_five,actions)
        role(self.resume_class_button,'primary')
        layout.addLayout(actions)
        for title, field in [('Last time','last_time'),('Due next','due_next')]:
            card, body = workspace_card(title)
            value = role(QLabel(),'reading')
            value.setTextFormat(Qt.TextFormat.PlainText)
            value.setWordWrap(True)
            body.addWidget(value)
            setattr(self,field,value)
            layout.addWidget(card)
        self.topic_list = QListWidget()
        self.topic_list.setAccessibleName('Topics in this class')
        self.topic_list.setMaximumHeight(160)
        layout.addWidget(role(QLabel('Topics'), 'section'))
        row = QHBoxLayout()
        self.topic_input = QLineEdit()
        self.topic_input.setPlaceholderText('Topic name')
        self.topic_input.setAccessibleName('Topic name')
        self.topic_input.setMaxLength(120)
        self.topic_input.returnPressed.connect(self.add_inline_topic)
        row.addWidget(self.topic_input, 1)
        self.button('Add topic', self.add_inline_topic, row)
        self.topic_menu = QToolButton()
        self.topic_menu.setText('Topic actions')
        self.topic_menu.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        menu = QMenu(self.topic_menu)
        menu.addAction('Rename…', self.rename_inline_topic)
        menu.addAction('Delete…', self.delete_inline_topic)
        self.move_topic = menu.addAction('Move up', self.reorder_topic)
        menu.addAction('Needs work', self.mark_topic_for_review)
        menu.addAction('View mastery evidence', self.open_mastery)
        self.topic_menu.setMenu(menu)
        row.addWidget(self.topic_menu)
        layout.addLayout(row)
        layout.addWidget(self.topic_list)
        self.topic_list.currentItemChanged.connect(self.refresh_topic_actions)
        self.refresh_topic_actions()
        layout = self.section_pages['Files']
        self.documents = QListWidget()
        self.documents.setAccessibleName('Class snapshots')
        self.documents.itemDoubleClicked.connect(self.preview_class_document)
        layout.addWidget(self.documents, 1)
        row = QHBoxLayout()
        self.button('Add file…', self.import_file, row)
        self.button('Attach checked files to Chat', self.attach_files, row)
        layout.addLayout(row)

        layout = self.section_pages['Assignments']
        self.assignments = QListWidget()
        self.assignments.setAccessibleName('Assignments for this class')
        self.assignments.itemDoubleClicked.connect(lambda _item:self.edit_assignment())
        layout.addWidget(self.assignments, 1)
        buttons = QHBoxLayout()
        self.add_assignment_button = self.button('Add assignment', lambda:self.edit_assignment(new=True), buttons)
        self.edit_assignment_button = self.button('Edit selected', self.edit_assignment, buttons)
        self.button('Open calendar', self.owner.open_school, buttons)
        layout.addLayout(buttons)
        self.assignments.currentItemChanged.connect(self.update_assignment_buttons)

    def choose_section(self, name):
        for index in range(self.tabs.count()):
            if self.tabs.tabText(index) == name:
                self.tabs.setCurrentIndex(index)
                break

    def refresh_linked_notes(self):
        if self.tabs.tabText(self.tabs.currentIndex()) != 'Notes':
            return
        brain = self.owner.ensure_brain()
        if self.linked_notes_layout.indexOf(brain) < 0:
            self.linked_notes_layout.addWidget(brain)
        brain.save()
        brain.refresh_scope(self.courses.currentData(), exact=True)
        brain.refresh_list(save_current=False)
        brain.refresh_views()

    def open_linked_notes(self, subject=None):
        index = self.courses.findData(subject)
        if index >= 0:self.courses.setCurrentIndex(index)
        self.tabs.show()
        self.empty_class.hide()
        self.choose_section('Notes')
        self.refresh_linked_notes()
        return self.owner.brain

    def preview_class_document(self, item):
        identity = item.data(Qt.ItemDataRole.UserRole)
        document = next((doc for doc in self.owner.workspace().data['documents'] if doc['id'] == identity), None)
        if document:
            dialog = QDialog(self)
            dialog.setWindowTitle(document['name'])
            dialog.resize(620, 540)
            layout = panel_layout(dialog)
            text_view = QPlainTextEdit()
            text_view.setReadOnly(True)
            text_view.setPlainText('\n\n'.join(page['label']+'\n'+page['text'] for page in document['pages']))
            layout.addWidget(text_view, 1)
            self.button('Done', dialog.accept, layout)
            dialog.exec()

    def chosen_files(self):
        return [self.documents.item(index).data(Qt.ItemDataRole.UserRole)
                for index in range(self.documents.count())
                if self.documents.item(index).checkState() == Qt.CheckState.Checked]

    def attach_files(self):
        subject, _ = self.selection()
        study = self.owner.ensure_study()
        files = self.chosen_files()
        if not study.select_class_context(subject):
            return
        study.source_ids = files
        study.persist()
        study.refresh_source_chips()
        self.owner.open_study()

    def import_file(self, path=None):
        if not isinstance(path, str):
            path, _ = QFileDialog.getOpenFileName(self, 'Add study file', '', 'Study documents (*.pdf *.pptx *.txt *.md)')
        if not path:
            return
        from .document_window import DocumentImport
        try:
            dialog = DocumentImport(path, self)
            if dialog.exec() != QDialog.DialogCode.Accepted or dialog.document is None:
                return
            subject, topic = self.selection()
            dialog.document.update(subject=subject, topic=topic)
            self.owner.workspace().add_document(dialog.document)
        except (ValueError, OSError) as error:
            self.status.setText(str(error))
            return
        self.owner.save_workspace()
        self.refresh_class_details()
        self.status.setText('File added.')

    def update_assignment_buttons(self, *_):
        self.add_assignment_button.setEnabled(bool(self.courses.currentData()))
        item = self.assignments.currentItem()
        self.edit_assignment_button.setEnabled(bool(item and item.data(Qt.ItemDataRole.UserRole)))

    def edit_assignment(self, *, new=False):
        item = self.assignments.currentItem()
        identity = item.data(Qt.ItemDataRole.UserRole) if item and not new else None
        subject, topic = self.selection()
        if subject and (new or identity):
            school = self.owner.ensure_school()
            school.edit_task(existing=not new, identity=identity, subject=subject, topic=topic, parent=self)
            self.refresh_class_details()

    def refresh_class_details(self):
        subject, topic = self.selection()
        record = self.record()
        self.class_summary.setText(record['name'] if record else NO_CLASSES)
        self.documents.clear()
        self.assignments.clear()
        data = self.owner.workspace().data
        for doc in data['documents']:
            if subject and doc.get('subject') == subject and (not topic or doc.get('topic') == topic):
                item = QListWidgetItem(doc['name'])
                item.setData(Qt.ItemDataRole.UserRole,doc['id'])
                study = getattr(self.owner, 'study', None)
                item.setCheckState(Qt.CheckState.Checked if study and doc['id'] in study.source_ids else Qt.CheckState.Unchecked)
                self.documents.addItem(item)
        if not self.documents.count():
            self.documents.addItem('No snapshots for this class yet.')
        tasks = sorted(data['tasks'],key=lambda task:datetime.fromisoformat(task['due']))
        for task in tasks:
            if subject and task.get('subject') == subject and (not topic or task.get('topic') == topic):
                due = datetime.fromisoformat(task['due']).astimezone()
                item = QListWidgetItem(f"{task['name']} · {due:%b %d, %H:%M}" + (' · Done' if task['done'] else ''))
                item.setData(Qt.ItemDataRole.UserRole,task['id'])
                self.assignments.addItem(item)
        if not self.assignments.count():
            self.assignments.addItem('No assignments for this class yet.')
        self.update_assignment_buttons()
        self.ask_class_button.setEnabled(record is not None)
        self.resume_class_button.setEnabled(record is not None)
        notes = sorted((note for note in data.get('brain_notes',[])
                        if subject and note.get('subject')==subject and (not topic or note.get('topic')==topic)),
                       key=lambda note:note['updated_at'],reverse=True)
        captures = [note for note in notes if note.get('origin') == 'capture'][:3]
        study = getattr(self.owner, 'study', None)
        profile = self.owner.profile
        chats = study.library.records if study else profile.data.get('chat_library', {}).get('records', []) if profile else []
        last_chat = next((row for row in reversed(chats) if row['state'].get('subject_id') == subject and row['state'].get('messages')), None)
        recap = [note['title'] + ' · ' + note['body'].split('\n')[0][:105] for note in captures]
        if last_chat:
            recap.append('Chat · '+last_chat['title'])
        self.last_time.setText('\n'.join(recap) or 'No captures or conversations for this class yet.')
        from .school_core import meetings
        from datetime import timedelta
        now = datetime.now().astimezone()
        upcoming = [row['start'].astimezone() for row in meetings(data, now, now+timedelta(days=14))
                    if row['subject'] == subject and row['start'] >= now]
        self.meeting_times.setText(f'Next meeting · {upcoming[0]:%a %H:%M}' if upcoming else 'No upcoming meeting')
        self.refresh_topics()

        due = [task for task in tasks if subject and task.get('subject')==subject
               and (not topic or task.get('topic')==topic) and not task['done'] and not task.get('deadline_cancelled')]
        self.due_next.setText('\n'.join(f"{task['name']} · {datetime.fromisoformat(task['due']).astimezone():%b %d, %H:%M}"
                                        for task in due[:3]) or 'No open assignments.')
        self.refresh_linked_notes()

    def refresh_topics(self):
        from .topic_status import topic_status
        previous = self.topic_list.currentItem()
        identity = previous.data(Qt.ItemDataRole.UserRole) if previous else None
        subject = self.courses.currentData()
        model = self.owner.workspace()
        with QSignalBlocker(self.topic_list):
            self.topic_list.clear()
            for topic in model.subject(subject)['topics'] if subject else ():
                item = QListWidgetItem(topic['name'] + ' · ' + topic_status(model.data, topic['id']))
                item.setData(Qt.ItemDataRole.UserRole, topic['id'])
                item.setData(Qt.ItemDataRole.UserRole + 1, topic['name'])
                self.topic_list.addItem(item)
                if identity == topic['id']:
                    self.topic_list.setCurrentItem(item)
        self.topic_list.setVisible(bool(self.topic_list.count()))
        self.refresh_topic_actions()

    def refresh_topic_actions(self, *_):
        self.topic_menu.setEnabled(self.topic_list.currentItem() is not None)
        self.move_topic.setEnabled(self.topic_list.currentRow() > 0)

    def active_topic(self):
        item = self.topic_list.currentItem()
        return (self.courses.currentData(), item.data(Qt.ItemDataRole.UserRole)) if item else (None, None)

    def open_mastery(self):
        subject, topic = self.active_topic()
        if topic:
            self.owner.open_learning('gaps', subject, topic)

    def add_inline_topic(self):
        subject = self.courses.currentData()
        if subject:
            try:
                self.owner.workspace().add_topic(subject, self.topic_input.text())
                self.owner.save_workspace()
                self.refresh_topics()
                self.topic_input.clear()
                self.topic_input.setFocus()
            except ValueError as error:
                self.status.setText(str(error))

    def rename_inline_topic(self):
        subject, identity = self.active_topic()
        if identity:
            record = self.owner.workspace().topic(subject, identity)
            name, ok = QInputDialog.getText(self, 'Rename topic', 'Topic name', text=record['name'])
            if ok:
                try:
                    record['name'] = text(name, 120)
                    self.owner.save_workspace()
                    self.refresh_topics()
                except ValueError as error:
                    self.status.setText(str(error))

    def delete_inline_topic(self):
        subject, identity = self.active_topic()
        if identity and QMessageBox.question(self, 'Delete topic?', 'Keep the class and remove this topic?') == QMessageBox.StandardButton.Yes:
            from .course_core import delete_scope
            delete_scope(self.owner.workspace(), subject, identity)
            self.owner.save_workspace()
            self.refresh()

    def mark_topic_for_review(self):
        subject, identity = self.active_topic()
        if not identity:
            self.status.setText('Choose a topic first.')
            return
        model = self.owner.workspace()
        topic = model.topic(subject, identity)
        notes = [note for note in model.data.get('brain_notes', []) if note.get('topic') == identity and note['body']]
        answer = topic.get('notes') or (notes[-1]['body'] if notes else
                   'Review your class notes and write a short explanation in your own words.')
        from .daily_core import mark_topic
        try:
            if mark_topic(model.data, subject, identity, 'How would you explain '+topic['name']+'?', answer[:40000]):
                topic['needs_work'] = True
                self.owner.save_workspace()
                self.status.setText('Topic added to tomorrow’s review.')
                self.refresh_topics()
            else:
                self.status.setText('This topic is already in review.')
        except ValueError as error:
            self.status.setText(str(error))

    def reorder_topic(self):
        subject, identity = self.active_topic()
        index = self.topic_list.currentRow()
        if identity and index > 0:
            topics = self.owner.workspace().subject(subject)['topics']
            topics[index-1], topics[index] = topics[index], topics[index-1]
            self.owner.save_workspace()
            self.refresh_topics()

    def practice_five(self):
        self.choose_section('Practice')
        if self.decks.count():
            self.decks.setCurrentRow(0)
            self.start_practice(short=True)
        else:
            self.generate_practice()

    def adjust_class_navigation(self):
        self.class_sidebar.setVisible(bool(self.courses.count()))
        self.courses.hide()
        self.topics.hide()
        self.add_class_toolbar.hide()

    def resizeEvent(self,event):
        super().resizeEvent(event)
        if self.embedded and hasattr(self,'add_class_toolbar'):self.adjust_class_navigation()

    def remember_tab(self,index):
        if self.owner.profile:
            name = 'home_class_section' if self.embedded else 'course_tab'
            self.owner.profile.put(name,self.tabs.tabText(index) if self.embedded else index)

    def selection(self):return self.courses.currentData(),self.topics.currentData()
    def record(self):
        s,t=self.selection()
        if not s:return None
        model=self.owner.workspace();return model.topic(s,t) if t else model.subject(s)
    def refresh(self):
        previous=self.selection();self.loading=True;self.courses.clear()
        for s in self.owner.workspace().data['subjects']:self.courses.addItem(s['name'],s['id'])
        stored=self.owner.profile.data.get('active_course') if self.owner.profile else None
        self.empty_class.setVisible(self.courses.count()==0)
        self.tabs.setVisible(bool(self.courses.count()))
        if self.embedded:
            self.class_list.blockSignals(True)
            self.class_list.clear()
            for index in range(self.courses.count()):
                item=QListWidgetItem(self.courses.itemText(index))
                item.setToolTip(item.text())
                self.class_list.addItem(item)
            self.class_list.blockSignals(False)
            self.adjust_class_navigation()
        i=self.courses.findData(previous[0] or stored);self.courses.setCurrentIndex(max(0,i));self.loading=False;self.select_course()
        if self.owner.profile and self.embedded:
            self.choose_section(self.owner.profile.data.get('home_class_section','Overview'))
        elif self.owner.profile:
            self.tabs.setCurrentIndex(max(0,min(5,self.owner.profile.data.get('course_tab',0))))
    def select_course(self,*_):
        if self.loading:return
        s=self.courses.currentData();old=self.topics.currentData() or (self.owner.profile.data.get('active_course_topic') if self.owner.profile else None);self.loading=True;self.topics.clear();self.topics.addItem('Whole course',None)
        if s:
            for t in self.owner.workspace().subject(s)['topics']:self.topics.addItem(t['name'],t['id'])
            if self.owner.profile:self.owner.profile.put('active_course',s)
        self.topics.setCurrentIndex(max(0,self.topics.findData(old)) if s else -1);self.topics.setEnabled(bool(s));self.loading=False
        if self.embedded:
            self.class_list.blockSignals(True)
            self.class_list.setCurrentRow(self.courses.currentIndex())
            self.class_list.blockSignals(False)
        self.select_topic()
    def select_topic(self,*_):
        if self.loading:return
        record=self.record();self.loading=True
        if self.owner.profile:self.owner.profile.put('active_course_topic',self.topics.currentData())
        self.notes.setPlainText(record.get('notes','') if record else '');self.scratch.setPlainText(record.get('scratchpad','') if record else '')
        self.checkpoint.setPlainText(record.get('checkpoint','') if record else '')
        self.level.setCurrentText(record.get('level','General') if record else 'General');self.approach.setCurrentText(record.get('approach','Worked examples') if record else 'Worked examples')
        self.pins.clear();self.glossary.clear();self.rubrics.clear();self.exams.clear()
        for field,widget in [('bookmarks',self.pins),('glossary',self.glossary),('rubrics',self.rubrics),('exams',self.exams)]:
            for item in record.get(field,[]) if record else []:
                label=item.get('title',item.get('term',item.get('text',item.get('name',''))))
                if field=='glossary':label+=' · '+item['definition']
                if field=='exams':
                    due=datetime.fromisoformat(item['due']).astimezone();days=(due.date()-datetime.now().astimezone().date()).days
                    label+=' · '+due.strftime('%b %d')+(' · '+str(days)+' day(s) away' if days>=0 else ' · passed')
                line=QListWidgetItem(label);line.setData(Qt.ItemDataRole.UserRole,item['id'])
                if field=='rubrics':line.setFlags(line.flags()|Qt.ItemFlag.ItemIsUserCheckable);line.setCheckState(Qt.CheckState.Checked if item.get('done') else Qt.CheckState.Unchecked)
                widget.addItem(line)
        s,t=self.selection();self.videos.clear();self.decks.clear()
        for resource in self.owner.workspace().data.get('resources',[]):
            if resource.get('subject')==s and (not t or resource.get('topic')==t):
                item=QListWidgetItem(('Watched · ' if resource.get('watched') else '')+resource['title']+' · '+resource.get('channel',''));item.setData(Qt.ItemDataRole.UserRole,resource['id']);self.videos.addItem(item)
        for deck in self.owner.workspace().data['decks']:
            if deck.get('subject')==s and (not t or deck.get('topic')==t):
                item=QListWidgetItem(deck['name']+' · '+deck['kind']);item.setData(Qt.ItemDataRole.UserRole,deck['id']);self.decks.addItem(item)
        self.canvas.load(record.get('drawing',[]) if record else [])
        self.loading=False
        if self.embedded:
            for editor in (self.notes,self.scratch,self.checkpoint,self.level,self.approach,self.canvas):
                editor.setEnabled(record is not None)
            self.refresh_class_details()
    def save_field(self,field,editor,limit):
        if self.loading:return
        r=self.record()
        if r is None:return
        value=editor.toPlainText()
        if len(value)>limit:self.status.setText('This section reached its text limit. Shorten it before saving.');return
        r[field]=value;self.owner.save_workspace()
    def build_notes(self):
        layout=self.page('Notes')
        if not self.embedded:self.button('Open my second brain',lambda:self.owner.open_brain(self.courses.currentData()),layout)
        self.notes=QPlainTextEdit();self.notes.setPlaceholderText('Notes for this course or topic…');self.notes.textChanged.connect(lambda:self.save_field('notes',self.notes,20000));layout.addWidget(self.notes,1)
        self.checkpoint=QPlainTextEdit();self.checkpoint.setMaximumHeight(80);self.checkpoint.setPlaceholderText('Where should I continue next time?');self.checkpoint.textChanged.connect(lambda:self.save_field('checkpoint',self.checkpoint,1000));layout.addWidget(self.checkpoint)
        row=QHBoxLayout();self.level=QComboBox();self.level.addItems(LEVELS);self.level.currentTextChanged.connect(self.save_preferences);row.addWidget(self.level)
        self.approach=QComboBox();self.approach.addItems(APPROACHES);self.approach.currentTextChanged.connect(self.save_preferences);row.addWidget(self.approach);layout.addLayout(row)
        self.pins=QListWidget();self.pins.setMaximumHeight(110);self.pins.itemDoubleClicked.connect(self.show_pin);layout.addWidget(self.pins)
        self.button('Pin the current tutor answer',self.pin_answer,layout)
    def save_preferences(self,*_):
        if self.loading:return
        r=self.record()
        if r:r.update(level=self.level.currentText(),approach=self.approach.currentText());self.owner.save_workspace()
    def build_videos(self):
        layout=self.page('Videos');note=QLabel('Resources you select for this course. Check the source and explanation; search metadata does not certify accuracy. Videos play through the official YouTube player.');note.setWordWrap(True);layout.addWidget(note)
        self.videos=QListWidget();self.videos.itemDoubleClicked.connect(self.play_video);layout.addWidget(self.videos,1)
        row=QHBoxLayout();self.button('Find / add a video',self.find_video,row);self.button('Play selected video',self.play_video,row);self.button('Remove saved link',self.remove_video,row);layout.addLayout(row)
        row=QHBoxLayout();self.button('Mark watched',lambda:self.set_video_watched(True),row);self.button('Mark unwatched',lambda:self.set_video_watched(False),row);layout.addLayout(row)
    def set_video_watched(self,watched):
        item=self.videos.currentItem()
        if item is None:self.status.setText('Choose a saved video first.');return
        identity=item.data(Qt.ItemDataRole.UserRole)
        resource=next((v for v in self.owner.workspace().data.get('resources',[]) if v['id']==identity),None)
        if resource is None:return
        from .video_core import mark_watched
        mark_watched(resource,watched);self.owner.save_workspace();self.select_topic()
        for i in range(self.videos.count()):
            if self.videos.item(i).data(Qt.ItemDataRole.UserRole)==identity:self.videos.setCurrentRow(i);break
        self.status.setText('Marked watched and saved. You can mark it unwatched anytime.' if watched else 'Marked unwatched and saved.')
    def find_video(self):
        s,t=self.selection()
        if not s:self.status.setText('Add a class first.');return
        from .video_window import VideoSearch
        model=self.owner.workspace()
        def save(v):model.data.setdefault('resources',[]).append({'id':key(),**v,'subject':s,'topic':t});self.owner.save_workspace();self.select_topic()
        self.lookup=VideoSearch(self.owner,model.subject(s),model.topic(s,t) if t else None,save,self);self.lookup.show()
    def play_video(self,*_):
        item=self.videos.currentItem()
        if item is None:return
        resource=next((v for v in self.owner.workspace().data.get('resources',[]) if v['id']==item.data(Qt.ItemDataRole.UserRole)),None)
        if resource:
            from .video_window import VideoWindow
            if self.player:self.player.close()
            self.player=VideoWindow(resource['video'],self);self.player.show()
    def remove_video(self):
        item=self.videos.currentItem()
        if item is None:return
        if QMessageBox.question(self,'Remove saved link?','Remove this link from the course? The video on YouTube is unchanged.',QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.Cancel,QMessageBox.StandardButton.Cancel)!=QMessageBox.StandardButton.Yes:return
        model=self.owner.workspace();model.data['resources']=[v for v in model.data.get('resources',[]) if v['id']!=item.data(Qt.ItemDataRole.UserRole)];self.owner.save_workspace();self.select_topic()
    def build_practice(self):
        layout=self.page('Practice');self.decks=QListWidget();layout.addWidget(self.decks,1)
        row=QHBoxLayout();self.button('Start saved practice',self.start_practice,row);self.button('Five-minute review',lambda:self.start_practice(short=True),row);layout.addLayout(row)
        self.templates=QComboBox();self.templates.addItems(['Quiz me','Prepare for an exam','Help me explain this back','Hints for a problem']);layout.addWidget(self.templates)
        self.button('Use this study template',lambda:self.template(self.templates.currentText()),layout)
        self.button('Generate reviewed quiz / flashcards',self.generate_practice,layout)
    def start_practice(self,*_,short=False):
        item=self.decks.currentItem()
        if item is None:self.status.setText('Choose a saved deck, or generate reviewed practice.');return
        deck=next(d for d in self.owner.workspace().data['decks'] if d['id']==item.data(Qt.ItemDataRole.UserRole))
        from .workspace_window import PracticeSession
        indices = range(min(5, len(deck['items']))) if short else None
        self.practice = PracticeSession(self.owner.workspace(), deck, self.owner.save_workspace,
                                        self, indices, mix_limit=5 if short else 30)
        self.practice.show()
        if short:self.status.setText('A short set of up to five items. Five minutes is a suggested budget, not a forced timer.')
    def generate_practice(self):
        from dataclasses import asdict
        from .practice_review import PracticeSources, PracticeReview
        from .practice_learning import BLOOM_PROMPT
        from .study_request import StudyRequest
        from .workspace_core import parse_practice
        subject, topic = self.selection()
        if not subject:
            return
        model = self.owner.workspace()
        name = model.subject(subject)['name']
        request = getattr(self, 'request', None)
        if request and request.isVisible():
            request.raise_()
            return
        sources = PracticeSources(model.data, subject, topic, name, set(self.chosen_files()), None, self)
        if sources.exec() != QDialog.DialogCode.Accepted:
            return
        prompt = (f'Write up to five quiz questions for {name}. Use supplied passages when present. '
                  'Return only JSON with kind "quiz" and items. Each item needs question, choices, '
                  'zero-based answer index, and an explanation. If passages were supplied, cite them. ' + BLOOM_PROMPT)

        def review(raw):
            kind, items = parse_practice(raw)
            excerpts = self.request.submitted_excerpts
            dialog = PracticeReview(kind, items, excerpts, self, require_bloom=True)
            if dialog.exec() != QDialog.DialogCode.Accepted:
                return
            title, questions, checked = dialog.validated
            deck = model.add_deck(title, kind, questions, subject, topic, checked, [asdict(e) for e in excerpts])
            self.owner.save_workspace()
            self.request.accept()
            self.refresh()
            for index in range(self.decks.count()):
                if self.decks.item(index).data(Qt.ItemDataRole.UserRole) == deck['id']:
                    self.decks.setCurrentRow(index)
                    break

        self.request = StudyRequest(self.owner.ensure_study(), prompt, sources.excerpts, review, self)
        self.request.show()

    def sync_workspace(self):
        s,t=self.selection();self.owner.open_workspace();v=self.owner.workspace_view
        for i in range(v.tree.topLevelItemCount()):
            parent=v.tree.topLevelItem(i)
            for item in [parent]+[parent.child(j) for j in range(parent.childCount())]:
                if tuple(item.data(0,Qt.ItemDataRole.UserRole))==(s,t):v.tree.setCurrentItem(item);return
    def template(self,prefix):
        r=self.record()
        if r is None:self.status.setText('Choose or add a class first.');return
        self.sync_workspace()
        if not self.owner.workspace_view.study_topic():return
        study=self.owner.ensure_study()
        if study.conversation.pending:return
        draft=prefix+' about '+r['name']+'. Level: '+r.get('level','General')+'. Approach: '+r.get('approach','Worked examples')+'.'
        if prefix=='Help me explain this back':draft+=' Ask me to explain one idea, then help me find gaps.'
        existing=study.input.toPlainText().strip()
        study.input.setPlainText(existing+'\n\n'+draft if existing else draft)
        (self.owner.open_study if self.embedded else self.owner.open_quick_chat)()
    def continue_study(self):
        self.sync_workspace();self.owner.workspace_view.study_topic()
        r=self.record()
        if r and r.get('checkpoint'):self.status.setText('Continue here: '+r['checkpoint'])
    def review(self):self.owner.open_today()
    def build_plan(self):
        layout=self.page('Plan');self.button('School day · timetable, assignments and catch-up plan',self.owner.open_school,layout);self.exams=QListWidget();self.exams.setMaximumHeight(130);layout.addWidget(self.exams)
        row=QHBoxLayout();self.button('Add exam',self.add_exam,row);self.button('Make exam study blocks',self.exam_blocks,row);layout.addLayout(row)
        layout.addWidget(QLabel('Rubric checklist · your checks, not an automatic grade'))
        self.rubrics=QListWidget();self.rubrics.itemChanged.connect(self.rubric_changed);layout.addWidget(self.rubrics,1)
        row=QHBoxLayout();self.button('Add checklist criteria',self.add_rubric,row);self.button('Remove selected criterion',self.remove_rubric,row);layout.addLayout(row)
    def add_exam(self):
        r=self.record()
        if r is None:return
        d=QDialog(self);d.setWindowTitle('Plan an exam');f=QFormLayout(d)
        from PySide6.QtWidgets import QLineEdit
        name=QLineEdit();f.addRow('Exam',name);due=QDateTimeEdit(QDateTime.currentDateTime().addDays(7));due.setCalendarPopup(True);f.addRow('When',due)
        minutes=QSpinBox();minutes.setRange(5,600);minutes.setValue(120);f.addRow('Total study minutes',minutes)
        buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Save|QDialogButtonBox.StandardButton.Cancel);buttons.accepted.connect(d.accept);buttons.rejected.connect(d.reject);f.addRow(buttons)
        if d.exec()!=QDialog.DialogCode.Accepted:return
        try:value=text(name.text())
        except ValueError as e:self.status.setText(str(e));return
        r.setdefault('exams',[]).append({'id':key(),'name':value,'due':due.dateTime().toPython().astimezone().isoformat(),'minutes':minutes.value()});self.owner.save_workspace();self.select_topic()
    def exam_blocks(self):
        item=self.exams.currentItem();r=self.record()
        if item is None or r is None:return
        exam=next(e for e in r['exams'] if e['id']==item.data(Qt.ItemDataRole.UserRole));s,t=self.selection();model=self.owner.workspace()
        if any(a.get('exam')==exam['id'] for a in model.data['tasks']):self.status.setText('This exam already has study blocks. Edit or remove those assignments in Calendar.');return
        from datetime import timedelta
        due=datetime.fromisoformat(exam['due']);now=datetime.now().astimezone()
        if due<=now:self.status.setText('Choose a future exam date before planning.');return
        blocks=[];left=exam['minutes'];count=(left+24)//25
        for i in range(count):
            n=min(25,left);when=now+(due-now)*(i+1)/(count+1);blocks.append((n,when));left-=n
        if QMessageBox.question(self,'Add study blocks?',f'Add {len(blocks)} editable assignments totaling {exam["minutes"]} minutes before {exam["name"]}?',QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.Cancel,QMessageBox.StandardButton.Cancel)!=QMessageBox.StandardButton.Yes:return
        for i,(n,when) in enumerate(blocks):
            task=model.add_task(exam['name']+f' · review {i+1}',when.isoformat(),max(5,n),s,t);task['minutes']=n;task['exam']=exam['id']
        self.owner.save_workspace();self.status.setText('Exam review blocks added. Their dates and completion remain under your control.')
    def add_rubric(self):
        r=self.record()
        if r is None:return
        value,ok=QInputDialog.getMultiLineText(self,'Add rubric criteria','One criterion per line')
        if not ok:return
        rows=[v.strip() for v in value.splitlines() if v.strip()]
        if len(rows)>50 or any(len(v)>500 for v in rows):self.status.setText('Use up to 50 criteria of 500 characters.');return
        r.setdefault('rubrics',[]).extend({'id':key(),'text':v,'done':False} for v in rows);self.owner.save_workspace();self.select_topic()
    def rubric_changed(self,item):
        if self.loading or self.record() is None:return
        for v in self.record().get('rubrics',[]):
            if v['id']==item.data(Qt.ItemDataRole.UserRole):v['done']=item.checkState()==Qt.CheckState.Checked
        self.owner.save_workspace()
    def remove_rubric(self):
        item=self.rubrics.currentItem();r=self.record()
        if item is None or r is None:return
        r['rubrics']=[v for v in r.get('rubrics',[]) if v['id']!=item.data(Qt.ItemDataRole.UserRole)];self.owner.save_workspace();self.select_topic()
    def build_scratch(self):
        layout=self.page('Scratchpad');self.scratch=QPlainTextEdit();self.scratch.setPlaceholderText('Work through a problem here. Nothing is sent automatically.');self.scratch.textChanged.connect(lambda:self.save_field('scratchpad',self.scratch,20000));layout.addWidget(self.scratch,1)
        self.button('Put scratchpad into an unsent question',self.use_scratch,layout)
        from .scratch_canvas import ScratchCanvas
        self.canvas=ScratchCanvas();self.canvas.changed.connect(self.save_drawing);layout.addWidget(self.canvas,1)
        row=QHBoxLayout();self.button('Undo stroke',self.canvas.undo,row);self.button('Clear drawing',self.canvas.clear,row);layout.addLayout(row)
    def save_drawing(self):
        if not self.loading and self.record() is not None:self.record()['drawing']=self.canvas.strokes.copy();self.owner.save_workspace()
    def use_scratch(self):
        if len(self.scratch.toPlainText())>7000:self.status.setText('Choose up to 7,000 characters for one question.');return
        self.template('Help me check my reasoning')
        study=self.owner.ensure_study()
        if not study.conversation.pending and (study.subject_id,study.topic_id)==self.selection():study.input.appendPlainText(self.scratch.toPlainText())
    def build_terms(self):
        layout=self.page('Glossary');self.glossary=QListWidget();layout.addWidget(self.glossary,1)
        row=QHBoxLayout();self.button('Add / edit term',self.edit_term,row);self.button('Remove selected term',self.remove_term,row);layout.addLayout(row)
    def edit_term(self):
        r=self.record()
        if r is None:return
        selected=self.glossary.currentItem();old=next((v for v in r.get('glossary',[]) if selected and v['id']==selected.data(Qt.ItemDataRole.UserRole)),None)
        term,ok=QInputDialog.getText(self,'Course glossary','Term',text=old['term'] if old else '')
        if not ok:return
        definition,ok=QInputDialog.getMultiLineText(self,'Reviewed definition','Definition',old['definition'] if old else '')
        if not ok:return
        try:term=text(term,120);definition=text(definition,2000)
        except ValueError as e:self.status.setText(str(e));return
        if old:old.update(term=term,definition=definition)
        else:r.setdefault('glossary',[]).append({'id':key(),'term':term,'definition':definition})
        self.owner.save_workspace();self.select_topic()
    def remove_term(self):
        item=self.glossary.currentItem();r=self.record()
        if item is None or r is None:return
        r['glossary']=[v for v in r.get('glossary',[]) if v['id']!=item.data(Qt.ItemDataRole.UserRole)];self.owner.save_workspace();self.select_topic()
    def pin_answer(self):
        r=self.record();study=self.owner.ensure_study();answer=next((m['content'] for m in reversed(study.conversation.messages) if m['role']=='assistant'),'')
        if r is None or not answer:self.status.setText('Choose a course and a tutor answer first.');return
        if len(answer)>20000:self.status.setText('This answer is too long to pin. Copy a shorter excerpt into Notes.');return
        title,ok=QInputDialog.getText(self,'Pin to selected course / topic','Name for this answer',text='Saved explanation')
        if not ok:return
        try:title=text(title,120)
        except ValueError as e:self.status.setText(str(e));return
        r.setdefault('bookmarks',[]).append({'id':key(),'title':title,'text':answer});self.owner.save_workspace();self.select_topic()
    def show_pin(self,*_):
        item=self.pins.currentItem();r=self.record()
        if item is None or r is None:return
        pin=next(v for v in r['bookmarks'] if v['id']==item.data(Qt.ItemDataRole.UserRole));d=QDialog(self);d.setWindowTitle(pin['title']);d.resize(650,600);layout=QVBoxLayout(d)
        from .conversation_view import ConversationView
        view=ConversationView();view.append_message('PINNED ANSWER',pin['text'],formatted=True);layout.addWidget(view);d.exec()
    def export_revision(self):
        s,_=self.selection()
        if not s:return
        answer=QMessageBox.question(self,'Include answer keys?','Include saved quiz answers and flashcard backs in the revision pack?',QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No|QMessageBox.StandardButton.Cancel,QMessageBox.StandardButton.No)
        if answer==QMessageBox.StandardButton.Cancel:return
        try:
            raw=make_revision(self.owner.workspace(),s,answer==QMessageBox.StandardButton.Yes)
            path,_=QFileDialog.getSaveFileName(self,'New Markdown revision pack','Seneca-revision.md','Markdown (*.md)')
            if not path:return
            from .tool_files import save_new,directory_identity,selected_path,parent_guard
            from types import SimpleNamespace
            import os
            p=selected_path(path)
            with parent_guard(p) as parent:identity=directory_identity(os.fstat(parent.fd) if parent.fd is not None else os.stat(p.parent))
            save_new(SimpleNamespace(path=path,text=raw,parent_identity=identity));self.status.setText('Revision pack saved to a new file.')
        except (OSError,ValueError) as e:self.status.setText(str(e))
    def export_pack(self):
        s,_=self.selection()
        if not s:return
        self.owner.open_backup();backup=self.owner.backups
        from .backup_core import encode,write_backup
        data=study_pack(self.owner.workspace(),s,False)
        if not backup.review('Share study pack · review the exact contents',data):return
        try:
            raw=encode(data)
            if backup.protect.isChecked():
                password=backup.password(True)
                if password is None:return
                from .backup_crypto import encrypt
                raw=encrypt(raw,password)
            path,_=QFileDialog.getSaveFileName(self,'New study pack file','Seneca-course.seneca-backup','Seneca pack (*.seneca-backup)')
            if path:write_backup(path,raw);self.status.setText('Study pack saved. Share the file yourself; classmates import it through Backup / restore. Personal chat, progress and source documents were excluded.')
        except (OSError,ValueError) as e:self.status.setText(str(e))
    def showEvent(self,event):super().showEvent(event);self.refresh()
    def closeEvent(self,event):
        if self.player:self.player.close()
        if self.lookup:self.lookup.close()
        event.accept()
