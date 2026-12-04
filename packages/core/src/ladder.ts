// Port of seneca_desktop/daily_core.py schedule() and review_queue(). Shared vectors keep them identical.
import type { Attempt, Deck, QuizItem, CardItem } from './records.gen.ts';

export const INTERVALS = [1, 3, 7, 14, 30];
export interface ReviewState { step: number; due: string; last: string; }

const DAY = 86400000;
// Matches Python datetime.isoformat() for UTC values with whole-second or millisecond precision.
export const iso = (d: Date) => d.toISOString().replace('.000Z', 'Z').replace(/(\.\d{3})Z$/, '$1000Z').replace('Z', '+00:00');

export function schedule(previous: Partial<ReviewState> | null | undefined, match: boolean, now = new Date(), easy = false): ReviewState {
  let step = previous?.step;
  if (typeof step !== 'number' || !Number.isInteger(step) || step < 0 || step > 6) step = 0;
  if (match) {
    step = Math.min(step + (easy ? 1 : 0), INTERVALS.length - 1);
    return { step: Math.min(step + 1, INTERVALS.length), due: iso(new Date(now.getTime() + INTERVALS[step] * DAY)), last: iso(now) };
  }
  // Tomorrow at local midnight, like datetime.combine(tomorrow, time.min).astimezone().
  const t = new Date(now.getFullYear(), now.getMonth(), now.getDate() + 1, 0, 0, 0, 0);
  return { step: 1, due: iso(t), last: iso(now) };
}

export interface QueueRow { deck: string; index: number; name: string; prompt: string; due: string | null; new: boolean; }

const localDay = (d: Date) => `${d.getFullYear()}-${d.getMonth()}-${d.getDate()}`;
const pyKey = (a: string, b: string) => (a < b ? -1 : a > b ? 1 : 0);

export function reviewQueue(decks: Deck[], reviews: Record<string, Partial<ReviewState>>, attempts: Pick<Attempt, 'deck' | 'item' | 'when'>[], now = new Date(), limit = 10): QueueRow[] {
  if (!Number.isInteger(limit) || limit < 1 || limit > 50) throw new Error('Choose 1–50 reviews.');
  const rows: QueueRow[] = [];
  for (const deck of decks) {
    deck.items.forEach((item, index) => {
      const saved = reviews[`${deck.id}:${index}`];
      let due: Date | null = null;
      if (saved?.due) { const d = new Date(saved.due); if (!isNaN(d.getTime())) due = d; }
      if (due && due > now) return;
      const prompt = (item as QuizItem).question ?? (item as CardItem).front ?? '';
      rows.push({ deck: deck.id, index, name: deck.name, prompt, due: due ? iso(due) : null, new: due === null });
    });
  }
  const today = localDay(now);
  const seen = new Set<string>();
  for (const a of attempts) { const d = new Date(a.when); if (!isNaN(d.getTime()) && localDay(d) === today) seen.add(`${a.deck}:${a.item}`); }
  let slots = Math.max(0, limit - seen.size);
  rows.sort((a, b) => Number(a.new) - Number(b.new) || pyKey(a.due ?? '', b.due ?? '') || pyKey(a.name, b.name) || a.index - b.index);
  const chosen: QueueRow[] = [];
  for (const row of rows) {
    if (!seen.has(`${row.deck}:${row.index}`)) { if (slots <= 0) continue; slots--; }
    chosen.push(row);
    if (chosen.length >= limit) break;
  }
  return chosen;
}

/** Same rule as Workspace.attempt(): quiz = chosen index equals answer; flashcards = Recall/Again. */
export function isMatch(deck: Deck, index: number, answer: number | boolean): boolean {
  const item = deck.items[index];
  if (deck.kind === 'quiz') {
    const q = item as QuizItem;
    if (typeof answer !== 'number' || answer < 0 || answer >= q.choices.length) throw new Error('Choose an answer.');
    return answer === q.answer;
  }
  if (typeof answer !== 'boolean') throw new Error('Record Recall or Again.');
  return answer;
}
