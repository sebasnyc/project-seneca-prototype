// Supabase Edge Function: generate-quiz
// Server-side text extraction + grounded LLM quiz generation + cost controls (private per user).

import { createClient } from 'https://esm.sh/@supabase/supabase-js@2';
import {
  chunkText,
  computeQuizContentHash,
  extractSourceText,
  type SourceChunk,
  type SourceInput,
} from '../_shared/extract.ts';
import { createProviderFromEnv, DEFAULT_QUIZ_MODEL } from '../_shared/provider.ts';
import { generateValidatedQuiz, type QuizQuestionType } from '../_shared/schema.ts';
import {
  DEFAULT_DAILY_QUIZ_CAP,
  enforceDailyCap,
  findCachedQuiz,
  logTokenUsage,
} from '../_shared/cost.ts';

const ALLOWED_TYPES: QuizQuestionType[] = ['mcq', 'short', 'cloze', 'true_false'];

const corsHeaders = {
  'Access-Control-Allow-Origin': '*',
  'Access-Control-Allow-Headers': 'authorization, x-client-info, apikey, content-type',
  'Access-Control-Allow-Methods': 'POST, OPTIONS',
};

function jsonResponse(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { ...corsHeaders, 'Content-Type': 'application/json' },
  });
}

Deno.serve(async (req: Request) => {
  if (req.method === 'OPTIONS') return new Response('ok', { headers: corsHeaders });
  if (req.method !== 'POST') return jsonResponse({ error: 'Method not allowed' }, 405);

  const supabaseUrl = Deno.env.get('SUPABASE_URL') ?? '';
  const anonKey = Deno.env.get('SUPABASE_ANON_KEY') ?? '';
  const serviceRoleKey = Deno.env.get('SUPABASE_SERVICE_ROLE_KEY') ?? '';
  if (!supabaseUrl || !anonKey || !serviceRoleKey) {
    return jsonResponse({ error: 'Supabase environment not configured' }, 500);
  }

  const authHeader = req.headers.get('Authorization') ?? '';
  if (!authHeader.startsWith('Bearer ')) {
    return jsonResponse({ error: 'Authentication required' }, 401);
  }

  const userClient = createClient(supabaseUrl, anonKey, {
    global: { headers: { Authorization: authHeader } },
  });
  const { data: authData, error: authErr } = await userClient.auth.getUser();
  if (authErr || !authData?.user) {
    return jsonResponse({ error: 'Invalid or expired session' }, 401);
  }
  const userId = authData.user.id;
  const admin = createClient(supabaseUrl, serviceRoleKey);

  let body: Record<string, unknown>;
  try {
    body = await req.json();
  } catch {
    return jsonResponse({ error: 'Invalid JSON request body' }, 400);
  }

  const noteIds = Array.isArray(body.note_ids)
    ? body.note_ids.filter((x): x is string => typeof x === 'string' && x.trim().length > 0).slice(0, 12)
    : [];
  const rawUploads = Array.isArray(body.uploads) ? (body.uploads as SourceInput[]).slice(0, 6) : [];
  const count = Math.max(1, Math.min(20, Number(body.count ?? 6) || 6));
  const requestedTypes = Array.isArray(body.types)
    ? body.types.filter((t): t is QuizQuestionType => ALLOWED_TYPES.includes(t as QuizQuestionType))
    : ALLOWED_TYPES;
  const types = requestedTypes.length ? requestedTypes : ALLOWED_TYPES;
  const focusTopic = typeof body.focus_topic === 'string' ? body.focus_topic.trim().slice(0, 120) : '';

  const sources: SourceInput[] = [];

  // Load user-owned notes from study_items when note_ids are provided.
  if (noteIds.length > 0) {
    const uuidNotes = noteIds.filter(id => /^[0-9a-f-]{36}$/i.test(id));
    if (uuidNotes.length > 0) {
      const { data: rows, error: noteErr } = await admin
        .from('study_items')
        .select('id, data')
        .eq('user_id', userId)
        .eq('kind', 'note')
        .is('deleted_at', null)
        .in('id', uuidNotes);
      if (noteErr) return jsonResponse({ error: 'Failed to load selected notes' }, 500);
      for (const row of rows ?? []) {
        const title = String(row.data?.title ?? 'Untitled note');
        const text = String(row.data?.body ?? '');
        if (text.trim()) {
          sources.push({ id: row.id, title, kind: 'note', text: `${title}\n\n${text}` });
        }
      }
    }
  }

  for (let i = 0; i < rawUploads.length; i++) {
    const u = rawUploads[i];
    if (!u || typeof u !== 'object') continue;
    sources.push({
      id: typeof u.id === 'string' && u.id.trim() ? u.id.trim() : `upload-${i + 1}`,
      title: typeof u.title === 'string' && u.title.trim() ? u.title.trim().slice(0, 120) : `Upload ${i + 1}`,
      kind: ['note', 'pdf', 'slides', 'text'].includes(u.kind) ? u.kind : 'text',
      text: typeof u.text === 'string' ? u.text : undefined,
      contentBase64: typeof u.contentBase64 === 'string' ? u.contentBase64 : undefined,
    });
  }

  if (sources.length === 0) {
    return jsonResponse({ error: 'Provide at least one note or uploaded file (PDF, slides, text).' }, 400);
  }

  // Server-side text extraction and chunking
  const extracted: Array<{ id: string; title: string; text: string }> = [];
  const allChunks: SourceChunk[] = [];
  try {
    for (const src of sources) {
      const text = await extractSourceText(src);
      extracted.push({ id: src.id, title: src.title, text });
      allChunks.push(...chunkText(src.id, src.title, text));
    }
  } catch (err) {
    return jsonResponse({ error: (err as Error).message }, 400);
  }

  if (allChunks.length === 0) {
    return jsonResponse({ error: 'No extractable text found in supplied sources.' }, 400);
  }

  const modelName = Deno.env.get('SENECA_QUIZ_MODEL') || DEFAULT_QUIZ_MODEL;
  const contentHash = await computeQuizContentHash(extracted, {
    count,
    types,
    focusTopic,
    model: modelName,
  });

  // 1) Content-hash cache check (same notes/content = no regen, zero quota used)
  const cached = await findCachedQuiz(admin, userId, contentHash);
  if (cached) {
    await logTokenUsage(admin, {
      userId,
      quizId: cached.quiz.id,
      contentHash,
      provider: cached.quiz.provider,
      model: cached.quiz.model,
      promptTokens: 0,
      completionTokens: 0,
      totalTokens: 0,
      cached: true,
    });
    return jsonResponse({
      cached: true,
      quiz: cached.quiz,
      questions: cached.questions,
      source_chunks: cached.quiz.source_chunks,
    });
  }

  // 2) Per-user daily generation cap
  const dailyCap = Math.max(1, Number(Deno.env.get('SENECA_DAILY_QUIZ_CAP') ?? DEFAULT_DAILY_QUIZ_CAP) || DEFAULT_DAILY_QUIZ_CAP);
  const quota = await enforceDailyCap(admin, userId, dailyCap);
  if (!quota.allowed) {
    return jsonResponse(
      { error: `Daily quiz generation limit reached (${quota.used}/${quota.cap}). Try again tomorrow.`, quota },
      429,
    );
  }

  // 3) Generate via swappable server-side LLM provider (retry once on invalid/ungrounded, then drop)
  let provider;
  try {
    provider = createProviderFromEnv(Deno.env.toObject());
  } catch (err) {
    return jsonResponse({ error: (err as Error).message }, 500);
  }

  let outcome;
  try {
    outcome = await generateValidatedQuiz(provider, allChunks.slice(0, 18), {
      count,
      types,
      focusTopic,
    });
  } catch (err) {
    return jsonResponse({ error: `Quiz generation failed: ${(err as Error).message}` }, 502);
  }

  if (outcome.questions.length === 0) {
    await logTokenUsage(admin, {
      userId,
      quizId: null,
      contentHash,
      provider: outcome.provider,
      model: outcome.model,
      promptTokens: outcome.usage.promptTokens,
      completionTokens: outcome.usage.completionTokens,
      totalTokens: outcome.usage.totalTokens,
      cached: false,
    });
    return jsonResponse({
      error: 'No valid, grounded questions could be generated from the provided content.',
      dropped_reasons: outcome.droppedReasons,
    }, 422);
  }

  const quizTitle = typeof body.title === 'string' && body.title.trim()
    ? body.title.trim().slice(0, 160)
    : outcome.title;

  const { data: insertedQuiz, error: insQuizErr } = await admin
    .from('quizzes')
    .insert({
      user_id: userId,
      title: quizTitle,
      content_hash: contentHash,
      source_note_ids: extracted.map(s => s.id),
      source_chunks: allChunks,
      provider: outcome.provider,
      model: outcome.model,
    })
    .select('id, title, content_hash, source_note_ids, source_chunks, provider, model, created_at')
    .single();

  if (insQuizErr || !insertedQuiz) {
    return jsonResponse({ error: 'Failed to store generated quiz' }, 500);
  }

  const questionRows = outcome.questions.map((q, position) => ({
    id: q.id,
    quiz_id: insertedQuiz.id,
    user_id: userId,
    position,
    source_note_ids: q.source_note_ids,
    source_chunk_id: q.source_chunk_id,
    citation_quote: q.citation_quote,
    type: q.type,
    question: q.question,
    options: q.options,
    answer: q.answer,
    explanation: q.explanation,
    difficulty: q.difficulty,
    topic: q.topic,
  }));

  const { error: insQErr } = await admin.from('quiz_questions').insert(questionRows);
  if (insQErr) {
    return jsonResponse({ error: 'Failed to store quiz questions' }, 500);
  }

  const nowIso = new Date().toISOString();
  const stateRows = outcome.questions.map(q => ({
    user_id: userId,
    question_id: q.id,
    quiz_id: insertedQuiz.id,
    state: 'new',
    stability: 0,
    difficulty: 5.0,
    elapsed_days: 0,
    scheduled_days: 0,
    reps: 0,
    lapses: 0,
    due: nowIso,
    last_review: null,
    updated_at: nowIso,
  }));
  await admin.from('quiz_card_states').insert(stateRows);

  await logTokenUsage(admin, {
    userId,
    quizId: insertedQuiz.id,
    contentHash,
    provider: outcome.provider,
    model: outcome.model,
    promptTokens: outcome.usage.promptTokens,
    completionTokens: outcome.usage.completionTokens,
    totalTokens: outcome.usage.totalTokens,
    cached: false,
  });

  return jsonResponse({
    cached: false,
    retried: outcome.retried,
    dropped_count: outcome.droppedReasons.length,
    quota,
    usage: outcome.usage,
    quiz: insertedQuiz,
    questions: questionRows,
    source_chunks: allChunks,
  });
});
