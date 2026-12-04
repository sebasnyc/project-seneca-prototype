// Local-first sync: a SQLite record store with a dirty-flag outbox, and an engine that pushes then pulls.
// Server rows carry only ids, timestamps, tombstones and ciphertext. Last writer wins per record;
// attempts are append-only so no answer is ever lost.
import { open, seal } from './crypto.ts';
import { stamp } from './bytes.ts';
import { KINDS, type Kind, type PayloadByKind } from './records.gen.ts';

/** Minimal async SQL surface implemented by expo-sqlite (mobile) and node:sqlite (tests). */
export interface Sql {
  run(sql: string, params?: unknown[]): Promise<void>;
  all<T = Record<string, unknown>>(sql: string, params?: unknown[]): Promise<T[]>;
}

export interface RemoteRow {
  kind: Kind; id: string; updated_at: string; deleted: boolean;
  nonce: string | null; ciphertext: string | null; seq?: number; device?: string;
}

export interface Transport {
  push(rows: RemoteRow[]): Promise<void>;
  pull(since: number, limit: number): Promise<RemoteRow[]>;
}

export interface LocalRow<K extends Kind = Kind> { kind: K; id: string; updated_at: string; deleted: boolean; data: PayloadByKind[K] | null; dirty: boolean; }

const SCHEMA = [
  `CREATE TABLE IF NOT EXISTS records (kind TEXT NOT NULL, id TEXT NOT NULL, updated_at TEXT NOT NULL,
     deleted INTEGER NOT NULL DEFAULT 0, json TEXT, dirty INTEGER NOT NULL DEFAULT 0, PRIMARY KEY (kind, id))`,
  `CREATE INDEX IF NOT EXISTS records_dirty ON records (dirty)`,
  `CREATE TABLE IF NOT EXISTS meta (k TEXT PRIMARY KEY, v TEXT NOT NULL)`,
];

export class RecordStore {
  constructor(private db: Sql) {}

  async init() { for (const s of SCHEMA) await this.db.run(s); }

  async meta(k: string): Promise<string | null> {
    const r = await this.db.all<{ v: string }>('SELECT v FROM meta WHERE k = ?', [k]);
    return r[0]?.v ?? null;
  }
  async setMeta(k: string, v: string | null) {
    if (v === null) await this.db.run('DELETE FROM meta WHERE k = ?', [k]);
    else await this.db.run('INSERT INTO meta (k, v) VALUES (?, ?) ON CONFLICT(k) DO UPDATE SET v = excluded.v', [k, v]);
  }

  private row<K extends Kind>(r: any): LocalRow<K> {
    return { kind: r.kind, id: r.id, updated_at: r.updated_at, deleted: !!r.deleted, data: r.json ? JSON.parse(r.json) : null, dirty: !!r.dirty };
  }

  async list<K extends Kind>(kind: K): Promise<PayloadByKind[K][]> {
    const rows = await this.db.all('SELECT * FROM records WHERE kind = ? AND deleted = 0', [kind]);
    return rows.map(r => this.row<K>(r).data!).filter(Boolean);
  }

  async get<K extends Kind>(kind: K, id: string): Promise<LocalRow<K> | null> {
    const rows = await this.db.all('SELECT * FROM records WHERE kind = ? AND id = ?', [kind, id]);
    return rows[0] ? this.row<K>(rows[0]) : null;
  }

  /** Local edit: stored immediately, marked for the next push. */
  async put<K extends Kind>(kind: K, id: string, data: PayloadByKind[K], updated_at = stamp()) {
    await this.db.run(
      `INSERT INTO records (kind, id, updated_at, deleted, json, dirty) VALUES (?, ?, ?, 0, ?, 1)
       ON CONFLICT(kind, id) DO UPDATE SET updated_at = excluded.updated_at, deleted = 0, json = excluded.json, dirty = 1`,
      [kind, id, updated_at, JSON.stringify(data)]);
  }

  async remove(kind: Kind, id: string, updated_at = stamp()) {
    await this.db.run(
      `INSERT INTO records (kind, id, updated_at, deleted, json, dirty) VALUES (?, ?, ?, 1, NULL, 1)
       ON CONFLICT(kind, id) DO UPDATE SET updated_at = excluded.updated_at, deleted = 1, json = NULL, dirty = 1`,
      [kind, id, updated_at]);
  }

