"""Encrypted, account-partitioned study cache and offline mutation queue."""
import json
from datetime import date
from uuid import uuid4

from .sync_store import SyncStore


def content(kind, title, body, done=False, due=''):
    title = title.strip()
    if not 1 <= len(title) <= 120 or len(body) > 24000 or '\x00' in title + body:
        raise ValueError('Enter a title of up to 120 characters and text of up to 24,000 characters.')
    value = {'title': title, 'body': body}
    if kind == 'task':
        if due and date.fromisoformat(due).isoformat() != due:
            raise ValueError('Enter a due date as YYYY-MM-DD.')
        value.update(done=bool(done), due=due)
    if len(json.dumps(value, ensure_ascii=False).encode()) > 110000:
        raise ValueError('This item is too large to sync.')
    return value


class StudyStore:
    def __init__(self, path, protection):
        self.path = path
        self.protection = protection
        with self.connect() as db:
            db.executescript("""
                create table if not exists study_progress (
                    owner text primary key, cursor integer not null default 0
                );
                create table if not exists study_cache (
                    owner text not null, id text not null, version integer not null,
                    encrypted blob not null, primary key(owner,id)
                );
                create table if not exists study_queue (
                    seq integer primary key autoincrement, owner text not null, id text not null,
                    operation text not null unique, base integer not null, kind text not null,
                    encrypted blob not null, deleted integer not null
                );
                create index if not exists study_queue_owner on study_queue(owner,seq);
            """)

    connect = SyncStore.connect

    def pack(self, value):
        return self.protection.encrypt(json.dumps(value, ensure_ascii=False).encode())

    def unpack(self, value):
        return json.loads(self.protection.decrypt(value))

    def active(self, owner):
        with self.connect() as db:
            return db.execute('select 1 from study_progress where owner=?', (owner,)).fetchone() is not None

    def enable(self, owner):
        # Prove secure storage is available before enrollment, including on Linux source builds.
        self.unpack(self.pack({}))
        with self.connect() as db:
            db.execute('insert or ignore into study_progress(owner) values (?)', (owner,))

    def enqueue(self, owner, record_id, base, kind, value, deleted=False):
        if not self.active(owner):
            raise ValueError('Open Cloud Study to enable it on this device.')
        encrypted = self.pack(value)
        record_id = record_id or str(uuid4())
        with self.connect() as db:
            db.execute("""
                insert into study_queue(owner,id,operation,base,kind,encrypted,deleted)
                values (?,?,?,?,?,?,?)
            """, (owner, record_id, str(uuid4()), base, kind, encrypted, deleted))
        return record_id

    def records(self, owner):
        with self.connect() as db:
            rows = {record_id: self.unpack(blob) for record_id, blob in db.execute(
                'select id,encrypted from study_cache where owner=?', (owner,)
            )}
            for record_id, base, kind, blob, deleted in db.execute("""
                select id,base,kind,encrypted,deleted from study_queue where owner=? order by seq
            """, (owner,)):
                if deleted:
                    rows.pop(record_id, None)
                else:
                    rows[record_id] = {**rows.get(record_id, {}), 'id': record_id, 'kind': kind,
                                       'version': base, 'data': self.unpack(blob), 'pending': True,
                                       'deleted_at': None}
        return [row for row in rows.values() if not row.get('deleted_at')]

    def apply(self, db, owner, row):
        if row['user_id'] != owner:
            raise ValueError('Unexpected study item owner')
        db.execute("""
            insert into study_cache values (?,?,?,?)
            on conflict (owner,id) do update set version=excluded.version,encrypted=excluded.encrypted
            where excluded.version > study_cache.version
        """, (owner, row['id'], row['version'], self.pack(row)))

    def sync(self, owner, rpc):
        outcomes = set()
        for _ in range(50):
            with self.connect() as db:
                pending = db.execute("""
                    select seq,id,operation,base,kind,encrypted,deleted from study_queue
                    where owner=? order by seq limit 1
                """, (owner,)).fetchone()
            if not pending:
                break
            seq, original, operation, base, kind, encrypted, deleted = pending
            result = rpc('seneca_study_write', {
                'record_id': original, 'operation_id': operation, 'base_version': base,
                'item_kind': kind, 'payload': self.unpack(encrypted), 'tombstone': bool(deleted),
            })
            row, outcome = result['item'], result['outcome']
            outcomes.add(outcome)
            with self.connect() as db:
                if row:
                    self.apply(db, owner, row)
                    if outcome != 'delete_skipped':
                        # Rebase only changes queued against the same local revision.
                        db.execute("""
                            update study_queue set id=?,base=? where owner=? and id=? and seq>? and base=?
                        """, (row['id'], result['version'], owner, original, seq, base))
                db.execute('delete from study_queue where owner=? and seq=?', (owner, seq))
        for _ in range(25):
            with self.connect() as db:
                cursor = db.execute('select cursor from study_progress where owner=?', (owner,)).fetchone()[0]
            rows = rpc('seneca_study_pull', {'after_cursor': cursor})
            if not rows:
                return outcomes
            with self.connect() as db:
                for row in rows:
                    self.apply(db, owner, row)
                db.execute('update study_progress set cursor=? where owner=?', (rows[-1]['change_cursor'], owner))
        return outcomes
