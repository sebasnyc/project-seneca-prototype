import * as SQLite from 'expo-sqlite';
import { RecordStore, type Sql, type Kind } from '@seneca/core';

let store: Promise<RecordStore> | null = null;
const listeners = new Set<() => void>();

function adapter(db: SQLite.SQLiteDatabase): Sql {
  return {
    async run(sql, params = []) { await db.runAsync(sql, params as SQLite.SQLiteBindParams); },
    async all(sql, params = []) { return db.getAllAsync(sql, params as SQLite.SQLiteBindParams) as any; },
  };
}

export function getStore(): Promise<RecordStore> {
  if (!store) store = (async () => {
    const db = await SQLite.openDatabaseAsync('seneca.db');
    await db.execAsync('PRAGMA journal_mode = WAL;');
    const s = new RecordStore(adapter(db));
    await s.init();
    return s;
  })();
  return store;
}

export const onChange = (fn: () => void) => { listeners.add(fn); return () => { listeners.delete(fn); }; };
export const emitChange = () => listeners.forEach(fn => fn());

export async function list<K extends Kind>(kind: K) { return (await getStore()).list(kind); }
