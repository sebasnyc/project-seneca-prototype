import { test } from 'node:test';
import assert from 'node:assert/strict';
import { nodeSql } from './node_sql.ts';
import {
  OfflineQuizStore,
  computeWeakTopics,
  createInitialCardState,
  dailyQuizQueue,
  gradeQuizAnswer,
  scheduleFSRS,
  type QuizBundle,
  type QuizReviewTransport,
  type FSRSCardState,
  type FSRSReviewEntry,
} from '../src/index.ts';
import { extractSourceText, chunkText, computeQuizContentHash } from '../../../supabase/functions/_shared/extract.ts';
import { generateValidatedQuiz } from '../../../supabase/functions/_shared/schema.ts';
import { DEFAULT_QUIZ_MODEL, type LLMProvider } from '../../../supabase/functions/_shared/provider.ts';

test('FSRS schedules intervals, tracks lapses, and ranks weak topics', () => {
  const t0 = new Date('2026-12-01T10:00:00.000Z');
  let card = createInitialCardState('q1', 'quiz1', t0);
  assert.equal(card.state, 'new');

  // Good rating moves to review with future due date
  card = scheduleFSRS(card, 3, t0);
  assert.equal(card.state, 'review');
  assert.ok(card.scheduled_days >= 1);
  assert.ok(Date.parse(card.due) > t0.getTime());

  // Missed later (Again=1) increments lapses and moves to relearning
  const t1 = new Date('2026-12-03T10:00:00.000Z');
  card = scheduleFSRS(card, 1, t1);
  assert.equal(card.state, 'relearning');
  assert.equal(card.lapses, 1);

  const questions = [
    { id: 'q1', quiz_id: 'quiz1', topic: 'Fourier Series', difficulty: 4, question: 'Q1' },
    { id: 'q2', quiz_id: 'quiz1', topic: 'Eigenvalues', difficulty: 2, question: 'Q2' },
  ];
  const card2 = scheduleFSRS(createInitialCardState('q2', 'quiz1', t0), 4, t0);
  const weak = computeWeakTopics(
    questions,
    { q1: card, q2: card2 },
    [
      { question_id: 'q1', correct: false },
      { question_id: 'q2', correct: true },
    ],
    t1,
  );
  assert.equal(weak[0].topic, 'Fourier Series');
  assert.ok(weak[0].weaknessScore > weak[1].weaknessScore);
});

test('Edge validation retries once on invalid/ungrounded output then drops bad items', async () => {
  const text1 = 'Fourier series decomposes a periodic function $f(x)$ with period $T$ into orthogonal sines and cosines.';
  const chunks = chunkText('note-1', 'Fourier Notes', text1);
  let calls = 0;

  const mockProvider: LLMProvider = {
    name: 'mock-gemini',
    model: DEFAULT_QUIZ_MODEL,
    async generateJson() {
      calls++;
      if (calls === 1) {
        // 1 valid grounded question + 1 ungrounded hallucination
        return {
          provider: 'mock-gemini',
          model: DEFAULT_QUIZ_MODEL,
          usage: { promptTokens: 100, completionTokens: 80, totalTokens: 180 },
          text: JSON.stringify({
            title: 'Fourier Practice',
            questions: [
              {
                id: '11111111-1111-4111-8111-111111111111',
                source_note_ids: ['note-1'],
                source_chunk_id: chunks[0].chunk_id,
                citation_quote: 'decomposes a periodic function $f(x)$ with period $T$',
                type: 'mcq',
                question: 'What does a Fourier series decompose a periodic function $f(x)$ into?',
                options: ['Orthogonal sines and cosines', 'Random matrices', 'Prime factors', 'Hash buckets'],
                answer: 'Orthogonal sines and cosines',
                explanation: 'By definition, Fourier series expands $f(x)$ in orthogonal sines and cosines.',
                difficulty: 2,
                topic: 'Fourier Series',
              },
              {
                id: '22222222-2222-4222-8222-222222222222',
                source_note_ids: ['note-1'],
                source_chunk_id: chunks[0].chunk_id,
                citation_quote: 'Quantum entanglement governs black hole entropy',
                type: 'true_false',
                question: 'Black hole entropy is discussed here.',
                options: ['True', 'False'],
                answer: 'True',
                explanation: 'Hallucinated.',
                difficulty: 3,
                topic: 'Physics',
              },
            ],
          }),
        };
      }
      // Retry yields 1 more grounded cloze question
      return {
        provider: 'mock-gemini',
        model: DEFAULT_QUIZ_MODEL,
        usage: { promptTokens: 90, completionTokens: 60, totalTokens: 150 },
        text: JSON.stringify({
          title: 'Fourier Practice',
          questions: [
            {
              id: '33333333-3333-4333-8333-333333333333',
              source_note_ids: ['note-1'],
              source_chunk_id: chunks[0].chunk_id,
              citation_quote: 'periodic function $f(x)$ with period $T$ into orthogonal sines',
              type: 'cloze',
              question: 'A Fourier series decomposes a ___ function $f(x)$ with period $T$.',
              options: [],
              answer: 'periodic',
              explanation: 'Fourier series applies to periodic functions of period $T$.',
              difficulty: 2,
              topic: 'Fourier Series',
            },
          ],
        }),
      };
    },
  };

  const out = await generateValidatedQuiz(mockProvider, chunks, {
    count: 2,
    types: ['mcq', 'cloze', 'true_false', 'short'],
  });
  assert.equal(calls, 2);
  assert.equal(out.retried, true);
  assert.equal(out.questions.length, 2);
  assert.equal(out.usage.totalTokens, 330);
});

