"""One short review session across courses, using saved answers and answer keys."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QWidget
from .conversation_view import ConversationView
from .daily_core import night_review_queue, schedule
from .theme import role
from .ui.components import panel_layout
from .workspace_window import PracticeSession


class NightReview(QWidget):
    def __init__(self, owner, parent):
        super().__init__(parent)
        self.owner = owner
        self.host = parent
        self.model = owner.workspace()
        self.queue = night_review_queue(self.model.data)
        self.total = len(self.queue)
        self.position = 0
        self.practice = None
        self.card = None
        self.setAccessibleName('Night review')
        self.setMinimumHeight(260)
        layout = panel_layout(self)
        self.heading = role(QLabel(), 'section')
        self.heading.setTextFormat(Qt.TextFormat.PlainText)
        self.heading.setWordWrap(True)
        layout.addWidget(self.heading)
        self.view = ConversationView(dark=False)
        self.view.setAccessibleName('Review prompt and saved answer')
        layout.addWidget(self.view, 1)
        actions = QHBoxLayout()
        self.begin = role(QPushButton('Review card'), 'primary')
        self.begin.clicked.connect(self.reveal)
        actions.addWidget(self.begin)
        self.again = QPushButton('Again tomorrow')
        self.again.clicked.connect(lambda: self.grade(False))
        self.recall = role(QPushButton('Good'), 'primary')
        self.recall.clicked.connect(lambda: self.grade(True))
        actions.addWidget(self.again)
        actions.addWidget(self.recall)
        self.easy = QPushButton('Easy')
        self.easy.clicked.connect(lambda: self.grade(True, easy=True))
        actions.addWidget(self.easy)
        self.source = QPushButton('Open original chat')
        self.source.clicked.connect(self.open_source)
        actions.addWidget(self.source)
        actions.addStretch()
        close = QPushButton('Done')
        close.clicked.connect(self.finish)
        actions.addWidget(close)
        layout.addLayout(actions)
        self.next_card()

    def next_card(self):
        self.card = None
        self.view.clear()
        self.again.hide()
        self.recall.hide()
        self.easy.hide()
        self.source.hide()
        self.begin.setVisible(bool(self.queue))
        if not self.queue:
            self.heading.setText(f'Review complete · {self.position} of {self.total} cards' if self.total
                                 else 'You’re caught up. No cards are due.')
            self.view.hide()
            return
        self.row = self.queue.pop(0)
        subject = self.row.get('subject')
        label = next((c['name'] for c in self.model.classes if c['id'] == subject), 'Unfiled')
        self.heading.setText(f'{label} · {self.position + 1} of {self.total}')
        self.view.show()
        if self.row['kind'] != 'practice':
            field = 'chat_reviews' if self.row['kind'] == 'chat' else 'topic_reviews'
            self.card = next((c for c in self.model.data[field] if c['id'] == self.row['id']), None)
            if self.card:
                self.view.append_message('Your question', self.card['question'])
                self.begin.setText('Show saved answer')
                if self.row['kind'] == 'chat':
                    identity = self.card['chat']
                    self.source.setVisible(any(row['id'] == identity for row in self.owner.ensure_study().library.records))
                return
        else:
            self.deck = next((deck for deck in self.model.data['decks'] if deck['id'] == self.row['id']), None)
            if self.deck is not None:
                item = self.deck['items'][self.row['index']]
                self.view.append_message(self.deck['name'], item.get('question', item.get('front', '')), formatted=True)
                self.begin.setText('Answer practice question')
                return
        self.next_card()

    def open_source(self):
        if self.card and self.card.get('chat'):
            study = self.owner.ensure_study()
            study.switch_chat(self.card['chat'])
            if study.library.active == self.card['chat']:
                self.owner.open_study()

    def reveal(self):
        if self.card:
            self.view.append_message('Saved answer', self.card['answer'], formatted=True)
            self.begin.hide()
            self.again.show()
            self.recall.show()
            self.easy.show()
            return
        self.practice = PracticeSession(self.model, self.deck, self.owner.save_workspace,
                                        self, [self.row['index']])
        self.practice.finished.connect(self.finish_practice)
        self.practice.show()

    def finish_practice(self):
        recorded = self.practice.next.isEnabled()
        self.practice.deleteLater()
        self.practice = None
        if recorded:
            self.position += 1
        self.next_card()

    def grade(self, remembered, *, easy=False):
        if self.card is None:
            return
        self.card.update(schedule(self.card, remembered, easy=easy))
        self.owner.save_workspace()
        self.position += 1
        self.next_card()

    def finish(self):
        self.hide()
        self.host.finish_night_review(self.position, self.total)
        self.deleteLater()
