'use client';

import React, { useEffect, useMemo, useState } from 'react';
import {
  computeWeakTopics,
  createInitialCardState,
  dailyQuizQueue,
  gradeQuizAnswer,
  parseBibtexQuick,
  scheduleFSRS,
  splitStemSegments,
} from '../../lib/quiz';

const STORAGE_KEY = 'seneca_web_quiz_cache_v1';

function readCache() {
  if (typeof window === 'undefined') return null;
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY);
    return raw ? JSON.parse(raw) : null;
  } catch {
    return null;
  }
}

function writeCache(state) {
  if (typeof window === 'undefined') return;
  try {
    window.localStorage.setItem(STORAGE_KEY, JSON.stringify(state));
  } catch {}
}

function StemAstNodes({ nodes }) {
  return (
    <>
      {nodes.map((node, i) => {
        if (node.type === 'text') return <React.Fragment key={i}>{node.value}</React.Fragment>;
        if (node.type === 'sup') return <sup key={i} className="stem-sup"><StemAstNodes nodes={node.inner} /></sup>;
        if (node.type === 'sub') return <sub key={i} className="stem-sub"><StemAstNodes nodes={node.inner} /></sub>;
        if (node.type === 'frac') {
          return (
            <span key={i} className="stem-frac">
              <span className="stem-num"><StemAstNodes nodes={node.num} /></span>
              <span className="stem-den"><StemAstNodes nodes={node.den} /></span>
            </span>
          );
        }
        if (node.type === 'sqrt') {
          return (
            <span key={i} className="stem-sqrt">
              <span aria-hidden="true">√</span>
              <span className="stem-radicand"><StemAstNodes nodes={node.inner} /></span>
            </span>
          );
        }
        if (node.type === 'vec' || node.type === 'hat' || node.type === 'bar' || node.type === 'dot' || node.type === 'ddot') {
          const mark = node.type === 'vec' ? '→' : node.type === 'hat' ? '^' : node.type === 'bar' ? '¯' : node.type === 'ddot' ? '¨' : '˙';
          return (
            <span key={i} className="stem-accent">
              <span className="stem-accent-mark" aria-hidden="true">{mark}</span>
              <span><StemAstNodes nodes={node.inner} /></span>
            </span>
          );
        }
        return null;
      })}
    </>
  );
}

function MathRichText({ text }) {
  const segments = splitStemSegments(text);
  return (
    <span className="stem-rich">
      {segments.map((seg, idx) => {
        if (seg.kind === 'display') {
          return (
            <span key={idx} className="math-block">
              <StemAstNodes nodes={seg.ast} />
            </span>
          );
        }
        if (seg.kind === 'inline') {
          return (
            <span key={idx} className="math-pill">
              <StemAstNodes nodes={seg.ast} />
            </span>
          );
        }
        return <React.Fragment key={idx}>{seg.value}</React.Fragment>;
      })}
    </span>
  );
}

