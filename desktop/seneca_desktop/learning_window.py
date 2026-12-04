"""Connected, local-first study tools using the workspace's existing notes and practice."""
from .ui import tokens

import json
from dataclasses import asdict

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox, QDialog, QFileDialog, QFormLayout, QHBoxLayout, QInputDialog,
    QLabel, QLineEdit, QListWidget, QListWidgetItem, QMessageBox, QPlainTextEdit,
    QPushButton, QProgressBar, QVBoxLayout, QWidget,
)

from .brain_core import add_relationship, new_note, update_note
from .document_core import citation_check
from .learning_core import LABS, PassageIndex, course_path, learning_gaps, simulate, sources
from .theme import WORK_WINDOW, PanelHeader, role
from .workspace_core import key, text
from .practice_learning import GUESS, INITIAL, LEARN, SLIP, topic_mastery

USER = Qt.ItemDataRole.UserRole
CHECKED = Qt.CheckState.Checked


def editor(label, placeholder='', read_only=False):
    field = QPlainTextEdit()
    field.setAccessibleName(label)
    field.setPlaceholderText(placeholder)
    field.setReadOnly(read_only)
    return field


def button(layout, label, action):
    control = QPushButton(label)
    control.clicked.connect(lambda: action())
    layout.addWidget(control)
    return control


def row_item(widget, title, value):
    item = QListWidgetItem(title)
    item.setData(USER, value)
    widget.addItem(item)
    return item


def selection(widget):
    item = widget.currentItem()
    return item.data(USER) if item else None


