import React, { useState } from 'react';
import {
  ActivityIndicator,
  Alert,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  View,
} from 'react-native';
import { useRouter } from 'expo-router';
import { useSnapshot } from '../../lib/study';
import { syncQuizzesNow, useQuizDashboard } from '../../lib/quizStore';
import { c, font, radius, space } from '../../lib/theme';

export default function Quizzes() {
  const router = useRouter();
  const snap = useSnapshot();
  const quizDash = useQuizDashboard(20);
  const [syncing, setSyncing] = useState(false);

  const decks = snap ? [...snap.decks].sort((a, b) => a.name.localeCompare(b.name)) : [];
  const quizzes = quizDash?.quizzes ?? [];
  const weakTopics = quizDash?.weakTopics ?? [];
  const questionsByQuiz = new Map<string, number>();
  for (const q of quizDash?.questions ?? []) {
    questionsByQuiz.set(q.quiz_id, (questionsByQuiz.get(q.quiz_id) ?? 0) + 1);
  }

  const handleSync = async () => {
    setSyncing(true);
    try {
      const res = await syncQuizzesNow();
      if (res) {
        Alert.alert('Quiz Sync Complete', `Pulled ${res.pulledQuizzes} quizzes • Pushed ${res.pushedReviews} reviews.`);
      } else {
        Alert.alert('Offline', 'Quizzes and offline reviews stay queued until you sign in online.');
      }
    } catch (err) {
      Alert.alert('Sync paused', err instanceof Error ? err.message : String(err));
    } finally {
      setSyncing(false);
    }
  };

  return (
    <ScrollView contentContainerStyle={s.container}>
      <View style={s.topRow}>
        <Pressable style={s.genBtn} onPress={() => router.push('/quiz/generate')}>
          <Text style={s.genBtnText}>+ Generate AI Quiz</Text>
        </Pressable>
        <Pressable style={s.syncBtn} onPress={handleSync} disabled={syncing}>
          {syncing ? (
            <ActivityIndicator size="small" color={c.ink} />
          ) : (
            <Text style={s.syncBtnText}>
              Sync{(quizDash?.pendingSync ?? 0) > 0 ? ` (${quizDash?.pendingSync})` : ''}
            </Text>
          )}
        </Pressable>
      </View>

      {weakTopics.length > 0 && (
        <View style={s.section}>
          <Text style={s.sectionTitle}>Weak Topics</Text>
          {weakTopics.slice(0, 5).map(w => {
            const pct = Math.round(w.accuracy * 100);
            return (
              <View key={w.topic} style={s.weakCard}>
                <View style={s.weakRow}>
                  <View style={{ flex: 1 }}>
                    <Text style={s.itemTitle}>{w.topic}</Text>
                    <Text style={s.meta}>
                      {pct}% accuracy • {w.totalLapses} lapses • {w.questionCount} cards
                    </Text>
                  </View>
                  <Pressable
                    style={s.drillBtn}
                    onPress={() => router.push(`/quiz/session?topic=${encodeURIComponent(w.topic)}`)}
                  >
                    <Text style={s.drillText}>Drill</Text>
                  </Pressable>
                </View>
                <View style={s.barBg}>
                  <View style={[s.barFill, { width: `${Math.min(100, Math.max(8, pct))}%` }]} />
                </View>
              </View>
            );
          })}
        </View>
      )}

      <View style={s.section}>
        <Text style={s.sectionTitle}>Offline Quizzes ({quizzes.length})</Text>
        {quizzes.length === 0 ? (
          <Text style={s.empty}>
            No quizzes downloaded yet. Tap &ldquo;+ Generate AI Quiz&rdquo; to build a citation-grounded quiz from your notes.
          </Text>
        ) : (
          quizzes.map(qz => (
            <Pressable
              key={qz.id}
              style={s.card}
              onPress={() => router.push(`/quiz/session?quizId=${encodeURIComponent(qz.id)}`)}
            >
              <Text style={s.itemTitle}>{qz.title}</Text>
              <Text style={s.meta}>
                {questionsByQuiz.get(qz.id) ?? 0} questions • {qz.model} • Ready offline
              </Text>
            </Pressable>
          ))
        )}
      </View>

      <View style={s.section}>
        <Text style={s.sectionTitle}>Flashcard Decks ({decks.length})</Text>
        {decks.length === 0 ? (
          <Text style={s.empty}>No synced decks yet.</Text>
        ) : (
          decks.map(d => (
            <Pressable
              key={d.id}
              style={s.card}
              onPress={() => router.push(`/quiz/${encodeURIComponent(d.id)}`)}
            >
              <Text style={s.itemTitle}>{d.name}</Text>
              <Text style={s.meta}>
                {snap?.cards.filter(card => card.deckId === d.id).length ?? 0} flashcards
              </Text>
            </Pressable>
          ))
        )}
      </View>
    </ScrollView>
  );
}

const s = StyleSheet.create({
  container: { padding: space.lg, gap: space.lg, paddingBottom: 40 },
  topRow: { flexDirection: 'row', gap: space.sm },
  genBtn: {
    flex: 1,
    backgroundColor: c.night,
    borderRadius: radius,
    paddingVertical: space.md,
    alignItems: 'center',
  },
  genBtnText: { color: c.nightInk, fontWeight: '700', fontSize: font.body - 1 },
  syncBtn: {
    backgroundColor: c.paper,
    borderWidth: 1,
    borderColor: c.strong,
    borderRadius: radius,
    paddingHorizontal: space.md,
    justifyContent: 'center',
    alignItems: 'center',
  },
  syncBtnText: { color: c.ink, fontWeight: '700', fontSize: font.label + 1 },
  section: { gap: space.sm },
  sectionTitle: { fontSize: font.section, fontWeight: '700', color: c.ink },
  weakCard: {
    backgroundColor: c.paper,
    borderWidth: 1,
    borderColor: c.border,
    borderRadius: radius,
    padding: space.md,
    gap: space.sm,
  },
  weakRow: { flexDirection: 'row', alignItems: 'center', gap: space.sm },
  drillBtn: {
    backgroundColor: c.tealWash,
    borderRadius: 8,
    paddingHorizontal: space.md,
    paddingVertical: 6,
  },
  drillText: { color: c.teal, fontWeight: '700', fontSize: font.label + 1 },
  barBg: { height: 6, borderRadius: 3, backgroundColor: c.sunken, overflow: 'hidden' },
  barFill: { height: 6, backgroundColor: c.teal },
  card: {
    backgroundColor: c.paper,
    borderWidth: 1,
    borderColor: c.border,
    borderRadius: radius,
    padding: space.md,
    gap: 4,
  },
  itemTitle: { fontSize: font.body, fontWeight: '700', color: c.ink },
  meta: { fontSize: font.label + 1, color: c.muted },
  empty: { color: c.muted, lineHeight: 20 },
});