test('End-to-end: pick 3 notes -> quiz generated -> played offline -> review queue updates after sync', async () => {
  const notes = [
    { id: 'n1', title: 'Calculus II', text: 'Integration by parts follows $\\int u\\,dv = uv - \\int v\\,du$.' },
    { id: 'n2', title: 'Linear Algebra', text: 'An eigenvector $v \\neq 0$ satisfies $Av = \\lambda v$ for eigenvalue $\\lambda$.' },
    { id: 'n3', title: 'Algorithms', text: 'Binary search runs in $O(\\log n)$ worst-case time on a sorted array.' },
  ];

  const extracted = await Promise.all(notes.map(async n => ({ id: n.id, title: n.title, text: await extractSourceText({ ...n, kind: 'note' }) })));
  const hashA = await computeQuizContentHash(extracted, { count: 4, types: ['mcq', 'short', 'cloze', 'true_false'], model: DEFAULT_QUIZ_MODEL });
  const hashB = await computeQuizContentHash([...extracted].reverse(), { count: 4, types: ['true_false', 'mcq', 'cloze', 'short'], model: DEFAULT_QUIZ_MODEL });
  assert.equal(hashA, hashB, 'Same 3 notes produce identical content hash for caching');

  const chunks = extracted.flatMap(s => chunkText(s.id, s.title, s.text));
  const bundle: QuizBundle = {
    quiz: {
      id: 'quiz-3-notes',
      title: '3-Note Mixed Review',
      content_hash: hashA,
      source_note_ids: ['n1', 'n2', 'n3'],
      source_chunks: chunks,
      provider: 'gemini',
      model: DEFAULT_QUIZ_MODEL,
      created_at: '2026-12-04T12:00:00.000Z',
    },
    questions: [
      {
        id: 'q-mcq', quiz_id: 'quiz-3-notes', position: 0, source_note_ids: ['n1'],
        source_chunk_id: 'n1#c1', citation_quote: 'Integration by parts follows',
        type: 'mcq', question: 'Which formula defines integration by parts?',
        options: ['$uv - \\int v\\,du$', '$u + v$', '$uv^2$', '$\\int u\\,du$'],
        answer: '$uv - \\int v\\,du$', explanation: 'Derived from product rule.', difficulty: 2, topic: 'Integration',
      },
      {
        id: 'q-short', quiz_id: 'quiz-3-notes', position: 1, source_note_ids: ['n2'],
        source_chunk_id: 'n2#c1', citation_quote: 'satisfies $Av = \\lambda v$',
        type: 'short', question: 'What equation defines eigenvector $v$ and eigenvalue $\\lambda$?',
        options: [], answer: '$Av = \\lambda v$', explanation: 'Scaling along $v$.', difficulty: 3, topic: 'Eigenvalues',
      },
      {
        id: 'q-cloze', quiz_id: 'quiz-3-notes', position: 2, source_note_ids: ['n3'],
        source_chunk_id: 'n3#c1', citation_quote: 'runs in $O(\\log n)$ worst-case time on a sorted array',
        type: 'cloze', question: 'Binary search requires a ___ array.',
        options: [], answer: 'sorted', explanation: 'Sorting enables halving.', difficulty: 1, topic: 'Algorithms',
      },
      {
        id: 'q-tf', quiz_id: 'quiz-3-notes', position: 3, source_note_ids: ['n3'],
        source_chunk_id: 'n3#c1', citation_quote: 'worst-case time on a sorted array',
        type: 'true_false', question: 'Binary search runs in $O(\\log n)$ worst-case time.',
        options: ['True', 'False'], answer: 'True', explanation: 'Each step halves the search space.', difficulty: 1, topic: 'Algorithms',
      },
    ],
  };

  // Simulated server state
  const serverQuizzes = [bundle.quiz];
  const serverQuestions = [...bundle.questions];
  const serverStates = new Map<string, FSRSCardState>();
  const serverReviews: FSRSReviewEntry[] = [];
  let offline = false;

  const transport: QuizReviewTransport = {
    async pullQuizzes() {
      if (offline) throw new Error('offline');
      return { quizzes: serverQuizzes, questions: serverQuestions, states: [...serverStates.values()], reviews: [...serverReviews] };
    },
    async pushReviews({ reviews, states }) {
      if (offline) throw new Error('offline');
      for (const r of reviews) {
        if (!serverReviews.some(x => x.client_op_id === r.client_op_id)) serverReviews.push(r);
      }
      for (const s of states) {
        const cur = serverStates.get(s.question_id);
        if (!cur || Date.parse(cur.updated_at) < Date.parse(s.updated_at)) serverStates.set(s.question_id, s);
      }
      return { synced_reviews: reviews.length, updated_states: states.length };
    },
  };

  const client = new OfflineQuizStore(nodeSql());
  await client.init();
  // 1) Sync down generated quiz
  await client.saveQuizBundle(bundle, new Date('2026-12-04T12:00:00.000Z'));
  const initialQueue = await client.getDailyQueue(new Date('2026-12-04T12:01:00.000Z'));
  assert.equal(initialQueue.length, 4);

  // 2) Go offline and take the full 4-type quiz
  offline = true;
  await assert.rejects(client.sync(transport), /offline/);

  const tPlay = new Date('2026-12-04T12:05:00.000Z');
  const r1 = await client.recordOfflineAnswer(bundle.questions[0], '$uv - \\int v\\,du$', { rating: 3, now: tPlay });
  const r2 = await client.recordOfflineAnswer(bundle.questions[1], 'Av = \\lambda v', { rating: 4, now: tPlay });
  const r3 = await client.recordOfflineAnswer(bundle.questions[2], 'unsorted', { rating: 1, now: tPlay }); // wrong!
  const r4 = await client.recordOfflineAnswer(bundle.questions[3], 'True', { rating: 3, now: tPlay });
  assert.equal(r1.correct, true);
  assert.equal(r2.correct, true);
  assert.equal(r3.correct, false);
  assert.equal(r4.correct, true);
  assert.equal(await client.pendingSyncCount(), 8); // 4 reviews + 4 states queued offline

  // 3) Reconnect and sync back
  offline = false;
  const synced = await client.sync(transport);
  assert.equal(synced.pushedReviews, 4);
  assert.equal(synced.updatedStates, 4);
  assert.equal(await client.pendingSyncCount(), 0);
  assert.equal(serverReviews.length, 4);

  // 4) Daily review queue updates after sync: 3 good/easy cards moved to future days; 1 missed card comes back soon!
  const afterQueue = await client.getDailyQueue(new Date('2026-12-04T12:20:00.000Z'));
  assert.equal(afterQueue.length, 1);
  assert.equal(afterQueue[0].question_id, 'q-cloze');

  // Verify dailyQuizQueue directly on server states as well
  const serverQueue = dailyQuizQueue(serverQuestions, Object.fromEntries(serverStates), new Date('2026-12-04T12:20:00.000Z'));
  assert.equal(serverQueue.length, 1);
  assert.equal(serverQueue[0].question_id, 'q-cloze');

  assert.equal(gradeQuizAnswer(bundle.questions[3], 'true'), true);
});

import { renderInline, renderNote } from '../src/index.ts';

test('STEM rendering handles mathematics, chemistry \\ce/\\pu, and physics bra-ket cleanly', () => {
  const chem = renderInline(r'Combustion: \ce{2H2 + O2 -> 2H2O}, equilibrium \ce{N2 + 3H2 <=> 2NH3}');
  assert.ok(chem.includes('katex'), 'Expected KaTeX output for chemistry');
  assert.ok(!chem.includes('\\ce{'), 'Raw \\ce should be expanded');

  const phys = renderInline(r'State $\ket{\psi} = \frac{1}{\sqrt{2}}(\ket{0} + \ket{1})$, $\dv{x}{t}$, $g = \pu{9.8 m/s^2}$');
  assert.ok(phys.includes('katex'), 'Expected KaTeX output for physics');
  assert.ok(!phys.includes('\\ket{'), 'Raw \\ket should be expanded by KaTeX macros');

  const note = renderNote('# Schrodinger\n\n$$\ni\\hbar \\pdv{\\psi}{t} = \\hat{H}\\ket{\\psi}\n$$');
  assert.ok(note.includes('katex-display'), 'Expected display math block');
});
