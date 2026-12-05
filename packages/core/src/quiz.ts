// Shared Quiz Engine types, answer grading, offline SQLite store, and sync transport.
import type { Sql } from './sync.ts';
import {
  createInitialCardState,
  dailyQuizQueue,
  scheduleFSRS,
  computeWeakTopics,
  type DailyQueueItem,
  type FSRSCardState,
  type FSRSRating,
  type FSRSReviewEntry,
  type WeakTopicSummary,
} from './fsrs.ts';

export type QuizQuestionType = 'mcq' | 'short' | 'cloze' | 'true_false';

export interface SourceChunk {
  chunk_id: string;
  source_id: string;
  source_title: string;
  text: string;
}

export interface QuizQuestion {
  id: string;
  quiz_id: string;
  position: number;
  source_note_ids: string[];
  source_chunk_id: string;
  citation_quote: string;
  type: QuizQuestionType;
  question: string;
  options: string[];
  answer: string;
  explanation: string;
  difficulty: 1 | 2 | 3 | 4 | 5;
  topic: string;
}

export interface QuizRecord {
  id: string;
  title: string;
  content_hash: string;
  source_note_ids: string[];
  source_chunks: SourceChunk[];
  provider: string;
  model: string;
  created_at: string;
}

export interface QuizBundle {
  quiz: QuizRecord;
  questions: QuizQuestion[];
  states?: FSRSCardState[];
}

export interface QuizReviewTransport {
  pullQuizzes(): Promise<{ quizzes: QuizRecord[]; questions: QuizQuestion[]; states: FSRSCardState[]; reviews: FSRSReviewEntry[] }>;
  pushReviews(payload: { reviews: FSRSReviewEntry[]; states: FSRSCardState[] }): Promise<{ synced_reviews: number; updated_states: number }>;
}

function normalizeAnswer(raw: string): string {
  return raw
    .trim()
    .toLowerCase()
    .replace(/^\$+|\$+$/g, '')
    .replace(/\\(?:text|mathrm)\{([^}]*)\}/g, '$1')
    .replace(/\s+/g, ' ');
}

export function gradeQuizAnswer(question: Pick<QuizQuestion, 'type' | 'answer' | 'options'>, userAnswer: string): boolean {
  const given = normalizeAnswer(userAnswer);
  const expected = normalizeAnswer(question.answer);
  if (!given) return false;

  if (question.type === 'true_false') {
    if (['t', 'true'].includes(given)) return expected === 'true';
    if (['f', 'false'].includes(given)) return expected === 'false';
    return given === expected;
  }

  if (question.type === 'mcq') {
    if (given === expected) return true;
    const idx = Number(given);
    if (Number.isInteger(idx) && idx >= 0 && idx < question.options.length) {
      return normalizeAnswer(question.options[idx]) === expected;
    }
    return false;
  }

  if (given === expected) return true;
  // Allow numeric equivalence (e.g., "0.5" vs ".5") or stripping trailing punctuation in short/cloze answers.
  const cleanGiven = given.replace(/[.,;!?]+$/, '');
  const cleanExpected = expected.replace(/[.,;!?]+$/, '');
  return cleanGiven === cleanExpected;
}

const QUIZ_SCHEMA = [
  `CREATE TABLE IF NOT EXISTS local_quizzes (
     id TEXT PRIMARY KEY,
     json TEXT NOT NULL,
     created_at TEXT NOT NULL
   )`,
  `CREATE TABLE IF NOT EXISTS local_quiz_questions (
     id TEXT PRIMARY KEY,
     quiz_id TEXT NOT NULL,
     position INTEGER NOT NULL,
     json TEXT NOT NULL
   )`,
  `CREATE TABLE IF NOT EXISTS local_quiz_states (
     question_id TEXT PRIMARY KEY,
     quiz_id TEXT NOT NULL,
     json TEXT NOT NULL,
     dirty INTEGER NOT NULL DEFAULT 0,
     updated_at TEXT NOT NULL
   )`,
  `CREATE TABLE IF NOT EXISTS local_quiz_reviews (
     id TEXT PRIMARY KEY,
     question_id TEXT NOT NULL,
     quiz_id TEXT NOT NULL,
     json TEXT NOT NULL,
     dirty INTEGER NOT NULL DEFAULT 1,
     reviewed_at TEXT NOT NULL
   )`,
];

export class OfflineQuizStore {
  constructor(private db: Sql) {}

  async init() {
    for (const s of QUIZ_SCHEMA) await this.db.run(s);
  }

