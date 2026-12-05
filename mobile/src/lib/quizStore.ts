import * as SQLite from 'expo-sqlite';
import { useEffect, useState } from 'react';
import {
  OfflineQuizStore,
  type DailyQueueItem,
  type FSRSCardState,
  type FSRSRating,
  type FSRSReviewEntry,
  type QuizBundle,
  type QuizQuestion,
  type QuizRecord,
  type QuizReviewTransport,
  type Sql,
  type WeakTopicSummary,
} from '@seneca/core';
import { SUPABASE_ANON_KEY, SUPABASE_URL, configured } from './config';
import { emitChange, onChange } from './db';
import { accessToken } from './supabase';
import { snapshot, type Snapshot } from './study';
import { getStatus, watchStatus, type SyncStatus } from './sync';

export function useSnapshot(): Snapshot | null {
  const [snap, setSnap] = useState<Snapshot | null>(null);
  useEffect(() => {
    let live = true;
    const refresh = () => {
      snapshot()
        .then(next => {
          if (live) setSnap(next);
        })
        .catch(() => {});
    };
    refresh();
    const off = onChange(refresh);
    return () => {
      live = false;
      off();
    };
  }, []);
  return snap;
}

export function useSyncStatus(): SyncStatus {
  const [status, setStatus] = useState<SyncStatus>(() => getStatus());
  useEffect(() => watchStatus(setStatus), []);
  return status;
}

let storePromise: Promise<OfflineQuizStore> | null = null;

function sqlAdapter(db: SQLite.SQLiteDatabase): Sql {
  return {
    async run(sql, params = []) {
      await db.runAsync(sql, params as SQLite.SQLiteBindParams);
    },
    async all(sql, params = []) {
      return (await db.getAllAsync(sql, params as SQLite.SQLiteBindParams)) as any;
    },
  };
}

export function getQuizStore(): Promise<OfflineQuizStore> {
  if (!storePromise) {
    storePromise = (async () => {
      const db = await SQLite.openDatabaseAsync('seneca.db');
      await db.execAsync('PRAGMA journal_mode = WAL;');
      const s = new OfflineQuizStore(sqlAdapter(db));
      await s.init();
      return s;
    })();
  }
  return storePromise;
}

async function restReq<T>(path: string, init: RequestInit = {}): Promise<T> {
  if (!configured()) throw new Error('Cloud sync is not configured.');
  const token = await accessToken();
  if (!token) throw new Error('Sign in to sync quizzes.');
  const res = await fetch(`${SUPABASE_URL.replace(/\/$/, '')}${path}`, {
    ...init,
    headers: {
      apikey: SUPABASE_ANON_KEY,
      Authorization: `Bearer ${token}`,
      'Content-Type': 'application/json',
      ...(init.headers ?? {}),
    },
  });
  const text = await res.text();
  if (!res.ok) {
    let msg = text.slice(0, 220);
    try {
      const parsed = JSON.parse(text);
      msg = parsed.error || parsed.message || msg;
    } catch {}
    throw new Error(`Quiz server returned ${res.status}: ${msg}`);
  }
  return (text ? JSON.parse(text) : null) as T;
}

