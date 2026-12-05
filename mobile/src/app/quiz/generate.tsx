import React, { useMemo, useState } from 'react';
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
import { useRouter } from 'expo-router';
import { useSnapshot } from '../../lib/study';
import { generateServerQuiz } from '../../lib/quizStore';
import { c, font, radius, space } from '../../lib/theme';

export default function GenerateQuizScreen() {
  const router = useRouter();
  const snap = useSnapshot();
  const notes = useMemo(
    () => (snap ? [...snap.notes].sort((a, b) => b.updatedAt.localeCompare(a.updatedAt)) : []),
    [snap],
  );

  const [selectedIds, setSelectedIds] = useState<string[]>([]);
  const [title, setTitle] = useState('');
  const [rawText, setRawText] = useState('');
  const [questionCount, setQuestionCount] = useState(8);
  const [focusTopic, setFocusTopic] = useState('');
  const [loading, setLoading] = useState(false);

  const toggleNote = (id: string) => {
    setSelectedIds(prev => (prev.includes(id) ? prev.filter(x => x !== id) : [...prev, id]));
  };

  const handleGenerate = async () => {
    const picked = notes.filter(n => selectedIds.includes(n.id));
    if (picked.length === 0 && rawText.trim().length < 30) {
      Alert.alert('Add source material', 'Select at least 1 note (3+ recommended) or paste course material.');
      return;
    }

    setLoading(true);
    try {
      const result = await generateServerQuiz({
        title: title.trim() || undefined,
        notes: picked.map(n => ({ id: n.id, title: n.title, body: n.body })),
        raw_text: rawText.trim() || undefined,
        question_count: questionCount,
        topics_focus: focusTopic.trim() ? [focusTopic.trim()] : undefined,
      });
      router.replace(`/quiz/session?quizId=${encodeURIComponent(result.quiz.id)}`);
    } catch (err) {
      Alert.alert('Quiz generation failed', err instanceof Error ? err.message : String(err));
    } finally {
      setLoading(false);
    }
  };

  return (
    <ScrollView contentContainerStyle={s.container}>
      <Text style={s.heading}>Generate Grounded Quiz</Text>
      <Text style={s.sub}>
        Runs inside SENECA&apos;s Supabase Edge Function (`gemini-4-hydrogen`). Every question cites a source chunk.
      </Text>

      <Text style={s.label}>Quiz Title (optional)</Text>
      <TextInput
        style={s.input}
        value={title}
        onChangeText={setTitle}
        placeholder="e.g., Midterm Review: Thermodynamics"
        placeholderTextColor={c.muted}
      />

      <Text style={s.label}>Questions ({questionCount})</Text>
      <View style={s.chipsRow}>
        {[5, 8, 12, 16].map(n => (
          <Pressable
            key={n}
            onPress={() => setQuestionCount(n)}
            style={[s.chip, questionCount === n && s.chipActive]}
          >
            <Text style={[s.chipText, questionCount === n && s.chipTextActive]}>{n}</Text>
          </Pressable>
        ))}
      </View>

      <Text style={s.label}>Focus Topic (optional)</Text>
      <TextInput
        style={s.input}
        value={focusTopic}
        onChangeText={setFocusTopic}
        placeholder="e.g., Entropy, Bayes Theorem"
        placeholderTextColor={c.muted}
      />

      <Text style={s.label}>Select Encrypted Notes ({selectedIds.length} selected)</Text>
      <View style={s.list}>
        {notes.length === 0 ? (
          <Text style={s.empty}>No notes saved yet. Paste lecture notes or syllabus text below.</Text>
        ) : (
          notes.map(note => {
            const checked = selectedIds.includes(note.id);
            return (
              <Pressable
                key={note.id}
                onPress={() => toggleNote(note.id)}
                style={[s.noteCard, checked && s.noteCardChecked]}
              >
                <View style={s.noteHeader}>
                  <Text style={s.noteTitle} numberOfLines={1}>
                    {checked ? '[x] ' : '[ ] '}
                    {note.title}
                  </Text>
                </View>
                <Text style={s.notePreview} numberOfLines={2}>
                  {note.body}
                </Text>
              </Pressable>
            );
          })
        )}
      </View>

      <Text style={s.label}>Or Paste Extra Lecture / Slide Text</Text>
      <TextInput
        style={[s.input, s.multiline]}
        value={rawText}
        onChangeText={setRawText}
        placeholder="Paste definitions, formulas ($...$), or slide excerpts..."
        placeholderTextColor={c.muted}
        multiline
        textAlignVertical="top"
      />

      <Pressable
        style={[s.button, loading && s.buttonDisabled]}
        onPress={handleGenerate}
        disabled={loading}
      >
        {loading ? (
          <ActivityIndicator color={c.nightInk} />
        ) : (
          <Text style={s.buttonText}>Generate Quiz</Text>
        )}
      </Pressable>
    </ScrollView>
  );
}

const s = StyleSheet.create({
  container: { padding: space.lg, gap: space.md, paddingBottom: 48 },
  heading: { fontSize: font.page, fontWeight: '700', color: c.ink },
  sub: { fontSize: font.label + 1, color: c.muted, lineHeight: 19 },
  label: { fontSize: font.label, fontWeight: '700', color: c.ink, textTransform: 'uppercase', letterSpacing: 0.6, marginTop: 4 },
  input: {
    backgroundColor: c.paper,
    borderWidth: 1,
    borderColor: c.border,
    borderRadius: radius,
    paddingHorizontal: space.md,
    paddingVertical: space.sm + 2,
    fontSize: font.body - 1,
    color: c.ink,
  },
  multiline: { minHeight: 110 },
  chipsRow: { flexDirection: 'row', gap: space.sm },
  chip: {
    paddingHorizontal: space.md,
    paddingVertical: space.sm,
    borderRadius: radius,
    borderWidth: 1,
    borderColor: c.border,
    backgroundColor: c.paper,
  },
  chipActive: { backgroundColor: c.goldWash, borderColor: c.goldDeep },
  chipText: { color: c.muted, fontWeight: '600' },
  chipTextActive: { color: c.ink },
  list: { gap: space.sm },
  empty: { color: c.muted, fontStyle: 'italic' },
  noteCard: {
    backgroundColor: c.paper,
    borderWidth: 1,
    borderColor: c.border,
    borderRadius: radius,
    padding: space.md,
    gap: 4,
  },
  noteCardChecked: { borderColor: c.teal, backgroundColor: c.tealWash },
  noteTitle: { fontSize: font.body, fontWeight: '600', color: c.ink },
  noteHeader: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' },
  notePreview: { fontSize: font.label + 1, color: c.muted },
  button: {
    backgroundColor: c.night,
    borderRadius: radius,
    paddingVertical: space.md + 2,
    alignItems: 'center',
    marginTop: space.sm,
  },
  buttonDisabled: { opacity: 0.6 },
  buttonText: { color: c.nightInk, fontWeight: '700', fontSize: font.body },
});
