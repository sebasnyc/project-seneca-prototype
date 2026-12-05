// FSRS (Free Spaced Repetition Scheduler) implementation with per-card review history,
// daily review queue, and weak-topic analytics.

export type FSRSRating = 1 | 2 | 3 | 4; // 1=Again, 2=Hard, 3=Good, 4=Easy
export type FSRSStateName = 'new' | 'learning' | 'review' | 'relearning';

export interface FSRSCardState {
  question_id: string;
  quiz_id: string;
  state: FSRSStateName;
  stability: number;
  difficulty: number;
  elapsed_days: number;
  scheduled_days: number;
  reps: number;
  lapses: number;
  due: string;
  last_review: string | null;
  updated_at: string;
}

export interface FSRSReviewEntry {
  id: string;
  question_id: string;
  quiz_id: string;
  rating: FSRSRating;
  correct: boolean;
  user_answer: string;
  elapsed_ms?: number;
  reviewed_at: string;
  device: string;
  client_op_id: string;
}

export interface FSRSParams {
  requestRetention: number;
  maximumInterval: number;
  weights: readonly number[];
}

// Default FSRS-4.5 weights
export const DEFAULT_FSRS_PARAMS: FSRSParams = {
  requestRetention: 0.9,
  maximumInterval: 36500,
  weights: [
    0.4872, 1.4003, 3.7145, 13.8206, 5.1618, 1.2298, 0.8975, 0.031,
    1.6474, 0.1367, 1.0461, 2.1072, 0.0793, 0.3246, 1.587, 0.2272, 2.8755,
  ],
};

const DAY_MS = 86_400_000;
const FSRS_FACTOR = 19 / 81;
const FSRS_DECAY = -0.5;

const clamp = (v: number, lo: number, hi: number) => Math.max(lo, Math.min(hi, v));

export function createInitialCardState(
  questionId: string,
  quizId: string,
  now = new Date(),
): FSRSCardState {
  const iso = now.toISOString();
  return {
    question_id: questionId,
    quiz_id: quizId,
    state: 'new',
    stability: 0,
    difficulty: 5.0,
    elapsed_days: 0,
    scheduled_days: 0,
    reps: 0,
    lapses: 0,
    due: iso,
    last_review: null,
    updated_at: iso,
  };
}

export function forgettingCurve(elapsedDays: number, stability: number): number {
  if (stability <= 0) return 0;
  return Math.pow(1 + (FSRS_FACTOR * Math.max(0, elapsedDays)) / stability, FSRS_DECAY);
}

export function cardRetrievability(card: Pick<FSRSCardState, 'state' | 'stability' | 'last_review'>, now = new Date()): number {
  if (card.state === 'new' || !card.last_review || card.stability <= 0) return 0;
  const elapsed = Math.max(0, (now.getTime() - Date.parse(card.last_review)) / DAY_MS);
  return forgettingCurve(elapsed, card.stability);
}

function initDifficulty(rating: FSRSRating, w: readonly number[]): number {
  return clamp(w[4] - (rating - 3) * w[5], 1, 10);
}

function initStability(rating: FSRSRating, w: readonly number[]): number {
  return Math.max(0.1, w[rating - 1]);
}

function nextDifficulty(d: number, rating: FSRSRating, w: readonly number[]): number {
  const next = d - w[6] * (rating - 3);
  return clamp(w[7] * initDifficulty(3, w) + (1 - w[7]) * next, 1, 10);
}

function nextRecallStability(d: number, s: number, r: number, rating: FSRSRating, w: readonly number[]): number {
  const hardPenalty = rating === 2 ? w[15] : 1;
  const easyBonus = rating === 4 ? w[16] : 1;
  const growth = Math.exp(w[8]) * (11 - d) * Math.pow(s, -w[9]) * (Math.exp((1 - r) * w[10]) - 1) * hardPenalty * easyBonus;
  return Math.max(0.1, s * (1 + growth));
}

