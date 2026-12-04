// Read models over the local store and the offline practice writer.
import { reviewQueue, schedule, isMatch, iso, stamp, type Attempt, type Deck, type Note, type Review, type Subject } from '@seneca/core';
import { getStore, emitChange } from './db';

export async function snapshot() {
  const s = await getStore();
  const [subjects, notes, decks, attempts, reviews] = await Promise.all([
    s.list('subject'), s.list('note'), s.list('deck'), s.list('attempt'), s.list('review')]);
  return { subjects, notes, decks, attempts, reviews: Object.fromEntries(reviews.map(r => [r.id, r])) as Record<string, Review> };
}
export type Snapshot = Awaited<ReturnType<typeof snapshot>>;

export const subjectName = (subjects: Subject[], id: string | null) => subjects.find(s => s.id === id)?.name ?? 'Unfiled';

export function queue(s: Snapshot, limit = 10, now = new Date()) {
  return reviewQueue(s.decks, s.reviews, s.attempts, now, limit);
}

export function dueCount(s: Snapshot, now = new Date()) {
  return reviewQueue(s.decks, s.reviews, s.attempts, now, 50).filter(r => !r.new).length;
}

/** Same effect as desktop Workspace.attempt(): append the attempt, advance the card on the shared ladder. */
export async function answer(deck: Deck, index: number, value: number | boolean, easy = false) {
  const store = await getStore();
  const match = isMatch(deck, index, value);
  const now = new Date();
  const attempt: Attempt = {
    id: crypto.randomUUID().replace(/-/g, ''), deck: deck.id, item: index, match, key_reviewed: deck.key_reviewed,
    kind: deck.kind, subject: deck.subject, topic: deck.topic, when: iso(now), device: 'phone',
  };
  const rid = `${deck.id}:${index}`;
  const prev = (await store.get('review', rid))?.data ?? null;
  const next = schedule(prev, match, now, easy);
  await store.put('attempt', attempt.id, attempt, stamp(now));
  await store.put('review', rid, { id: rid, ...next }, stamp(now));
  emitChange();
  return match;
}

export async function saveNote(note: Note, title: string, body: string) {
  const store = await getStore();
  const now = stamp();
  const next: Note = { ...note, title: title.trim().slice(0, 120) || note.title, body: body.slice(0, 40000), updated_at: now };
  await store.put('note', note.id, next, now);
  emitChange();
  return next;
}