  async dirty(limit = 200): Promise<LocalRow[]> {
    const rows = await this.db.all('SELECT * FROM records WHERE dirty = 1 ORDER BY updated_at LIMIT ?', [limit]);
    return rows.map(r => this.row(r));
  }

  async pendingCount(): Promise<number> {
    const r = await this.db.all<{ n: number }>('SELECT COUNT(*) AS n FROM records WHERE dirty = 1');
    return Number(r[0]?.n ?? 0);
  }

  /** Clear dirty only if the row was not edited again while the push was in flight. */
  async markPushed(rows: LocalRow[]) {
    for (const r of rows) await this.db.run('UPDATE records SET dirty = 0 WHERE kind = ? AND id = ? AND updated_at = ?', [r.kind, r.id, r.updated_at]);
  }

  /** Remote wins unless the local copy is unpushed and strictly newer. */
  async applyRemote(kind: Kind, id: string, updated_at: string, deleted: boolean, data: unknown): Promise<boolean> {
    const local = await this.get(kind, id);
    if (local && local.dirty && Date.parse(local.updated_at) > Date.parse(updated_at)) return false;
    if (local && !local.dirty && Date.parse(local.updated_at) > Date.parse(updated_at)) return false;
    await this.db.run(
      `INSERT INTO records (kind, id, updated_at, deleted, json, dirty) VALUES (?, ?, ?, ?, ?, 0)
       ON CONFLICT(kind, id) DO UPDATE SET updated_at = excluded.updated_at, deleted = excluded.deleted, json = excluded.json, dirty = 0`,
      [kind, id, updated_at, deleted ? 1 : 0, deleted ? null : JSON.stringify(data)]);
    return true;
  }

  async wipe() { await this.db.run('DELETE FROM records'); await this.db.run('DELETE FROM meta'); }
}

export interface SyncResult { pushed: number; pulled: number; applied: number; skipped: number; }

export class SyncEngine {
  private running: Promise<SyncResult> | null = null;
  constructor(private store: RecordStore, private transport: Transport, private key: () => Uint8Array | null, private device = 'mobile') {}

  /** Coalesces concurrent calls (reconnect + foreground + timer) into one run. */
  sync(): Promise<SyncResult> {
    if (!this.running) this.running = this.run().finally(() => { this.running = null; });
    return this.running;
  }

  private async run(): Promise<SyncResult> {
    const key = this.key();
    if (!key) throw new Error('Unlock sync with your passphrase first.');
    const result: SyncResult = { pushed: 0, pulled: 0, applied: 0, skipped: 0 };
    for (;;) {
      const batch = await this.store.dirty(200);
      if (!batch.length) break;
      const rows: RemoteRow[] = batch.map(r => {
        const s = r.deleted ? null : seal(key, r.kind, r.id, r.data);
        return { kind: r.kind, id: r.id, updated_at: r.updated_at, deleted: r.deleted, nonce: s?.nonce ?? null, ciphertext: s?.ciphertext ?? null, device: this.device };
      });
      await this.transport.push(rows);
      await this.store.markPushed(batch);
      result.pushed += rows.length;
      if (batch.length < 200) break;
    }
    let since = Number((await this.store.meta('cursor')) ?? 0);
    for (;;) {
      const rows = await this.transport.pull(since, 500);
      for (const r of rows) {
        if (!(KINDS as readonly string[]).includes(r.kind)) continue;
        const data = r.deleted ? null : open(key, r.kind, r.id, { nonce: r.nonce!, ciphertext: r.ciphertext! });
        (await this.store.applyRemote(r.kind, r.id, r.updated_at, r.deleted, data)) ? result.applied++ : result.skipped++;
        since = Math.max(since, Number(r.seq ?? since));
      }
      result.pulled += rows.length;
      await this.store.setMeta('cursor', String(since));
      if (rows.length < 500) break;
    }
    await this.store.setMeta('last_sync', stamp());
    return result;
  }
}