class LearningWindow(QDialog):
    def __init__(self, owner, *, embedded=False):
        super().__init__(owner, Qt.WindowType.Widget if embedded else WORK_WINDOW)
        self.owner = owner
        self.setWindowTitle('Seneca · Study tools')

        self.resize(940, 700)
        layout = QVBoxLayout(self)
        if not embedded:layout.addWidget(PanelHeader('Study workspace', 'Study tools', 'Use your courses and saved sources to decide what to work on next.'))
        top = QHBoxLayout()
        self.course = QComboBox()
        self.course.setAccessibleName('Study course')
        self.topic = QComboBox()
        self.topic.setAccessibleName('Study topic')
        top.addWidget(self.course, 1)
        top.addWidget(self.topic, 1)
        layout.addLayout(top)
        body = QHBoxLayout()
        self.navigation = QListWidget()
        self.navigation.setAccessibleName('Study tools')
        self.navigation.setFixedWidth(155)
        body.addWidget(self.navigation)
        from PySide6.QtWidgets import QStackedWidget
        self.pages = QStackedWidget()
        self.page_ids = {}
        body.addWidget(self.pages, 1)
        layout.addLayout(body, 1)
        self.status = role(QLabel(), 'status')
        self.status.setTextFormat(Qt.TextFormat.PlainText)
        self.status.setWordWrap(True)
        self.status.hide()
        layout.addWidget(self.status)
        self.build_ask()
        self.build_coach()
        self.build_session()
        self.build_inbox()
        self.build_writing()
        self.build_memory()
        self.build_path()
        self.build_lab()
        self.build_connections()
        self.navigation.currentRowChanged.connect(self.pages.setCurrentIndex)
        self.navigation.setCurrentRow(0)
        self.refresh_courses()
        self.course.currentIndexChanged.connect(self.course_changed)
        self.topic.currentIndexChanged.connect(self.refresh_recommendations)
        self.navigation.currentRowChanged.connect(self.refresh_recommendations)
        self.focus_timer = owner.ensure_study().focus.service
        self.load_session()
        self.focus_timer.changed.connect(self.refresh_clock)
        self.focus_timer.completed.connect(self.session_complete)

    @property
    def data(self):
        return self.owner.workspace().data

    def scope(self):
        return self.course.currentData(), self.topic.currentData()

    def page(self, identity, title):
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(8, 2, 2, 2)
        self.page_ids[identity] = self.pages.addWidget(widget)
        self.navigation.addItem(title)
        return layout

    def note_status(self, value):
        self.status.setText(value)
        self.status.setVisible(bool(value))

    def activate(self, page, subject=None, topic=None):
        self.refresh_courses(subject, topic)
        if page in self.page_ids:
            self.navigation.setCurrentRow(self.page_ids[page])
        self.refresh_recommendations()

    def refresh_courses(self, subject=None, topic=None):
        subject = self.course.currentData() if subject is None else subject
        topic = self.topic.currentData() if topic is None else topic
        self.course.blockSignals(True)
        self.course.clear()
        self.course.addItem('All courses / unfiled', None)
        for course in self.data['subjects']:
            self.course.addItem(course['name'], course['id'])
        self.course.setCurrentIndex(max(0, self.course.findData(subject)))
        self.course.blockSignals(False)
        self.course_changed(topic=topic)

    def course_changed(self, *_, topic=None):
        self.topic.blockSignals(True)
        self.topic.clear()
        self.topic.addItem('All topics', None)
        course = next((s for s in self.data['subjects'] if s['id']==self.course.currentData()), None)
        for record in course['topics'] if course else []:
            self.topic.addItem(record['name'], record['id'])
        self.topic.setCurrentIndex(max(0, self.topic.findData(topic)))
        self.topic.blockSignals(False)
        self.refresh_sources()
        self.refresh_recommendations()

    def refresh_recommendations(self, *_):
        self.note_status('')
        page = self.pages.currentIndex()
        if page == self.page_ids['gaps']:
            self.refresh_gaps()
        if page == self.page_ids['inbox']:
            self.refresh_inbox()
        if page == self.page_ids['writing']:
            self.refresh_writing()
        if page == self.page_ids['memory']:
            self.refresh_memory()
        if page == self.page_ids['path']:
            self.refresh_path()

    def build_ask(self):
        layout = self.page('ask', 'Ask your notes')
        self.query = QLineEdit()
        self.query.setAccessibleName('Question for your notes')
        self.query.setMaxLength(800)
        self.query.setPlaceholderText('What can your materials tell you?')
        self.query.returnPressed.connect(self.find_passages)
        layout.addWidget(self.query)
        label = QLabel('Search your notes locally, or check specific notes and files to limit the search.')
        layout.addWidget(label)
        self.source_list = QListWidget()
        self.source_list.setAccessibleName('Sources to search')
        layout.addWidget(self.source_list, 1)
        row = QHBoxLayout()
        button(row, 'Search passages', self.find_passages)
        button(row, 'Ask AI from these results…', self.ask_tutor)
        layout.addLayout(row)
        self.passage_list = QListWidget()
        self.passage_list.setAccessibleName('Matching passage citations')
        self.passage_list.currentItemChanged.connect(self.show_passage)
        layout.addWidget(self.passage_list, 1)
        self.passage_text = editor('Exact matching passage', read_only=True)
        layout.addWidget(self.passage_text, 2)
        button(layout, 'Open note or full source page', self.open_passage)
        from .notebook_core import NoteIndex
        self.notebook_index = NoteIndex()
        self.matches = []
        self.searched = ''

    def refresh_sources(self):
        scopes = self.scope()
        checked = {self.source_list.item(i).data(USER) for i in range(self.source_list.count())
                   if self.source_list.item(i).checkState() == CHECKED}
        self.source_list.clear()
        for record in sources(self.data):
            if scopes[0] is not None and record.get('subject') not in (None, scopes[0]):
                continue
            item = row_item(self.source_list, record['name'], record['id'])
            item.setCheckState(CHECKED if record['id'] in checked else Qt.CheckState.Unchecked)

    def find_passages(self):
        chosen = {self.source_list.item(i).data(USER) for i in range(self.source_list.count())
                  if self.source_list.item(i).checkState() == CHECKED}
        self.searched = self.query.text().strip()
        if not chosen:
            from .learning_core import terms
            self.notebook_index.refresh(self.data)
            chosen = {note['id'] for note in self.notebook_index.search(
                ' '.join(terms(self.searched)), self.scope()[0], any_word=True, limit=40)}
        self.matches = PassageIndex(record for record in sources(self.data) if record['id'] in chosen).search(self.searched)
        self.passage_list.clear()
        self.passage_text.clear()
        for hit in self.matches:
            row_item(self.passage_list, f'[{hit.citation}]  {hit.name} · {hit.label}', asdict(hit))
        if self.matches:
            self.passage_list.setCurrentRow(0)
            self.note_status(f'{len(self.matches)} matching passages from your selection. Select a citation to read it.')
        else:
            self.note_status('No matching evidence in the selected sources. Add sources or try a more specific term.')

    def show_passage(self, *_):
        result = selection(self.passage_list)
        self.passage_text.setPlainText(result['text'] if result else '')

    def open_passage(self):
        result = selection(self.passage_list)
        if not result:
            return
        note = next((n for n in self.data.get('brain_notes',[]) if n['id']==result['document']), None)
        if note:
            self.owner.open_brain(note.get('subject'))
            self.owner.brain.open_note(note['id'])
            return
        document = next((d for d in self.data['documents'] if d['id']==result['document']), None)
        page = next((p for p in document['pages'] if p['number']==result['page']), None) if document else None
        if page:
            self.passage_text.setPlainText(page['text'])

    def ask_tutor(self):
        self.find_passages()
        if not self.matches:
            return
        from .source_evidence import COVERAGE_INSTRUCTIONS
        from .study_request import StudyRequest
        prompt = (COVERAGE_INSTRUCTIONS + 'When citing a student note, write "From your note [[Title]]" '
                  'using its exact supplied note title, followed by the supplied citation ID. '
                  'Use only notes that appear in the supplied excerpts.\n\nQuestion: ' + self.searched)
        def review(answer):
            known, unknown = citation_check(answer, dialog.submitted_excerpts)
            if unknown:
                raise ValueError('Remove unsupported citation IDs: '+', '.join(unknown))
            answer = text(answer, 10000)
            if not known and QMessageBox.question(self, 'Save without a source citation?',
                    'This answer has no matching citation. Save it as an unverified AI interpretation?') != QMessageBox.StandardButton.Yes:
                return
            subject, topic = self.scope()
            note = new_note(self.data, 'Evidence answer · '+key()[:8], self.searched, subject, topic, ('evidence',))
            from .brain_core import stamp
            note['interpretations'].append({'id':key(), 'body':answer, 'when':stamp(), 'label':'Answer with selected evidence', 'sources':[asdict(e) for e in dialog.submitted_excerpts]})
            self.owner.save_workspace()
            self.note_status('Saved as an AI interpretation attached to a local Second Brain note.')
            dialog.accept()
        dialog = StudyRequest(self.owner.ensure_study(), prompt, self.matches, review, self)
        dialog.apply.setText('Save as AI interpretation')
        dialog.exec()
        dialog.cancel()
        dialog.deleteLater()

    def build_coach(self):
        layout = self.page('gaps', 'Learning gaps')
        self.mastery_label = role(QLabel(), 'reading')
        self.mastery_label.setWordWrap(True)
        layout.addWidget(self.mastery_label)
        row = QHBoxLayout()
        self.mastery_meter = QProgressBar()
        self.mastery_meter.setRange(0, 100)
        self.mastery_meter.setAccessibleName('Topic mastery estimate based on reviewed quiz keys')
        row.addWidget(self.mastery_meter, 1)
        self.mastery_button = button(row, 'View evidence', self.show_mastery_evidence)
        layout.addLayout(row)
        layout.addWidget(QLabel('Recent misses against reviewed quiz keys. Recall ratings and activity points stay separate.'))
        self.gap_list = QListWidget()
        self.gap_list.setAccessibleName('Practice gaps and attempt evidence')
        layout.addWidget(self.gap_list, 3)
        row = QHBoxLayout()
        button(row, 'Retry selected question', self.retry_gap)
        button(row, 'Explain it to Seneca', self.explain_gap)
        layout.addLayout(row)
        self.teach_history = QListWidget()
        self.teach_history.setAccessibleName('Teach Seneca revisions')
        layout.addWidget(self.teach_history, 2)
        button(layout, 'Open explanation revisions', self.open_explanation)

    def refresh_gaps(self):
        subject, topic = self.scope()
        estimate, attempts = topic_mastery(self.data, subject, topic)
        self.mastery_meter.setVisible(estimate is not None)
        self.mastery_button.setEnabled(bool(attempts))
        if estimate is None:
            self.mastery_label.setText('Choose a topic to see its mastery estimate.' if topic is None
                                       else 'No reviewed quiz attempts for this topic yet.')
        else:
            self.mastery_meter.setValue(round(estimate * 100))
            distinct = len({(row['deck'], row['item']) for row in attempts})
            self.mastery_label.setText(f'Mastery estimate · {len(attempts)} reviewed attempts across '
                                       f'{distinct} distinct questions. This is a provisional estimate.')
        self.gap_list.clear()
        for evidence in learning_gaps(self.data, *self.scope())[:100]:
            row_item(self.gap_list, f"{evidence['misses']}/{evidence['attempts']} recent misses · {evidence['question'][:126]}", evidence)
        if not self.gap_list.count():
            self.gap_list.addItem('No current gaps measured in this selection. Try a quiz with a reviewed answer key.')
        self.teach_history.clear()
        for note in self.data.get('brain_notes', []):
            if 'Teach Seneca' in note.get('tags', []) and (not self.scope()[0] or note.get('subject')==self.scope()[0]):
                row_item(self.teach_history, f"{note['title']} · {len(note['revisions'])} earlier revisions", note['id'])

    def show_mastery_evidence(self):
        _, attempts = topic_mastery(self.data, *self.scope())
        if not attempts:
            return
        dialog = QDialog(self)
        dialog.setWindowTitle('Topic mastery evidence')
        dialog.resize(600, 450)
        layout = QVBoxLayout(dialog)
        note = QLabel(f'Bayesian knowledge tracing uses fixed assumptions of {INITIAL:.0%} initial knowledge, '
                      f'{LEARN:.0%} learning per attempt, {GUESS:.0%} guessing, and {SLIP:.0%} slips. '
                      'Reviewed quiz matches and misses contribute. XP, confidence and recall ratings stay separate.')
        note.setWordWrap(True)
        layout.addWidget(note)
        decks = {deck['id']: deck for deck in self.data['decks']}
        lines = []
        for row in reversed(attempts[-100:]):
            deck = decks.get(row['deck'])
            title = deck['name'] if deck else 'Removed practice deck'
            result = 'Matched' if row['match'] else 'Missed'
            lines.append(f"{row['when'][:10]} · {result} · {title}, question {row['item'] + 1}")
        if len(attempts) > 100:
            lines.append(f'{len(attempts) - 100} earlier attempts also contribute to the estimate.')
        listing = QPlainTextEdit('\n'.join(lines))
        listing.setReadOnly(True)
        listing.setAccessibleName('Reviewed quiz attempts used in estimate')
        layout.addWidget(listing, 1)
        button(layout, 'Done', dialog.accept)
        dialog.exec()
        dialog.deleteLater()

    def retry_gap(self):
        item = selection(self.gap_list)
        if item:
            self.practice(item['deck'], [item['index']])

    def practice(self, identity, indices=None):
        deck = next((d for d in self.data['decks'] if d['id']==identity), None)
        if deck:
            from .workspace_window import PracticeSession
            dialog = PracticeSession(self.owner.workspace(), deck, self.owner.save_workspace, self, indices)
            dialog.exec()
            dialog.deleteLater()
            self.refresh_recommendations()

    def explain_gap(self):
        gap = selection(self.gap_list)
        self.owner.open_teach()
        teach = self.owner.teach
        if gap and not teach.explanation.toPlainText().strip():
            teach.refresh_choices(self.scope()[0], gap['topic'], None)
            teach.question.setText(gap['question'][:240])

    def open_explanation(self):
        identity = selection(self.teach_history)
        if identity:
            self.owner.open_brain()
            self.owner.brain.open_note(identity)

    def build_session(self):
        layout = self.page('session', 'Study with me')
        row = QHBoxLayout()
        self.session_duration = QComboBox()
        self.session_duration.setAccessibleName('Study session time')
        for minutes in (15, 30, 60):
            self.session_duration.addItem(f'{minutes} min', minutes)
        row.addWidget(self.session_duration)
        button(row, 'Plan session', self.plan_session)
        button(row, 'Start / resume timer', self.start_session)
        row.addStretch(1)
        layout.addLayout(row)
        self.session_goal = QLineEdit()
        self.session_goal.setMaxLength(240)
        self.session_goal.setAccessibleName('Session goal')
        self.session_goal.setPlaceholderText('One goal for this session')
        layout.addWidget(self.session_goal)
        self.session_activity = editor('Focused activity and check', read_only=True)
        layout.addWidget(self.session_activity, 1)
        self.session_left = role(QLabel(), 'reading')
        layout.addWidget(self.session_left)
        self.session_company = role(QLabel(), 'reading')
        self.session_company.setWordWrap(True)
        layout.addWidget(self.session_company)
        row = QHBoxLayout()
        self.pause_button=button(row, 'Pause', self.pause_session)
        self.pause_button.setEnabled(False)
        button(row, 'Open quick check', self.session_check)
        button(row, 'Save checkpoint', self.finish_session)
        layout.addLayout(row)
        self.session_next = editor('Next study step', 'What should you do next time?')
        layout.addWidget(self.session_next, 1)
        self.session_goal.textChanged.connect(self.save_session)
        self.session_next.textChanged.connect(self.save_session)

    def load_session(self):
        self.session = dict(self.data.get('guided_session', {}))
        self.session_duration.setCurrentIndex(max(0, self.session_duration.findData(self.session.get('minutes',15))))
        self.session_goal.blockSignals(True);self.session_next.blockSignals(True)
        self.session_goal.setText(self.session.get('goal', ''))
        self.session_next.setPlainText(self.session.get('next', ''))
        self.session_goal.blockSignals(False);self.session_next.blockSignals(False)
        self.session_activity.setPlainText(self.session.get('activity', 'Plan a session around an active course or a goal you choose.'))
        if self.focus_timer.origin == 'guided' and not self.session:
            self.focus_timer.reset()
        self.refresh_clock()

    def save_session(self,*_):
        if getattr(self, 'session', None):
            self.session.update(goal=self.session_goal.text(), next=self.session_next.toPlainText()[:1000])
            self.data['guided_session'] = self.session
            self.owner.save_workspace()

    def plan_session(self):
        if self.running_session:
            self.note_status('Pause or finish the active timer before creating another plan.')
            return
        if self.session and self.session_next.toPlainText().strip():
            choice = QMessageBox.question(self, 'Replace this session draft?', 'Save the current checkpoint first to keep it in your course.')
            if choice != QMessageBox.StandardButton.Yes:
                return
        subject, topic = self.scope()
        minutes = self.session_duration.currentData()
        path = course_path(self.data, subject, minutes)
        if not topic and path:
            topic = path[0]['topic']
        from datetime import timedelta
        from .daily_core import instant,review_queue
        from .school_core import meetings
        now = instant()
        if meetings(self.data,now,now+timedelta(minutes=minutes)):
            self.note_status('This session overlaps a class. Choose a shorter session or return after class.')
            return
        model = self.owner.workspace()
        title = model.topic(subject, topic)['name'] if topic else model.subject(subject)['name'] if subject else 'My study goal'
        decks = [d['id'] for d in self.data['decks'] if (not topic or d.get('topic')==topic) and (not subject or d.get('subject')==subject)]
        gap = next(iter(learning_gaps(self.data, subject, topic)), None)
        due = next((r for r in review_queue(self.data,now,50) if r['deck'] in decks and not r['new']),None)
        deck = gap['deck'] if gap else due['deck'] if due else decks[0] if decks else None
        index = gap['index'] if gap else due['index'] if due else 0
        activity = (f'Goal and setup · {max(2, minutes//10)} min\n'
                    f'Focus on {title}. Work one example and explain your steps.\n'
                    'Finish with a short check from your course or write the idea from memory.')
        if self.focus_timer.origin == 'guided':
            self.focus_timer.reset()
        self.session_next.blockSignals(True);self.session_next.clear();self.session_next.blockSignals(False)
        self.session = {'subject':subject, 'topic':topic, 'minutes':minutes, 'left':minutes*60,
                        'activity':activity, 'deck':deck, 'index':index}
        self.session_goal.setText(f'Work through {title}')
        self.session_activity.setPlainText(activity)
        self.save_session()
        self.refresh_clock()

    @property
    def running_session(self):
        return self.focus_timer.origin == 'guided' and self.focus_timer.running

    def start_session(self):
        if not self.session:
            self.plan_session()
        if not self.session or self.running_session:
            return
        if self.focus_timer.running:
            self.note_status('Pause the current focus block before starting this session.')
            return
        if self.session['left'] <= 0:
            self.note_status('This timer completed. Save a checkpoint or plan a new session.')
            return
        self.focus_timer.configure(self.session['minutes'], self.session['left'], origin='guided')
        self.focus_timer.toggle()
        self.session_company.setText('I’m here while you work. Start with the goal you set.')

    def session_complete(self, origin):
        if origin == 'guided':
            self.session_company.setText('Time’s up. What clicked, and what would you like to revisit?')
            if self.session_next.isVisible():
                self.session_next.setFocus()

    def pause_session(self):
        if self.running_session:
            self.focus_timer.pause()
            self.session_company.setText('Paused. Resume when you’re ready.')
            self.save_session()

    def refresh_clock(self):
        self.pause_button.setEnabled(self.running_session)
        if not self.session:
            self.session_company.clear()
            self.session_left.setText('')
            return
        if self.focus_timer.origin == 'guided':
            before = self.session['left']
            self.session['left'] = self.focus_timer.seconds()
            if before != self.session['left'] and (not self.running_session or self.session['left'] % 15 == 0):
                self.save_session()
        left = self.session['left']
        self.session_left.setText(f'{left//60:02d}:{left%60:02d}')

    def session_check(self):
        if self.session.get('deck') and any(d['id']==self.session['deck'] for d in self.data['decks']):
            self.practice(self.session['deck'], [self.session['index']])
        else:
            self.note_status('Without notes, explain the idea in one sentence and give an example. Record what to revisit.')

    def finish_session(self):
        if not self.session:
            return
        self.pause_session()
        try:
            next_step = text(self.session_next.toPlainText(),1000)
            goal = text(self.session_goal.text(),240)
            model = self.owner.workspace()
            subject, topic = self.session['subject'], self.session['topic']
            record = (model.topic(subject,topic) if topic else model.subject(subject)) if subject else None
            new_note(self.data,'Study checkpoint · '+key()[:8],goal+'\n\nNext step\n'+next_step,subject,topic,('checkpoint',))
            if record is not None:
                record['checkpoint'] = next_step
            from .daily_core import instant
            minutes = (self.session['minutes'] * 60 - self.session['left']) // 60
            if minutes:
                self.data.setdefault('sessions',[]).append({'id':key(),'kind':'focus','subject':subject,'topic':topic,
                    'minutes':minutes,'when':instant().isoformat(),'name':goal[:160]})
        except ValueError as error:
            self.note_status(str(error))
            return
        self.data.pop('guided_session', None)
        self.load_session()
        self.owner.save_workspace()
        self.note_status('Checkpoint saved to Second Brain and your course.')

    def build_inbox(self):
        layout = self.page('inbox', 'Capture inbox')
        self.capture = editor('Quote or idea', 'Paste or write a quote or idea to capture.')
        layout.addWidget(self.capture, 1)
        row = QHBoxLayout()
        self.capture_source = QLineEdit()
        self.capture_source.setMaxLength(1200)
        self.capture_source.setPlaceholderText('Source link or reference')
        self.capture_source.setAccessibleName('Capture source or link')
        row.addWidget(self.capture_source, 1)
        button(row, 'Capture to inbox', self.capture_quote)
        layout.addLayout(row)
        self.inbox = QListWidget()
        self.inbox.setAccessibleName('Unfiled notes')
        layout.addWidget(self.inbox, 2)
        row = QHBoxLayout()
        button(row, 'Open captured note', lambda: self.open_item_note(self.inbox))
        button(row, 'File under selected course', self.file_capture)
        layout.addLayout(row)

    def capture_quote(self):
        value = self.capture.toPlainText()
        try:
            quote = text(value, 12000)
            name = quote.splitlines()[0][:92]
            body = quote + ('\n\nSource\n'+self.capture_source.text().strip() if self.capture_source.text().strip() else '')
            new_note(self.data, name+' · '+key()[:6], body, tags=('inbox',))
        except ValueError as error:
            self.note_status(str(error))
            return
        self.capture.clear()
        self.capture_source.clear()
        self.owner.save_workspace()
        self.refresh_inbox()
        self.note_status('Captured locally. Choose a course and file it any time.')

    def refresh_inbox(self):
        self.inbox.clear()
        for note in reversed(self.data.get('brain_notes', [])):
            if 'inbox' in note.get('tags', []):
                row_item(self.inbox, note['title'], note['id'])

    def open_item_note(self, widget):
        identity = selection(widget)
        if identity:
            self.owner.open_brain()
            self.owner.brain.open_note(identity)

    def file_capture(self):
        subject, topic = self.scope()
        identity = selection(self.inbox)
        if not identity or not subject:
            self.note_status('Select an inbox entry and a course.')
            return
        note = next((n for n in self.data.get('brain_notes', []) if n['id']==identity),None)
        if note:
            try:
                update_note(self.data,note,note['title'],note['body'],[tag for tag in note['tags'] if tag!='inbox'])
            except ValueError as error:
                self.note_status(str(error))
                return
            note.update(subject=subject,topic=topic)
            self.owner.save_workspace()
            self.refresh_inbox()
            self.note_status('Filed in the course’s Second Brain.')

    def build_writing(self):
        layout = self.page('writing', 'Writing studio')
        row = QHBoxLayout()
        self.writing_notes = QComboBox()
        self.writing_notes.setAccessibleName('Saved writing projects')
        row.addWidget(self.writing_notes,1)
        button(row,'Open draft',self.load_writing)
        button(row,'New draft',self.new_writing)
        layout.addLayout(row)
        self.writing_title = QLineEdit()
        self.writing_title.setMaxLength(108)
        self.writing_title.setPlaceholderText('Working title')
        layout.addWidget(self.writing_title)
        from PySide6.QtWidgets import QSplitter
        panes = QSplitter(Qt.Orientation.Horizontal)
        self.writing = editor('Argument outline','Use a heading for each claim. Add the evidence and your interpretation under it.')
        panes.addWidget(self.writing)
        self.writing_review = editor('Writing evidence and revisions', read_only=True)
        panes.addWidget(self.writing_review)
        layout.addWidget(panes, 1)
        row = QHBoxLayout()
        button(row, 'Attach evidence to claim…', self.attach_evidence)
        button(row, 'Check evidence', self.check_writing)
        button(row, 'Compare with last saved', self.compare_writing)
        button(row, 'Save revision', self.save_writing)
        layout.addLayout(row)
        self.writing_note = None
        self.writing_sources = []
        self.writing_version = None
        draft = self.owner.profile.data.get('writing_studio_draft', {}) if self.owner.profile else {}
        self.writing_note = draft.get('note')
        self.writing_version = draft.get('version')
        self.writing_sources = draft.get('sources', [])
        self.writing_title.setText(draft.get('title',''))
        self.writing.setPlainText(draft.get('body',''))
        self.writing.textChanged.connect(self.persist_writing)
        self.writing_title.textChanged.connect(self.persist_writing)

    def persist_writing(self, *_):
        if self.owner.profile:
            self.owner.profile.put('writing_studio_draft', {'note':self.writing_note, 'version':self.writing_version,
                'title':self.writing_title.text(),'body':self.writing.toPlainText()[:40000],'sources':self.writing_sources})

    def refresh_writing(self):
        self.writing_notes.clear()
        for note in self.data.get('brain_notes', []):
            if 'writing' in note.get('tags',[]) and (not self.scope()[0] or self.scope()[0]==note.get('subject')):
                self.writing_notes.addItem(note['title'], note['id'])
        index = self.writing_notes.findData(self.writing_note)
        if index >= 0:
            self.writing_notes.setCurrentIndex(index)

    def writing_original(self):
        return next((n for n in self.data.get('brain_notes',[]) if n['id']==self.writing_note),None)

    def confirm_writing_switch(self):
        original = self.writing_original()
        same = original and (self.writing_title.text(),self.writing.toPlainText())==(original['title'],original['body'])
        return same or not (self.writing_title.text() or self.writing.toPlainText()) or QMessageBox.question(
            self,'Switch writing drafts?', 'Save any changes you want to keep before replacing the current draft.') == QMessageBox.StandardButton.Yes

    def new_writing(self):
        if not self.confirm_writing_switch():
            return
        self.writing_note, self.writing_version, self.writing_sources = None, None, []
        self.writing_title.clear()
        self.writing.clear()
        self.writing_review.clear()
        self.persist_writing()

    def load_writing(self):
        identity = self.writing_notes.currentData()
        if not identity or not self.confirm_writing_switch():
            return
        self.writing_note = identity
        note = self.writing_original()
        if note:
            self.writing_version = note['updated_at']
            self.writing_sources = list(note['source_ids'])
            self.writing_title.setText(note['title'])
            self.writing.setPlainText(note['body'])
            self.persist_writing()
            self.check_writing()

    def attach_evidence(self):
        claim = self.writing.textCursor().selectedText().replace('\u2029',' ').strip()
        if not claim:
            claim, ok = QInputDialog.getText(self,'Find evidence','Enter a claim or key terms')
            if not ok:
                return
        subject = self.scope()[0]
        search = PassageIndex(r for r in sources(self.data) if not subject or r.get('subject') in (None, subject))
        passages = search.search(claim)
        if not passages:
            self.note_status('No matching evidence found for that claim in this scope.')
            return
        choices = [f'{i+1}. {e.name} · {e.label}\n{e.text[:120]}' for i,e in enumerate(passages)]
        choice, ok = QInputDialog.getItem(self,'Find evidence','Select a matching passage',choices,editable=False)
        if not ok:
            return
        passage = passages[choices.index(choice)]
        preview = QMessageBox(self)
        preview.setWindowTitle('Add evidence to this claim?')
        preview.setTextFormat(Qt.TextFormat.PlainText)
        preview.setText(f'{passage.name} · {passage.label}')
        preview.setDetailedText(passage.text)
        preview.setStandardButtons(QMessageBox.StandardButton.Ok | QMessageBox.StandardButton.Cancel)
        if preview.exec() != QMessageBox.StandardButton.Ok:
            return
        self.writing.appendPlainText(f'\nEvidence for: {claim[:320]}\n[{passage.citation}] {passage.name} · {passage.label}\n{passage.text}')
        if any(d['id']==passage.document for d in self.data['documents']) and passage.document not in self.writing_sources and len(self.writing_sources)<20:
            self.writing_sources.append(passage.document)
        self.persist_writing()

    def check_writing(self):
        body = self.writing.toPlainText()
        groups = [part.strip() for part in body.split('\n\n') if part.strip()]
        missing = [part.splitlines()[0][:130] for part in groups if part.lstrip().startswith('#') and '[' not in part]
        result = ('Review citation coverage for these claims:\n'+'\n'.join(missing)) if missing else 'No uncited headings detected. Verify that each quotation supports the claim and follows your citation style.'
        self.writing_review.setPlainText(result)

    def compare_writing(self):
        from difflib import unified_diff
        note = self.writing_original()
        if not note:
            self.writing_review.setPlainText('Save a revision first.')
            return
        body = self.writing.toPlainText()
        old = note['body']
        if body==old and note['revisions']:
            old=note['revisions'][-1]['body']
        result = '\n'.join(unified_diff(old.splitlines(),body.splitlines(),fromfile='Earlier version',tofile='Current draft',lineterm=''))
        self.writing_review.setPlainText(result or 'These versions have the same text.')

    def save_writing(self):
        try:
            title = text(self.writing_title.text(),108)
            body = self.writing.toPlainText()
            note = self.writing_original()
            if note:
                if note['updated_at'] != self.writing_version:
                    raise ValueError('The note changed in Second Brain. Open the saved draft before replacing it.')
                update_note(self.data,note,title,body,note['tags'])
            else:
                note = new_note(self.data,title,body,*self.scope(),tags=('writing',))
            known = {d['id'] for d in self.data['documents']}
            note['source_ids'] = [identity for identity in self.writing_sources if identity in known]
            self.writing_note = note['id']
            self.writing_version = note['updated_at']
            self.owner.save_workspace()
            self.persist_writing()
            self.refresh_writing()
            self.note_status('Writing revision saved in Second Brain.')
        except ValueError as error:
            self.note_status(str(error))

    def build_memory(self):
        layout = self.page('memory', 'Your memory')
        layout.addWidget(QLabel('Save goals, preferences or difficulties here. Choose which entries a tutoring request can use.'))
        self.memory = QListWidget()
        self.memory.setAccessibleName('Your saved memories')
        layout.addWidget(self.memory,1)
        row = QHBoxLayout()
        button(row,'Add memory',lambda:self.edit_memory(None))
        button(row,'Edit',lambda:self.edit_memory(selection(self.memory)))
        button(row,'Delete',self.delete_memory)
        button(row,'Export selected scope…',self.export_memory)
        layout.addLayout(row)

    def refresh_memory(self):
        self.memory.clear()
        for item in self.data.get('student_memory',[]):
            if not self.scope()[0] or item.get('subject') in (None,self.scope()[0]):
                row_item(self.memory, f"{item['kind']} · {item['body']} · {item['provenance']}", item['id'])

    def edit_memory(self, identity):
        records = self.data.setdefault('student_memory',[])
        existing = next((i for i in records if i['id']==identity),None)
        if existing is None and len(records)>=200:
            self.note_status('Memory holds up to 200 entries.')
            return
        dialog = QDialog(self)
        dialog.setWindowTitle('Edit your memory')
        form = QFormLayout(dialog)
        kind = QComboBox()
        kind.addItems(['Goal','Explanation preference','Recurring difficulty'])
        kind.setCurrentText(existing['kind'] if existing else 'Goal')
        form.addRow('Kind',kind)
        body = editor('Memory')
        body.setPlainText(existing['body'] if existing else '')
        form.addRow('Text',body)
        course = QComboBox()
        course.addItem('All courses',None)
        for row in self.data['subjects']:
            course.addItem(row['name'],row['id'])
        course.setCurrentIndex(max(0,course.findData(existing.get('subject') if existing else self.scope()[0])))
        form.addRow('Scope',course)
        row = QHBoxLayout()
        button(row,'Save',dialog.accept)
        button(row,'Cancel',dialog.reject)
        form.addRow(row)
        if dialog.exec()!=QDialog.DialogCode.Accepted:
            return
        try:
            value = text(body.toPlainText(),1000)
        except ValueError as error:
            self.note_status(str(error))
            return
        item = {'id':identity or key(),'kind':kind.currentText(),'body':value,
                'subject':course.currentData(),'topic':None,'provenance':'Entered by you'}
        if existing:
            existing.update(item)
        else:
            records.append(item)
        self.owner.save_workspace()
        self.refresh_memory()

    def delete_memory(self):
        identity = selection(self.memory)
        if identity and QMessageBox.question(self,'Delete this memory?', 'Remove this entry from your study data?')==QMessageBox.StandardButton.Yes:
            self.data['student_memory'] = [i for i in self.data['student_memory'] if i['id']!=identity]
            self.owner.save_workspace()
            if self.owner.profile:
                self.owner.profile.forget_previous()
            self.refresh_memory()

    def export_memory(self):
        from .exchange_files import write_new
        path,_ = QFileDialog.getSaveFileName(self,'Export memories as readable JSON','Seneca-memory.json','JSON (*.json)')
        if path:
            identities = {self.memory.item(i).data(USER) for i in range(self.memory.count())}
            records = [i for i in self.data.get('student_memory',[]) if i['id'] in identities]
            try:
                write_new(path,json.dumps(records,ensure_ascii=False,indent=2),{'.json'},1024*1024)
                self.note_status('Exported the displayed memories as readable JSON.')
            except (ValueError,OSError) as error:
                self.note_status(str(error))

    def build_path(self):
        layout = self.page('path', 'Course path')
        row = QHBoxLayout()
        self.path_budget = QComboBox()
        self.path_budget.setAccessibleName('Available study time')
        for minutes in (15,30,60):
            self.path_budget.addItem(f'{minutes} min',minutes)
        self.path_budget.currentIndexChanged.connect(self.refresh_path)
        row.addWidget(self.path_budget)
        button(row,'Refresh recommendation',self.refresh_path)
        button(row,'Set preferred order…',self.order_topics)
        layout.addLayout(row)
        self.path_list = QListWidget()
        self.path_list.setAccessibleName('Suggested topic sequence and reasons')
        layout.addWidget(self.path_list, 1)
        button(layout,'Study selected topic',self.study_path_item)

    def refresh_path(self,*_):
        self.path_list.clear()
        rows = course_path(self.data,self.scope()[0],self.path_budget.currentData())
        for row in rows:
            row_item(self.path_list, f"{row['name']} · {row['minutes']} min · {row['why']}", row['topic'])
        if not rows:
            self.path_list.addItem('Choose a course with topics and an open study block.')

    def order_topics(self):
        subject = self.scope()[0]
        if not subject:
            self.note_status('Choose a course first.')
            return
        course = self.owner.workspace().subject(subject)
        records = {t['id']:t for t in course['topics']}
        identifiers = list(dict.fromkeys([i for i in course.get('learning_order',[]) if i in records]+list(records)))
        dialog = QDialog(self)
        dialog.setWindowTitle('Preferred topic order')
        layout = QVBoxLayout(dialog)
        layout.addWidget(QLabel('Drag topics into order. Prerequisites and next-day deadlines can still move a topic earlier.'))
        choices = QListWidget()
        choices.setDragDropMode(QListWidget.DragDropMode.InternalMove)
        for identity in identifiers:
            row_item(choices,records[identity]['name'],identity)
        layout.addWidget(choices)
        button(layout,'Apply order',dialog.accept)
        if dialog.exec()==QDialog.DialogCode.Accepted:
            course['learning_order'] = [choices.item(i).data(USER) for i in range(choices.count())]
            self.owner.save_workspace()
            self.refresh_path()

    def study_path_item(self):
        identity=selection(self.path_list)
        if identity:
            self.topic.setCurrentIndex(self.topic.findData(identity))
            self.navigation.setCurrentRow(self.page_ids['session'])
            self.session_duration.setCurrentIndex(self.path_budget.currentIndex())
            self.plan_session()

    def build_lab(self):
        from PySide6.QtWidgets import QDoubleSpinBox,QGraphicsScene,QGraphicsView
        layout = self.page('lab', 'Concept lab')
        self.lab = QComboBox()
        self.lab.addItems(LABS)
        layout.addWidget(self.lab)
        inputs = QHBoxLayout()
        self.lab_inputs = []
        for _ in range(3):
            label, field = QLabel(), QDoubleSpinBox()
            field.setRange(-10000,10000)
            field.setDecimals(3)
            form = QFormLayout()
            form.addRow(label,field)
            self.lab_inputs.append((label,field))
            inputs.addLayout(form)
        layout.addLayout(inputs)
        self.prediction = QLineEdit()
        self.prediction.setAccessibleName('Predict the result')
        self.prediction.setMaxLength(800)
        self.prediction.setPlaceholderText('Predict the result before you run it')
        layout.addWidget(self.prediction)
        row = QHBoxLayout()
        button(row,'Run simulation',self.run_lab)
        button(row,'Save setup as note',self.save_lab)
        layout.addLayout(row)
        self.lab_result = QLabel()
        self.lab_result.setTextFormat(Qt.TextFormat.PlainText)
        layout.addWidget(self.lab_result)
        self.lab_scene = QGraphicsScene(self)
        self.lab_plot = QGraphicsView(self.lab_scene)
        self.lab_plot.setAccessibleName('Simulation plot')
        layout.addWidget(self.lab_plot,1)
        self.lab.currentTextChanged.connect(self.reset_lab)
        self.reset_lab()

    def reset_lab(self,*_):
        spec = LABS[self.lab.currentText()]
        for (label,field),title,value in zip(self.lab_inputs,spec[:3],spec[3]):
            label.setText(title)
            field.setAccessibleName(title)
            field.setValue(value)
        self.lab_scene.clear()
        self.lab_result.setText(spec[4])
        self.prediction.clear()

    def run_lab(self):
        from PySide6.QtGui import QColor,QPen
        name = self.lab.currentText()
        try:
            result, points, x_name, y_name, chosen = simulate(name, *(field.value() for _,field in self.lab_inputs))
        except ValueError as error:
            self.note_status(str(error))
            return None
        guess=self.prediction.text().strip()
        self.lab_result.setText(f'You predicted {guess}. Result: {result}' if guess else result)
        self.lab_scene.clear()
        low_x, high_x = min(x for x,_ in points),max(x for x,_ in points)
        low_y, high_y = min(y for _,y in points),max(y for _,y in points)
        scaled = [(55+500*(x-low_x)/(high_x-low_x or 1),210-180*(y-low_y)/(high_y-low_y or 1)) for x,y in points]
        axis = QPen(QColor(tokens.MUTED))
        line = QPen(QColor(tokens.TEAL),3)
        self.lab_scene.addLine(52,210,560,210,axis)
        self.lab_scene.addLine(52,26,52,212,axis)
        for value,x,y in [(x_name,270,230),(y_name,50,0),(f'{low_y:.4g}',0,200),(f'{high_y:.4g}',0,18),
                          (f'{low_x:.4g}',52,210),(f'{high_x:.4g}',523,210)]:
            self.lab_scene.addSimpleText(value).setPos(x,y)
        if name=='Binomial probability':
            for x,y in scaled:
                self.lab_scene.addLine(x,210,x,y,line)
        else:
            for (x,y),(nx,ny) in zip(scaled,scaled[1:]):
                self.lab_scene.addLine(x,y,nx,ny,line)
        x,y=chosen
        selected_x=55+500*(x-low_x)/(high_x-low_x or 1)
        selected_y=210-180*(y-low_y)/(high_y-low_y or 1)
        self.lab_point=self.lab_scene.addEllipse(selected_x-4,selected_y-4,8,8,
                                                QPen(QColor(tokens.MAP_OUTLINE)),QColor(tokens.GOLD))
        self.lab_point.setToolTip(result)
        self.lab_plot.fitInView(self.lab_scene.itemsBoundingRect(),Qt.AspectRatioMode.KeepAspectRatio)
        return result

    def save_lab(self):
        result = self.run_lab()
        if result:
            setup = '\n'.join(f'{label.text()} = {field.value():g}' for label,field in self.lab_inputs)
            prediction = self.prediction.text().strip() or 'No prediction recorded'
            body = f'{setup}\n\nPrediction\n{prediction}\n\nResult\n{result}'
            new_note(self.data, self.lab.currentText()+' · '+key()[:8], body, *self.scope(), tags=('lab',))
            self.owner.save_workspace()
            self.note_status('Simulation setup, prediction and result saved to Second Brain.')

    def build_connections(self):
        layout = self.page('connections', 'Across classes')
        button(layout, 'Find shared concepts locally', self.find_connections)
        self.connections = QListWidget()
        self.connections.setAccessibleName('Suggested cross-course connections')
        self.connections.currentItemChanged.connect(self.show_connection)
        layout.addWidget(self.connections,1)
        self.connection_evidence = editor('Compare both source passages',read_only=True)
        layout.addWidget(self.connection_evidence,2)
        row = QHBoxLayout()
        button(row,'Link in map',lambda:self.resolve_connection(True))
        button(row,'Dismiss',lambda:self.resolve_connection(False))
        layout.addLayout(row)
        self.connection_rows = []

    def find_connections(self):
        data = self.data
        excluded = {tuple(sorted((e['from_id'],e['to_id']))) for e in data.get('knowledge_links',[])}
        excluded.update(tuple(sorted(pair)) for pair in data.get('connection_dismissals',[]))
        self.connection_rows = PassageIndex(sources(data)).connections(excluded)
        self.connections.clear()
        self.connection_evidence.clear()
        for index,(left,right,words,_) in enumerate(self.connection_rows):
            row_item(self.connections, f'{left.name} / {right.name} · {", ".join(words[:4])}', index)
        self.note_status('Read the passages before linking. Shared terms suggest a connection to check.' if self.connection_rows
                         else 'No new connections. Add materials to two courses with concepts in common.')

    def show_connection(self,*_):
        index = selection(self.connections)
        if index is not None:
            left,right,_,_ = self.connection_rows[index]
            self.connection_evidence.setPlainText(f'{left.name} · {left.label}\n{left.text}\n\n{right.name} · {right.label}\n{right.text}')

    def resolve_connection(self,keep):
        index = selection(self.connections)
        if index is None:
            return
        _,_,_,pair = self.connection_rows[index]
        if keep:
            try:
                add_relationship(self.data,*pair,'related')
            except ValueError as error:
                self.note_status(str(error))
                return
        else:
            dismissed = self.data.setdefault('connection_dismissals',[])
            dismissed.append(list(pair))
            del dismissed[:-1000]
        self.owner.save_workspace()
        self.find_connections()

    def closeEvent(self,event):
        self.pause_session()
        super().closeEvent(event)
