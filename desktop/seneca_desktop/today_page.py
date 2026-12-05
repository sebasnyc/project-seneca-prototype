"""The student's next action, timeline, deadlines and review in Home."""
from datetime import datetime, time, timedelta
from PySide6.QtGui import QIcon
from PySide6.QtCore import QSize, Qt, QTimer
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QPushButton, QScrollArea, QVBoxLayout, QWidget
from .daily_core import due_cards
from .school_core import meetings, aware
from .strings import ADD_CLASS, ADD_YOUR_CLASSES
from .theme import workspace_card, role
from .ui import tokens
from .ui.components import EmptyState, PrimaryButton, panel_layout


def next_up(data, now):
    if not data['subjects']:
        return ADD_YOUR_CLASSES, ADD_CLASS, 'class'
    upcoming = meetings(data, now, now + timedelta(minutes=60, seconds=1))
    lesson = next((row for row in upcoming if row['start'] > now), None)
    if lesson:
        return 'Get ready for ' + lesson['name'], 'Open calendar', 'calendar'
    due = len(due_cards(data, now))
    if due:
        return f'Review {due} ' + ('question' if due == 1 else 'questions'), 'Review now', 'review'
    return 'Start a 25-minute study block', 'Start study block', 'focus'


class TodayPage(QWidget):
    def __init__(self, owner):
        super().__init__()
        self.owner = owner
        self.alternative = False
        shell = QVBoxLayout(self)
        shell.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        shell.addWidget(scroll)
        content = QWidget()
        content.setObjectName('settingsContent')
        scroll.setWidget(content)
        layout = panel_layout(content, compact=True)

        self.summary = role(QLabel(), 'date')
        layout.addWidget(self.summary)
        card, body = workspace_card('Next up', 'resume')
        self.resume_title = self.label(body)
        actions = QHBoxLayout()
        self.resume = PrimaryButton('')
        self.resume.clicked.connect(self.open_next)
        actions.addWidget(self.resume)
        alternative = QPushButton('Something else')
        alternative.setFlat(True)
        alternative.clicked.connect(self.switch_suggestion)
        actions.addWidget(alternative)
        actions.addStretch()
        body.addLayout(actions)
        layout.addWidget(card)

        self.focus_card, focus_body = workspace_card('Active study block')
        self.focus_status = self.label(focus_body)
        focus_actions = QHBoxLayout()
        self.focus_toggle_btn = PrimaryButton('Pause')
        self.focus_toggle_btn.clicked.connect(lambda: self.owner.ensure_study().focus.toggle())
        focus_actions.addWidget(self.focus_toggle_btn)
        focus_reset_btn = QPushButton('End / Reset')
        focus_reset_btn.clicked.connect(lambda: self.owner.ensure_study().focus.reset_clock())
        focus_actions.addWidget(focus_reset_btn)
        focus_actions.addStretch()
        focus_body.addLayout(focus_actions)
        layout.addWidget(self.focus_card)
        self.focus_card.hide()
        self.timeline, self.timeline_empty = self.list_and_empty(body, 'Nothing scheduled today.')
        self.timeline.itemActivated.connect(self.open_timeline)
        layout.addWidget(card)

        row = QHBoxLayout()
        card, body = workspace_card('Due soon')
        self.deadlines, self.deadlines_empty = self.list_and_empty(body, 'Nothing due in the next seven days.')
        self.deadlines.itemActivated.connect(self.open_deadline)
        row.addWidget(card, 1)
        card, body = workspace_card('Tonight’s review')
        self.review_count = self.label(body)
        self.review_button = QPushButton('Review now')
        self.review_button.clicked.connect(self.start_review)
        body.addWidget(self.review_button)
        row.addWidget(card, 1)
        layout.addLayout(row)
        self.recap_card, recap = workspace_card('Study recap')
        self.recap = self.label(recap)
        close_recap = QPushButton('Close recap')
        close_recap.clicked.connect(self.recap_card.hide)
        recap.addWidget(close_recap)
        layout.addWidget(self.recap_card)
        self.recap_card.hide()
        self.new_card, news = workspace_card('What’s new')
        self.label(news, 'Capture a line or image in a class.\nReview missed material tomorrow.\nAsk Seneca from the companion bubble.')
        dismiss_news = QPushButton('Dismiss')
        dismiss_news.clicked.connect(self.dismiss_news)
        news.addWidget(dismiss_news)
        layout.addWidget(self.new_card)
        self.new_card.hide()
        self.capture_card, captured = workspace_card('Captured today')
        self.captured, self.captured_empty = self.list_and_empty(captured, 'No captures yet today.')
        self.captured.setIconSize(QSize(80, 48))
        self.captured.itemActivated.connect(self.open_capture_note)
        row = QHBoxLayout()
        capture_button = QPushButton('Capture')
        capture_button.clicked.connect(owner.open_capture)
        row.addWidget(capture_button)
        inbox = QPushButton('Inbox')
        inbox.clicked.connect(owner.open_inbox)
        row.addWidget(inbox)
        row.addStretch()
        captured.addLayout(row)
        layout.addWidget(self.capture_card)
        self.night_review = None
        layout.addStretch()
        self.content_layout = layout

        self.timer = QTimer(self)
        self.timer.setInterval(60000)
        self.timer.timeout.connect(self.refresh)
        focus = owner.ensure_study().focus
        focus.service.changed.connect(self.refresh_focus_banner)

    def label(self, layout, text=""):
        label = role(QLabel(text), 'reading')
        label.setTextFormat(Qt.TextFormat.PlainText)
        label.setWordWrap(True)
        layout.addWidget(label)
        return label

    def list_and_empty(self, body, text):
        items = role(QListWidget(), 'flat')
        items.setMaximumHeight(132)
        items.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        body.addWidget(items)
        empty = EmptyState(text, None)
        body.addWidget(empty)
        return items, empty

    def open_next(self):
        action = {'class': self.owner.add_class, 'calendar': self.owner.open_school,
                  'review': self.start_review, 'focus': self.start_focus, 'chat': self.owner.open_study}
        if self.nudge:
            self.owner.open_nudge_target(self.nudge)
        else:
            action[self.next_action]()

    def switch_suggestion(self):
        self.alternative = not self.alternative
        self.refresh()

    def resume_chat(self):
        self.owner.open_study()

    def start_focus(self):
        self.owner.start_study_block()

    def open_assignment(self, identity):
        self.owner.open_school()
        school = self.owner.school
        school.tabs.setCurrentWidget(school.assignment_page)
        school.mode.setCurrentIndex(0)
        for index in range(school.tasks.topLevelItemCount()):
            item = school.tasks.topLevelItem(index)
            if item.data(0, Qt.ItemDataRole.UserRole) == identity:
                school.tasks.setCurrentItem(item)
                school.tasks.scrollToItem(item)
                break

    def open_deadline(self, item):
        self.open_assignment(item.data(Qt.ItemDataRole.UserRole))

    def open_timeline(self, item):
        action, ref = item.data(Qt.ItemDataRole.UserRole)
        if action == 'assignment':
            self.open_assignment(ref)
        elif action == 'review':
            self.start_review()
        else:
            self.owner.open_school()

    def start_review(self):
        if self.night_review is not None:
            return
        from .night_review import NightReview
        self.night_review = NightReview(self.owner, self)
        self.content_layout.insertWidget(1, self.night_review)
        self.night_review.show()
        self.findChild(QScrollArea).verticalScrollBar().setValue(0)

    def finish_night_review(self, position, total):
        self.night_review = None
        if position:
            self.owner.usage.record('reviews', position)
        if total and position == total:
            data = self.owner.workspace().data
            now = datetime.now().astimezone()
            days = data.setdefault('review_days', [])
            if not any(datetime.fromisoformat(day).astimezone().date() == now.date() for day in days):
                days.append(now.isoformat())
                self.owner.save_workspace()
            if self.owner.ready:
                self.owner.bridge.send('student_activity', value='success')
        self.refresh()

    def open_capture_note(self, item):
        self.owner.open_capture_note(item.data(Qt.ItemDataRole.UserRole))

    def dismiss_news(self):
        from . import __version__
        if self.owner.profile:
            self.owner.profile.put('whats_new_dismissed', __version__)
        self.new_card.hide()

    def show_recap(self, *, weekly=False):
        from .beta_core import morning, weekly as weekly_summary
        now = datetime.now().astimezone()
        data = self.owner.workspace().data
        if weekly:
            solved, blocks, subject, next_step = weekly_summary(data, now)
            lines = [f'{solved} problems solved · {blocks} study blocks finished']
            if subject:
                lines.append('Most-studied class · '+subject)
            lines.append(next_step)
        else:
            card = morning(data, now)
            lines = card['classes'] or ['No classes today.']
            if card['deadline']:
                lines.append('Next deadline · '+card['deadline'])
            lines.extend([f"{card['due']} due review cards", 'Next up · '+self.resume_title.text()])
        self.recap.setText('\n'.join(lines))
        self.recap_card.show()

    def refresh_captures(self, now):
        model = self.owner.workspace()
        class_names = {row['id']: row['name'] for row in model.classes}
        captures = [note for note in model.data.get('brain_notes', []) if note.get('origin') == 'capture'
                    and datetime.fromisoformat(note['created_at']).astimezone().date() == now.date()]
        from .capture_strip import decode_capture_image
        self.captured.clear()
        for note in sorted(captures, key=lambda row: row['created_at'], reverse=True)[:5]:
            body = ' '.join(note['body'].split())
            preview = body[:157] + '…' if len(body) > 158 else body
            label = class_names.get(note.get('subject'), 'Inbox')
            image = decode_capture_image(note['capture_image']) if note.get('capture_image') else None
            item = QListWidgetItem(f'{preview or "Image capture"} · {label}')
            item.setToolTip((body[:450] or note['title']) + '\n' + label)
            if image is not None and not image.isNull():
                item.setIcon(QIcon(image.scaled(80, 48, Qt.AspectRatioMode.KeepAspectRatio,
                                                Qt.TransformationMode.SmoothTransformation)))
                item.setSizeHint(QSize(0, 54))
            item.setData(Qt.ItemDataRole.UserRole, note['id'])
            self.captured.addItem(item)
        self.captured.setVisible(bool(captures))
        self.captured_empty.setVisible(not captures)

    def refresh_focus_banner(self):
        focus = self.owner.ensure_study().focus
        running = focus.clock.started is not None
        secs = focus.service.seconds()
        paused_mid = (not running) and (0 < secs < focus.clock.duration)
        if not running and not paused_mid:
            self.focus_card.hide()
            return
        task = getattr(self.owner, 'focus_task', None) or {}
        label = task.get('name') or '25-minute focus block'
        state_word = 'Running' if running else 'Paused'
        self.focus_status.setText(f"{state_word} · {label} · {secs // 60:02d}:{secs % 60:02d} left")
        self.focus_toggle_btn.setText('Pause' if running else 'Resume')
        self.focus_card.show()

    def refresh(self):
        now = datetime.now().astimezone()
        data = self.owner.workspace().data
        self.summary.setText(now.strftime('%A, %B %d'))
        self.refresh_focus_banner()
        self.owner.home_window().refresh_streak(now)
        from . import __version__
        profile = self.owner.profile
        self.new_card.setVisible(bool(profile and profile.data.get('whats_new_dismissed') != __version__
                                      and self.owner.updater.just_updated))
        title, button, self.next_action = next_up(data, now)
        self.nudge = None
        if data['subjects'] and not self.alternative:
            candidate = self.owner.nudge_engine().top(now)
            if candidate and candidate.action != 'today':
                self.nudge = candidate
                title, button = candidate.text, candidate.action_label
        if self.alternative and data['subjects']:
            title, button, self.next_action = 'Continue a conversation', 'Open Chat', 'chat'
        self.resume_title.setText(title)
        self.resume.setText(button)
        count = len(due_cards(data, now))
        self.refresh_captures(now)
        self.review_count.setText(f'{count} due' if count else 'You’re caught up.')
        self.review_button.setEnabled(bool(count))

        start = datetime.combine(now.date(), time.min).astimezone()
        end = datetime.combine(now.date()+timedelta(days=1), time.min).astimezone()
        due = sorted((task for task in data['tasks'] if not task.get('done') and not task.get('deadline_cancelled')),
                     key=lambda task: aware(task['due']))
        near = [task for task in due if aware(task['due']) <= now+timedelta(days=7)][:4]
        self.deadlines.clear()
        for task in near:
            deadline = aware(task['due']).astimezone()
            item = QListWidgetItem(f"{task['name']} · {deadline:%a %b %d, %H:%M}")
            item.setData(Qt.ItemDataRole.UserRole, task['id'])
            self.deadlines.addItem(item)
        self.deadlines.setVisible(bool(near))
        self.deadlines_empty.setVisible(not near)

        events = [(row['start'], row['end'], row['name'], 'class', row['class']) for row in meetings(data, start, end)]
        for block in data.get('school_blocks', []):
            begins, ends = aware(block['start']), aware(block['end'])
            if start <= begins < end:
                events.append((begins, ends, block['name'], 'block', block['id']))
        for task in due:
            deadline = aware(task['due'])
            if start <= deadline < end:
                events.append((deadline, deadline, task['name'], 'assignment', task['id']))
        if count:
            from .nudge import night_time
            review = datetime.combine(now.date(), night_time(self.owner.profile.data if self.owner.profile else {})).astimezone()
            events.append((review, review+timedelta(minutes=15), 'Night review', 'review', None))
        self.timeline.clear()
        for begins, ends, name, action, ref in sorted(events):
            item = QListWidgetItem(f'{begins.astimezone():%H:%M} · {name}')
            item.setData(Qt.ItemDataRole.UserRole, (action, ref))
            if ends < now:
                item.setForeground(QColor(tokens.MUTED))
            elif begins <= now < ends:
                item.setBackground(QColor(tokens.TEAL_WASH))
            item.setToolTip(item.text())
            self.timeline.addItem(item)
        self.timeline.setVisible(bool(events))
        self.timeline_empty.setVisible(not events)

    def showEvent(self, event):
        super().showEvent(event)
        self.refresh()
        self.timer.start()

    def hideEvent(self, event):
        self.timer.stop()
        super().hideEvent(event)
