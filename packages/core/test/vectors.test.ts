import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { schedule, reviewQueue } from '../src/ladder.ts';
import { deriveKey, seal, open, createVault, unlockVault } from '../src/crypto.ts';
import { hex, unhex, stamp } from '../src/bytes.ts';

const v = JSON.parse(readFileSync(new URL('../../schema/vectors.json', import.meta.url), 'utf8'));

test('runs in the vector time zone', () => assert.equal(process.env.TZ, v.tz));

test('schedule matches desktop daily_core.schedule', () => {
  for (const c of v.schedule) {
    const got = schedule(c.prev, c.match, new Date(c.now), c.easy);
    assert.deepEqual(got, c.expected, JSON.stringify(c));
  }
});

test('review queue matches desktop review_queue', () => {
  const q = v.queue;
  for (const c of q.cases) {
    const rows = reviewQueue(q.decks, q.reviews, q.attempts, new Date(q.now), c.limit);
    assert.deepEqual(rows.map(r => [r.deck, r.index, r.new]), c.expected, `limit ${c.limit}`);
  }
});

test('crypto is byte-identical to desktop sync_core', async () => {
  const c = v.crypto;
  const key = await deriveKey(c.passphrase, unhex(c.salt), c.kdf);
  assert.equal(hex(key), c.key);
  assert.deepEqual(seal(key, c.kind, c.id, c.payload, new Uint8Array(Buffer.from(c.nonce, 'base64'))), { nonce: c.nonce, ciphertext: c.ciphertext });
  assert.deepEqual(open(key, c.kind, c.id, c), c.payload);
  assert.throws(() => open(key, c.kind, 'other-id', c), /could not be decrypted/);
});

test('stamp matches desktop stamp', () => {
  for (const [input, out] of v.stamp) assert.equal(stamp(new Date(input)), out);
});

test('vault round trip and wrong passphrase', async () => {
  const { vault, key } = await createVault('a long sync passphrase');
  assert.equal(hex(await unlockVault('a long sync passphrase', vault)), hex(key));
  await assert.rejects(unlockVault('the wrong passphrase!', vault), /does not match/);
});
