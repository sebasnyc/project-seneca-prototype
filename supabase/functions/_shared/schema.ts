// Strict quiz JSON schema validation, citation grounding verification, and retry-once-then-drop pipeline.
import type { SourceChunk } from './extract.ts';
import type { LLMProvider, LLMTokenUsage } from './provider.ts';

export type QuizQuestionType = 'mcq' | 'short' | 'cloze' | 'true_false';

export interface ValidatedQuizQuestion {
  id: string;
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

const VALID_TYPES = new Set<QuizQuestionType>(['mcq', 'short', 'cloze', 'true_false']);
const STOPWORDS = new Set([
  'the', 'and', 'for', 'that', 'with', 'this', 'from', 'are', 'was', 'were', 'have', 'has',
  'not', 'but', 'what', 'when', 'where', 'which', 'who', 'why', 'how', 'into', 'than', 'then',
  'such', 'only', 'also', 'can', 'will', 'may', 'its', 'their', 'about', 'each', 'true', 'false',
]);

function normForMatch(s: string): string {
  return s.toLowerCase().replace(/[^a-z0-9\s]/g, ' ').replace(/\s+/g, ' ').trim();
}

function contentTokens(s: string): string[] {
  return normForMatch(s)
    .split(' ')
    .filter(w => w.length >= 3 && !STOPWORDS.has(w));
}

export function isGroundedInChunk(
  q: Pick<ValidatedQuizQuestion, 'citation_quote' | 'question' | 'answer'>,
  chunk: SourceChunk,
): boolean {
  const normChunk = normForMatch(chunk.text);
  const normQuote = normForMatch(q.citation_quote);
  if (!normChunk || normQuote.length < 10) return false;

  let quoteGrounded = normChunk.includes(normQuote);
  if (!quoteGrounded) {
    const qTokens = contentTokens(q.citation_quote);
    if (qTokens.length < 2) return false;
    const chunkSet = new Set(contentTokens(chunk.text));
    const hits = qTokens.filter(t => chunkSet.has(t)).length;
    quoteGrounded = hits / qTokens.length >= 0.7;
  }
  if (!quoteGrounded) return false;

  // Ensure question/answer actually ties to terms in the cited chunk.
  const qaTokens = contentTokens(`${q.question} ${q.answer}`);
  if (qaTokens.length === 0) return true;
  const chunkTokens = new Set(contentTokens(chunk.text));
  const qaHits = qaTokens.filter(t => chunkTokens.has(t)).length;
  return qaHits >= 1;
}

function uuidOrGenerate(raw: unknown): string {
  if (typeof raw === 'string' && /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(raw)) {
    return raw.toLowerCase();
  }
  return globalThis.crypto.randomUUID();
}

export function validateQuestionCandidate(
  raw: unknown,
  chunkById: Map<string, SourceChunk>,
): { ok: true; value: ValidatedQuizQuestion } | { ok: false; reason: string } {
  if (!raw || typeof raw !== 'object' || Array.isArray(raw)) {
    return { ok: false, reason: 'Question item must be a JSON object.' };
  }
  const r = raw as Record<string, unknown>;
  const type = typeof r.type === 'string' ? (r.type.trim() as QuizQuestionType) : null;
  if (!type || !VALID_TYPES.has(type)) {
    return { ok: false, reason: 'Invalid question type (must be mcq|short|cloze|true_false).' };
  }

  const question = typeof r.question === 'string' ? r.question.trim() : '';
  const answer = typeof r.answer === 'string' ? r.answer.trim() : '';
  const explanation = typeof r.explanation === 'string' ? r.explanation.trim() : '';
  const topic = typeof r.topic === 'string' ? r.topic.trim() : '';
  const sourceChunkId = typeof r.source_chunk_id === 'string' ? r.source_chunk_id.trim() : '';
  const citationQuote = typeof r.citation_quote === 'string' ? r.citation_quote.trim() : '';

  if (!question || question.length > 2000) return { ok: false, reason: 'Missing or oversized question.' };
  if (!answer || answer.length > 1000) return { ok: false, reason: 'Missing or oversized answer.' };
  if (!explanation || explanation.length > 3000) return { ok: false, reason: 'Missing or oversized explanation.' };
  if (!topic || topic.length > 120) return { ok: false, reason: 'Missing or oversized topic.' };

  const difficulty = Number(r.difficulty);
  if (!Number.isInteger(difficulty) || difficulty < 1 || difficulty > 5) {
    return { ok: false, reason: 'Difficulty must be an integer from 1 to 5.' };
  }

  if (!Array.isArray(r.source_note_ids) || r.source_note_ids.length === 0) {
    return { ok: false, reason: 'source_note_ids must be a non-empty array.' };
  }
  const sourceNoteIds = [...new Set(
    r.source_note_ids
      .filter((x): x is string => typeof x === 'string' && x.trim().length > 0)
      .map(x => x.trim()),
  )];
  if (sourceNoteIds.length === 0) {
    return { ok: false, reason: 'source_note_ids contained no valid IDs.' };
  }

  const chunk = chunkById.get(sourceChunkId);
  if (!chunk) {
    return { ok: false, reason: `Unknown source_chunk_id: ${sourceChunkId}` };
  }

  if (!Array.isArray(r.options) || r.options.some(o => typeof o !== 'string')) {
    return { ok: false, reason: 'options must be an array of strings.' };
  }
  let options = (r.options as string[]).map(o => o.trim()).filter(Boolean);

  if (type === 'mcq') {
    if (options.length < 2 || options.length > 6) {
      return { ok: false, reason: 'mcq requires 2 to 6 options.' };
    }
    if (!options.includes(answer)) {
      return { ok: false, reason: 'mcq answer must exactly match one of options[].' };
    }
  } else if (type === 'true_false') {
    options = ['True', 'False'];
    if (answer !== 'True' && answer !== 'False') {
      return { ok: false, reason: 'true_false answer must be "True" or "False".' };
    }
  } else if (type === 'cloze') {
    if (!question.includes('___')) {
      return { ok: false, reason: 'cloze question must include a ___ blank.' };
    }
    options = [];
  } else if (type === 'short') {
    options = [];
  }

  const candidate: ValidatedQuizQuestion = {
    id: uuidOrGenerate(r.id),
    source_note_ids: sourceNoteIds.includes(chunk.source_id) ? sourceNoteIds : [chunk.source_id, ...sourceNoteIds],
    source_chunk_id: chunk.chunk_id,
    citation_quote: citationQuote,
    type,
    question,
    options,
    answer,
    explanation,
    difficulty: difficulty as 1 | 2 | 3 | 4 | 5,
    topic,
  };

  if (!isGroundedInChunk(candidate, chunk)) {
    return { ok: false, reason: `Ungrounded question dropped (citation did not match ${chunk.chunk_id}).` };
  }

  return { ok: true, value: candidate };
}

export function extractJsonObject(rawText: string): unknown {
  const trimmed = rawText.trim().replace(/^```(?:json)?\s*/i, '').replace(/\s*```$/i, '').trim();
  return JSON.parse(trimmed);
}

export function buildQuizPrompts(
  chunks: SourceChunk[],
  opts: { count: number; types: QuizQuestionType[]; focusTopic?: string },
  repairErrors?: string[],
): [{ role: 'system'; content: string }, { role: 'user'; content: string }] {
  const system = [
    'You are Seneca, a rigorous academic quiz generator for college and graduate students.',
    'Return ONLY valid JSON matching this exact top-level shape:',
    '{"title": string, "questions": [',
    '  {',
    '    "id": string (UUID),',
    '    "source_note_ids": string[] (non-empty list of source_id values),',
    '    "source_chunk_id": string (exact chunk_id from the provided sources),',
    '    "citation_quote": string (verbatim excerpt >= 12 chars from that exact chunk proving the answer),',
    '    "type": "mcq" | "short" | "cloze" | "true_false",',
    '    "question": string (write all mathematical expressions in LaTeX using $...$ or $$...$$; for cloze use ___ for the blank),',
    '    "options": string[] (2-6 choices for mcq with exact answer string included; ["True","False"] for true_false; [] for short and cloze),',
    '    "answer": string,',
    '    "explanation": string (clear reasoning citing the concept, math in LaTeX),',
    '    "difficulty": integer 1..5,',
    '    "topic": string (concise subtopic name)',
    '  }',
    ']}',
    'Strict grounding rule: every question MUST be directly supported by one provided source_chunk_id and include a verbatim citation_quote from that chunk. Never invent facts outside the provided chunks.',
  ].join('\n');

  const sourceBlock = chunks
    .map(c => `[chunk_id=${c.chunk_id} | source_id=${c.source_id} | title=${c.source_title}]\n${c.text}`)
    .join('\n\n---\n\n');

  const userLines = [
    `Generate ${opts.count} diverse questions using only types: ${opts.types.join(', ')}.`,
    opts.focusTopic ? `Prioritize weak/focus topic: ${opts.focusTopic}` : '',
    repairErrors?.length ? `Previous attempt had invalid/ungrounded items:\n- ${repairErrors.join('\n- ')}\nFix these issues and output valid, strictly grounded JSON.` : '',
    'SOURCES:',
    sourceBlock,
  ].filter(Boolean);

  return [
    { role: 'system', content: system },
    { role: 'user', content: userLines.join('\n\n') },
  ];
}

export interface QuizGenerationOutcome {
  title: string;
  questions: ValidatedQuizQuestion[];
  droppedReasons: string[];
  retried: boolean;
  usage: LLMTokenUsage;
  provider: string;
  model: string;
}

export async function generateValidatedQuiz(
  provider: LLMProvider,
  chunks: SourceChunk[],
  opts: { count: number; types: QuizQuestionType[]; focusTopic?: string },
): Promise<QuizGenerationOutcome> {
  const chunkById = new Map(chunks.map(c => [c.chunk_id, c]));
  const totalUsage: LLMTokenUsage = { promptTokens: 0, completionTokens: 0, totalTokens: 0 };
  const kept: ValidatedQuizQuestion[] = [];
  const seenQuestions = new Set<string>();
  let title = '';

  const parseBatch = (rawText: string): { batchTitle: string; valid: ValidatedQuizQuestion[]; errors: string[] } => {
    const errors: string[] = [];
    let parsed: unknown;
    try {
      parsed = extractJsonObject(rawText);
    } catch (e) {
      return { batchTitle: '', valid: [], errors: [`Invalid JSON: ${(e as Error).message}`] };
    }
    const obj = parsed as Record<string, unknown>;
    const batchTitle = typeof obj?.title === 'string' ? obj.title.trim().slice(0, 160) : '';
    const arr = Array.isArray(obj?.questions) ? obj.questions : Array.isArray(parsed) ? parsed : null;
    if (!arr) {
      return { batchTitle, valid: [], errors: ['Response JSON must contain a questions[] array.'] };
    }
    const valid: ValidatedQuizQuestion[] = [];
    for (const item of arr) {
      const check = validateQuestionCandidate(item, chunkById);
      if (check.ok) {
        const key = check.value.question.toLowerCase();
        if (!seenQuestions.has(key)) {
          seenQuestions.add(key);
          valid.push(check.value);
        }
      } else {
        errors.push(check.reason);
      }
    }
    return { batchTitle, valid, errors };
  };

  // Attempt 1
  const res1 = await provider.generateJson(buildQuizPrompts(chunks, opts));
  totalUsage.promptTokens += res1.usage.promptTokens;
  totalUsage.completionTokens += res1.usage.completionTokens;
  totalUsage.totalTokens += res1.usage.totalTokens;

  const first = parseBatch(res1.text);
  if (first.batchTitle) title = first.batchTitle;
  kept.push(...first.valid);

  let retried = false;
  let droppedReasons = first.errors;

  // Invalid output or dropped ungrounded items -> retry once, then drop.
  if (kept.length < opts.count && (first.errors.length > 0 || kept.length === 0)) {
    retried = true;
    const needed = Math.max(1, opts.count - kept.length);
    const res2 = await provider.generateJson(
      buildQuizPrompts(chunks, { ...opts, count: needed }, first.errors.slice(0, 8)),
    );
    totalUsage.promptTokens += res2.usage.promptTokens;
    totalUsage.completionTokens += res2.usage.completionTokens;
    totalUsage.totalTokens += res2.usage.totalTokens;

    const second = parseBatch(res2.text);
    if (!title && second.batchTitle) title = second.batchTitle;
    kept.push(...second.valid);
    droppedReasons = [...first.errors, ...second.errors];
  }

  return {
    title: title || `Practice Quiz (${chunks[0]?.source_title ?? 'Course Notes'})`,
    questions: kept.slice(0, opts.count),
    droppedReasons,
    retried,
    usage: totalUsage,
    provider: res1.provider,
    model: res1.model,
  };
}
