"""Regression check for the desktop cloud-preview preference."""
import os
import subprocess
import sys
import textwrap
import unittest


class CompanionCloudReviewTests(unittest.TestCase):
    def test_optional_preview_applies_only_to_regular_chat(self):
        script = """
            from types import SimpleNamespace
            from unittest.mock import patch
            from PySide6.QtWidgets import QApplication
            from seneca_desktop.study_window import StudyWindow
            from seneca_desktop.tutor_core import ProviderConfig

            app = QApplication([])
            for settings, question, previews, sends in (
                ({}, 'Explain mitosis', 1, 0),
                ({'review_cloud_chat': False}, 'Explain mitosis', 0, 1),
                ({'review_cloud_chat': False}, 'My email is student@example.org', 1, 0),
                ({'review_cloud_chat': False, 'local_only_ai': True}, 'Explain mitosis', 0, 0),
            ):
                study = StudyWindow(embedded=True)
                study.profile = SimpleNamespace(data=settings, put=settings.__setitem__)
                study.config = ProviderConfig('cloud', 'https://example.org/v1', 'fixture').validated()
                study.input.setPlainText(question)
                with patch('seneca_desktop.study_window.RequestPreview') as review, patch.object(study.transport, 'send') as send:
                    review.return_value.exec.return_value = 0
                    study.send_message()
                    assert review.call_count == previews, (settings, review.call_count)
                    assert send.call_count == sends, (settings, send.call_count)
                    if not sends:
                        assert study.input.toPlainText() == question
                study.profile = None
                study.close()
        """
        result = subprocess.run([sys.executable, '-c', textwrap.dedent(script)],
                                env={**os.environ, 'QT_QPA_PLATFORM': 'offscreen'},
                                capture_output=True, text=True, timeout=40)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
