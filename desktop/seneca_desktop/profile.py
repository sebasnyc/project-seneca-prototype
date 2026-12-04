"""Version-independent user data, protected by Windows DPAPI; no plaintext fallback."""
from contextlib import closing, contextmanager
import ctypes
from ctypes import wintypes
import json
import os
from pathlib import Path
import sqlite3
import sys
import tempfile

MAX_BYTES = 16 * 1024 * 1024
CURRENT_SCHEMA = 2


class ProfileError(Exception):
    pass


class WindowsProtection:
    class Blob(ctypes.Structure):
        _fields_ = [('size', wintypes.DWORD), ('data', ctypes.POINTER(ctypes.c_ubyte))]

    def _run(self, value, decrypt=False):
        if sys.platform != 'win32':
            raise ProfileError('Saved profiles require Windows encryption. Nothing was saved to disk.')
        buffer = ctypes.create_string_buffer(value)
        source = self.Blob(len(value), ctypes.cast(buffer, ctypes.POINTER(ctypes.c_ubyte)))
        output = self.Blob()
        crypt = ctypes.WinDLL('crypt32', use_last_error=True)
        kernel = ctypes.WinDLL('kernel32', use_last_error=True)
        operation = crypt.CryptUnprotectData if decrypt else crypt.CryptProtectData
        operation.argtypes = [ctypes.POINTER(self.Blob), ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(self.Blob)]
        operation.restype = wintypes.BOOL
        kernel.LocalFree.argtypes = [ctypes.c_void_p]
        kernel.LocalFree.restype = ctypes.c_void_p
        if not operation(ctypes.byref(source), None, None, None, None, 1, ctypes.byref(output)):
            raise ProfileError('Windows could not unlock or save this profile. Your previous saved data was kept.')
        try:
            return ctypes.string_at(output.data, output.size)
        finally:
            kernel.LocalFree(output.data)

    def encrypt(self, value): return self._run(value)
    def decrypt(self, value): return self._run(value, True)


class ProfileFile:
    def __init__(self, root, protection=None):
        self.root = Path(root)
        self.path = self.root / 'profile.dat'
        self.backup = self.root / 'profile.bak'
        self.protection = protection if protection is not None else native_protection()
        self.blocked = False
        self.recovered = False
        self.loaded_schema = None

    def _read(self, path):
        if path.is_symlink() or path.stat().st_size > MAX_BYTES + 65536:
            raise ProfileError('Saved profile could not be read. The original file has been kept.')
        raw = self.protection.decrypt(path.read_bytes())
        if len(raw) > MAX_BYTES: raise ProfileError('Saved profile is too large.')
        data = json.loads(raw)
        if not isinstance(data, dict) or type(data.get('schema')) is not int or data.get('schema') not in (1,CURRENT_SCHEMA) or not isinstance(data.get('data'), dict):
            raise ProfileError('This profile needs a compatible Seneca version. The original file has been kept.')
        self.loaded_schema=data['schema']
        return data['data']

    def load(self):
        if not self.path.exists() and not self.backup.exists(): return {}
        try:
            if self.path.exists(): return self._read(self.path)
        except (OSError, ValueError, ProfileError):
            # Never downgrade a newer schema even when an older backup exists.
            try: metadata = json.loads(self.protection.decrypt(self.path.read_bytes()))
            except (OSError, ValueError, ProfileError): metadata = None
            if isinstance(metadata, dict) and metadata.get('schema') not in (1,CURRENT_SCHEMA):
                self.blocked = True
                raise ProfileError('This profile needs a newer Seneca version. Nothing was overwritten.')
        try:
            data = self._read(self.backup)
            self.recovered = True
            return data
        except (OSError, ValueError, ProfileError):
            self.blocked = True
            raise ProfileError('Saved data could not be unlocked. Both saved files were kept; nothing will overwrite them.') from None

    def save(self, data):
        if self.blocked: raise ProfileError('Saved data is protected from overwrite until it can be recovered.')
        raw = json.dumps({'schema': CURRENT_SCHEMA, 'data': data}, ensure_ascii=False).encode('utf-8')
        if len(raw) > MAX_BYTES: raise ProfileError('Saved data exceeds 16 MB. The previous save was kept.')
        encrypted = self.protection.encrypt(raw)
        self.root.mkdir(parents=True, exist_ok=True)
        if self.path.is_symlink() or self.backup.is_symlink(): raise ProfileError('Saved profile path is unavailable.')
        # Keep only a known-decryptable prior save as the recovery copy.
        if self.path.exists() and not self.recovered:
            self._read(self.path)
            self._replace(self.backup, self.path.read_bytes())
        self._replace(self.path, encrypted)
        self.recovered = False

    def discard_previous(self):
        if self.blocked:raise ProfileError('Saved data is protected from overwrite.')
        self._read(self.path)
        self._replace(self.backup,self.path.read_bytes())

    def _replace(self, path, value):
        fd, name = tempfile.mkstemp(prefix='.seneca-', dir=self.root)
        try:
            with os.fdopen(fd, 'wb') as stream:
                stream.write(value); stream.flush(); os.fsync(stream.fileno())
            os.replace(name, path)
        finally:
            if os.path.exists(name): os.unlink(name)


