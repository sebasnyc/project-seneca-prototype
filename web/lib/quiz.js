// Shared client/server FSRS helpers, offline quiz grading, BibTeX parser, and STEM tokenizer for SENECA web.

export const DEFAULT_FSRS_WEIGHTS = [
  0.4872, 1.4003, 3.7145, 13.8206, 5.1618, 1.2298, 0.8975, 0.031,
  1.6474, 0.1367, 1.0461, 2.1072, 0.0793, 0.3246, 1.587, 0.2272, 2.8755,
];
const REQUEST_RETENTION = 0.9;
const MAXIMUM_INTERVAL = 36500;
const DAY_MS = 86_400_000;
const FSRS_FACTOR = 19 / 81;
const FSRS_DECAY = -0.5;

const clamp = (v, lo, hi) => Math.max(lo, Math.min(hi, v));

export function createInitialCardState(questionId, quizId, now = new Date()) {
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

export function forgettingCurve(elapsedDays, stability) {
  if (!stability || stability <= 0) return 0;
  return Math.pow(1 + (FSRS_FACTOR * Math.max(0, elapsedDays)) / stability, FSRS_DECAY);
}

export function cardRetrievability(card, now = new Date()) {
  if (!card || card.state === 'new' || !card.last_review || card.stability <= 0) return 0;
  const elapsed = Math.max(0, (now.getTime() - Date.parse(card.last_review)) / DAY_MS);
  return forgettingCurve(elapsed, card.stability);
}

function initDifficulty(rating, w = DEFAULT_FSRS_WEIGHTS) {
  return clamp(w[4] - (rating - 3) * w[5], 1, 10);
}

function initStability(rating, w = DEFAULT_FSRS_WEIGHTS) {
  return Math.max(0.1, w[rating - 1]);
}

function nextDifficulty(d, rating, w = DEFAULT_FSRS_WEIGHTS) {
  const next = d - w[6] * (rating - 3);
  return clamp(w[7] * initDifficulty(3, w) + (1 - w[7]) * next, 1, 10);
}

function nextRecallStability(d, s, r, rating, w = DEFAULT_FSRS_WEIGHTS) {
  const hardPenalty = rating === 2 ? w[15] : 1;
  const easyBonus = rating === 4 ? w[16] : 1;
  const growth =
    Math.exp(w[8]) *
    (11 - d) *
    Math.pow(s, -w[9]) *
    (Math.exp((1 - r) * w[10]) - 1) *
    hardPenalty *
    easyBonus;
  return Math.max(0.1, s * (1 + growth));
}

function nextForgetStability(d, s, r, w = DEFAULT_FSRS_WEIGHTS) {
  return Math.max(0.1, w[11] * Math.pow(d, -w[12]) * (Math.pow(s + 1, w[13]) - 1) * Math.exp((1 - r) * w[14]));
}

function nextIntervalDays(stability) {
  const raw = (stability / FSRS_FACTOR) * (Math.pow(REQUEST_RETENTION, 1 / FSRS_DECAY) - 1);
  return clamp(Math.round(raw), 1, MAXIMUM_INTERVAL);
}

export function scheduleFSRS(previous, rating, now = new Date()) {
  const lastMs = previous.last_review ? Date.parse(previous.last_review) : NaN;
  const elapsedDays = Number.isFinite(lastMs) ? Math.max(0, Math.floor((now.getTime() - lastMs) / DAY_MS)) : 0;

  let nextStability;
  let nextDiff;
  let nextState;
  let scheduledDays;
  let lapses = previous.lapses || 0;

  if (previous.state === 'new' || previous.reps === 0 || previous.stability <= 0) {
    nextDiff = initDifficulty(rating);
    nextStability = initStability(rating);
    if (rating === 1) {
      nextState = 'learning';
      scheduledDays = 0;
      lapses += 1;
    } else if (rating === 2) {
      nextState = 'learning';
      scheduledDays = 1;
    } else {
      nextState = 'review';
      scheduledDays = nextIntervalDays(nextStability);
    }
  } else {
    const r = forgettingCurve(elapsedDays, previous.stability);
    nextDiff = nextDifficulty(previous.difficulty, rating);
    if (rating === 1) {
      nextStability = nextForgetStability(nextDiff, previous.stability, r);
      nextState = 'relearning';
      scheduledDays = 0;
      lapses += 1;
    } else {
      nextStability = nextRecallStability(nextDiff, previous.stability, r, rating);
      nextState = 'review';
      scheduledDays = Math.max(1, nextIntervalDays(nextStability));
    }
  }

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
    reps: (previous.reps || 0) + 1,
    lapses,
    due: new Date(dueMs).toISOString(),
    last_review: nowIso,
    updated_at: nowIso,
  };
}