export const mobileQuizTransport: QuizReviewTransport = {
  async pullQuizzes() {
    const [quizzes, questions, states, reviews] = await Promise.all([
      restReq<QuizRecord[]>('/rest/v1/quizzes?select=id,title,content_hash,source_note_ids,source_chunks,provider,model,created_at&order=created_at.desc&limit=50'),
      restReq<QuizQuestion[]>('/rest/v1/quiz_questions?select=id,quiz_id,position,source_note_ids,source_chunk_id,citation_quote,type,question,options,answer,explanation,difficulty,topic&order=position.asc&limit=500'),
      restReq<FSRSCardState[]>('/rest/v1/quiz_card_states?select=question_id,quiz_id,state,stability,difficulty,elapsed_days,scheduled_days,reps,lapses,due,last_review,updated_at&limit=500'),
      restReq<FSRSReviewEntry[]>('/rest/v1/quiz_reviews?select=id,question_id,quiz_id,rating,correct,user_answer,elapsed_ms,reviewed_at,device,client_op_id&order=reviewed_at.desc&limit=1000'),
    ]);
    return {
      quizzes: quizzes ?? [],
      questions: questions ?? [],
      states: states ?? [],
      reviews: reviews ?? [],
    };
  },

  async pushReviews(payload) {
    const res = await restReq<{ synced_reviews: number; updated_states: number }>(
      '/rest/v1/rpc/seneca_sync_quiz_reviews',
      {
        method: 'POST',
        body: JSON.stringify({ p_reviews: payload.reviews, p_states: payload.states }),
      },
    );
    return res ?? { synced_reviews: 0, updated_states: 0 };
  },
};

export interface GenerateQuizInput {
  title?: string;
  note_ids?: string[];
  notes?: Array<{ id: string; title: string; body: string }>;
  raw_text?: string;
  question_count?: number;
  topics_focus?: string[];
}

export async function generateServerQuiz(input: GenerateQuizInput): Promise<QuizBundle & { cached?: boolean }> {
  const payload = await restReq<{
    quiz: QuizRecord;
    questions: QuizQuestion[];
    cached?: boolean;
  }>('/functions/v1/generate-quiz', {
    method: 'POST',
    body: JSON.stringify(input),
  });

  const store = await getQuizStore();
  const bundle: QuizBundle = { quiz: payload.quiz, questions: payload.questions };
  await store.saveQuizBundle(bundle);
  emitChange();
  return { ...bundle, cached: Boolean(payload.cached) };
}

export async function recordQuizAnswerOffline(
  question: QuizQuestion,
  userAnswer: string,
  rating?: FSRSRating,
  elapsedMs?: number,
) {
  const store = await getQuizStore();
  const result = await store.recordOfflineAnswer(question, userAnswer, {
    rating,
    elapsedMs,
    device: 'mobile',
  });
  emitChange();
  return result;
}

export async function syncQuizzesNow(): Promise<{
  pushedReviews: number;
  updatedStates: number;
  pulledQuizzes: number;
} | null> {
  if (!configured() || !(await accessToken())) return null;
  const store = await getQuizStore();
  const summary = await store.sync(mobileQuizTransport);
  emitChange();
  return summary;
}

export interface QuizDashboardSnapshot {
  quizzes: QuizRecord[];
  questions: QuizQuestion[];
  states: Record<string, FSRSCardState>;
  reviews: FSRSReviewEntry[];
  dailyQueue: DailyQueueItem[];
  weakTopics: WeakTopicSummary[];
  pendingSync: number;
}

export async function loadQuizDashboard(queueLimit = 20): Promise<QuizDashboardSnapshot> {
  const store = await getQuizStore();
  const [quizzes, questions, states, reviews, dailyQueue, weakTopics, pendingSync] = await Promise.all([
    store.listQuizzes(),
    store.listQuestions(),
    store.listCardStates(),
    store.listReviews(),
    store.getDailyQueue(new Date(), queueLimit),
    store.getWeakTopics(new Date()),
    store.pendingSyncCount(),
  ]);
  return { quizzes, questions, states, reviews, dailyQueue, weakTopics, pendingSync };
}

export function useQuizDashboard(queueLimit = 20): QuizDashboardSnapshot | null {
  const [snap, setSnap] = useState<QuizDashboardSnapshot | null>(null);
  useEffect(() => {
    let live = true;
    const refresh = () => {
      loadQuizDashboard(queueLimit)
        .then(next => {
          if (live) setSnap(next);
        })
        .catch(() => {});
    };
    refresh();
    const off = onChange(refresh);
    return () => {
      live = false;
      off();
    };
  }, [queueLimit]);
  return snap;
}
