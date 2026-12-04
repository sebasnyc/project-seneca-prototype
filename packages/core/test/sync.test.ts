import { test } from 'node:test';
import assert from 'node:assert/strict';
import { RecordStore, SyncEngine, type RemoteRow, type Transport } from '../src/sync.ts';
import { nodeSql } from './node_sql.ts';

class Memory implements Transport {
  seq = 0; rows = new Map<string, RemoteRow>(); down = false;
  async push(rows: RemoteRow[]) {
    if (this.down) throw new Error('offline');
    for (const r of rows) {
      const k = `${r.kind}:${r.id}`, old = this.rows.get(k);
      if (!old || Date.parse(old.updated_at) < Date.parse(r.updated_at)) this.rows.set(k, { ...r, seq: ++this.seq });
    }
  }
  async pull(since: number, limit: number) {
    if (this.down) throw new Error('offline');
    return [...this.rows.values()].filter(r => r.seq! > since).sort((a, b) => a.seq! - b.seq!).slice(0, limit);
  }
}

const key = new Uint8Array(32).fill(7);
const note = (body: string, t: string) => ({ id: 'n', title: 'T', body, subject: null, topic: null, tags: [], created_at: t, updated_at: t });

async function device(server: Memory, name: string) {
  const store = new RecordStore(nodeSql()); await store.init();
  return { store, engine: new SyncEngine(store, server, () => key, name) };
}

test('two devices converge, newest edit wins, offline edits queue', async () => {
  const server = new Memory();
  const a = await device(server, 'a'), b = await device(server, 'b');
  await a.store.put('note', 'n', note('one', '2026-12-04T10:00:00.000Z'), '2026-12-04T10:00:00.000Z');
  await a.engine.sync(); await b.engine.sync();
  assert.equal((await b.store.list('note'))[0].body, 'one');

  server.down = true;
  await b.store.put('note', 'n', note('two', '2026-12-04T11:00:00.000Z'), '2026-12-04T11:00:00.000Z');
  await assert.rejects(b.engine.sync(), /offline/);
  assert.equal(await b.store.pendingCount(), 1);
  server.down = false;

  await a.store.put('note', 'n', note('older', '2026-12-04T10:30:00.000Z'), '2026-12-04T10:30:00.000Z');
  await b.engine.sync(); await a.engine.sync();
  assert.equal((await a.store.list('note'))[0].body, 'two');
  assert.equal(await a.store.pendingCount(), 0);
  for (const r of server.rows.values()) assert.ok(!r.ciphertext!.includes('two'));
});

test('tombstones remove records and concurrent sync calls coalesce', async () => {
  const server = new Memory();
  const a = await device(server, 'a'), b = await device(server, 'b');
  await a.store.put('subject', 's', { id: 's', name: 'Bio' });
  const [x, y] = await Promise.all([a.engine.sync(), a.engine.sync()]);
  assert.equal(x, y);
  await b.engine.sync();
  await a.store.remove('subject', 's', new Date(Date.now() + 1000).toISOString());
  await a.engine.sync(); await b.engine.sync();
  assert.equal((await b.store.list('subject')).length, 0);
});
