import json
import os
from pathlib import Path
import subprocess
import sys
import unittest
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import patch

from PySide6.QtGui import QCursor
from PySide6.QtWidgets import QApplication, QDialog, QPlainTextEdit, QWidget

from seneca_desktop.backup_core import decode, encode, merge
from seneca_desktop.backup_crypto import decrypt, encrypt
from seneca_desktop.document_core import Excerpt, draft_note_excerpt, note_source_draft
from seneca_desktop.geometry import Rect
from seneca_desktop.practice_learning import interleaved_items, topic_mastery
from seneca_desktop.practice_review import PracticeReview
from seneca_desktop.quick_chat import QuickChat
from seneca_desktop.source_evidence import reply_evidence
from seneca_desktop.daily_core import schedule
from seneca_desktop.study_window import RequestPreview, StudyWindow
from seneca_desktop.tutor_core import Conversation, ProviderConfig
from seneca_desktop.window import CompanionWindow
from seneca_desktop.workspace_core import Workspace
from seneca_desktop.workspace_window import PracticeSession


class ResearchTutoringTests(unittest.TestCase):
    def test_ladder_and_language_are_in_the_exact_payload(self):
        conversation = Conversation()
        typed = conversation.prepare('Show solution', 'Explain')
        self.assertEqual(typed.help_action, 'guide')
        self.assertIn('Use rung 1', typed.messages[0]['content'])
        self.assertNotIn('deliberately selected', typed.messages[0]['content'])
        for action, expected in [('hint', 'Use rung 2'), ('check', 'submitted step'), ('why', 'Use rung 3'),
                                 ('solution', 'deliberately selected Show solution')]:
            turn = conversation.prepare('Fixture question', 'Guide me', help_action=action,
                                        reply_preferences={'reply_language': 'Spanish', 'english_terms': True})
            with self.subTest(action=action):
                self.assertIn(expected, turn.messages[0]['content'])
                self.assertIn('Reply in Spanish', turn.messages[0]['content'])
                self.assertIn('English technical terms', turn.messages[0]['content'])
        generator = conversation.prepare('Make quiz JSON', 'Explain', help_action=None)
        self.assertNotIn('help ladder', generator.messages[0]['content'])

    def test_tutor_preferences_survive_backup_without_double_counting(self):
        data = Workspace().data
        saved = {'reply_language': 'Vietnamese', 'english_terms': True, 'solution_reveals': 9}
        data['tutor_preferences'] = saved
        password = 'Local QA password only'
        encrypted = encrypt(encode({'workspace': data}), password)
        self.assertNotIn(b'Vietnamese', encrypted)
        imported = decode(decrypt(encrypted, password))
        fresh = merge({}, imported)
        self.assertEqual(fresh['workspace']['tutor_preferences'], saved)
        again = merge(fresh, imported)
        self.assertEqual(again['workspace']['tutor_preferences'], saved)

    def test_focus_presence_never_polls_the_pointer(self):
        with patch.object(QCursor, 'pos', side_effect=AssertionError('Unexpected cursor access')):
            CompanionWindow._cursor_attention(SimpleNamespace(focused=True))

    def test_mixing_stays_within_course_and_kind_and_alternates_topics(self):
        model = Workspace()
        subject = model.add_subject('Calculus')['id']
        other = model.add_subject('Physics')['id']
        first = model.add_topic(subject, 'Series')['id']
        second = model.add_topic(subject, 'Integrals')['id']
        item = {'question': 'Fixture?', 'choices': ['One', 'Two'], 'answer': 0}
        a = model.add_deck('Series', 'quiz', [item, item], subject, first)
        b = model.add_deck('Integrals', 'quiz', [item, item], subject, second)
        model.add_deck('Elsewhere', 'quiz', [item], other)
        model.add_deck('Recall', 'flashcards', [{'front': 'Fixture', 'back': 'Fixture'}], subject, second)
        sequence = interleaved_items(model.data['decks'], a, 3)
        self.assertEqual(sequence, [(a, 0), (b, 0), (a, 1)])

    def test_mastery_uses_only_dated_reviewed_quiz_matches(self):
        model = Workspace()
        course = model.add_subject('Calculus')['id']
        topic = model.add_topic(course, 'Series')['id']
        item = {'question': 'Fixture?', 'choices': ['One', 'Two'], 'answer': 0}
        reviewed = model.add_deck('Reviewed', 'quiz', [item], course, topic, verified=True)
        unreviewed = model.add_deck('Unreviewed', 'quiz', [item], course, topic)
        cards = model.add_deck('Recall', 'flashcards', [{'front': 'Q', 'back': 'A'}],
                               course, topic, verified=True)
        now = datetime(2026, 12, 4, tzinfo=timezone.utc)
        model.attempt(unreviewed['id'], 0, 0, now)
        model.attempt(cards['id'], 0, True, now)
        self.assertEqual(topic_mastery(model.data, course, topic), (None, []))
        hit = model.attempt(reviewed['id'], 0, 0, now)
        hit_score, observed = topic_mastery(model.data, course, topic)
        self.assertEqual(observed, [hit])
        self.assertAlmostEqual(hit_score, .5368421052631579)
        miss = model.attempt(reviewed['id'], 0, 1, now)
        score, observed = topic_mastery(model.data, course, topic)
        self.assertEqual(observed, [hit, miss])
        self.assertLess(score, hit_score)
        restored = merge({}, decode(encode({'workspace': model.data})))['workspace']
        restored_course = restored['subjects'][0]
        score_after_restore, _ = topic_mastery(restored, restored_course['id'], restored_course['topics'][0]['id'])
        self.assertEqual(score_after_restore, score)

    def test_existing_review_schedule_preserves_due_dates(self):
        now = datetime(2026, 12, 4, tzinfo=timezone.utc)
        first = schedule(None, True, now)
        self.assertEqual(first['due'], '2026-12-05T00:00:00+00:00')
        second = schedule(first, True, now)
        self.assertEqual(second['due'], '2026-12-07T00:00:00+00:00')

    def test_quote_evidence_checks_exact_passage_and_marks_coverage(self):
        excerpt = Excerpt('S1 p.1', 'a' * 32, 'Notes', 1, 'Page 1', 'A series\ncan converge.')
        blocks = list(reply_evidence('First claim.\nSource: [S1 p.1] “A series can converge.”\n\n'
                                     'Wrong quote.\nSource: [S1 p.1] “A series cannot converge.”\n\n'
                                     'Missing ID.\nSource: [S2 p.1] “Some words.”\n\n'
                                     'Unsupported paragraph.', [excerpt]))
        self.assertEqual(blocks[0][0], 'First claim.')
        self.assertEqual(blocks[0][1][0].passage, 'A series\ncan converge.')
        self.assertEqual([checks[0].status for _, checks in blocks],
                         ['Quote found', 'Quote could not be verified', 'Not in your sources', 'Not in your sources'])
        code = '```python\nx = 1\n\nprint(x)\n```'
        self.assertEqual(list(reply_evidence(code, [excerpt]))[0][0], code)
        note = {'title': 'Selected note', 'id': 'a' * 32}
        draft = note_source_draft(note, 'student-approved selection')
        restored = {'title': note['title'], 'id': 'b' * 32}
        selected = draft_note_excerpt(restored, draft)
        self.assertEqual((selected.document, selected.text), (restored['id'], 'student-approved selection'))
        self.assertIsNone(draft_note_excerpt(note, 'Removed selected text'))

    def test_native_help_cards_and_error_feedback(self):
        run = subprocess.run([sys.executable, str(Path(__file__).resolve())],
                             env={**os.environ, 'QT_QPA_PLATFORM': 'offscreen',
                                  'PYTHONPATH': str(Path(__file__).resolve().parents[1])},
                             capture_output=True, text=True, timeout=30)
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)


