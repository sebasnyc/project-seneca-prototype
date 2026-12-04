"""Find and track internships, jobs, research projects and scholarships in Home.

Searching opens the student's browser on an explicit click. Nothing is fetched,
read or chosen in the background, and guidance requests stay unsent chat drafts.
"""
from datetime import datetime
from PySide6.QtCore import QDate, Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QBoxLayout, QCheckBox, QComboBox, QDateEdit, QFormLayout, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem,
    QMessageBox, QPlainTextEdit, QScrollArea, QTabWidget, QVBoxLayout, QWidget,
)

from . import opportunity_core as core
from .theme import role
from .ui.components import DangerButton, EmptyState, PrimaryButton, SecondaryButton, SectionHeader, panel_layout

ALL_KINDS = 'All kinds'


class OpportunitiesPage(QWidget):
    def __init__(self, owner):
        super().__init__()
        self.owner = owner
        self.current = None
        self.loading = False
        self.dirty = False
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        intro = role(QLabel('Find internships, jobs, research projects and scholarships, then work through each '
                            'application one step at a time. Seneca saves only what you add.'), 'muted')
        intro.setWordWrap(True)
        layout.addWidget(intro)
        self.tabs = QTabWidget()
        self.tabs.addTab(self._applications(), 'My applications')
        self.tabs.addTab(self._finder(), 'Find')
        layout.addWidget(self.tabs, 1)
        self.status = role(QLabel(), 'status')
        self.status.setWordWrap(True)
        self.status.setTextFormat(Qt.TextFormat.PlainText)
        self.status.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.status.setAccessibleName('Opportunities status')
        layout.addWidget(self.status)
        self.status.hide()
        self.refresh()
        self.update_preview()

    # ---- My applications -------------------------------------------------

    def _applications(self):
        page = QWidget()
        self.split = row = QHBoxLayout(page)
        left = QVBoxLayout()
        bar = QHBoxLayout()
        self.filter = QComboBox()
        self.filter.addItems([ALL_KINDS, *core.KINDS])
        self.filter.setAccessibleName('Show kind')
        self.filter.currentIndexChanged.connect(lambda _index: self.refresh_list())
        bar.addWidget(self.filter, 1)
        self.add_button = PrimaryButton('Add opportunity')
        self.add_button.clicked.connect(lambda: self.start_new())
        bar.addWidget(self.add_button)
        left.addLayout(bar)
        self.list = QListWidget()
        self.list.setAccessibleName('Saved opportunities')
        self.list.setWordWrap(True)
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.list.currentItemChanged.connect(self.selection_changed)
        left.addWidget(self.list, 1)
        self.empty = EmptyState('Nothing saved yet. Find a posting, then add it here to track its deadline and steps.',
                                ('Find opportunities', lambda: self.tabs.setCurrentIndex(1)))
        left.addWidget(self.empty)
        row.addLayout(left, 2)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        detail = QWidget()
        detail.setObjectName('settingsContent')
        scroll.setWidget(detail)
        body = panel_layout(detail, compact=True)
        self.detail_title = SectionHeader('New opportunity')
        body.addWidget(self.detail_title)
        form = QFormLayout()
        self.kind = QComboBox()
        self.kind.addItems(core.KINDS)
        form.addRow('Kind', self.kind)
        self.title = QLineEdit()
        self.title.setMaxLength(140)
        self.title.setPlaceholderText('Role, program or award name')
        form.addRow('Title', self.title)
        self.organization = QLineEdit()
        self.organization.setMaxLength(140)
        self.organization.setPlaceholderText('Employer, lab, school or sponsor')
        form.addRow('Organization', self.organization)
        self.link = QLineEdit()
        self.link.setPlaceholderText('https:// address of the official posting')
        form.addRow('Link', self.link)
        deadline = QHBoxLayout()
        self.has_deadline = QCheckBox('Has a deadline')
        self.deadline = QDateEdit(QDate.currentDate().addDays(14))
        self.deadline.setCalendarPopup(True)
        self.deadline.setDisplayFormat('MMM d, yyyy')
        self.deadline.setAccessibleName('Deadline day')
        self.deadline.setEnabled(False)
        self.has_deadline.toggled.connect(self.deadline.setEnabled)
        deadline.addWidget(self.has_deadline)
        deadline.addWidget(self.deadline, 1)
        form.addRow('Deadline', deadline)
        self.state = QComboBox()
        self.state.addItems(core.STATUSES)
        form.addRow('Status', self.state)
        self.notes = QPlainTextEdit()
        self.notes.setPlaceholderText('Requirements, contacts, questions to ask…')
        self.notes.setFixedHeight(72)
        self.notes.setTabChangesFocus(True)
        form.addRow('Notes', self.notes)
        body.addLayout(form)
        for widget, name in ((self.kind, 'Kind'), (self.title, 'Title'), (self.organization, 'Organization'),
                             (self.link, 'Link'), (self.state, 'Status'), (self.notes, 'Notes')):
            widget.setAccessibleName(name)

        actions = QHBoxLayout()
        self.save_button = PrimaryButton('Save opportunity')
        self.save_button.clicked.connect(lambda: self.commit())
        actions.addWidget(self.save_button)
        self.open_button = SecondaryButton('Open posting')
        self.open_button.clicked.connect(self.open_posting)
        actions.addWidget(self.open_button)
        actions.addStretch()
        self.delete_button = DangerButton('Delete')
        self.delete_button.clicked.connect(self.delete)
        actions.addWidget(self.delete_button)
        body.addLayout(actions)

        guide = QHBoxLayout()
        self.ask_button = SecondaryButton('Ask Seneca for help')
        self.ask_button.setAccessibleName('Ask Seneca about this application')
        self.ask_button.clicked.connect(self.ask_about_application)
        guide.addWidget(self.ask_button)
        self.calendar_button = SecondaryButton('Add deadline to Calendar')
        self.calendar_button.clicked.connect(self.add_to_calendar)
        guide.addWidget(self.calendar_button)
        guide.addStretch()
        body.addLayout(guide)

        self.steps_title = SectionHeader('Application steps')
        body.addWidget(self.steps_title)
        steps = QVBoxLayout()
        steps.setSpacing(2)
        self.step_boxes = []
        self.step_details = []
        # Every kind's checklist fits these rows, so switching records only changes text.
        for index in range(max(len(rows) for rows in core.STEPS.values())):
            box = QCheckBox()
            box.toggled.connect(lambda checked, index=index: self.step_changed(index, checked))
            steps.addWidget(box)
            about = role(QLabel(), 'muted')
            about.setWordWrap(True)
            about.setTextFormat(Qt.TextFormat.PlainText)
            about.setIndent(27)
            steps.addWidget(about)
            self.step_boxes.append(box)
            self.step_details.append(about)
        body.addLayout(steps)
        body.addStretch()
        row.addWidget(scroll, 3)

        self.kind.currentIndexChanged.connect(self.edited)
        self.state.currentIndexChanged.connect(self.edited)
        self.title.textEdited.connect(self.edited)
        self.organization.textEdited.connect(self.edited)
        self.link.textEdited.connect(self.edited)
        self.notes.textChanged.connect(self.edited)
        self.has_deadline.toggled.connect(self.edited)
        self.deadline.dateChanged.connect(self.edited)
        return page

    def data(self):
        return self.owner.workspace().data

    def today(self):
        return datetime.now().astimezone().date()

    def say(self, message):
        self.status.setText(message)
        self.status.setVisible(bool(message))

    def edited(self, *_):
        if not self.loading:
            self.dirty = True

    def refresh(self):
        """Show saved records again without discarding an unfinished edit."""
        self.refresh_list()
        if not self.dirty:
            self.load()

    def refresh_list(self):
        kind = self.filter.currentText()
        rows = core.ordered(self.data(), self.today(), None if kind == ALL_KINDS else kind)
        self.loading = True
        try:
            self.list.clear()
            for record in rows:
                item = QListWidgetItem(record['title'] + '\n' + core.summary(record, self.today()))
                item.setData(Qt.ItemDataRole.UserRole, record['id'])
                self.list.addItem(item)
                if record['id'] == self.current:
                    self.list.setCurrentItem(item)
        finally:
            self.loading = False
        saved = bool(core.records(self.data()))
        self.empty.setVisible(not saved)
        self.list.setVisible(saved)
        if self.current is not None and not any(r['id'] == self.current for r in core.records(self.data())):
            self.current = None
            self.dirty = False

    def load(self):
        """Show the open record, or a blank form for a new one."""
        record = core.find(self.data(), self.current) if self.current else None
        self.loading = True
        try:
            self.detail_title.setText(record['title'] if record else 'New opportunity')
            self.kind.setCurrentText(record['kind'] if record else self.kind.currentText())
            self.title.setText(record['title'] if record else '')
            self.organization.setText(record['organization'] if record else '')
            self.link.setText(record['link'] if record else '')
            self.has_deadline.setChecked(bool(record and record['deadline']))
            if record and record['deadline']:
                self.deadline.setDate(QDate.fromString(record['deadline'], Qt.DateFormat.ISODate))
            self.state.setCurrentText(record['status'] if record else 'Saved')
            self.notes.setPlainText(record['notes'] if record else '')
            rows = core.steps(record) if record else ()
            done = set(record.get('steps', [])) if record else set()
            for index, (box, about) in enumerate(zip(self.step_boxes, self.step_details)):
                used = index < len(rows)
                box.setVisible(used)
                about.setVisible(used)
                if used:
                    box.setText(f'{index+1}. {rows[index][0]}')
                    box.setChecked(index in done)
                    box.setAccessibleDescription(rows[index][1])
                    about.setText(rows[index][1])
            self.show_progress(record)
        finally:
            self.loading = False
        self.dirty = False
        self.save_button.setText('Save changes' if record else 'Save opportunity')
        for widget in (self.delete_button, self.ask_button):
            widget.setEnabled(record is not None)
        self.calendar_button.setEnabled(bool(record and record['deadline']))
        self.open_button.setEnabled(bool(record and record['link']))

    def form_values(self):
        return dict(kind=self.kind.currentText(), title=self.title.text(), organization=self.organization.text(),
                    link=self.link.text(),
                    deadline=self.deadline.date().toPython() if self.has_deadline.isChecked() else None,
                    notes=self.notes.toPlainText())

    def commit(self, quiet=False):
        """Save the form. Returns False when a detail needs fixing."""
        values = self.form_values()
        if quiet and (not self.dirty or (self.current is None and not values['title'].strip())):
            return True
        try:
            if self.current is None:
                record = core.add(self.data(), **values)
                if self.state.currentText() != 'Saved':
                    core.update(self.data(), record['id'], status=self.state.currentText())
                self.current = record['id']
            else:
                record = core.update(self.data(), self.current, status=self.state.currentText(), **values)
        except ValueError as error:
            self.say(str(error))
            return False
        self.dirty = False
        self.owner.save_workspace()
        if not quiet:
            self.say(f'Saved “{record["title"]}”.')
        self.refresh()
        return True

    def select(self, identity):
        self.loading = True
        try:
            row = next((i for i in range(self.list.count())
                        if self.list.item(i).data(Qt.ItemDataRole.UserRole) == identity), -1)
            self.list.setCurrentRow(row)
        finally:
            self.loading = False

    def selection_changed(self, item, _previous):
        if self.loading:
            return
        # Saving rebuilds the list, so read the requested record first.
        target = item.data(Qt.ItemDataRole.UserRole) if item else None
        if self.dirty and not self.commit(quiet=True):
            # Keep the unfinished edit open instead of discarding it.
            self.select(self.current)
            return
        self.current = target
        self.select(target)
        self.load()

    def start_new(self, kind=None):
        if self.dirty and not self.commit(quiet=True):
            return False
        self.current = None
        self.select(None)
        self.loading = True
        try:
            preset = kind or (self.filter.currentText() if self.filter.currentText() != ALL_KINDS else None)
            if preset:
                self.kind.setCurrentText(preset)
        finally:
            self.loading = False
        self.load()
        self.tabs.setCurrentIndex(0)
        self.title.setFocus()
        self.say('Enter the details from the official posting, then choose Save opportunity.')
        return True

    def delete(self):
        if self.current is None:
            return
        record = core.find(self.data(), self.current)
        extra = ' Its Calendar deadline stays until you remove it there.' if record.get('task') else ''
        answer = QMessageBox.question(self, 'Delete this opportunity?',
                                      f'Delete “{record["title"]}” and its notes and checklist?' + extra,
                                      QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel,
                                      QMessageBox.StandardButton.Cancel)
        if answer != QMessageBox.StandardButton.Yes:
            return
        core.remove(self.data(), self.current)
        self.current = None
        self.dirty = False
        self.owner.save_workspace()
        self.refresh()
        self.say(f'Deleted “{record["title"]}”.')

    def show_progress(self, record):
        if record is None:
            self.steps_title.setText('Application steps · save the opportunity to start its checklist')
            return
        finished, total = core.progress(record)
        self.steps_title.setText(f'Application steps · {finished} of {total} done')

    def step_changed(self, index, checked):
        if self.loading or self.current is None:
            return
        self.show_progress(core.set_step(self.data(), self.current, index, checked))
        self.owner.save_workspace()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        narrow = self.width() < 700
        self.split.setDirection(QBoxLayout.Direction.TopToBottom if narrow else QBoxLayout.Direction.LeftToRight)
        self.list.setMaximumHeight(150 if narrow else 16777215)
        self.find_actions.setDirection(QBoxLayout.Direction.TopToBottom if narrow else QBoxLayout.Direction.LeftToRight)

    def open_posting(self):
        try:
            link = core.clean_link(self.link.text())
        except ValueError as error:
            self.say(str(error))
            return
        if not link:
            self.say('Paste the posting’s https:// address first.')
        elif QDesktopServices.openUrl(QUrl(link)):
            self.say('Opened the posting in your browser. Check the requirements and deadline there.')
        else:
            self.say('Your browser did not open. Copy the link from the Link box instead.')

    def add_to_calendar(self):
        if not self.commit(quiet=True) or self.current is None:
            return
        try:
            task, created = core.add_deadline_task(self.owner.workspace(), self.current, datetime.now().astimezone())
        except ValueError as error:
            self.say(str(error))
            return
        self.owner.save_workspace()
        due = datetime.fromisoformat(task['due'])
        self.say(('Added to Calendar' if created else 'Calendar updated') + f': “{task["name"]}” on {due:%b} {due.day} at '
                 f'{core.REMINDER_HOUR}:00 AM. Check the posting for the exact cut-off time.')

    def hand_to_chat(self, draft):
        """Open a separate, unsent conversation in the guide mode."""
        study = self.owner.ensure_study()
        if study.conversation.pending:
            self.say('Wait for the current chat reply, or stop it, before starting application help.')
            return False
        if study.conversation.messages or study.input.toPlainText().strip() or getattr(study, 'subject_id', None):
            # The earlier chat and its draft stay saved in chat history.
            study.new_chat()
        study.choose_chat_mode(core.GUIDE_MODE, '')
        study.input.setPlainText(draft)
        study.persist()
        self.owner.open_study()
        study.set_status('Application help is ready as an unsent draft. Add the posting’s requirements, then Send.')
        return True

    def ask_about_application(self):
        if not self.commit(quiet=True) or self.current is None:
            return
        self.hand_to_chat(core.guide_draft(core.find(self.data(), self.current), self.today()))

    # ---- Find ------------------------------------------------------------

    def _finder(self):
        page = QWidget()
        layout = panel_layout(page, compact=True)
        form = QFormLayout()
        self.find_kind = QComboBox()
        self.find_kind.addItems(core.KINDS)
        self.find_kind.setAccessibleName('Kind to find')
        form.addRow('I’m looking for', self.find_kind)
        self.keywords = QLineEdit()
        self.keywords.setMaxLength(120)
        self.keywords.setPlaceholderText('For example: mechanical engineering, data analysis, first-generation students')
        self.keywords.setAccessibleName('Field, role or interest')
        form.addRow('Field, role or interest', self.keywords)
        self.location = QLineEdit()
        self.location.setMaxLength(80)
        self.location.setPlaceholderText('City, state or Remote (optional)')
        self.location.setAccessibleName('Location')
        form.addRow('Location', self.location)
        layout.addLayout(form)
        layout.addWidget(SectionHeader('Where to look'))
        self.sources = QListWidget()
        self.sources.setAccessibleName('Search sites')
        self.sources.setWordWrap(True)
        self.sources.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        layout.addWidget(self.sources, 1)
        self.preview = role(QLabel(), 'muted')
        self.preview.setWordWrap(True)
        self.preview.setTextFormat(Qt.TextFormat.PlainText)
        self.preview.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.preview.setAccessibleName('Address your browser will open')
        layout.addWidget(self.preview)
        # Stacks vertically in narrow windows (see resizeEvent).
        self.find_actions = actions = QHBoxLayout()
        self.search_button = PrimaryButton('Search in browser')
        self.search_button.clicked.connect(self.search)
        actions.addWidget(self.search_button)
        self.plan_button = SecondaryButton('Plan my search with Seneca')
        self.plan_button.clicked.connect(self.plan_search)
        actions.addWidget(self.plan_button)
        save = SecondaryButton('Add one I found')
        save.clicked.connect(self.add_found)
        actions.addWidget(save)
        actions.addStretch()
        layout.addLayout(actions)
        note = role(QLabel('Seneca opens the site in your browser and does not read the results or choose listings '
                           'for you. These sites are mostly U.S.-focused; your school’s career or financial aid '
                           'office may list more.'), 'muted')
        note.setWordWrap(True)
        layout.addWidget(note)
        self.find_kind.currentIndexChanged.connect(self.fill_sources)
        self.sources.currentItemChanged.connect(lambda *_: self.update_preview())
        self.keywords.textChanged.connect(lambda *_: self.update_preview())
        self.location.textChanged.connect(lambda *_: self.update_preview())
        self.fill_sources()
        # Scrolls instead of setting the page's minimum width.
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        scroll.setWidget(page)
        return scroll

    def fill_sources(self, *_):
        self.sources.clear()
        for site in core.search_sources(self.find_kind.currentText()):
            item = QListWidgetItem(site['name'] + '\n' + site['about'])
            item.setData(Qt.ItemDataRole.UserRole, site['id'])
            self.sources.addItem(item)
        self.sources.setCurrentRow(0)
        self.update_preview()

    def chosen_url(self):
        item = self.sources.currentItem()
        if item is None:
            raise ValueError('Choose a search site.')
        return core.search_url(item.data(Qt.ItemDataRole.UserRole), self.find_kind.currentText(),
                               self.keywords.text(), self.location.text())

    def update_preview(self):
        try:
            self.preview.setText('Your browser will open: ' + self.chosen_url())
            self.search_button.setEnabled(True)
        except ValueError as error:
            self.preview.setText(str(error))
            self.search_button.setEnabled(False)

    def search(self):
        try:
            url = self.chosen_url()
        except ValueError as error:
            self.say(str(error))
            return
        if not core.allowed_search_url(url):
            self.say('That search site is not available.')
            return
        name = core.source(self.sources.currentItem().data(Qt.ItemDataRole.UserRole))['name']
        if QDesktopServices.openUrl(QUrl(url)):
            self.say(f'Opened {name} in your browser. When you find a posting, copy its address and choose Add one I found.')
        else:
            self.say('Your browser did not open. Copy this address instead: ' + url)

    def plan_search(self):
        try:
            draft = core.search_draft(self.find_kind.currentText(), self.keywords.text(), self.location.text())
        except ValueError as error:
            self.say(str(error))
            return
        self.hand_to_chat(draft)

    def add_found(self):
        self.start_new(self.find_kind.currentText())
