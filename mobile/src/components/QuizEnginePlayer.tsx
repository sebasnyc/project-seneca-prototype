import React, { useMemo, useRef, useState } from 'react';
import {
  ActivityIndicator,
  Alert,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  View,
} from 'react-native';
import {
  gradeQuizAnswer,
  type FSRSCardState,
  type FSRSRating,
  type QuizQuestion,
  type QuizRecord,
} from '@seneca/core';
import { MathText } from './MathView';
import { recordQuizAnswerOffline, syncQuizzesNow } from '../lib/quizStore';
import { c, font, radius, space } from '../lib/theme';

interface AnsweredSummary {
  question: QuizQuestion;
  userAnswer: string;
  correct: boolean;
  rating: FSRSRating;
  nextState: FSRSCardState;
}

const RATINGS: Array<{ value: FSRSRating; label: string; hint: string; bg: string }> = [
  { value: 1, label: 'Again', hint: '10m', bg: '#fee2e2' },
  { value: 2, label: 'Hard', hint: '1d+', bg: '#fef3c7' },
  { value: 3, label: 'Good', hint: 'FSRS', bg: c.tealWash },
  { value: 4, label: 'Easy', hint: 'Bonus', bg: c.goldWash },
];

export function QuizEnginePlayer({
  title,
  questions,
  quizzesById,
  onDone,
}: {
  title: string;
  questions: QuizQuestion[];
  quizzesById: Record<string, QuizRecord>;
  onDone: () => void;
}) {
  const [index, setIndex] = useState(0);
  const [draftAnswer, setDraftAnswer] = useState('');
  const [submitted, setSubmitted] = useState<{ answer: string; correct: boolean } | null>(null);
  const [showCitation, setShowCitation] = useState(false);
  const [saving, setSaving] = useState(false);
  const [syncing, setSyncing] = useState(false);
  const [history, setHistory] = useState<AnsweredSummary[]>([]);
  const cardStartedAt = useRef<number>(Date.now());

  const current = questions[index];
  const finished = index >= questions.length;

  const sourceChunk = useMemo(() => {
    if (!current) return null;
    const quiz = quizzesById[current.quiz_id];
    return quiz?.source_chunks?.find(ch => ch.chunk_id === current.source_chunk_id) ?? null;
  }, [current, quizzesById]);

  if (questions.length === 0) {
    return (
      <View style={s.centered}>
        <Text style={s.doneTitle}>All caught up</Text>
        <Text style={s.muted}>No due FSRS cards or matching quiz questions right now.</Text>
        <Pressable style={s.primaryBtn} onPress={onDone}>
          <Text style={s.primaryBtnText}>Back</Text>
        </Pressable>
      </View>
    );
  }

  if (finished) {
    const correctCount = history.filter(h => h.correct).length;
    const pct = history.length ? Math.round((correctCount / history.length) * 100) : 0;

    const handleSync = async () => {
      setSyncing(true);
      try {
        const res = await syncQuizzesNow();
        if (res) {
          Alert.alert('Synced', `Pushed ${res.pushedReviews} reviews and updated ${res.updatedStates} FSRS cards.`);
        } else {
          Alert.alert('Saved Offline', 'Sign in and go online whenever you are ready to sync your FSRS progress.');
        }
      } catch (err) {
        Alert.alert('Offline queue preserved', err instanceof Error ? err.message : String(err));
      } finally {
        setSyncing(false);
      }
    };

    return (
      <ScrollView contentContainerStyle={s.container}>
        <Text style={s.kicker}>SESSION COMPLETE</Text>
        <Text style={s.doneTitle}>{title}</Text>
        <View style={s.scoreCard}>
          <Text style={s.scoreHero}>{pct}%</Text>
          <Text style={s.muted}>
            {correctCount} of {history.length} correct • Saved locally for FSRS spaced repetition
          </Text>
        </View>

        <View style={s.actionsRow}>
          <Pressable style={s.secondaryBtn} onPress={handleSync} disabled={syncing}>
            {syncing ? <ActivityIndicator color={c.ink} /> : <Text style={s.secondaryBtnText}>Sync Reviews</Text>}
          </Pressable>
          <Pressable style={s.primaryBtn} onPress={onDone}>
            <Text style={s.primaryBtnText}>Finish</Text>
          </Pressable>
        </View>

        <Text style={s.sectionTitle}>Question Review & Source Citations</Text>
        {history.map((item, i) => (
          <View key={`${item.question.id}-${i}`} style={[s.reviewCard, !item.correct && s.reviewWrong]}>
            <View style={s.metaRow}>
              <Text style={s.badge}>{item.question.topic}</Text>
              <Text style={s.badge}>
                {item.correct ? 'Correct' : 'Missed'} • Next {item.nextState.scheduled_days}d
              </Text>
            </View>
            <MathText text={item.question.question} size={15} bold />
            <Text style={s.answerLine}>Your answer: {item.userAnswer || '(blank)'}</Text>
            <Text style={s.answerLine}>Expected: {item.question.answer}</Text>
            <MathText text={item.question.explanation} size={14} />
            <Text style={s.quoteText}>
              Source [{item.question.source_chunk_id}]: &ldquo;{item.question.citation_quote}&rdquo;
            </Text>
          </View>
        ))}
      </ScrollView>
    );
  }

  const checkAnswer = (chosen: string) => {
    const clean = chosen.trim();
    if (!clean) return;
    const isCorrect = gradeQuizAnswer(current, clean);
    setSubmitted({ answer: clean, correct: isCorrect });
  };

  const rateAndNext = async (rating: FSRSRating) => {
    if (!submitted || saving) return;
    setSaving(true);
    try {
      const elapsedMs = Math.max(0, Date.now() - cardStartedAt.current);
      const res = await recordQuizAnswerOffline(current, submitted.answer, rating, elapsedMs);
      setHistory(prev => [
        ...prev,
        {
          question: current,
          userAnswer: submitted.answer,
          correct: res.correct,
          rating,
          nextState: res.state,
        },
      ]);
      setIndex(i => i + 1);
      setDraftAnswer('');
      setSubmitted(null);
      setShowCitation(false);
      cardStartedAt.current = Date.now();
    } finally {
      setSaving(false);
    }
  };

  return (
    <ScrollView contentContainerStyle={s.container}>
      <View style={s.metaRow}>
        <Text style={s.kicker}>
          {index + 1} / {questions.length} • {current.type.toUpperCase()}
        </Text>
        <Text style={s.badge}>
          {current.topic} • D{current.difficulty}
        </Text>
      </View>

      <View style={s.questionCard}>
        <MathText text={current.question} size={18} bold />
      </View>

      {!submitted ? (
        <View style={s.answerBox}>
          {current.type === 'mcq' && (
            <View style={s.optionsCol}>
              {current.options.map((opt, idx) => (
                <Pressable key={idx} style={s.optionBtn} onPress={() => checkAnswer(opt)}>
                  <MathText text={opt} size={15} />
                </Pressable>
              ))}
            </View>
          )}

          {current.type === 'true_false' && (
            <View style={s.tfRow}>
              {['True', 'False'].map(tf => (
                <Pressable key={tf} style={[s.optionBtn, s.tfBtn]} onPress={() => checkAnswer(tf)}>
                  <Text style={s.tfText}>{tf}</Text>
                </Pressable>
              ))}
            </View>
          )}

          {(current.type === 'short' || current.type === 'cloze') && (
            <View style={s.shortCol}>
              <TextInput
                style={s.input}
                value={draftAnswer}
                onChangeText={setDraftAnswer}
                placeholder={current.type === 'cloze' ? 'Fill the blank...' : 'Type your concise answer...'}
                placeholderTextColor={c.muted}
                autoCapitalize="none"
                onSubmitEditing={() => checkAnswer(draftAnswer)}
              />
              <Pressable style={s.primaryBtn} onPress={() => checkAnswer(draftAnswer)}>
                <Text style={s.primaryBtnText}>Check Answer</Text>
              </Pressable>
            </View>
          )}
        </View>
      ) : (
        <View style={s.feedbackCol}>
          <View style={[s.resultBanner, submitted.correct ? s.resultGood : s.resultBad]}>
            <Text style={s.resultTitle}>{submitted.correct ? 'Correct' : 'Not quite'}</Text>
            <Text style={s.answerLine}>Expected: {current.answer}</Text>
          </View>

          <View style={s.explainBox}>
            <Text style={s.label}>Explanation</Text>
            <MathText text={current.explanation} size={15} />
          </View>

          <Pressable style={s.citationToggle} onPress={() => setShowCitation(v => !v)}>
            <Text style={s.citationToggleText}>
              {showCitation ? 'Hide' : 'Show'} Source Citation ({current.source_chunk_id})
            </Text>
          </Pressable>

          {showCitation && (
            <View style={s.citationBox}>
              {sourceChunk && <Text style={s.sourceTitle}>{sourceChunk.source_title}</Text>}
              <Text style={s.quoteText}>&ldquo;{current.citation_quote}&rdquo;</Text>
              {sourceChunk && <Text style={s.chunkExcerpt}>{sourceChunk.text}</Text>}
            </View>
          )}

          <Text style={s.label}>Schedule Next Review (FSRS)</Text>
          <View style={s.ratingRow}>
            {RATINGS.map(r => (
              <Pressable
                key={r.value}
                style={[s.ratingBtn, { backgroundColor: r.bg }]}
                onPress={() => rateAndNext(r.value)}
                disabled={saving}
              >
                <Text style={s.ratingLabel}>{r.label}</Text>
                <Text style={s.ratingHint}>{r.hint}</Text>
              </Pressable>
            ))}
          </View>
        </View>
      )}
    </ScrollView>
  );
}