function nextForgetStability(d: number, s: number, r: number, w: readonly number[]): number {
  return Math.max(0.1, w[11] * Math.pow(d, -w[12]) * (Math.pow(s + 1, w[13]) - 1) * Math.exp((1 - r) * w[14]));
}

function nextIntervalDays(stability: number, params: FSRSParams): number {
  const raw = (stability / FSRS_FACTOR) * (Math.pow(params.requestRetention, 1 / FSRS_DECAY) - 1);
  return clamp(Math.round(raw), 1, params.maximumInterval);
}

export function scheduleFSRS(
  previous: FSRSCardState,
  rating: FSRSRating,
  now = new Date(),
  params: FSRSParams = DEFAULT_FSRS_PARAMS,
): FSRSCardState {
  const w = params.weights;
  const lastMs = previous.last_review ? Date.parse(previous.last_review) : NaN;
  const elapsedDays = Number.isFinite(lastMs) ? Math.max(0, Math.floor((now.getTime() - lastMs) / DAY_MS)) : 0;

  let nextStability: number;
  let nextDiff: number;
  let nextState: FSRSStateName;
  let scheduledDays: number;
  let lapses = previous.lapses;

  if (previous.state === 'new' || previous.reps === 0 || previous.stability <= 0) {
    nextDiff = initDifficulty(rating, w);
    nextStability = initStability(rating, w);
    if (rating === 1) {
      nextState = 'learning';
      scheduledDays = 0;
      lapses += 1;
    } else if (rating === 2) {
      nextState = 'learning';
      scheduledDays = 1;
    } else {
      nextState = 'review';
      scheduledDays = nextIntervalDays(nextStability, params);
    }
  } else {
    const r = forgettingCurve(elapsedDays, previous.stability);
    nextDiff = nextDifficulty(previous.difficulty, rating, w);
    if (rating === 1) {
      nextStability = nextForgetStability(nextDiff, previous.stability, r, w);
      nextState = 'relearning';
      scheduledDays = 0;
      lapses += 1;
    } else {
      nextStability = nextRecallStability(nextDiff, previous.stability, r, rating, w);
      nextState = 'review';
      scheduledDays = Math.max(rating === 2 ? 1 : 1, nextIntervalDays(nextStability, params));
    }
  }

  // Learning / relearning rating 1 becomes due in 10 minutes so it can be re-checked today; otherwise scheduledDays ahead.
  const dueMs = scheduledDays === 0 ? now.getTime() + 10 * 60_000 : now.getTime() + scheduledDays * DAY_MS;
  const nowIso = now.toISOString();

  return {
    question_id: previous.question_id,
    quiz_id: previous.quiz_id,
    state: nextState,
    stability: Number(nextStability.toFixed(4)),
    difficulty: Number(nextDiff.toFixed(4)),
    elapsed_days: elapsedDays,
    scheduled_days: scheduledDays,
    reps: previous.reps + 1,
    lapses,
    due: new Date(dueMs).toISOString(),
    last_review: nowIso,
    updated_at: nowIso,
  };
}

export interface QuizQuestionRef {
  id: string;
  quiz_id: string;
  topic: string;
  difficulty: number;
  question: string;
}

export interface DailyQueueItem {
  question_id: string;
  quiz_id: string;
  topic: string;
  question: string;
  state: FSRSStateName;
  due: string;
  retrievability: number;
  is_new: boolean;
}