export function dailyQuizQueue(questions, statesByQuestionId, now = new Date(), limit = 20) {
  const dueItems = [];
  for (const q of questions) {
    const st = statesByQuestionId[q.id] ?? createInitialCardState(q.id, q.quiz_id, now);
    const dueTime = Date.parse(st.due);
    if (Number.isFinite(dueTime) && dueTime > now.getTime()) continue;
    dueItems.push({
      question_id: q.id,
      quiz_id: q.quiz_id,
      topic: q.topic || 'General',
      question: q.question,
      state: st.state,
      due: st.due,
      retrievability: cardRetrievability(st, now),
      is_new: st.state === 'new',
    });
  }

  dueItems.sort((a, b) => {
    if (a.is_new !== b.is_new) return Number(a.is_new) - Number(b.is_new);
    if (!a.is_new && Math.abs(a.retrievability - b.retrievability) > 0.01) {
      return a.retrievability - b.retrievability;
    }
    return Date.parse(a.due) - Date.parse(b.due);
  });

  return dueItems.slice(0, Math.max(1, limit));
}

export function computeWeakTopics(questions, statesByQuestionId, reviews, now = new Date()) {
  const byTopic = new Map();
  const qToTopic = new Map();

  for (const q of questions) {
    const topic = (q.topic || '').trim() || 'General';
    qToTopic.set(q.id, topic);
    let b = byTopic.get(topic);
    if (!b) {
      b = { qIds: new Set(), attempts: 0, correct: 0, lapses: 0, diffSum: 0, diffCount: 0, retSum: 0, retCount: 0 };
      byTopic.set(topic, b);
    }
    b.qIds.add(q.id);
    const st = statesByQuestionId[q.id];
    if (st) {
      b.lapses += st.lapses || 0;
      b.diffSum += st.difficulty ?? 5;
      b.diffCount += 1;
      if (st.state !== 'new') {
        b.retSum += cardRetrievability(st, now);
        b.retCount += 1;
      }
    }
  }

  for (const r of reviews) {
    const topic = qToTopic.get(r.question_id);
    if (!topic) continue;
    const b = byTopic.get(topic);
    if (!b) continue;
    b.attempts += 1;
    if (r.correct) b.correct += 1;
  }

  const summaries = [];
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

function normalizeAnswer(raw) {
  return String(raw ?? '')
    .trim()
    .toLowerCase()
    .replace(/^\$+|\$+$/g, '')
    .replace(/\\(?:text|mathrm)\{([^}]*)\}/g, '$1')
    .replace(/\s+/g, ' ');
}

export function gradeQuizAnswer(question, userAnswer) {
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
    if (Number.isInteger(idx) && idx >= 0 && idx < (question.options || []).length) {
      return normalizeAnswer(question.options[idx]) === expected;
    }
    return false;
  }

  if (given === expected) return true;
  return given.replace(/[.,;!?]+$/, '') === expected.replace(/[.,;!?]+$/, '');
}