const s = StyleSheet.create({
  container: { padding: space.lg, gap: space.md, paddingBottom: 48 },
  centered: { flex: 1, padding: space.xl, justifyContent: 'center', alignItems: 'center', gap: space.md },
  kicker: { fontSize: font.label, fontWeight: '700', color: c.muted, letterSpacing: 0.7 },
  metaRow: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', gap: space.sm, flexWrap: 'wrap' },
  badge: {
    fontSize: font.label,
    color: c.teal,
    backgroundColor: c.tealWash,
    paddingHorizontal: 8,
    paddingVertical: 3,
    borderRadius: 6,
    overflow: 'hidden',
    fontWeight: '600',
  },
  questionCard: {
    backgroundColor: c.paper,
    borderWidth: 1,
    borderColor: c.border,
    borderRadius: radius,
    padding: space.lg,
  },
  answerBox: { gap: space.sm },
  optionsCol: { gap: space.sm },
  optionBtn: {
    backgroundColor: c.paper,
    borderWidth: 1,
    borderColor: c.border,
    borderRadius: radius,
    padding: space.md,
  },
  tfRow: { flexDirection: 'row', gap: space.md },
  tfBtn: { flex: 1, alignItems: 'center' },
  tfText: { fontSize: font.body, fontWeight: '700', color: c.ink },
  shortCol: { gap: space.sm },
  input: {
    backgroundColor: c.paper,
    borderWidth: 1,
    borderColor: c.border,
    borderRadius: radius,
    padding: space.md,
    fontSize: font.body,
    color: c.ink,
  },
  primaryBtn: {
    backgroundColor: c.night,
    borderRadius: radius,
    paddingVertical: space.md,
    paddingHorizontal: space.lg,
    alignItems: 'center',
  },
  primaryBtnText: { color: c.nightInk, fontWeight: '700', fontSize: font.body },
  secondaryBtn: {
    backgroundColor: c.paper,
    borderWidth: 1,
    borderColor: c.strong,
    borderRadius: radius,
    paddingVertical: space.md,
    paddingHorizontal: space.lg,
    alignItems: 'center',
    flex: 1,
  },
  secondaryBtnText: { color: c.ink, fontWeight: '700', fontSize: font.body },
  feedbackCol: { gap: space.md },
  resultBanner: { padding: space.md, borderRadius: radius, borderWidth: 1, gap: 4 },
  resultGood: { backgroundColor: c.tealWash, borderColor: c.teal },
  resultBad: { backgroundColor: '#fee2e2', borderColor: c.red },
  resultTitle: { fontSize: font.section, fontWeight: '700', color: c.ink },
  answerLine: { fontSize: font.label + 1, color: c.ink },
  explainBox: {
    backgroundColor: c.paper,
    borderWidth: 1,
    borderColor: c.border,
    borderRadius: radius,
    padding: space.md,
    gap: 6,
  },
  label: { fontSize: font.label, fontWeight: '700', color: c.muted, textTransform: 'uppercase', letterSpacing: 0.5 },
  citationToggle: { alignSelf: 'flex-start', paddingVertical: 4 },
  citationToggleText: { color: c.teal, fontWeight: '700', fontSize: font.label + 1 },
  citationBox: {
    backgroundColor: c.wash,
    borderLeftWidth: 3,
    borderLeftColor: c.goldDeep,
    padding: space.md,
    borderRadius: 6,
    gap: 6,
  },
  sourceTitle: { fontWeight: '700', fontSize: font.label + 1, color: c.ink },
  quoteText: { fontStyle: 'italic', color: c.ink, fontSize: font.label + 1 },
  chunkExcerpt: { color: c.muted, fontSize: font.label },
  ratingRow: { flexDirection: 'row', gap: space.sm },
  ratingBtn: {
    flex: 1,
    borderRadius: radius,
    paddingVertical: space.sm + 2,
    alignItems: 'center',
    borderWidth: 1,
    borderColor: c.border,
  },
  ratingLabel: { fontWeight: '700', color: c.ink, fontSize: font.label + 1 },
  ratingHint: { fontSize: 11, color: c.muted },
  doneTitle: { fontSize: font.page, fontWeight: '700', color: c.ink },
  scoreCard: {
    backgroundColor: c.paper,
    borderWidth: 1,
    borderColor: c.border,
    borderRadius: radius,
    padding: space.lg,
    alignItems: 'center',
    gap: 6,
  },
  scoreHero: { fontSize: 42, fontWeight: '800', color: c.teal },
  muted: { color: c.muted, textAlign: 'center' },
  actionsRow: { flexDirection: 'row', gap: space.md },
  sectionTitle: { fontSize: font.section, fontWeight: '700', color: c.ink, marginTop: space.sm },
  reviewCard: {
    backgroundColor: c.paper,
    borderWidth: 1,
    borderColor: c.border,
    borderRadius: radius,
    padding: space.md,
    gap: 6,
  },
  reviewWrong: { borderColor: c.red },
});