  async saveQuizBundle(bundle: QuizBundle, now = new Date()): Promise<void> {
    await this.db.run(
      `INSERT INTO local_quizzes (id, json, created_at) VALUES (?, ?, ?)
       ON CONFLICT(id) DO UPDATE SET json = excluded.json`,
      [bundle.quiz.id, JSON.stringify(bundle.quiz), bundle.quiz.created_at],
    );
    for (const q of bundle.questions) {
      await this.db.run(
        `INSERT INTO local_quiz_questions (id, quiz_id, position, json) VALUES (?, ?, ?, ?)
         ON CONFLICT(id) DO UPDATE SET quiz_id = excluded.quiz_id, position = excluded.position, json = excluded.json`,
        [q.id, q.quiz_id || bundle.quiz.id, q.position ?? 0, JSON.stringify({ ...q, quiz_id: q.quiz_id || bundle.quiz.id })],
      );
      const existing = await this.db.all<{ question_id: string }>('SELECT question_id FROM local_quiz_states WHERE question_id = ?', [q.id]);
      if (existing.length === 0) {
        const provided = bundle.states?.find(s => s.question_id === q.id);
        const st = provided ?? createInitialCardState(q.id, bundle.quiz.id, now);
        await this.db.run(
          `INSERT INTO local_quiz_states (question_id, quiz_id, json, dirty, updated_at) VALUES (?, ?, ?, 0, ?)`,
          [q.id, bundle.quiz.id, JSON.stringify(st), st.updated_at],
        );
      }
    }
  }

  async listQuizzes(): Promise<QuizRecord[]> {
    const rows = await this.db.all<{ json: string }>('SELECT json FROM local_quizzes ORDER BY created_at DESC');
    return rows.map(r => JSON.parse(r.json) as QuizRecord);
  }

  async listQuestions(quizId?: string): Promise<QuizQuestion[]> {
    const rows = quizId
      ? await this.db.all<{ json: string }>('SELECT json FROM local_quiz_questions WHERE quiz_id = ? ORDER BY position ASC', [quizId])
      : await this.db.all<{ json: string }>('SELECT json FROM local_quiz_questions ORDER BY quiz_id, position ASC');
    return rows.map(r => JSON.parse(r.json) as QuizQuestion);
  }

  async listCardStates(): Promise<Record<string, FSRSCardState>> {
    const rows = await this.db.all<{ json: string }>('SELECT json FROM local_quiz_states');
    const out: Record<string, FSRSCardState> = {};
    for (const r of rows) {
      const st = JSON.parse(r.json) as FSRSCardState;
      out[st.question_id] = st;
    }
    return out;
  }

  async listReviews(questionId?: string): Promise<FSRSReviewEntry[]> {
    const rows = questionId
      ? await this.db.all<{ json: string }>('SELECT json FROM local_quiz_reviews WHERE question_id = ? ORDER BY reviewed_at DESC', [questionId])
      : await this.db.all<{ json: string }>('SELECT json FROM local_quiz_reviews ORDER BY reviewed_at DESC');
    return rows.map(r => JSON.parse(r.json) as FSRSReviewEntry);
  }

  async pendingSyncCount(): Promise<number> {
    const r1 = await this.db.all<{ n: number }>('SELECT COUNT(*) AS n FROM local_quiz_reviews WHERE dirty = 1');
    const r2 = await this.db.all<{ n: number }>('SELECT COUNT(*) AS n FROM local_quiz_states WHERE dirty = 1');
    return Number(r1[0]?.n ?? 0) + Number(r2[0]?.n ?? 0);
  }

  /** Plays & grades a card offline, updates FSRS state immediately, and queues review for sync. */
  async recordOfflineAnswer(
    question: QuizQuestion,
    userAnswer: string,
    opts?: { rating?: FSRSRating; elapsedMs?: number; now?: Date; device?: string },
  ): Promise<{ correct: boolean; state: FSRSCardState; review: FSRSReviewEntry }> {
    const now = opts?.now ?? new Date();
    const correct = gradeQuizAnswer(question, userAnswer);
    const rating: FSRSRating = opts?.rating ?? (correct ? 3 : 1);

    const stateRows = await this.db.all<{ json: string }>('SELECT json FROM local_quiz_states WHERE question_id = ?', [question.id]);
    const prev = stateRows[0] ? (JSON.parse(stateRows[0].json) as FSRSCardState) : createInitialCardState(question.id, question.quiz_id, now);
    const nextState = scheduleFSRS(prev, rating, now);

    const id = globalThis.crypto.randomUUID();
    const review: FSRSReviewEntry = {
      id,
      question_id: question.id,
      quiz_id: question.quiz_id,
      rating,
      correct,
      user_answer: userAnswer,
      elapsed_ms: opts?.elapsedMs,
      reviewed_at: now.toISOString(),
      device: opts?.device ?? 'mobile',
      client_op_id: id,
    };

    await this.db.run(
      `INSERT INTO local_quiz_states (question_id, quiz_id, json, dirty, updated_at) VALUES (?, ?, ?, 1, ?)
       ON CONFLICT(question_id) DO UPDATE SET json = excluded.json, dirty = 1, updated_at = excluded.updated_at`,
      [question.id, question.quiz_id, JSON.stringify(nextState), nextState.updated_at],
    );
    await this.db.run(
      `INSERT INTO local_quiz_reviews (id, question_id, quiz_id, json, dirty, reviewed_at) VALUES (?, ?, ?, ?, 1, ?)`,
      [review.id, review.question_id, review.quiz_id, JSON.stringify(review), review.reviewed_at],
    );

    return { correct, state: nextState, review };
  }

