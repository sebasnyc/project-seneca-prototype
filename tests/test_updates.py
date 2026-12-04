"""Private updates use explicit browser actions; no token or network in the app."""
import os
import subprocess
import sys
import textwrap
import unittest


class UpdateTests(unittest.TestCase):
    def test_private_browser_flow_and_quit_confirmation(self):
        code = r'''
from unittest.mock import patch
from PySide6.QtWidgets import QApplication, QWidget, QMessageBox
from seneca_desktop.update_window import UpdateWindow, BUILDS_URL
from seneca_desktop import __version__
app = QApplication([])
class Owner(QWidget):
    quits = 0
    def request_quit(self): self.quits += 1
owner = Owner()
with patch('PySide6.QtNetwork.QNetworkAccessManager.get', side_effect=AssertionError('Unexpected app network request')), patch('seneca_desktop.update_window.QDesktopServices.openUrl', return_value=True) as browser:
    panel = UpdateWindow(owner)
    panel.show(); app.processEvents()
    assert __version__ in panel.version.text()
    assert 'No update check' in panel.status.text()
    browser.assert_not_called()
    panel.check_button.click()
    browser.assert_called_once()
    assert browser.call_args.args[0].toString() == BUILDS_URL
    assert 'public release downloads' in panel.status.text()
    browser.return_value = False
    panel.check_button.click()
    assert 'Could not open' in panel.status.text()
    panel.copy_button.click()
    assert app.clipboard().text() == BUILDS_URL
    with patch('seneca_desktop.update_window.QMessageBox.question', return_value=QMessageBox.StandardButton.Cancel) as confirm:
        panel.quit_button.click()
        assert owner.quits == 0
        assert confirm.call_args.args[-1] == QMessageBox.StandardButton.Cancel
    with patch('seneca_desktop.update_window.QMessageBox.question', return_value=QMessageBox.StandardButton.Yes):
        panel.quit_button.click()
        assert owner.quits == 1
    panel.close()
print('Private update browser, failure, clipboard and quit boundaries passed.')
'''
        result = subprocess.run(
            [sys.executable, '-c', textwrap.dedent(code)],
            env={**os.environ, 'QT_QPA_PLATFORM': 'offscreen'},
            capture_output=True, text=True, timeout=20,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
