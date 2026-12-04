import React from 'react';
import { FlatList, Pressable, Text } from 'react-native';
import { router } from 'expo-router';
import { Card, Label, Empty } from '../../components/ui';
import { useSnapshot } from '../../components/hooks';
import { subjectName } from '../../lib/study';
import { SyncLine } from '../../components/SyncLine';
import { c, space } from '../../lib/theme';

export default function Quizzes() {
  const snap = useSnapshot();
  const decks = snap ? [...snap.decks].sort((a, b) => a.name.localeCompare(b.name)) : [];
  const stats = (id: string) => {
    const a = snap!.attempts.filter(x => x.deck === id);
    return a.length ? `${a.filter(x => x.match).length}/${a.length} matched the answer key so far` : 'Not attempted yet';
  };
  return (
    <FlatList
      contentContainerStyle={{ padding: space * 2 }}
      data={decks}
      keyExtractor={d => d.id}
      ListHeaderComponent={<SyncLine />}
      renderItem={({ item }) => (
        <Pressable onPress={() => router.push({ pathname: '/quiz/[id]', params: { id: item.id } })}>
          <Card>
            <Label>{item.kind === 'quiz' ? 'QUIZ' : 'FLASHCARDS'} · {subjectName(snap!.subjects, item.subject)}</Label>
            <Text style={{ fontSize: 17, fontWeight: '600', color: c.ink }}>{item.name}</Text>
            <Text style={{ color: c.muted, marginTop: 2 }}>{item.items.length} item{item.items.length === 1 ? '' : 's'} · {stats(item.id)}{item.key_reviewed ? '' : ' · answer key not reviewed'}</Text>
          </Card>
        </Pressable>
      )}
      ListEmptyComponent={snap ? <Empty title="No quizzes yet" body="Quizzes and flashcards you make on your computer appear here and work offline." /> : undefined}
    />
  );
}
