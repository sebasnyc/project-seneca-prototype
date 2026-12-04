"""SQLite replica with a durable, per-owner outbox."""
from contextlib import closing, contextmanager
import hashlib
import json
import sqlite3
from uuid import UUID, uuid4


def setting_id(owner, key):
    return str(UUID(hashlib.md5(f'{owner}:{key}'.encode(), usedforsecurity=False).hexdigest()))


class SyncStore:
    def __init__(self, path):
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as db:
            db.executescript("""
                create table if not exists cursor (owner text primary key, position integer not null);
                create table if not exists replica (
                    owner text, entity text, id text, version integer not null, row text not null,
                    primary key (owner, entity, id)
                );
                create table if not exists outbox (
                    seq integer primary key autoincrement, owner text not null,
                    operation_id text unique not null, entity text not null, id text not null,
                    payload text not null, tombstone integer not null
                );
                create index if not exists outbox_owner on outbox(owner, seq);
                create table if not exists install (id text primary key);
            """)
            db.execute('insert into install select ? where not exists (select 1 from install)', (str(uuid4()),))

    @contextmanager
    def connect(self):
        with closing(sqlite3.connect(self.path)) as db, db:
            yield db

    def device_id(self, owner):
        with self.connect() as db:
            return setting_id(owner, db.execute('select id from install').fetchone()[0])

    def set(self, owner, entity, record_id, payload, tombstone=False):
        with self.connect() as db:
            db.execute(
                'insert into outbox (owner, operation_id, entity, id, payload, tombstone) values (?,?,?,?,?,?)',
                (owner, str(uuid4()), entity, record_id, json.dumps(payload), tombstone),
            )

    def read(self, owner, entity, record_id):
        with self.connect() as db:
            args = (owner, entity, record_id)
            pending = db.execute(
                'select payload,tombstone from outbox where owner=? and entity=? and id=? order by seq desc limit 1',
                args,
            ).fetchone()
            if pending:
                return None if pending[1] else json.loads(pending[0])
            confirmed = db.execute('select row from replica where owner=? and entity=? and id=?', args).fetchone()
        if confirmed:
            row = json.loads(confirmed[0])
            return None if row['deleted_at'] else row['data']
        return None

    @staticmethod
    def apply(db, owner, entity, row):
        if row['user_id'] != owner:
            raise ValueError('Unexpected record owner')
        db.execute("""
            insert into replica values (?,?,?,?,?)
            on conflict (owner,entity,id) do update set version=excluded.version,row=excluded.row
            where excluded.version > replica.version
        """, (owner, entity, row['id'], row['version'], json.dumps(row)))

    def sync(self, owner, rpc):
        with self.connect() as db:
            pending = db.execute(
                'select operation_id,entity,id,payload,tombstone from outbox where owner=? order by seq limit 100',
                (owner,),
            ).fetchall()
        for op, entity, record, payload, tombstone in pending:
            row = rpc('seneca_write', dict(entity=entity, record_id=record, operation_id=op,
                                           payload=json.loads(payload), tombstone=bool(tombstone)))
            with self.connect() as db:
                self.apply(db, owner, entity, row)
                db.execute('delete from outbox where owner=? and operation_id=?', (owner, op))
        with self.connect() as db:
            pos = db.execute('select position from cursor where owner=?', (owner,)).fetchone()
        after = pos[0] if pos else 0
        through = None
        while True:
            page = rpc('seneca_pull', dict(after_cursor=after, through_cursor=through))
            through = page['watermark']
            rows = page['rows']
            after = rows[-1]['change_cursor'] if len(rows) == 100 else through
            with self.connect() as db:
                for row in rows:
                    self.apply(db, owner, row['entity'], row)
                db.execute('insert or replace into cursor values (?,?)', (owner, after))
            if after >= through:
                return