export function parseBibtexQuick(source) {
  const entries = [];
  const headRe = /@(\w+)\s*\{\s*([^,\s]+)\s*,/gi;
  let match;
  while ((match = headRe.exec(source)) !== null) {
    const type = match[1].toLowerCase();
    const key = match[2].trim();
    const open = source.indexOf('{', match.index);
    let depth = 0;
    let end = source.length;
    for (let i = open; i < source.length; i++) {
      if (source[i] === '{') depth++;
      else if (source[i] === '}') {
        depth--;
        if (depth === 0) {
          end = i;
          break;
        }
      }
    }
    const body = source.slice(match.index + match[0].length, end);
    const getField = (name) => {
      const rx = new RegExp(`\\b${name}\\s*=\\s*(?:\\{([^}]*)\\}|"([^"]*)")`, 'i');
      const m = body.match(rx);
      return ((m && (m[1] || m[2])) || '').replace(/\s+/g, ' ').trim();
    };
    entries.push({
      key,
      type,
      title: getField('title') || key,
      author: getField('author') || 'Unknown',
      year: getField('year') || 'n.d.',
      venue: getField('journal') || getField('booktitle') || getField('publisher') || '',
      doi: getField('doi'),
    });
  }
  return entries;
}

const STEM_SYMBOLS = {
  '\\alpha': 'α', '\\beta': 'β', '\\gamma': 'γ', '\\delta': 'δ', '\\epsilon': 'ε', '\\varepsilon': 'ε',
  '\\zeta': 'ζ', '\\eta': 'η', '\\theta': 'θ', '\\iota': 'ι', '\\kappa': 'κ', '\\lambda': 'λ',
  '\\mu': 'μ', '\\nu': 'ν', '\\xi': 'ξ', '\\pi': 'π', '\\rho': 'ρ', '\\sigma': 'σ',
  '\\tau': 'τ', '\\upsilon': 'υ', '\\phi': 'φ', '\\varphi': 'φ', '\\chi': 'χ', '\\psi': 'ψ', '\\omega': 'ω',
  '\\Gamma': 'Γ', '\\Delta': 'Δ', '\\Theta': 'Θ', '\\Lambda': 'Λ', '\\Xi': 'Ξ', '\\Pi': 'Π',
  '\\Sigma': 'Σ', '\\Upsilon': 'Υ', '\\Phi': 'Φ', '\\Psi': 'Ψ', '\\Omega': 'Ω',
  '\\hbar': 'ℏ', '\\nabla': '∇', '\\partial': '∂', '\\infty': '∞', '\\ell': 'ℓ',
  '\\sum': '∑', '\\prod': '∏', '\\int': '∫', '\\oint': '∮', '\\iint': '∬',
  '\\approx': '≈', '\\equiv': '≡', '\\propto': '∝', '\\sim': '∼', '\\neq': '≠', '\\ne': '≠',
  '\\leq': '≤', '\\le': '≤', '\\geq': '≥', '\\ge': '≥', '\\ll': '≪', '\\gg': '≫',
  '\\times': '×', '\\cdot': '·', '\\div': '÷', '\\pm': '±', '\\mp': '∓',
  '\\rightarrow': '→', '\\to': '→', '\\leftarrow': '←', '\\leftrightarrow': '↔',
  '\\rightleftharpoons': '⇌', '\\leftrightharpoons': '⇌',
  '\\Rightarrow': '⇒', '\\Leftarrow': '⇐', '\\Leftrightarrow': '⇔',
  '\\uparrow': '↑', '\\downarrow': '↓', '\\langle': '⟨', '\\rangle': '⟩',
  '\\degree': '°', '\\circ': '°', '\\Angstrom': 'Å', '\\AA': 'Å', '\\ohm': 'Ω',
  '\\in': '∈', '\\notin': '∉', '\\subset': '⊂', '\\subseteq': '⊆', '\\cup': '∪', '\\cap': '∩',
  '\\forall': '∀', '\\exists': '∃', '\\neg': '¬', '\\land': '∧', '\\lor': '∨',
};

function readBracedArg(src, start) {
  if (src[start] !== '{') {
    return [src[start] ?? '', start + 1];
  }
  let depth = 0;
  let i = start;
  for (; i < src.length; i++) {
    if (src[i] === '{') depth++;
    else if (src[i] === '}') {
      depth--;
      if (depth === 0) return [src.slice(start + 1, i), i + 1];
    }
  }
  return [src.slice(start + 1), src.length];
}

function normalizeChemText(body) {
  let out = String(body || '').trim();
  out = out.replace(/<=>|<->/g, ' ⇌ ').replace(/->/g, ' → ').replace(/<-/g, ' ← ');
  out = out.replace(/\s+\^\s+/g, ' ↑ ').replace(/\s+v(?=\s|$)/g, ' ↓ ').replace(/\s+\*\s+/g, '·');
  out = out.replace(/([A-Za-z\])])(\d+)/g, '$1_{$2}');
  out = out.replace(/\^(\d*[+-])/g, '^{$1}');
  return out;
}

