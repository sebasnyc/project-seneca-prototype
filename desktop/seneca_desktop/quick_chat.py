"""An anchored companion bubble backed by the same saved conversation as Home."""
from PySide6.QtCore import Qt, QEvent, QRectF, QTimer
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QApplication, QDialog, QHBoxLayout, QLabel, QMenu
from PySide6.QtWidgets import QPlainTextEdit, QPushButton, QToolButton, QWidget
from .conversation_view import ConversationView
from .geometry import Rect, companion_bubble_position
from .theme import role
from .tutor_cards import TutorCards
from .ui.components import Toast, panel_layout
from .ui import tokens
from .ui.tokens import SPACE


class QuickChat(QDialog):
    def __init__(self, owner, study):
        super().__init__(owner, Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint |
                         Qt.WindowType.WindowStaysOnTopHint)
        self.owner = owner
        self.study = study
        self.awaiting = False
        self.thread_id = study.library.active
        self.setWindowTitle('Seneca · Companion')
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setObjectName('companionSpeechBubble')
        self.setStyleSheet('QDialog#companionSpeechBubble { background: transparent; border: none; }')
        self.tail_size = 11
        self.setMaximumSize(420, 435)
        layout = panel_layout(self, compact=True)
        self.layout_box = layout
        padding = SPACE * 2 + self.tail_size
        layout.setContentsMargins(padding, padding, padding, padding)

        header = QHBoxLayout()
        header.addWidget(role(QLabel('Seneca'), 'section'))
        header.addStretch()
        more = QToolButton()
        more.setText('More')
        more.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        actions = QMenu(more)
        for title, action in [
            ('New conversation', study.new_chat), ('Paste clipboard', self.paste_clipboard),
            ('Check sources', study.show_sources), ('Read aloud', self.read_aloud),
            ('AI connection', study.open_connections), ('Voice and speakers', study.open_voice),
        ]:
            actions.addAction(title, action)
        more.setMenu(actions)
        header.addWidget(more)
        close = QPushButton('×')
        close.setAccessibleName('Close companion bubble')
        close.clicked.connect(self.hide)
        header.addWidget(close)
        layout.addLayout(header)

        self.context = role(QLabel(), 'reading')
        self.context.setTextFormat(Qt.TextFormat.PlainText)
        self.context.setWordWrap(True)
        self.context.setMaximumHeight(55)
        layout.addWidget(self.context)

        row = QHBoxLayout()
        self.primary = role(QPushButton(), 'primary')
        self.primary.clicked.connect(self.take_action)
        row.addWidget(self.primary)
        self.dismiss = QPushButton('Not now')
        self.dismiss.setFlat(True)
        self.dismiss.clicked.connect(self.dismiss_suggestion)
        row.addWidget(self.dismiss)
        row.addStretch()
        layout.addLayout(row)

        self.view = ConversationView(dark=False)
        if hasattr(owner, 'open_capture_note'):
            self.view.noteSelected.connect(owner.open_capture_note)
        self.view.setMinimumHeight(72)
        self.view.setAccessibleName('Seneca response')
        layout.addWidget(self.view, 1)
        self.view.hide()
        self.guidance = role(QLabel(), 'reading')
        layout.addWidget(self.guidance)
        self.guidance.hide()
        self.tutor_cards = TutorCards(self.choose_tutor_action, compact=True)
        layout.addWidget(self.tutor_cards)
        self.tutor_cards.hide()
        study.guidanceChanged.connect(self.guidance.setText)
        study.refresh_guidance()

        self.reply_actions = QWidget()
        row = QHBoxLayout(self.reply_actions)
        row.setContentsMargins(0, 0, 0, 0)
        got = QPushButton('Got it')
        got.clicked.connect(self.acknowledge)
        row.addWidget(got)
        self.unclear = QPushButton('Didn’t get it')
        self.unclear.setAccessibleName('Didn’t get it, add to review')
        self.unclear.clicked.connect(self.review_answer)
        self.unclear.setVisible(hasattr(study, 'mark_reply_for_review'))
        row.addWidget(self.unclear)
        self.open_chat = QPushButton('Open in Chat')
        self.open_chat.clicked.connect(self.open_full)
        row.addWidget(self.open_chat)
        row.addStretch()
        layout.addWidget(self.reply_actions)
        self.reply_actions.hide()

        row = QHBoxLayout()
        self.input = QPlainTextEdit()
        self.input.setPlainText(study.input.toPlainText())
        self.input.textChanged.connect(lambda: self.sync_text(self.input, study.input))
        study.input.textChanged.connect(lambda: self.sync_text(study.input, self.input))
        self.input.installEventFilter(self)
        self.input.setAccessibleName('Ask Seneca')
        self.input.setPlaceholderText('Ask Seneca…')
        self.input.setFixedHeight(max(37, self.input.fontMetrics().height()+15))
        self.input.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        row.addWidget(self.input, 1)
        self.send = QPushButton('Send')
        self.send.setAutoDefault(False)
        self.send.clicked.connect(self.submit)
        row.addWidget(self.send)
        self.mic = QPushButton('Mic')
        self.mic.setToolTip('Hold to talk')
        self.mic.setAccessibleName('Hold to talk')
        self.mic.setAutoDefault(False)
        self.mic.pressed.connect(self.press)
        self.mic.released.connect(self.release)
        row.addWidget(self.mic)
        self.stop = QPushButton('Stop')
        self.stop.clicked.connect(study.stop_all)
        self.stop.hide()
        row.addWidget(self.stop)
        layout.addLayout(row)

        self.status = Toast('')
        self.status.setMaximumHeight(38)
        layout.addWidget(self.status)
        self.status.hide()
        self.voice_timer = QTimer(self)
        self.voice_timer.setInterval(150)
        self.voice_timer.timeout.connect(self.voice_status)
        study.messageAdded.connect(self.incoming)
        study.stateChanged.connect(self.show_status)
        study.busyChanged.connect(self.set_busy)
        study.historyChanged.connect(self.thread_changed)
        self.refresh_context()

    def eventFilter(self, watched, event):
        if watched is self.input and event.type() == QEvent.Type.KeyPress:
            if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and not event.modifiers() & Qt.KeyboardModifier.ShiftModifier:
                self.submit()
                return True
        return super().eventFilter(watched, event)

    @staticmethod
    def sync_text(source, destination):
        text = source.toPlainText()
        if text != destination.toPlainText():
            destination.setPlainText(text)

    def choose_tutor_action(self, action):
        self.study.choose_tutor_action(action)
        self.input.setFocus()
        self.reposition()

    def acknowledge(self):
        self.show_suggestion()
        self.hide()

    def review_answer(self):
        if self.study.mark_reply_for_review():
            self.show_suggestion()
            self.show_status('Added to tomorrow’s review.')

    def refresh_context(self):
        suggestion = self.owner.suggestion
        self.context.setText(suggestion.text if suggestion else 'Ready when you are.')
        self.context.setToolTip(suggestion.text if suggestion else '')
        self.primary.setText(suggestion.action_label if suggestion else 'Open Seneca')
        self.dismiss.setVisible(suggestion is not None and not self.view.isVisibleTo(self))
        self.reposition()

    def show_suggestion(self):
        self.context.show()
        self.primary.show()
        self.view.hide()
        self.reply_actions.hide()
        self.tutor_cards.hide()
        self.guidance.hide()
        self.status.hide()
        self.refresh_context()

    def take_action(self):
        self.hide()
        self.owner.respond_to_nudge()

    def dismiss_suggestion(self):
        self.owner.respond_to_nudge(dismiss=True)
        self.hide()

    def open_full(self):
        self.hide()
        self.owner.open_study()

    def show_status(self, message):
        if not self.isVisible():
            return
        self.status.setText(message)
        self.status.setToolTip(message)
        self.status.setVisible(bool(message))
        self.reposition()

    def paste_clipboard(self):
        text = QApplication.clipboard().text()
        if not text:
            self.show_status('The clipboard has no text.')
        elif len(text)+len(self.input.toPlainText())>8000:
            self.show_status('Clipboard text plus your draft exceeds 8,000 characters.')
        else:
            self.input.insertPlainText(text)
            self.show_status('Clipboard text added to your draft.')

    def thread_changed(self):
        if self.thread_id != self.study.library.active:
            self.thread_id = self.study.library.active
            self.awaiting = False
            self.view.clear()
            self.show_suggestion()

    def submit(self):
        if self.study.conversation.pending:
            return
        self.awaiting = True
        self.study.send_message()
        if self.study.conversation.pending is None:
            self.awaiting = False

    def incoming(self, label, text):
        if not self.awaiting:
            return
        if label == 'SENECA':
            self.awaiting = False
            self.display(text)
        elif label in {'REQUEST FAILED', 'CANCELLED'}:
            self.awaiting = False

    def display(self, text):
        self.view.clear()
        self.view.append_tutor_reply('Seneca', text, self.study.latest_sources)
        self.view.verticalScrollBar().setValue(0)
        self.view.show()
        self.reply_actions.show()
        self.tutor_cards.setVisible(bool(self.study.completed_exchanges()))
        self.guidance.setVisible(self.tutor_cards.isVisibleTo(self))
        self.context.hide()
        self.primary.hide()
        self.dismiss.hide()
        self.reposition()

    def set_busy(self, busy):
        self.send.setEnabled(not busy)
        self.tutor_cards.setEnabled(not busy)
        self.mic.setEnabled(not busy)
        self.stop.setVisible(bool(busy or self.study.voice and self.study.voice.busy))
        self.reposition()

    def ensure_voice(self):
        if self.study.voice is None:self.study.make_voice()
        voice=self.study.voice;voice.quick_host=self;return voice
    def press(self):
        voice=self.ensure_voice()
        if voice.config is None:
            self.show_status('Configure a transcription connection in Voice & speakers first.');return
        voice.enabled.setChecked(True)
        if voice.devices.count()==0:voice.refresh_devices()
        voice.press();self.voice_timer.start()
    def release(self):
        if self.study.voice:self.study.voice.release()
    def voice_status(self):
        voice=self.study.voice
        self.stop.setVisible(bool(self.study.conversation.pending or voice and (voice.busy or voice.speech.reading)))
        if voice and (voice.busy or voice.speech.reading):self.show_status(voice.status.text()+' '+voice.indicator.text())
        elif voice:self.voice_timer.stop();self.show_status(voice.status.text())
    def read_aloud(self):
        voice=self.ensure_voice()
        from .conversation_view import spoken_response
        answer=next((m['content'] for m in reversed(self.study.conversation.messages) if m['role']=='assistant'),'')
        if not answer:self.show_status('There is no tutor reply to read yet.');return
        voice.last_reply=spoken_response(answer);voice.speech.say(voice.last_reply);self.voice_timer.start()

    def reposition(self):
        work = self.owner._work_area()
        width = min(420, work.width - 12)
        height = min(435, work.height - 12, 435 if not self.view.isHidden() else self.layout_box.sizeHint().height())
        self.resize(width, height)
        anchor = Rect(self.owner.x(), self.owner.y(), self.owner.width(), self.owner.height())
        self.move(*companion_bubble_position(anchor, work, self.width(), self.height()))
        self.update()

    def paintEvent(self, event):
        inset = self.tail_size
        body = QRectF(self.rect()).adjusted(inset, inset, -inset, -inset)
        anchor = self.owner.frameGeometry()
        center = self.mapFromGlobal(anchor.center())
        path = QPainterPath()
        path.addRoundedRect(body, 17, 17)
        tail = QPainterPath()
        if anchor.left() >= self.frameGeometry().right() or anchor.right() <= self.frameGeometry().left():
            right = center.x() > body.center().x()
            base = body.right() if right else body.left()
            tip = base + (inset - 2 if right else 2 - inset)
            y = max(body.top() + 24, min(center.y(), body.bottom() - 24))
            inside = base + (-2 if right else 2)
            tail.moveTo(inside, y - 9)
            tail.lineTo(tip, y + 2)
            tail.lineTo(inside, y + 9)
        else:
            below = center.y() > body.center().y()
            base = body.bottom() if below else body.top()
            tip = base + (inset - 2 if below else 2 - inset)
            x = max(body.left() + 24, min(center.x(), body.right() - 24))
            inside = base + (-2 if below else 2)
            tail.moveTo(x - 9, inside)
            tail.lineTo(x, tip)
            tail.lineTo(x + 9, inside)
        tail.closeSubpath()
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QPen(QColor(tokens.BORDER), 1))
        painter.setBrush(QColor(tokens.PAPER))
        painter.drawPath(path.united(tail))
        painter.end()

    def showEvent(self, event):
        super().showEvent(event)
        self.reposition()
        self.input.setFocus()

    def hideEvent(self, event):
        self.voice_timer.stop()
        if self.study.voice and self.study.voice.quick_host is self:
            self.study.voice.disable()
        super().hideEvent(event)

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type()==QEvent.Type.ActivationChange and not self.isActiveWindow():
            if self.study.voice:
                voice = self.study.voice
                if voice.capture.recording or voice.held or voice.queued_clip is not None:
                    voice.cancel()
            if self.isVisible() and not self.awaiting:
                QTimer.singleShot(0, self.dismiss_if_unfocused)

    def dismiss_if_unfocused(self):
        active = QApplication.activeWindow()
        if (self.isVisible() and active is not self and active is not None
                and active is not self.owner and not self.isAncestorOf(active)
                and QApplication.activeModalWidget() is None and not self.awaiting):
            self.hide()
