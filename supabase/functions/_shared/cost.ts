// Cost controls: content-hash cache lookup, per-user daily generation cap, and per-user token logging.

export interface AdminClientLike {
  from(table: string): any;
  rpc(fn: string, args: Record<string, unknown>): Promise<{ data: any; error: any }>;
}

export const DEFAULT_DAILY_QUIZ_CAP = 20;

export async function findCachedQuiz(admin: AdminClientLike, userId: string, contentHash: string) {
  const { data: quiz, error } = await admin
    .from('quizzes')
    .select('id, title, content_hash, source_note_ids, source_chunks, provider, model, created_at')
    .eq('user_id', userId)
    .eq('content_hash', contentHash)
    .is('deleted_at', null)
    .maybeSingle();

  if (error || !quiz) return null;

  const { data: questions, error: qErr } = await admin
    .from('quiz_questions')
    .select('id, source_note_ids, source_chunk_id, citation_quote, type, question, options, answer, explanation, difficulty, topic, position')
    .eq('user_id', userId)
    .eq('quiz_id', quiz.id)
    .order('position', { ascending: true });

  if (qErr || !questions?.length) return null;
  return { quiz, questions };
}

export async function enforceDailyCap(
  admin: AdminClientLike,
  userId: string,
  cap = DEFAULT_DAILY_QUIZ_CAP,
): Promise<{ allowed: boolean; used: number; cap: number }> {
  const { data, error } = await admin.rpc('seneca_consume_quiz_quota', {
    target_user: userId,
    cap,
  });
  if (error || !data) {
    throw new Error(`Daily quota check failed: ${error?.message ?? 'unknown error'}`);
  }
  return {
    allowed: Boolean(data.allowed),
    used: Number(data.used ?? 0),
    cap: Number(data.cap ?? cap),
  };
}

export async function logTokenUsage(
  admin: AdminClientLike,
  entry: {
    userId: string;
    quizId: string | null;
    contentHash: string;
    provider: string;
    model: string;
    promptTokens: number;
    completionTokens: number;
    totalTokens: number;
    cached: boolean;
  },
) {
  const { error } = await admin.from('quiz_token_logs').insert({
    user_id: entry.userId,
    quiz_id: entry.quizId,
    content_hash: entry.contentHash,
    provider: entry.provider,
    model: entry.model,
    prompt_tokens: Math.max(0, Math.round(entry.promptTokens)),
    completion_tokens: Math.max(0, Math.round(entry.completionTokens)),
    total_tokens: Math.max(0, Math.round(entry.totalTokens)),
    cached: entry.cached,
  });
  if (error) {
    console.error('Failed to log quiz token usage:', error.message);
  }
}