/**
 * Parses a LaTeX math/chemistry/physics expression into an AST of nodes
 * ({ type: 'text'|'sup'|'sub'|'frac'|'sqrt'|'vec'|'hat'|'bar'|'dot', ... })
 * so React renders real fractions, exponents, subscripts, isotopes, and vectors safely.
 */
export function parseStemAst(input) {
  let s = String(input ?? '').trim();
  s = s.replace(/\\(?:left|right|bigl|bigr|displaystyle|textstyle)\b/g, '');
  s = s.replace(/\\ce\{([^{}]+)\}/g, (_m, body) => normalizeChemText(body));
  s = s.replace(/\\pu\{([^{}]+)\}/g, (_m, body) => normalizeChemText(body));

  const nodes = [];
  let i = 0;
  const pushText = (t) => {
    if (!t) return;
    if (nodes.length && nodes[nodes.length - 1].type === 'text') nodes[nodes.length - 1].value += t;
    else nodes.push({ type: 'text', value: t });
  };

  while (i < s.length) {
    const ch = s[i];
    if (ch === '\\') {
      const m = s.slice(i).match(/^\\([A-Za-z]+)/);
      if (m) {
        const cmd = '\\' + m[1];
        let nextIdx = i + cmd.length;
        while (s[nextIdx] === ' ') nextIdx++;

        if (cmd === '\\frac' || cmd === '\\dfrac' || cmd === '\\tfrac') {
          const [num, i1] = readBracedArg(s, nextIdx);
          let j = i1;
          while (s[j] === ' ') j++;
          const [den, i2] = readBracedArg(s, j);
          nodes.push({ type: 'frac', num: parseStemAst(num), den: parseStemAst(den) });
          i = i2;
          continue;
        }
        if (cmd === '\\dv' || cmd === '\\pdv') {
          const [num, i1] = readBracedArg(s, nextIdx);
          let j = i1;
          while (s[j] === ' ') j++;
          const [den, i2] = readBracedArg(s, j);
          const dSym = cmd === '\\pdv' ? '∂' : 'd';
          nodes.push({ type: 'frac', num: parseStemAst(dSym + num), den: parseStemAst(dSym + den) });
          i = i2;
          continue;
        }
        if (cmd === '\\sqrt') {
          const [inner, i1] = readBracedArg(s, nextIdx);
          nodes.push({ type: 'sqrt', inner: parseStemAst(inner) });
          i = i1;
          continue;
        }
        if (cmd === '\\bra') {
          const [inner, i1] = readBracedArg(s, nextIdx);
          pushText('⟨');
          nodes.push(...parseStemAst(inner));
          pushText('|');
          i = i1;
          continue;
        }
        if (cmd === '\\ket') {
          const [inner, i1] = readBracedArg(s, nextIdx);
          pushText('|');
          nodes.push(...parseStemAst(inner));
          pushText('⟩');
          i = i1;
          continue;
        }
        if (cmd === '\\braket') {
          const [inner, i1] = readBracedArg(s, nextIdx);
          pushText('⟨');
          nodes.push(...parseStemAst(inner));
          pushText('⟩');
          i = i1;
          continue;
        }
        if (cmd === '\\vec' || cmd === '\\hat' || cmd === '\\bar' || cmd === '\\dot' || cmd === '\\ddot' || cmd === '\\overline') {
          const [inner, i1] = readBracedArg(s, nextIdx);
          const kind = cmd === '\\overline' ? 'bar' : cmd.slice(1);
          nodes.push({ type: kind, inner: parseStemAst(inner) });
          i = i1;
          continue;
        }
        if (cmd === '\\text' || cmd === '\\mathrm' || cmd === '\\mathbf' || cmd === '\\mathit' || cmd === '\\operatorname' || cmd === '\\boxed' || cmd === '\\unit') {
          const [inner, i1] = readBracedArg(s, nextIdx);
          if (cmd === '\\unit') pushText(' ');
          nodes.push(...parseStemAst(inner));
          i = i1;
          continue;
        }
        if (STEM_SYMBOLS[cmd]) {
          pushText(STEM_SYMBOLS[cmd]);
          i += cmd.length;
          continue;
        }
      }
      if (s[i + 1] === ' ' || s[i + 1] === ',' || s[i + 1] === ';') {
        pushText(' ');
        i += 2;
        continue;
      }
      pushText(s[i]);
      i += 1;
      continue;
    }

    if (ch === '^' || ch === '_') {
      const [inner, i1] = readBracedArg(s, i + 1);
      nodes.push({ type: ch === '^' ? 'sup' : 'sub', inner: parseStemAst(inner) });
      i = i1;
      continue;
    }
    if (ch === '{' || ch === '}') {
      i += 1;
      continue;
    }
    if (ch === '-' && s[i + 1] === '>') {
      pushText('→');
      i += 2;
      continue;
    }
    pushText(ch);
    i += 1;
  }
  return nodes;
}

