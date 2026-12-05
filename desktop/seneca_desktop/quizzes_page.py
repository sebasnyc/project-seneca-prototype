"""Quiz Engine, FSRS spaced-repetition player, Weak Topics drill, and offline review sync."""
from __future__ import annotations

from datetime import datetime, timezone
import json
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from uuid import uuid4

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem,
    QMessageBox, QPlainTextEdit, QPushButton, QScrollArea, QVBoxLayout, QWidget,
)

from .fsrs import (
    FSRSCardState, QuizQuestionRef, compute_weak_topics,
    create_initial_card_state, schedule_fsrs, daily_quiz_queue,
)
from .response_format import math_text, stem_rich_html
from .theme import role, workspace_card
from .ui.components import PrimaryButton, panel_layout


def _normalize_ans(raw: str) -> str:
    text = (raw or '').strip().lower()
    if text.startswith('$') and text.endswith('$'):
        text = text.strip('$').strip()
    return ' '.join(text.split())


def grade_answer(question: dict, given: str) -> bool:
    u = _normalize_ans(given)
    exp = _normalize_ans(question.get('answer', ''))
    if not u:
        return False
    qtype = question.get('type', 'short')
    if qtype == 'true_false':
        if u in {'t', 'true'}:
            return exp == 'true'
        if u in {'f', 'false'}:
            return exp == 'false'
        return u == exp
    if qtype == 'mcq':
        if u == exp:
            return True
        try:
            idx = int(u)
            opts = question.get('options') or []
            if 0 <= idx < len(opts):
                return _normalize_ans(opts[idx]) == exp
        except ValueError:
            pass
        return False
    return u.rstrip('.,;!?') == exp.rstrip('.,;!?')


def _dict_to_state(row: dict) -> FSRSCardState:
    return FSRSCardState(
        question_id=str(row['question_id']),
        quiz_id=str(row['quiz_id']),
        state=row.get('state', 'new'),
        stability=float(row.get('stability', 0.0)),
        difficulty=float(row.get('difficulty', 5.0)),
        elapsed_days=int(row.get('elapsed_days', 0)),
        scheduled_days=int(row.get('scheduled_days', 0)),
        reps=int(row.get('reps', 0)),
        lapses=int(row.get('lapses', 0)),
        due=str(row.get('due', '')),
        last_review=row.get('last_review'),
        updated_at=str(row.get('updated_at', '')),
    )


def _state_to_dict(st: FSRSCardState) -> dict:
    return {
        'question_id': st.question_id,
        'quiz_id': st.quiz_id,
        'state': st.state,
        'stability': st.stability,
        'difficulty': st.difficulty,
        'elapsed_days': st.elapsed_days,
        'scheduled_days': st.scheduled_days,
        'reps': st.reps,
        'lapses': st.lapses,
        'due': st.due,
        'last_review': st.last_review,
        'updated_at': st.updated_at,
    }


