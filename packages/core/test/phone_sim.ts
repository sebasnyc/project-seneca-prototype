// Simulated phone for the cross-language test (tests/test_sync_e2e.py): sign in, pull desktop data,
// take a quiz with the network down, then reconnect and push. Prints a JSON summary.
import { RecordStore, SyncEngine } from '../src/sync.ts';
import { SyncApi } from '../src/api.ts';
import { unlockVault } from '../src/crypto.ts';
import { schedule, reviewQueue, isMatch } from '../src/ladder.ts';
import type { Deck, Note, Attempt, Review } from '../src/records.gen.ts';
import { stamp } from '../src/bytes.ts';
import { renderNote } from '../src/markdown.ts';
import { nodeSql } from './node_sql.ts';

const [url, user, passphrase] = process.argv.slice(2);
const online = new SyncApi({ url, anonKey: 'anon', token: async () => user });
const airplane = new SyncApi({ url: 'http://127.0.0.1:9', anonKey: 'anon', token: async () => user });

const store = new RecordStore(nodeSql());
await store.init();
const vault = await online.getVault();
if (!vault) throw new Error('no vault');
const key = await unlockVault(passphrase, vault);

const first = await new SyncEngine(store, online, () => key).sync();
const notes = await store.list('note');
const decks = await store.list('deck');
const html = renderNote(notes[0]?.body ?? '');

// Airplane mode: everything below is local only.
const now = new Date();
const reviews = Object.fromEntries((await store.list('review')).map((r: Review) => [r.id, r]));
const queue = reviewQueue(decks, reviews, await store.list('attempt'), now, 10);
const quiz = decks.find((d: Deck) => d.kind === 'quiz')!;
const answers: boolean[] = [];
for (let index = 0; index < quiz.items.length; index++) {
  const match = isMatch(quiz, index, index === 0 ? (quiz.items[0] as any).answer : ((quiz.items[index] as any).answer + 1) % 2);
  answers.push(match);
  const when = new Date(now.getTime() + index * 1000);
  const attempt: Attempt = { id: crypto.randomUUID().replace(/-/g, ''), deck: quiz.id, item: index, match, key_reviewed: quiz.key_reviewed,
    kind: quiz.kind, subject: quiz.subject, topic: quiz.topic, when: when.toISOString(), device: 'phone' };
  await store.put('attempt', attempt.id, attempt, stamp(when));
  const rid = `${quiz.id}:${index}`;
  const next = schedule(reviews[rid] ?? null, match, when);
  await store.put('review', rid, { id: rid, ...next }, stamp(when));
}
const note = notes[0] as Note;
const edited = { ...note, body: note.body + '\n\nEdited on phone.', updated_at: new Date(now.getTime() + 5000).toISOString() };
await store.put('note', note.id, edited, edited.updated_at);

let offlineError = '';
try { await new SyncEngine(store, airplane, () => key).sync(); } catch (e) { offlineError = String((e as Error).message); }
const pendingOffline = await store.pendingCount();

const second = await new SyncEngine(store, online, () => key).sync();
console.log(JSON.stringify({ first, notes: notes.length, decks: decks.length, queue: queue.length, katex: html.includes('class="katex"'),
  answers, offlineError: offlineError.slice(0, 80), pendingOffline, second, pendingAfter: await store.pendingCount(), quiz: quiz.id, note: note.id }));