  async getDailyQueue(now = new Date(), limit = 20): Promise<DailyQueueItem[]> {
    const [questions, states] = await Promise.all([this.listQuestions(), this.listCardStates()]);
    return dailyQuizQueue(questions, states, now, limit);
  }

  async getWeakTopics(now = new Date()): Promise<WeakTopicSummary[]> {
    const [questions, states, reviews] = await Promise.all([
      this.listQuestions(),
      this.listCardStates(),
      this.listReviews(),
    ]);
    return computeWeakTopics(questions, states, reviews, now);
  }

  /** Pushes offline reviews/states first, then pulls remote updates without clobbering newer dirty local states. */
  async sync(transport: QuizReviewTransport): Promise<{ pushedReviews: number; updatedStates: number; pulledQuizzes: number }> {
    const dirtyReviewRows = await this.db.all<{ json: string }>('SELECT json FROM local_quiz_reviews WHERE dirty = 1 ORDER BY reviewed_at ASC');
    const dirtyStateRows = await this.db.all<{ json: string }>('SELECT json FROM local_quiz_states WHERE dirty = 1');
    const reviews = dirtyReviewRows.map(r => JSON.parse(r.json) as FSRSReviewEntry);
    const states = dirtyStateRows.map(r => JSON.parse(r.json) as FSRSCardState);

    let pushedReviews = 0;
    let updatedStates = 0;
    if (reviews.length > 0 || states.length > 0) {
      const res = await transport.pushReviews({ reviews, states });
      pushedReviews = res.synced_reviews;
      updatedStates = res.updated_states;
      for (const r of reviews) {
        await this.db.run('UPDATE local_quiz_reviews SET dirty = 0 WHERE id = ?', [r.id]);
      }
      for (const s of states) {
        await this.db.run('UPDATE local_quiz_states SET dirty = 0 WHERE question_id = ? AND updated_at = ?', [s.question_id, s.updated_at]);
      }
    }

    const remote = await transport.pullQuizzes();
    for (const qz of remote.quizzes) {
      await this.db.run(
        `INSERT INTO local_quizzes (id, json, created_at) VALUES (?, ?, ?)
         ON CONFLICT(id) DO UPDATE SET json = excluded.json`,
        [qz.id, JSON.stringify(qz), qz.created_at],
      );
    }
    for (const q of remote.questions) {
      await this.db.run(
        `INSERT INTO local_quiz_questions (id, quiz_id, position, json) VALUES (?, ?, ?, ?)
         ON CONFLICT(id) DO UPDATE SET json = excluded.json`,
        [q.id, q.quiz_id, q.position ?? 0, JSON.stringify(q)],
      );
    }
    for (const st of remote.states) {
      const local = await this.db.all<{ dirty: number; updated_at: string }>(
        'SELECT dirty, updated_at FROM local_quiz_states WHERE question_id = ?',
        [st.question_id],
      );
      if (local[0] && (local[0].dirty === 1 || Date.parse(local[0].updated_at) >= Date.parse(st.updated_at))) {
        continue;
      }
      await this.db.run(
        `INSERT INTO local_quiz_states (question_id, quiz_id, json, dirty, updated_at) VALUES (?, ?, ?, 0, ?)
         ON CONFLICT(question_id) DO UPDATE SET json = excluded.json, dirty = 0, updated_at = excluded.updated_at`,
        [st.question_id, st.quiz_id, JSON.stringify(st), st.updated_at],
      );
    }
    for (const rev of remote.reviews) {
      await this.db.run(
        `INSERT INTO local_quiz_reviews (id, question_id, quiz_id, json, dirty, reviewed_at) VALUES (?, ?, ?, ?, 0, ?)
         ON CONFLICT(id) DO NOTHING`,
        [rev.id, rev.question_id, rev.quiz_id, JSON.stringify(rev), rev.reviewed_at],
      );
    }

    return { pushedReviews, updatedStates, pulledQuizzes: remote.quizzes.length };
  }
}