class QuizzesPage(QWidget):
    """Home destination for offline-capable FSRS quizzes, Weak Topics, and server generation."""

    def __init__(self, owner):
        super().__init__()
        self.owner = owner
        self.active_questions: list[dict] = []
        self.active_index = 0
        self.checked_result: tuple[str, bool] | None = None
        self.show_citation = False

        shell = QVBoxLayout(self)
        shell.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        shell.addWidget(scroll)
        content = QWidget()
        content.setObjectName('settingsContent')
        scroll.setWidget(content)
        layout = panel_layout(content, compact=True)

        # Header & Queue Summary
        summary_card, sum_body = workspace_card('Daily FSRS Quiz Queue & Sync')
        self.queue_summary = role(QLabel(), 'reading')
        self.queue_summary.setWordWrap(True)
        sum_body.addWidget(self.queue_summary)
        row = QHBoxLayout()
        self.session_limit = QComboBox()
        for count in (5, 10, 20):
            self.session_limit.addItem(f'{count} cards', count)
        self.session_limit.setCurrentIndex(1)
        row.addWidget(self.session_limit)
        self.start_queue_btn = PrimaryButton('Start FSRS Queue')
        self.start_queue_btn.clicked.connect(self.start_daily_queue)
        row.addWidget(self.start_queue_btn)
        self.sync_btn = QPushButton('Sync Quizzes & Reviews')
        self.sync_btn.clicked.connect(self.sync_with_cloud)
        row.addWidget(self.sync_btn)
        row.addStretch()
        sum_body.addLayout(row)
        layout.addWidget(summary_card)

        # Active Quiz Player
        self.player_card, player_body = workspace_card('Quiz Player')
        self.player_meta = role(QLabel(), 'muted')
        self.player_stem = role(QLabel(), 'reading')
        self.player_stem.setTextFormat(Qt.TextFormat.RichText)
        self.player_stem.setWordWrap(True)
        player_body.addWidget(self.player_meta)
        player_body.addWidget(self.player_stem)

        self.mcq_area = QVBoxLayout()
        player_body.addLayout(self.mcq_area)
        self.answer_input = QLineEdit()
        self.answer_input.setPlaceholderText('Type your answer and press Check Answer...')
        self.answer_input.returnPressed.connect(self.check_text_answer)
        player_body.addWidget(self.answer_input)
        self.check_btn = PrimaryButton('Check Answer')
        self.check_btn.clicked.connect(self.check_text_answer)
        player_body.addWidget(self.check_btn)

        self.feedback_label = role(QLabel(), 'reading')
        self.feedback_label.setTextFormat(Qt.TextFormat.RichText)
        self.feedback_label.setWordWrap(True)
        player_body.addWidget(self.feedback_label)

        cit_row = QHBoxLayout()
        self.citation_btn = QPushButton('Show source citation')
        self.citation_btn.clicked.connect(self.toggle_citation)
        cit_row.addWidget(self.citation_btn)
        cit_row.addStretch()
        player_body.addLayout(cit_row)
        self.citation_label = role(QLabel(), 'muted')
        self.citation_label.setTextFormat(Qt.TextFormat.RichText)
        self.citation_label.setWordWrap(True)
        player_body.addWidget(self.citation_label)

        rate_row = QHBoxLayout()
        self.rating_buttons: list[QPushButton] = []
        for rating, label in ((1, 'Again (10m)'), (2, 'Hard (1d+)'), (3, 'Good (FSRS)'), (4, 'Easy (Bonus)')):
            btn = QPushButton(label)
            btn.clicked.connect(lambda _=False, r=rating: self.rate_card(r))
            rate_row.addWidget(btn)
            self.rating_buttons.append(btn)
        player_body.addLayout(rate_row)
        layout.addWidget(self.player_card)
        self.player_card.hide()

        # Generator + Synced Quizzes + Weak Topics
        split = QHBoxLayout()
        gen_card, gen_body = workspace_card('Generate Grounded Quiz (Edge Function)')
        self.quiz_title = QLineEdit()
        self.quiz_title.setPlaceholderText('Optional title (e.g., Thermodynamics Midterm)')
        gen_body.addWidget(self.quiz_title)
        self.note_picker = QListWidget()
        self.note_picker.setSelectionMode(QListWidget.SelectionMode.MultiSelection)
        self.note_picker.setMaximumHeight(130)
        gen_body.addWidget(self.note_picker)
        self.extra_text = QPlainTextEdit()
        self.extra_text.setPlaceholderText('Optional extra lecture notes or LaTeX excerpts...')
        self.extra_text.setMaximumHeight(84)
        gen_body.addWidget(self.extra_text)
        gen_row = QHBoxLayout()
        self.gen_count = QComboBox()
        for n in (5, 8, 12, 16):
            self.gen_count.addItem(f'{n} questions', n)
        self.gen_count.setCurrentIndex(1)
        gen_row.addWidget(self.gen_count)
        self.gen_btn = PrimaryButton('Generate Quiz')
        self.gen_btn.clicked.connect(self.generate_quiz)
        gen_row.addWidget(self.gen_btn)
        gen_body.addLayout(gen_row)
        split.addWidget(gen_card, 1)

        right_col = QVBoxLayout()
        quizzes_card, quizzes_body = workspace_card('Offline Quizzes')
        self.quiz_list = QListWidget()
        self.quiz_list.setMaximumHeight(130)
        self.quiz_list.itemActivated.connect(self.open_selected_quiz)
        quizzes_body.addWidget(self.quiz_list)
        open_quiz_btn = QPushButton('Play Selected Quiz')
        open_quiz_btn.clicked.connect(self.open_selected_quiz)
        quizzes_body.addWidget(open_quiz_btn)
        right_col.addWidget(quizzes_card)

        weak_card, weak_body = workspace_card('Weak Topics (FSRS)')
        self.weak_list = QListWidget()
        self.weak_list.setMaximumHeight(130)
        self.weak_list.itemActivated.connect(self.drill_weak_topic)
        weak_body.addWidget(self.weak_list)
        drill_btn = QPushButton('Drill Selected Weak Topic')
        drill_btn.clicked.connect(self.drill_weak_topic)
        weak_body.addWidget(drill_btn)
        right_col.addWidget(weak_card)
        split.addLayout(right_col, 1)
        layout.addLayout(split)
        layout.addStretch()

    def _bucket(self) -> dict:
        data = self.owner.workspace().data
        return data.setdefault('quiz_engine', {
            'quizzes': [],
            'questions': [],
            'states': {},
            'reviews': [],
            'outbox_reviews': [],
        })

    def _account_client(self):
        acct = getattr(self.owner, 'account', None)
        return getattr(acct, 'client', None) if acct else None

    def refresh(self):
        bucket = self._bucket()
        quizzes = bucket.get('quizzes', [])
        questions = bucket.get('questions', [])
        raw_states = bucket.get('states', {})
        reviews = bucket.get('reviews', [])
        pending = len(bucket.get('outbox_reviews', []))

        refs = [
            QuizQuestionRef(
                id=str(q['id']),
                quiz_id=str(q['quiz_id']),
                topic=str(q.get('topic') or 'General'),
                difficulty=int(q.get('difficulty') or 3),
                question=str(q.get('question') or ''),
            )
            for q in questions
        ]
        state_objs = {qid: _dict_to_state(row) for qid, row in raw_states.items()}
        due = daily_quiz_queue(refs, state_objs, limit=int(self.session_limit.currentData() or 20))
        weak = compute_weak_topics(refs, state_objs, reviews)

        self.queue_summary.setText(
            f'{len(due)} FSRS cards due today · {len(quizzes)} offline quizzes ({len(questions)} cards)'
            + (f' · {pending} pending review(s) to sync' if pending else '')
        )
        self.start_queue_btn.setEnabled(bool(due))

        self.quiz_list.clear()
        for qz in quizzes:
            cnt = sum(1 for q in questions if q.get('quiz_id') == qz['id'])
            item = QListWidgetItem(f"{qz.get('title', 'Quiz')} · {cnt} cards · {qz.get('model', '')}")
            item.setData(Qt.ItemDataRole.UserRole, qz['id'])
            self.quiz_list.addItem(item)

        self.weak_list.clear()
        for w in weak:
            pct = round(w.accuracy * 100)
            item = QListWidgetItem(f'{w.topic} · {pct}% accuracy · {w.total_lapses} lapses · score {w.weakness_score}')
            item.setData(Qt.ItemDataRole.UserRole, w.topic)
            self.weak_list.addItem(item)

        self.note_picker.clear()
        notes = sorted(
            self.owner.workspace().data.get('brain_notes', []),
            key=lambda n: n.get('updated_at', ''),
            reverse=True,
        )
        for n in notes[:40]:
            item = QListWidgetItem(n.get('title') or 'Untitled Note')
            item.setData(Qt.ItemDataRole.UserRole, {'id': n['id'], 'title': n.get('title', ''), 'body': n.get('body', '')})
            self.note_picker.addItem(item)

    def _begin_session(self, questions: list[dict]):
        if not questions:
            QMessageBox.information(self, 'Quizzes', 'No matching quiz questions ready right now.')
            return
        self.active_questions = questions
        self.active_index = 0
        self.checked_result = None
        self.show_citation = False
        self.player_card.show()
        self._render_question()

    def start_daily_queue(self):
        bucket = self._bucket()
        questions = bucket.get('questions', [])
        raw_states = bucket.get('states', {})
        refs = [
            QuizQuestionRef(
                id=str(q['id']), quiz_id=str(q['quiz_id']),
                topic=str(q.get('topic') or 'General'), difficulty=int(q.get('difficulty') or 3),
                question=str(q.get('question') or ''),
            )
            for q in questions
        ]
        state_objs = {qid: _dict_to_state(row) for qid, row in raw_states.items()}
        due = daily_quiz_queue(refs, state_objs, limit=int(self.session_limit.currentData() or 20))
        by_id = {q['id']: q for q in questions}
        self._begin_session([by_id[d.question_id] for d in due if d.question_id in by_id])

    def open_selected_quiz(self):
        item = self.quiz_list.currentItem()
        if not item:
            return
        qid = item.data(Qt.ItemDataRole.UserRole)
        questions = [q for q in self._bucket().get('questions', []) if q.get('quiz_id') == qid]
        self._begin_session(questions)

    def drill_weak_topic(self):
        item = self.weak_list.currentItem()
        if not item:
            return
        topic = str(item.data(Qt.ItemDataRole.UserRole) or '').lower()
        questions = [q for q in self._bucket().get('questions', []) if str(q.get('topic') or '').strip().lower() == topic]
        self._begin_session(questions)

    def _clear_mcq_buttons(self):
        while self.mcq_area.count():
            child = self.mcq_area.takeAt(0)
            if child.widget():
                child.widget().deleteLater()

    def _render_question(self):
        self._clear_mcq_buttons()
        if self.active_index >= len(self.active_questions):
            self.player_meta.setText('Session complete')
            self.player_stem.setText('All questions finished and saved offline for FSRS spaced repetition.')
            self.answer_input.hide()
            self.check_btn.hide()
            self.feedback_label.hide()
            self.citation_btn.hide()
            self.citation_label.hide()
            for btn in self.rating_buttons:
                btn.hide()
            self.refresh()
            return

        q = self.active_questions[self.active_index]
        qtype = q.get('type', 'short')
        self.player_meta.setText(f"{self.active_index + 1} / {len(self.active_questions)} · {qtype.upper()} · {q.get('topic', 'General')} · D{q.get('difficulty', 3)}")
        self.player_stem.setText(stem_rich_html(q.get('question', '')))
        answered = self.checked_result is not None

        self.feedback_label.setVisible(answered)
        self.citation_btn.setVisible(answered)
        self.citation_label.setVisible(answered and self.show_citation)
        for btn in self.rating_buttons:
            btn.setVisible(answered)

        if not answered:
            if qtype == 'mcq':
                self.answer_input.hide()
                self.check_btn.hide()
                for opt in q.get('options') or []:
                    b = QPushButton(math_text(str(opt)))
                    b.clicked.connect(lambda _=False, ans=str(opt): self._submit_answer(ans))
                    self.mcq_area.addWidget(b)
            elif qtype == 'true_false':
                self.answer_input.hide()
                self.check_btn.hide()
                for opt in ('True', 'False'):
                    b = QPushButton(opt)
                    b.clicked.connect(lambda _=False, ans=opt: self._submit_answer(ans))
                    self.mcq_area.addWidget(b)
            else:
                self.answer_input.clear()
                self.answer_input.show()
                self.check_btn.show()
        else:
            self.answer_input.hide()
            self.check_btn.hide()
            _, ok = self.checked_result
            verdict = 'Correct' if ok else 'Needs review'
            self.feedback_label.setText(
                stem_rich_html(f"**{verdict}** — Expected: {q.get('answer', '')}\n\n{q.get('explanation', '')}")
            )
            self.citation_btn.setText(('Hide' if self.show_citation else 'Show') + f" source citation ({q.get('source_chunk_id', 'source')})")
            self.citation_label.setText(stem_rich_html(f"> {q.get('citation_quote', '')}"))

    def _submit_answer(self, given: str):
        if self.active_index >= len(self.active_questions):
            return
        q = self.active_questions[self.active_index]
        ok = grade_answer(q, given)
        self.checked_result = (given, ok)
        self.show_citation = False
        self._render_question()

    def check_text_answer(self):
        if self.answer_input.text().strip():
            self._submit_answer(self.answer_input.text())

    def toggle_citation(self):
        self.show_citation = not self.show_citation
        self._render_question()

    def rate_card(self, rating: int):
        if self.active_index >= len(self.active_questions) or self.checked_result is None:
            return
        q = self.active_questions[self.active_index]
        given, ok = self.checked_result
        bucket = self._bucket()
        now = datetime.now(timezone.utc)
        raw_prev = bucket['states'].get(q['id'])
        prev = _dict_to_state(raw_prev) if raw_prev else create_initial_card_state(q['id'], q['quiz_id'], now)
        nxt = schedule_fsrs(prev, rating, now)  # type: ignore[arg-type]
        bucket['states'][q['id']] = _state_to_dict(nxt)

        rev_id = str(uuid4())
        review = {
            'id': rev_id,
            'question_id': q['id'],
            'quiz_id': q['quiz_id'],
            'rating': rating,
            'correct': ok,
            'user_answer': given,
            'reviewed_at': now.isoformat().replace('+00:00', 'Z'),
            'device': 'desktop',
            'client_op_id': rev_id,
        }
        bucket['reviews'].insert(0, review)
        bucket['outbox_reviews'].append(review)
        self.owner.save_workspace()
        self.active_index += 1
        self.checked_result = None
        self.show_citation = False
        self._render_question()

    def _edge_request(self, path: str, body: dict) -> dict:
        client = self._account_client()
        if not client or not client.available or not client.session:
            raise RuntimeError('Sign in to your Seneca account under Settings → Account first.')
        client.refresh()
        req = Request(
            client.origin.rstrip('/') + path,
            data=json.dumps(body).encode('utf-8'),
            headers={
                'apikey': client.key,
                'Authorization': 'Bearer ' + client.session['access_token'],
                'Content-Type': 'application/json',
                'Accept': 'application/json',
            },
        )
        try:
            with urlopen(req, timeout=45) as resp:
                return json.loads(resp.read(4 * 1024 * 1024))
        except HTTPError as exc:
            detail = exc.read(1024).decode('utf-8', errors='replace')
            raise RuntimeError(f'Server returned {exc.code}: {detail}') from None

    def generate_quiz(self):
        picked = [item.data(Qt.ItemDataRole.UserRole) for item in self.note_picker.selectedItems()]
        raw_text = self.extra_text.toPlainText().strip()
        if not picked and len(raw_text) < 30:
            QMessageBox.information(self, 'Generate Quiz', 'Select at least 1 note (3+ recommended) or paste course material.')
            return
        try:
            payload = self._edge_request('/functions/v1/generate-quiz', {
                'title': self.quiz_title.text().strip() or None,
                'notes': picked,
                'raw_text': raw_text or None,
                'question_count': int(self.gen_count.currentData() or 8),
            })
        except Exception as exc:
            QMessageBox.warning(self, 'Generate Quiz', str(exc))
            return

        qz = payload.get('quiz')
        qs = payload.get('questions') or []
        if not qz or not qs:
            QMessageBox.warning(self, 'Generate Quiz', 'Quiz server did not return valid questions.')
            return
        bucket = self._bucket()
        bucket['quizzes'] = [qz, *[x for x in bucket['quizzes'] if x.get('id') != qz.get('id')]]
        bucket['questions'] = [*qs, *[x for x in bucket['questions'] if x.get('quiz_id') != qz.get('id')]]
        for q in qs:
            bucket['states'].setdefault(q['id'], _state_to_dict(create_initial_card_state(q['id'], qz['id'])))
        self.owner.save_workspace()
        self.refresh()
        self._begin_session(qs)

    def sync_with_cloud(self):
        client = self._account_client()
        if not client or not client.available or not client.session:
            QMessageBox.information(self, 'Quiz Sync', 'Sign in under Settings → Account to sync quizzes and FSRS progress.')
            return
        bucket = self._bucket()
        try:
            out_reviews = bucket.get('outbox_reviews', [])
            out_states = list(bucket.get('states', {}).values())
            if out_reviews or out_states:
                client.rpc('seneca_sync_quiz_reviews', {'p_reviews': out_reviews, 'p_states': out_states})
                bucket['outbox_reviews'] = []
            quizzes = client.request('/rest/v1/quizzes?select=id,title,content_hash,source_note_ids,source_chunks,provider,model,created_at&order=created_at.desc&limit=50', token=client.session['access_token'])
            questions = client.request('/rest/v1/quiz_questions?select=id,quiz_id,position,source_note_ids,source_chunk_id,citation_quote,type,question,options,answer,explanation,difficulty,topic&order=position.asc&limit=500', token=client.session['access_token'])
            states = client.request('/rest/v1/quiz_card_states?select=question_id,quiz_id,state,stability,difficulty,elapsed_days,scheduled_days,reps,lapses,due,last_review,updated_at&limit=500', token=client.session['access_token'])
            bucket['quizzes'] = quizzes or []
            bucket['questions'] = questions or []
            for st in states or []:
                bucket['states'][st['question_id']] = st
            self.owner.save_workspace()
            self.refresh()
            QMessageBox.information(self, 'Quiz Sync', f"Synced {len(bucket['quizzes'])} quizzes and FSRS progress.")
        except Exception as exc:
            QMessageBox.warning(self, 'Quiz Sync', str(exc))
