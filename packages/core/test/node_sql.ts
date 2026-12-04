import { DatabaseSync } from 'node:sqlite';
import type { Sql } from '../src/sync.ts';

export function nodeSql(path = ':memory:'): Sql {
  const db = new DatabaseSync(path);
  return {
    async run(sql, params = []) { db.prepare(sql).run(...(params as any[])); },
    async all(sql, params = []) { return db.prepare(sql).all(...(params as any[])) as any; },
  };
}