export default function StudyWorkspace({ notes = [], initialData }) {
  const [tab, setTab] = useState('generate');
  const [online, setOnline] = useState(true);
  const [quizzes, setQuizzes] = useState(initialData?.quizzes ?? []);
  const [questions, setQuestions] = useState(initialData?.questions ?? []);
  const [statesById, setStatesById] = useState(() => {
    const map = {};
    for (const s of initialData?.states ?? []) map[s.question_id] = s;
    return map;
  });
  const [reviews, setReviews] = useState(initialData?.reviews ?? []);
  const [outboxReviews, setOutboxReviews] = useState([]);
  const [outboxStates, setOutboxStates] = useState([]);
  const [syncMessage, setSyncMessage] = useState('');

  // Generate tab state
  const [selectedNoteIds, setSelectedNoteIds] = useState(() => notes.slice(0, 3).map(n => n.id));
  const [quizTitle, setQuizTitle] = useState('');
  const [rawText, setRawText] = useState('');
  const [uploadFiles, setUploadFiles] = useState([]);
  const [questionCount, setQuestionCount] = useState(8);
  const [generating, setGenerating] = useState(false);
  const [genError, setGenError] = useState('');

  // Player state
  const [activeQueueIds, setActiveQueueIds] = useState([]);
  const [playerTitle, setPlayerTitle] = useState('');
  const [playerIndex, setPlayerIndex] = useState(0);
  const [draftAnswer, setDraftAnswer] = useState('');
  const [checkedAnswer, setCheckedAnswer] = useState(null);
  const [showCitation, setShowCitation] = useState(false);
  const [sessionHistory, setSessionHistory] = useState([]);

  // Notes & BibTeX preview state
  const [previewNoteId, setPreviewNoteId] = useState(notes[0]?.id ?? '');
  const [bibtexInput, setBibtexInput] = useState('');

  useEffect(() => {
    setOnline(typeof navigator !== 'undefined' ? navigator.onLine : true);
    const cached = readCache();
    if (cached) {
      if ((cached.quizzes?.length ?? 0) > (initialData?.quizzes?.length ?? 0)) setQuizzes(cached.quizzes);
      if ((cached.questions?.length ?? 0) > (initialData?.questions?.length ?? 0)) setQuestions(cached.questions);
      if (cached.statesById && Object.keys(cached.statesById).length > 0) {
        setStatesById(prev => ({ ...prev, ...cached.statesById }));
      }
      if (Array.isArray(cached.reviews) && cached.reviews.length > (initialData?.reviews?.length ?? 0)) {
        setReviews(cached.reviews);
      }
      if (Array.isArray(cached.outboxReviews)) setOutboxReviews(cached.outboxReviews);
      if (Array.isArray(cached.outboxStates)) setOutboxStates(cached.outboxStates);
    }

    const onOnline = () => setOnline(true);
    const onOffline = () => setOnline(false);
    window.addEventListener('online', onOnline);
    window.addEventListener('offline', onOffline);
    return () => {
      window.removeEventListener('online', onOnline);
      window.removeEventListener('offline', onOffline);
    };
  }, [initialData]);

  useEffect(() => {
    writeCache({ quizzes, questions, statesById, reviews, outboxReviews, outboxStates });
  }, [quizzes, questions, statesById, reviews, outboxReviews, outboxStates]);

  const dailyQueue = useMemo(() => dailyQuizQueue(questions, statesById, new Date(), 20), [questions, statesById]);
  const weakTopics = useMemo(() => computeWeakTopics(questions, statesById, reviews, new Date()), [questions, statesById, reviews]);
  const questionsById = useMemo(() => Object.fromEntries(questions.map(q => [q.id, q])), [questions]);
  const quizzesById = useMemo(() => Object.fromEntries(quizzes.map(qz => [qz.id, qz])), [quizzes]);
  const bibEntries = useMemo(() => parseBibtexQuick(bibtexInput), [bibtexInput]);

  const startSession = (title, qList) => {
    setPlayerTitle(title);
    setActiveQueueIds(qList.map(q => q.id));
    setPlayerIndex(0);
    setDraftAnswer('');
    setCheckedAnswer(null);
    setShowCitation(false);
    setSessionHistory([]);
    setTab('play');
  };

  const handleGenerateQuiz = async (e) => {
    e.preventDefault();
    setGenError('');
    if (selectedNoteIds.length === 0 && rawText.trim().length < 30 && uploadFiles.length === 0) {
      setGenError('Pick notes (3+ recommended), paste text, or attach a PDF / PPTX / TXT file.');
      return;
    }

    setGenerating(true);
    try {
      const form = new FormData();
      if (quizTitle.trim()) form.append('title', quizTitle.trim());
      form.append('question_count', String(questionCount));
      form.append('note_ids', JSON.stringify(selectedNoteIds));
      if (rawText.trim()) form.append('raw_text', rawText.trim());
      for (const f of uploadFiles) form.append('files', f);

      const res = await fetch('/api/quiz/generate', { method: 'POST', body: form });
      const data = await res.json();
      if (!res.ok) throw new Error(data.error || `Generation failed (${res.status})`);

      const nextQuiz = data.quiz;
      const nextQuestions = data.questions || [];
      setQuizzes(prev => [nextQuiz, ...prev.filter(q => q.id !== nextQuiz.id)]);
      setQuestions(prev => [...nextQuestions, ...prev.filter(q => q.quiz_id !== nextQuiz.id)]);
      setStatesById(prev => {
        const copy = { ...prev };
        for (const q of nextQuestions) {
          if (!copy[q.id]) copy[q.id] = createInitialCardState(q.id, nextQuiz.id);
        }
        return copy;
      });
      startSession(nextQuiz.title, nextQuestions);
    } catch (err) {
      setGenError(err instanceof Error ? err.message : String(err));
    } finally {
      setGenerating(false);
    }
  };

  const handleRateCard = (rating) => {
    const q = questionsById[activeQueueIds[playerIndex]];
    if (!q || !checkedAnswer) return;
    const now = new Date();
    const prev = statesById[q.id] ?? createInitialCardState(q.id, q.quiz_id, now);
    const nextState = scheduleFSRS(prev, rating, now);
    const opId = globalThis.crypto.randomUUID();
    const review = {
      id: opId,
      question_id: q.id,
      quiz_id: q.quiz_id,
      rating,
      correct: checkedAnswer.correct,
      user_answer: checkedAnswer.answer,
      reviewed_at: now.toISOString(),
      device: 'web',
      client_op_id: opId,
    };

    setStatesById(s => ({ ...s, [q.id]: nextState }));
    setReviews(r => [review, ...r]);
    setOutboxReviews(o => [...o, review]);
    setOutboxStates(o => [...o.filter(st => st.question_id !== q.id), nextState]);
    setSessionHistory(h => [...h, { q, userAnswer: checkedAnswer.answer, correct: checkedAnswer.correct, nextState }]);
    setPlayerIndex(i => i + 1);
    setDraftAnswer('');
    setCheckedAnswer(null);
    setShowCitation(false);
  };

  const handleSyncReviews = async () => {
    setSyncMessage('Syncing...');
    try {
      const res = await fetch('/api/quiz/sync', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ reviews: outboxReviews, states: outboxStates }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.error || `Sync failed (${res.status})`);
      setQuizzes(data.quizzes ?? []);
      setQuestions(data.questions ?? []);
      const stateMap = {};
      for (const s of data.states ?? []) stateMap[s.question_id] = s;
      setStatesById(stateMap);
      setReviews(data.reviews ?? []);
      setOutboxReviews([]);
      setOutboxStates([]);
      setSyncMessage(`Synced ${data.synced_reviews ?? 0} reviews cleanly.`);
    } catch (err) {
      setSyncMessage(`Saved offline cleanly (${err instanceof Error ? err.message : 'offline'}).`);
    }
  };

  const currentQuestion = questionsById[activeQueueIds[playerIndex]];
  const previewNote = notes.find(n => n.id === previewNoteId) ?? notes[0];

  return (
    <section className="quiz-workspace" aria-label="AI Quiz Engine and FSRS Workspace">
      <div className="quiz-top-bar">
        <div>
          <p className="eyebrow">QUIZ ENGINE • FSRS • OFFLINE SYNC</p>
          <h2>Active Recall &amp; Spaced Repetition</h2>
        </div>
        <div className="quiz-status-pills">
          <span className={`status-pill ${online ? 'is-online' : 'is-offline'}`}>
            {online ? 'Online' : 'Offline Mode'}
          </span>
          <span className="status-pill">{dailyQueue.length} due today</span>
          <button type="button" className="btn-secondary" onClick={handleSyncReviews}>
            Sync Reviews {outboxReviews.length > 0 ? `(${outboxReviews.length})` : ''}
          </button>
        </div>
      </div>
      {syncMessage && <p className="sync-msg">{syncMessage}</p>}

      <div className="quiz-tabs" role="tablist">
        <button type="button" className={tab === 'generate' ? 'tab active' : 'tab'} onClick={() => setTab('generate')}>
          Generate Quiz
        </button>
        <button type="button" className={tab === 'queue' ? 'tab active' : 'tab'} onClick={() => setTab('queue')}>
          FSRS Queue ({dailyQueue.length})
        </button>
        <button type="button" className={tab === 'play' ? 'tab active' : 'tab'} onClick={() => setTab('play')}>
          Quiz Player
        </button>
        <button type="button" className={tab === 'weak' ? 'tab active' : 'tab'} onClick={() => setTab('weak')}>
          Weak Topics ({weakTopics.length})
        </button>
        <button type="button" className={tab === 'research' ? 'tab active' : 'tab'} onClick={() => setTab('research')}>
          Math &amp; BibTeX
        </button>
      </div>

      {tab === 'generate' && (
        <form onSubmit={handleGenerateQuiz} className="quiz-panel">
          <div className="field-grid">
            <label>
              <span>Quiz title (optional)</span>
              <input
                type="text"
                value={quizTitle}
                onChange={e => setQuizTitle(e.target.value)}
                placeholder="e.g., Quantum Mechanics Lecture 4–6"
              />
            </label>
            <label>
              <span>Question count</span>
              <select value={questionCount} onChange={e => setQuestionCount(Number(e.target.value))}>
                {[5, 8, 12, 16, 20].map(n => (
                  <option key={n} value={n}>{n} questions</option>
                ))}
              </select>
            </label>
          </div>

          <div className="note-picker">
            <span className="picker-label">Select study notes ({selectedNoteIds.length} picked • 3+ ideal)</span>
            <div className="note-check-grid">
              {notes.map(n => {
                const checked = selectedNoteIds.includes(n.id);
                return (
                  <label key={n.id} className={checked ? 'note-chip checked' : 'note-chip'}>
                    <input
                      type="checkbox"
                      checked={checked}
                      onChange={() =>
                        setSelectedNoteIds(prev => (checked ? prev.filter(id => id !== n.id) : [...prev, n.id]))
                      }
                    />
                    <span>{n.title || 'Untitled Note'}</span>
                  </label>
                );
              })}
            </div>
          </div>

          <label>
            <span>Upload course files (PDF, PPTX slides, Markdown/TXT — extracted server-side)</span>
            <input
              type="file"
              multiple
              accept=".pdf,.pptx,.txt,.md"
              onChange={e => setUploadFiles(Array.from(e.target.files || []))}
            />
          </label>

          <label>
            <span>Or paste lecture notes / derivations ($LaTeX$ supported)</span>
            <textarea
              rows={4}
              value={rawText}
              onChange={e => setRawText(e.target.value)}
              placeholder="Paste theorem proofs, definitions, or syllabus excerpts..."
            />
          </label>

          {genError && <p className="err-text">{genError}</p>}
          <button type="submit" className="btn-primary" disabled={generating}>
            {generating ? 'Generating grounded quiz...' : 'Generate Grounded Quiz (Edge Function)'}
          </button>
        </form>
      )}

      {tab === 'queue' && (
        <div className="quiz-panel">
          <div className="queue-actions">
            <button
              type="button"
              className="btn-primary"
              disabled={dailyQueue.length === 0}
              onClick={() =>
                startSession(
                  'Daily FSRS Queue',
                  dailyQueue.map(d => questionsById[d.question_id]).filter(Boolean),
                )
              }
            >
              Play Daily FSRS Queue ({dailyQueue.length})
            </button>
          </div>

          <h3>Synced Offline Quizzes ({quizzes.length})</h3>
          <div className="quiz-cards">
            {quizzes.map(qz => {
              const qzQuestions = questions.filter(q => q.quiz_id === qz.id);
              return (
                <div key={qz.id} className="quiz-card-item">
                  <div>
                    <strong>{qz.title}</strong>
                    <p className="muted-meta">{qzQuestions.length} cards • Model: {qz.model} • Cached offline</p>
                  </div>
                  <button
                    type="button"
                    className="btn-secondary"
                    onClick={() => startSession(qz.title, qzQuestions)}
                  >
                    Play Quiz
                  </button>
                </div>
              );
            })}
          </div>
        </div>
      )}

      {tab === 'play' && (
        <div className="quiz-panel">
          {activeQueueIds.length === 0 ? (
            <p className="muted-meta">Choose a quiz or start your Daily FSRS Queue to begin practicing offline.</p>
          ) : playerIndex >= activeQueueIds.length ? (
            <div className="session-results">
              <h3>{playerTitle} — Results</h3>
              <p>
                {sessionHistory.filter(h => h.correct).length} / {sessionHistory.length} correct • Queued for FSRS sync.
              </p>
              <button type="button" className="btn-primary" onClick={handleSyncReviews}>
                Sync Reviews Now
              </button>
              <div className="results-list">
                {sessionHistory.map((item, idx) => (
                  <div key={idx} className={`result-row ${item.correct ? 'ok' : 'miss'}`}>
                    <strong>[{item.q.topic}] <MathRichText text={item.q.question} /></strong>
                    <p>Answer: {item.q.answer} • Next review in {item.nextState.scheduled_days}d</p>
                    <p className="muted-meta"><MathRichText text={item.q.explanation} /></p>
                    <blockquote>Source [{item.q.source_chunk_id}]: &ldquo;{item.q.citation_quote}&rdquo;</blockquote>
                  </div>
                ))}
              </div>
            </div>
          ) : currentQuestion ? (
            <div className="player-stage">
              <div className="player-meta">
                <span>{playerIndex + 1} / {activeQueueIds.length}</span>
                <span>{currentQuestion.type.toUpperCase()} • {currentQuestion.topic} • D{currentQuestion.difficulty}</span>
              </div>
              <h3 className="question-stem">
                <MathRichText text={currentQuestion.question} />
              </h3>

              {!checkedAnswer ? (
                <div className="answer-controls">
                  {currentQuestion.type === 'mcq' && (
                    <div className="options-stack">
                      {(currentQuestion.options || []).map((opt, idx) => (
                        <button
                          key={idx}
                          type="button"
                          className="opt-btn"
                          onClick={() =>
                            setCheckedAnswer({
                              answer: opt,
                              correct: gradeQuizAnswer(currentQuestion, opt),
                            })
                          }
                        >
                          <MathRichText text={opt} />
                        </button>
                      ))}
                    </div>
                  )}

                  {currentQuestion.type === 'true_false' && (
                    <div className="tf-stack">
                      {['True', 'False'].map(tf => (
                        <button
                          key={tf}
                          type="button"
                          className="opt-btn"
                          onClick={() =>
                            setCheckedAnswer({
                              answer: tf,
                              correct: gradeQuizAnswer(currentQuestion, tf),
                            })
                          }
                        >
                          {tf}
                        </button>
                      ))}
                    </div>
                  )}

                  {(currentQuestion.type === 'short' || currentQuestion.type === 'cloze') && (
                    <div className="short-stack">
                      <input
                        type="text"
                        value={draftAnswer}
                        onChange={e => setDraftAnswer(e.target.value)}
                        placeholder={currentQuestion.type === 'cloze' ? 'Fill the blank...' : 'Enter concise answer...'}
                      />
                      <button
                        type="button"
                        className="btn-primary"
                        onClick={() =>
                          setCheckedAnswer({
                            answer: draftAnswer,
                            correct: gradeQuizAnswer(currentQuestion, draftAnswer),
                          })
                        }
                      >
                        Check Answer
                      </button>
                    </div>
                  )}
                </div>
              ) : (
                <div className="feedback-stage">
                  <div className={`grade-box ${checkedAnswer.correct ? 'ok' : 'miss'}`}>
                    <strong>{checkedAnswer.correct ? 'Correct' : 'Needs review'}</strong>
                    <span>Expected: {currentQuestion.answer}</span>
                  </div>
                  <p><MathRichText text={currentQuestion.explanation} /></p>
                  <button type="button" className="btn-link" onClick={() => setShowCitation(v => !v)}>
                    {showCitation ? 'Hide' : 'Show'} Source Citation ({currentQuestion.source_chunk_id})
                  </button>
                  {showCitation && (
                    <blockquote className="citation-quote">
                      &ldquo;{currentQuestion.citation_quote}&rdquo;
                      {quizzesById[currentQuestion.quiz_id]?.source_chunks?.find(
                        c => c.chunk_id === currentQuestion.source_chunk_id,
                      )?.text && (
                        <p className="muted-meta">
                          {
                            quizzesById[currentQuestion.quiz_id].source_chunks.find(
                              c => c.chunk_id === currentQuestion.source_chunk_id,
                            ).text
                          }
                        </p>
                      )}
                    </blockquote>
                  )}
                  <div className="fsrs-ratings">
                    {[
                      { r: 1, label: 'Again (10m)' },
                      { r: 2, label: 'Hard (1d+)' },
                      { r: 3, label: 'Good (FSRS)' },
                      { r: 4, label: 'Easy (Bonus)' },
                    ].map(btn => (
                      <button key={btn.r} type="button" className="btn-secondary" onClick={() => handleRateCard(btn.r)}>
                        {btn.label}
                      </button>
                    ))}
                  </div>
                </div>
              )}
            </div>
          ) : null}
        </div>
      )}

      {tab === 'weak' && (
        <div className="quiz-panel">
          <h3>Weak Topics Ranked by FSRS Lapses &amp; Accuracy</h3>
          {weakTopics.length === 0 ? (
            <p className="muted-meta">Answer a few quiz questions first to see weak-topic analytics.</p>
          ) : (
            <div className="weak-list">
              {weakTopics.map(w => (
                <div key={w.topic} className="weak-row-item">
                  <div className="weak-head">
                    <strong>{w.topic}</strong>
                    <span>{Math.round(w.accuracy * 100)}% accuracy • {w.totalLapses} lapses • score {w.weaknessScore}</span>
                    <button
                      type="button"
                      className="btn-secondary"
                      onClick={() =>
                        startSession(
                          `Drill: ${w.topic}`,
                          questions.filter(q => (q.topic || '').trim().toLowerCase() === w.topic.toLowerCase()),
                        )
                      }
                    >
                      Drill Topic
                    </button>
                  </div>
                  <div className="weak-bar">
                    <div className="weak-bar-fill" style={{ width: `${Math.max(8, Math.round(w.accuracy * 100))}%` }} />
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {tab === 'research' && (
        <div className="quiz-panel research-grid">
          <div>
            <h3>LaTeX &amp; Markdown Note Preview</h3>
            <select value={previewNote?.id ?? ''} onChange={e => setPreviewNoteId(e.target.value)}>
              {notes.map(n => (
                <option key={n.id} value={n.id}>{n.title || 'Untitled Note'}</option>
              ))}
            </select>
            {previewNote && (
              <div className="math-preview-box">
                {(previewNote.body || '').split('\n').map((line, i) => (
                  <p key={i}><MathRichText text={line || ' '} /></p>
                ))}
              </div>
            )}
          </div>
          <div>
            <h3>BibTeX Quick Importer</h3>
            <textarea
              rows={5}
              value={bibtexInput}
              onChange={e => setBibtexInput(e.target.value)}
              placeholder="@article{shannon1948, author={Shannon, C.}, title={...}, journal={...}, year={1948}}"
            />
            {bibEntries.map(e => (
              <div key={e.key} className="bib-card">
                <strong>[{e.key}]</strong> {e.author} ({e.year}). <em>{e.title}</em>. {e.venue}
              </div>
            ))}
          </div>
        </div>
      )}
    </section>
  );
}
