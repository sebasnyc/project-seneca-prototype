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
import { MathText } from '../../components/MathView';
import { queue } from '../../lib/study';
import { syncNow } from '../../lib/sync';
import { syncQuizzesNow, useQuizDashboard, useSnapshot, useSyncStatus } from '../../lib/quizStore';
import { c, font, radius, space } from '../../lib/theme';

const MICRO_SIZES = [5, 10, 20] as const;
const S = { sm: space, md: space * 1.5, lg: space * 2, xl: space * 3 };

export default function Today() {
  const router = useRouter();
  const snap = useSnapshot();
  const status = useSyncStatus();
  const [sessionSize, setSessionSize] = useState<number>(10);
  const [syncing, setSyncing] = useState(false);

  const quizDash = useQuizDashboard(sessionSize);
  const rows = snap ? queue(snap, sessionSize) : [];
  const dueFlashcards = rows.filter(r => !r.new).length;
  const fsrsDue = quizDash?.dailyQueue ?? [];
  const pendingQuizSync = quizDash?.pendingSync ?? 0;

  const handleSyncAll = async () => {
    setSyncing(true);
    try {
      await Promise.all([syncNow().catch(() => null), syncQuizzesNow().catch(() => null)]);
    } catch (err) {
      Alert.alert('Offline mode', err instanceof Error ? err.message : String(err));
    } finally {
      setSyncing(false);
    }
  };

  return (
    <ScrollView contentContainerStyle={s.container}>
      <View style={s.headerRow}>
        <View style={{ flex: 1 }}>
          <Text style={s.title}>Today</Text>
          <Text style={s.sub}>
            {status.state === 'syncing' ? 'Syncing vault...' : `${fsrsDue.length} FSRS cards • ${dueFlashcards} flashcards due`}
          </Text>
        </View>
        <Pressable style={s.syncPill} onPress={handleSyncAll} disabled={syncing}>
          {syncing ? (
            <ActivityIndicator size="small" color={c.ink} />
          ) : (
            <Text style={s.syncText}>
              {pendingQuizSync > 0 ? `Sync (${pendingQuizSync})` : 'Sync'}
            </Text>
          )}
        </Pressable>
      </View>

      <View style={s.card}>
        <Text style={s.kicker}>COMMUTE MICRO-SESSION (FSRS)</Text>
        <Text style={s.cardTitle}>
          {fsrsDue.length > 0
            ? `${fsrsDue.length} grounded questions ready offline`
            : 'No FSRS quiz questions due right now'}
        </Text>
        <View style={s.chipsRow}>
          {MICRO_SIZES.map(n => (
            <Pressable
              key={n}
              style={[s.chip, sessionSize === n && s.chipActive]}
              onPress={() => setSessionSize(n)}
            >
              <Text style={[s.chipText, sessionSize === n && s.chipTextActive]}>{n} cards</Text>
            </Pressable>
          ))}
        </View>
        <View style={s.actionsRow}>
          <Pressable
            style={[s.primaryBtn, fsrsDue.length === 0 && s.btnDisabled]}
            disabled={fsrsDue.length === 0}
            onPress={() => router.push(`/quiz/session?mode=queue&limit=${sessionSize}`)}
          >
            <Text style={s.primaryText}>Start FSRS Queue</Text>
          </Pressable>
          <Pressable style={s.secondaryBtn} onPress={() => router.push('/quiz/generate')}>
            <Text style={s.secondaryText}>+ New Quiz</Text>
          </Pressable>
        </View>
      </View>

      {fsrsDue.length > 0 && (
        <View style={s.section}>
          <Text style={s.sectionTitle}>Up Next (FSRS)</Text>
          {fsrsDue.slice(0, 4).map(item => (
            <Pressable
              key={item.question_id}
              style={s.rowCard}
              onPress={() => router.push(`/quiz/session?mode=queue&limit=${sessionSize}`)}
            >
              <View style={s.rowMeta}>
                <Text style={s.topicBadge}>{item.topic}</Text>
                <Text style={s.mutedSmall}>
                  {item.is_new ? 'New' : `R ${Math.round(item.retrievability * 100)}%`}
                </Text>
              </View>
              <MathText text={item.question} size={15} />
            </Pressable>
          ))}
        </View>
      )}

      <View style={s.section}>
        <Text style={s.sectionTitle}>Flashcard Decks Due ({rows.length})</Text>
        {rows.length === 0 ? (
          <Text style={s.muted}>No encrypted deck flashcards due right now.</Text>
        ) : (
          rows.slice(0, 6).map(r => (
            <Pressable
              key={`${r.deck}:${r.index}`}
              style={s.rowCard}
              onPress={() => router.push(`/quiz/${encodeURIComponent(r.deck)}`)}
            >
              <Text style={s.topicBadge}>{r.name}</Text>
              <MathText text={r.prompt} size={15} bold />
            </Pressable>
          ))
        )}
      </View>
    </ScrollView>
  );
}

const s = StyleSheet.create({
  container: { padding: S.lg, gap: S.lg, paddingBottom: 40 },
  headerRow: { flexDirection: 'row', alignItems: 'center', gap: S.md },
  title: { fontSize: font.hero, fontWeight: '700', color: c.ink },
  sub: { fontSize: font.label + 1, color: c.muted, marginTop: 2 },
  syncPill: {
    backgroundColor: c.paper,
    borderWidth: 1,
    borderColor: c.strong,
    borderRadius: 999,
    paddingHorizontal: S.md,
    paddingVertical: S.sm,
  },
  syncText: { fontSize: font.label, fontWeight: '700', color: c.ink },
  card: {
    backgroundColor: c.paper,
    borderWidth: 1,
    borderColor: c.border,
    borderRadius: radius,
    padding: S.lg,
    gap: S.md,
  },
  kicker: { fontSize: font.label, fontWeight: '700', color: c.goldDeep, letterSpacing: 0.7 },
  cardTitle: { fontSize: font.section, fontWeight: '700', color: c.ink },
  chipsRow: { flexDirection: 'row', gap: S.sm },
  chip: {
    paddingHorizontal: S.md,
    paddingVertical: 6,
    borderRadius: 999,
    borderWidth: 1,
    borderColor: c.border,
    backgroundColor: c.bg,
  },
  chipActive: { backgroundColor: c.goldWash, borderColor: c.goldDeep },
  chipText: { fontSize: font.label, fontWeight: '600', color: c.muted },
  chipTextActive: { color: c.ink },
  actionsRow: { flexDirection: 'row', gap: S.sm },
  primaryBtn: {
    flex: 1,
    backgroundColor: c.night,
    borderRadius: radius,
    paddingVertical: S.md,
    alignItems: 'center',
  },
  btnDisabled: { opacity: 0.45 },
  primaryText: { color: c.nightInk, fontWeight: '700', fontSize: font.body - 1 },
  secondaryBtn: {
    backgroundColor: c.tealWash,
    borderRadius: radius,
    paddingHorizontal: S.md,
    paddingVertical: S.md,
    alignItems: 'center',
  },
  secondaryText: { color: c.teal, fontWeight: '700', fontSize: font.body - 1 },
  section: { gap: S.sm },
  sectionTitle: { fontSize: font.section, fontWeight: '700', color: c.ink },
  rowCard: {
    backgroundColor: c.paper,
    borderWidth: 1,
    borderColor: c.border,
    borderRadius: radius,
    padding: S.md,
    gap: 6,
  },
  rowMeta: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' },
  topicBadge: { fontSize: font.label, fontWeight: '700', color: c.teal },
  mutedSmall: { fontSize: font.label, color: c.muted },
  muted: { color: c.muted },
});