if __name__ == '__main__':
    class NativeGuidedTutor(unittest.TestCase):
        @classmethod
        def setUpClass(cls):
            cls.app = QApplication.instance() or QApplication([])

        def test_cards_only_draft_and_reveals_count_success_once(self):
            study = StudyWindow()
            self.addCleanup(study.deleteLater)
            self.assertEqual(study.mode.currentText(), 'Guide me')
            study.set_config(ProviderConfig('cloud', 'https://example.com/v1', 'fixture'))
            study.apply_chat({'messages': [{'role': 'user', 'content': 'Fixture question'},
                                           {'role': 'assistant', 'content': 'Fixture guiding question'}]})
            with patch.object(study.transport, 'send') as send:
                for action, button in study.tutor_cards.buttons.items():
                    button.click()
                    self.assertEqual(study.help_action, action)
                    send.assert_not_called()
                study.input.setPlainText('My draft stays intact')
                study.tutor_cards.buttons['solution'].click()
                self.assertEqual(study.input.toPlainText(), 'My draft stays intact')

                def reject(preview):
                    payload = json.loads(preview.findChild(QPlainTextEdit).toPlainText())
                    self.assertIn('deliberately selected Show solution', payload['messages'][0]['content'])
                    return QDialog.DialogCode.Rejected

                with patch.object(RequestPreview, 'exec', reject):
                    study.send_message()
                send.assert_not_called()
                self.assertEqual(study.tutor_preferences()['solution_reveals'], 0)
                with patch.object(RequestPreview, 'exec', return_value=QDialog.DialogCode.Accepted):
                    study.send_message()
                send.assert_called_once()
                pending = study.conversation.pending
                self.assertEqual(pending.help_action, 'solution')
                study.success(pending.token, 'Explicitly labeled solution fixture')
                study.success(pending.token, 'Duplicate')
                self.assertEqual(study.tutor_preferences()['solution_reveals'], 1)
                self.assertEqual(study.help_action, 'guide')

        def test_wrong_answer_asks_before_revealing_saved_explanation(self):
            model = Workspace()
            deck = model.add_deck('Fixture quiz', 'quiz', [
                {'question': 'Which option fits?', 'choices': ['One', 'Two'], 'answer': 1,
                 'explanation': 'Saved explanation fixture'}], verified=True)
            dialog = PracticeSession(model, deck, lambda: None)
            self.addCleanup(dialog.deleteLater)
            dialog.group.button(0).setChecked(True)
            dialog.respond()
            self.assertIn('Which detail in the question', dialog.card.toPlainText())
            self.assertNotIn('Saved explanation fixture', dialog.card.toPlainText())
            dialog.feedback.click()
            self.assertIn('Saved explanation fixture', dialog.card.toPlainText())
            self.assertEqual(len(model.data['attempts']), 1)


        def test_companion_cards_and_evidence_follow_the_shared_draft(self):
            owner = QWidget()
            owner.suggestion = None
            owner._work_area = lambda: Rect(0, 0, 1200, 800)
            study = StudyWindow(owner)
            study.apply_chat({'messages': [{'role': 'user', 'content': 'Fixture question'},
                                           {'role': 'assistant', 'content': 'Fixture reply'}]})
            bubble = QuickChat(owner, study)
            self.addCleanup(owner.deleteLater)
            excerpt = Excerpt('S1 p.1', 'a' * 32, 'Notes', 1, 'Page 1', 'exact fixture passage')
            study.latest_sources = [excerpt]
            bubble.display('Fixture claim.\nSource: [S1 p.1] “exact fixture passage”')
            self.assertIn('Quote found', bubble.view.toPlainText())
            with patch.object(study.transport, 'send') as send:
                bubble.tutor_cards.buttons['hint'].click()
                self.assertEqual(study.help_action, 'hint')
                self.assertEqual(bubble.input.toPlainText(), study.input.toPlainText())
                send.assert_not_called()

        def test_mix_toggle_and_editable_bloom_tag_survive_save(self):
            model = Workspace()
            course = model.add_subject('Calculus')['id']
            first = model.add_topic(course, 'Limits')['id']
            second = model.add_topic(course, 'Integrals')['id']
            question = {'question': 'Fixture question', 'choices': ['One', 'Two'], 'answer': 0,
                        'explanation': 'Fixture explanation'}
            review = PracticeReview('quiz', [question], [], None, require_bloom=True)
            self.addCleanup(review.deleteLater)
            review.confirm()
            self.assertIsNone(review.validated)
            bloom = review.entries[0][4]
            bloom.setCurrentIndex(bloom.findData('Apply'))
            review.confirm()
            name, questions, checked = review.validated
            first_deck = model.add_deck(name, 'quiz', questions, course, first, checked)
            model.add_deck('Integrals', 'quiz', [question], course, second)
            session = PracticeSession(model, first_deck, lambda: None, mix_limit=30)
            self.addCleanup(session.deleteLater)
            self.assertTrue(session.mix.isChecked())
            self.assertEqual(len(session.items), 2)
            self.assertIn('Apply', session.heading.text())
            session.mix.click()
            self.assertEqual(len(session.items), 1)
            restored = merge({}, decode(encode({'workspace': model.data})))
            self.assertEqual(restored['workspace']['decks'][0]['items'][0]['bloom'], 'Apply')


    unittest.main(defaultTest='NativeGuidedTutor')
