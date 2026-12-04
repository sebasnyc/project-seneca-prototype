// Offline practice: one deck (id) or today's queue (id = "queue"). Every answer is stored locally first.
import React, { useMemo, useState } from 'react';
import { ScrollView, View, Text } from 'react-native';
import { Stack, router, useLocalSearchParams } from 'expo-router';
import type { Deck, QuizItem, CardItem } from '@seneca/core';
import { Button, Card, Label, Body } from '../../components/ui';
import { MathText } from '../../components/MathView';
import { useSnapshot } from '../../components/hooks';
import { answer, queue } from '../../lib/study';
import { c, space } from '../../lib/theme';

interface Step { deck: Deck; index: number; }

export default function Practice() {
  const { id, start } = useLocalSearchParams<{ id: string; start?: string }>();
  const snap = useSnapshot();
  const [pos, setPos] = useState(0);
  const [picked, setPicked] = useState<number | null>(null);
  const [revealed, setRevealed] = useState(false);
  const [results, setResults] = useState<boolean[]>([]);

  // Freeze the step list when the session starts so answering doesn't reshuffle it.
  const steps = useMemo<Step[]>(() => {
    if (!snap) return [];
    if (id === 'queue') return queue(snap, 10).map(r => ({ deck: snap.decks.find(d => d.id === r.deck)!, index: r.index })).filter(s => s.deck);
    const deck = snap.decks.find(d => d.id === id);
    if (!deck) return [];
    const all = deck.items.map((_, index) => ({ deck, index }));
    const s = Number(start ?? 0);
    return s > 0 && s < all.length ? [...all.slice(s), ...all.slice(0, s)] : all;
  }, [snap === null, id]);

  if (!snap) return null;
  const title = id === 'queue' ? "Today's review" : steps[0]?.deck.name ?? 'Practice';
  if (!steps.length) return <View style={{ padding: space * 3 }}><Stack.Screen options={{ title }} /><Body muted>Nothing to practice here.</Body></View>;

  if (pos >= steps.length) {
    const matched = results.filter(Boolean).length;
    return (
      <ScrollView contentContainerStyle={{ padding: space * 2 }}>
        <Stack.Screen options={{ title }} />
        <Card>
          <Label>SESSION COMPLETE</Label>
          <Text style={{ fontSize: 28, fontWeight: '700', color: c.ink }}>{matched} / {results.length}</Text>
          <Body muted>{steps[0].deck.kind === 'quiz' ? 'matched the answer key.' : 'recalled.'} Results are saved on this phone and sync to your computer.</Body>
          <Body muted>Missed cards come back tomorrow; recalled ones move further out on your review ladder.</Body>
        </Card>
        <Button kind="primary" title="Done" onPress={() => router.back()} />
      </ScrollView>
    );
  }

  const { deck, index } = steps[pos];
  const item = deck.items[index];
  const next = () => { setPos(p => p + 1); setPicked(null); setRevealed(false); };
  const record = async (value: number | boolean, easy = false) => { const m = await answer(deck, index, value, easy); setResults(r => [...r, m]); return m; };

  return (
    <ScrollView contentContainerStyle={{ padding: space * 2 }}>
      <Stack.Screen options={{ title }} />
      <Label>{pos + 1} OF {steps.length} · {deck.name}</Label>
      <View style={{ height: 4, backgroundColor: c.sunken, marginBottom: space * 2 }}>
        <View style={{ height: 4, width: `${(pos / steps.length) * 100}%`, backgroundColor: c.gold }} />
      </View>
      {deck.kind === 'quiz' ? (() => {
        const q = item as QuizItem;
        return (
          <>
            <Card><MathText text={q.question} size={18} bold /></Card>
            {q.choices.map((choice, i) => {
              const state = picked === null ? 'idle' : i === q.answer ? 'right' : i === picked ? 'wrong' : 'idle';
              return (
                <Card key={i} style={{ padding: 0, borderColor: state === 'right' ? c.teal : state === 'wrong' ? c.red : c.border,
                  backgroundColor: state === 'right' ? c.tealWash : c.paper, borderWidth: state === 'idle' ? 1 : 2 }}>
                  <Button kind="ghost" title="" disabled={picked !== null} onPress={async () => { setPicked(i); await record(i); }}
                    style={{ position: 'absolute', top: 0, left: 0, right: 0, bottom: 0, zIndex: 1, marginVertical: 0 }} />
                  <View style={{ padding: space * 1.5, flexDirection: 'row', gap: 10 }}>
                    <Text style={{ color: c.goldDeep, fontFamily: 'monospace', fontWeight: '700' }}>{String.fromCharCode(65 + i)}</Text>
                    <View style={{ flex: 1 }}><MathText text={choice} size={16} /></View>
                  </View>
                </Card>
              );
            })}
            {picked !== null && (
              <>
                <Card style={{ backgroundColor: c.wash }}>
                  <Label>{picked === q.answer ? 'MATCHES THE ANSWER KEY' : 'DOES NOT MATCH THE ANSWER KEY'}</Label>
                  <MathText text={q.explanation} size={15} />
                  {!deck.key_reviewed && <Text style={{ color: c.muted, fontSize: 12, marginTop: 6 }}>This answer key has not been reviewed yet.</Text>}
                </Card>
                <Button kind="primary" title={pos + 1 < steps.length ? 'Next' : 'Finish'} onPress={next} />
              </>
            )}
          </>
        );
      })() : (() => {
        const f = item as CardItem;
        return (
          <>
            <Card><Label>FRONT</Label><MathText text={f.front} size={18} bold /></Card>
            {revealed ? (
              <>
                <Card style={{ backgroundColor: c.wash }}><Label>BACK</Label><MathText text={f.back} size={16} /></Card>
                <View style={{ flexDirection: 'row', gap: 8 }}>
                  <Button title="Again" style={{ flex: 1 }} onPress={async () => { await record(false); next(); }} />
                  <Button kind="primary" title="Recall" style={{ flex: 1 }} onPress={async () => { await record(true); next(); }} />
                  <Button title="Easy" style={{ flex: 1 }} onPress={async () => { await record(true, true); next(); }} />
                </View>
              </>
            ) : <Button kind="primary" title="Show answer" onPress={() => setRevealed(true)} />}
          </>
        );
      })()}
    </ScrollView>
  );
}