const STEM_SPLIT_RE = /(\$\$[\s\S]+?\$\$|\\\[[\s\S]+?\\\]|\\\([\s\S]+?\\\)|(?<![\\\w$])\$(?![\s$])[^$\n]+?(?<!\s)\$(?![\d$])|\\ce\{[^{}\n]+\}|\\pu\{[^{}\n]+\})/g;

export function splitStemSegments(text) {
  const raw = String(text ?? '');
  return raw.split(STEM_SPLIT_RE).filter(Boolean).map((part) => {
    if (part.startsWith('$$') && part.endsWith('$$')) {
      return { kind: 'display', ast: parseStemAst(part.slice(2, -2)) };
    }
    if (part.startsWith('\\[') && part.endsWith('\\]')) {
      return { kind: 'display', ast: parseStemAst(part.slice(2, -2)) };
    }
    if ((part.startsWith('$') && part.endsWith('$')) || (part.startsWith('\\(') && part.endsWith('\\)'))) {
      const inner = part.startsWith('$') ? part.slice(1, -1) : part.slice(2, -2);
      return { kind: 'inline', ast: parseStemAst(inner) };
    }
    if (part.startsWith('\\ce{') || part.startsWith('\\pu{')) {
      return { kind: 'inline', ast: parseStemAst(part) };
    }
    return { kind: 'prose', value: part };
  });
}

export function formatMathDisplay(text) {
  let out = String(text ?? '');
  for (const [cmd, sym] of Object.entries(STEM_SYMBOLS)) {
    out = out.split(cmd).join(sym);
  }
  out = out.replace(/\\ce\{([^{}]+)\}/g, (_m, b) => normalizeChemText(b));
  out = out.replace(/\\pu\{([^{}]+)\}/g, (_m, b) => normalizeChemText(b));
  out = out.replace(/\\frac\{([^}]+)\}\{([^}]+)\}/g, '($1)/($2)');
  out = out.replace(/\\sqrt\{([^}]+)\}/g, '√($1)');
  out = out.replace(/\\(?:text|mathrm|mathbf)\{([^}]+)\}/g, '$1');
  return out;
}