# QObject/timers live outside the headless domain module.

def native_protection():
    if sys.platform == 'darwin':
        from .mac_protection import MacProtection
        return MacProtection()
    return WindowsProtection()


class SQLiteProfile(ProfileFile):
    """Keep the versioned profile encrypted before it crosses the SQLite boundary."""

    def __init__(self, root, protection=None):
        super().__init__(root, protection)
        self.database = self.root / 'profile.sqlite3'

    @contextmanager
    def connect(self):
        try:
            self.root.mkdir(parents=True, exist_ok=True)
            if self.database.is_symlink():
                raise ProfileError('Saved profile path is unavailable.')
            with closing(sqlite3.connect(self.database)) as db, db:
                db.execute('create table if not exists profile (slot text primary key, envelope blob not null)')
                yield db
        except sqlite3.Error as exc:
            raise ProfileError('The local profile database could not be opened or saved.') from exc

    def decode(self, encrypted):
        if len(encrypted) > MAX_BYTES + 65536:
            raise ProfileError('Saved profile is too large.')
        record = json.loads(self.protection.decrypt(encrypted))
        if not isinstance(record, dict) or type(record.get('schema')) is not int:
            raise ProfileError('Invalid saved profile.')
        if record['schema'] not in (1, CURRENT_SCHEMA):
            self.blocked = True
            raise ProfileError('This profile needs a compatible Seneca version.')
        if not isinstance(record.get('data'), dict):
            raise ProfileError('Invalid saved profile.')
        self.loaded_schema = record['schema']
        return record['data']

    def load(self):
        with self.connect() as db:
            rows = dict(db.execute('select slot,envelope from profile'))
            if not rows:
                data = super().load()
                self.write(db, 'current', self.encode(data))
                return data
            for slot in ('current', 'previous'):
                if slot not in rows:
                    continue
                try:
                    data = self.decode(rows[slot])
                    self.recovered = slot == 'previous'
                    return data
                except (OSError, ValueError, ProfileError):
                    if self.blocked:
                        raise
        self.blocked = True
        raise ProfileError('Saved data could not be unlocked. Both saved copies were kept.')

    def encode(self, data):
        raw = json.dumps({'schema': CURRENT_SCHEMA, 'data': data}, ensure_ascii=False).encode('utf-8')
        if len(raw) > MAX_BYTES:
            raise ProfileError('Saved data exceeds 16 MB. The previous save was kept.')
        return self.protection.encrypt(raw)

    @staticmethod
    def write(db, slot, envelope):
        db.execute('insert or replace into profile values (?,?)', (slot, envelope))

    def save(self, data):
        if self.blocked:
            raise ProfileError('Saved data is protected from overwrite until it can be recovered.')
        encrypted = self.encode(data)
        with self.connect() as db:
            row = db.execute("select envelope from profile where slot='current'").fetchone()
            if row and not self.recovered:
                self.decode(row[0])
                self.write(db, 'previous', row[0])
            self.write(db, 'current', encrypted)
        self.recovered = False

    def discard_previous(self):
        if self.blocked:
            raise ProfileError('Saved data is protected from overwrite.')
        with self.connect() as db:
            db.execute("delete from profile where slot='previous'")
        # Legacy encrypted recovery snapshots may also contain credentials the user forgot.
        for path in (self.path, self.backup):
            path.unlink(missing_ok=True)
