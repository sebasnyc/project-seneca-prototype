"""Native autosave controller. QA explicitly opts into disposable profiles only."""
from pathlib import Path
import sys
from PySide6.QtCore import QObject, QTimer, QStandardPaths, Signal
from .profile import ProfileFile, ProfileError, SQLiteProfile
from .profile_migrations import migrate


class SavedState(QObject):
    changed = Signal(str)

    def __init__(self, parent=None, root=None, protection=None, use_sqlite=False):
        super().__init__(parent)
        if root is None:
            root = Path(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.GenericDataLocation)) / 'Seneca'
        self.account = None
        profile_type = SQLiteProfile if use_sqlite and sys.platform in ('win32', 'darwin') else ProfileFile
        self.file = profile_type(root, protection)
        self.message = 'Settings, connections and chats are saved on this PC.'
        try:
            self.data = migrate(self.file.load())
            if self.file.recovered: self.message = 'Recovered the previous save. New changes will be saved normally.'
        except (OSError, ValueError, ProfileError):
            self.file.blocked = True
            self.data = {}; self.message = 'Saved data could not be unlocked. Previous files are kept and will not be overwritten.'
        self.timer = QTimer(self); self.timer.setSingleShot(True); self.timer.setInterval(600)
        self.timer.timeout.connect(self.flush)

    def put(self, key, value):
        if self.account and self.account.edit(key, value):
            return
        self.data[key] = value
        self.timer.start()

    def flush(self):
        self.timer.stop()
        try:
            self.file.save(self.data)
            self.message = ('Saved on this Mac · Keychain-protected keys, connections, settings and chats.' if sys.platform=='darwin' else 'Saved on this PC · Windows-protected keys, connections, settings and chats.')
            ok = True
        except ProfileError as error:
            self.message=str(error);ok=False
        except (OSError, ValueError):
            self.message = 'Could not save changes. Previous saved data is kept. Check your disk or account before updating.'
            ok = False
        self.changed.emit(self.message)
        return ok

    def forget_previous(self):
        if not self.flush():return False
        try:self.file.discard_previous()
        except (OSError,ValueError,ProfileError):
            self.message='The current save was updated, but the recovery copy could not be cleared. Check your disk before sharing or updating.'
            self.changed.emit(self.message);return False
        return True