export function dailyQuizQueue(
  questions: QuizQuestionRef[],
  statesByQuestionId: Record<string, FSRSCardState | undefined>,
  now = new Date(),
  limit = 20,
): DailyQueueItem[] {
  const dueItems: DailyQueueItem[] = [];
  for (const q of questions) {
    const st = statesByQuestionId[q.id] ?? createInitialCardState(q.id, q.quiz_id, now);
    const dueTime = Date.parse(st.due);
    if (Number.isFinite(dueTime) && dueTime > now.getTime()) continue;
    dueItems.push({
      question_id: q.id,
      quiz_id: q.quiz_id,
      topic: q.topic,
      question: q.question,
      state: st.state,
      due: st.due,
      retrievability: cardRetrievability(st, now),
      is_new: st.state === 'new',
    });
  }

  // Due reviews (lowest retrievability / most overdue first) before new cards.
  dueItems.sort((a, b) => {
    if (a.is_new !== b.is_new) return Number(a.is_new) - Number(b.is_new);
    if (!a.is_new && Math.abs(a.retrievability - b.retrievability) > 0.01) {
      return a.retrievability - b.retrievability;
    }
    return Date.parse(a.due) - Date.parse(b.due);
  });

  return dueItems.slice(0, Math.max(1, limit));
}

export interface WeakTopicSummary {
  topic: string;
  questionCount: number;
  attempts: number;
  correctCount: number;
  accuracy: number;
  totalLapses: number;
  avgDifficulty: number;
  avgRetrievability: number;
  weaknessScore: number; // Higher = weaker, needs practice first
}

export function computeWeakTopics(
  questions: QuizQuestionRef[],
  statesByQuestionId: Record<string, FSRSCardState | undefined>,
  reviews: Pick<FSRSReviewEntry, 'question_id' | 'correct'>[],
  now = new Date(),
): WeakTopicSummary[] {
  const byTopic = new Map<string, {
    qIds: Set<string>;
    attempts: number;
    correct: number;
    lapses: number;
    diffSum: number;
    diffCount: number;
    retSum: number;
    retCount: number;
  }>();

  const qToTopic = new Map<string, string>();
  for (const q of questions) {
    const topic = q.topic.trim() || 'General';
    qToTopic.set(q.id, topic);
    let bucket = byTopic.get(topic);
    if (!bucket) {
      bucket = { qIds: new Set(), attempts: 0, correct: 0, lapses: 0, diffSum: 0, diffCount: 0, retSum: 0, retCount: 0 };
      byTopic.set(topic, bucket);
    }
    bucket.qIds.add(q.id);
    const st = statesByQuestionId[q.id];
    if (st) {
      bucket.lapses += st.lapses;
      bucket.diffSum += st.difficulty;
      bucket.diffCount += 1;
      if (st.state !== 'new') {
        bucket.retSum += cardRetrievability(st, now);
        bucket.retCount += 1;
      }
    }
  }

  for (const r of reviews) {
    const topic = qToTopic.get(r.question_id);
    if (!topic) continue;
    const bucket = byTopic.get(topic);
    if (!bucket) continue;
    bucket.attempts += 1;
    if (r.correct) bucket.correct += 1;
  }

  const summaries: WeakTopicSummary[] = [];
  for (const [topic, b] of byTopic.entries()) {
    const accuracy = b.attempts > 0 ? b.correct / b.attempts : 0.5;
    const avgDifficulty = b.diffCount > 0 ? b.diffSum / b.diffCount : 5.0;
    const avgRetrievability = b.retCount > 0 ? b.retSum / b.retCount : 0;
    const errorRate = b.attempts > 0 ? 1 - accuracy : 0.35;
    const weaknessScore = Number(
      (errorRate * 50 + b.lapses * 12 + (avgDifficulty / 10) * 20 + (1 - avgRetrievability) * 18).toFixed(2),
    );
    summaries.push({
      topic,
      questionCount: b.qIds.size,
      attempts: b.attempts,
      correctCount: b.correct,
      accuracy: Number(accuracy.toFixed(4)),
      totalLapses: b.lapses,
      avgDifficulty: Number(avgDifficulty.toFixed(2)),
      avgRetrievability: Number(avgRetrievability.toFixed(4)),
      weaknessScore,
    });
  }

  summaries.sort((a, b) => b.weaknessScore - a.weaknessScore || a.accuracy - b.accuracy || a.topic.localeCompare(b.topic));
  return summaries;
}
