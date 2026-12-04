import React from 'react';
import { FlatList, Pressable, RefreshControl, View } from 'react-native';
import { router } from 'expo-router';
import { Button, Card, Label, Title, Body, Empty } from '../../components/ui';
import { MathText } from '../../components/MathView';
import { useSnapshot, useSyncStatus } from '../../components/hooks';
import { SyncLine } from '../../components/SyncLine';
import { queue } from '../../lib/study';
import { syncNow } from '../../lib/sync';
import { c, space } from '../../lib/theme';

export default function Today() {
  const snap = useSnapshot();
  const status = useSyncStatus();
  const rows = snap ? queue(snap, 10) : [];
  const due = rows.filter(r => !r.new).length;
  return (
    <FlatList
      contentContainerStyle={{ padding: space * 2 }}
      data={rows}
      keyExtractor={r => `${r.deck}:${r.index}`}
      refreshControl={<RefreshControl refreshing={status.state === 'syncing'} onRefresh={() => { syncNow('manual'); }} tintColor={c.gold} />}
      ListHeaderComponent={
        <View>
          <SyncLine />
          <Card>
            <Label>TODAY'S REVIEW</Label>
            <Title>{rows.length ? `${rows.length} card${rows.length === 1 ? '' : 's'} in your queue` : 'Queue clear'}</Title>
            <Body muted>{rows.length ? `${due} due for review, ${rows.length - due} new. Works offline.` : 'Nothing is due. New cards appear as you add quizzes on your computer.'}</Body>
            {rows.length > 0 && <Button kind="primary" title="Start review" onPress={() => router.push('/quiz/queue')} style={{ marginTop: space * 1.5 }} />}
          </Card>
        </View>}
      renderItem={({ item }) => (
        <Pressable onPress={() => router.push({ pathname: '/quiz/[id]', params: { id: item.deck, start: String(item.index) } })}>
          <Card style={{ paddingVertical: space * 1.5 }}>
            <Label>{item.new ? 'NEW' : 'DUE'} · {item.name}</Label>
            <MathText text={item.prompt} size={16} />
          </Card>
        </Pressable>
      )}
      ListEmptyComponent={snap && !snap.decks.length ? <Empty title="No quizzes yet" body="Make quizzes or flashcards in Seneca on your computer. They show up here after sync." />   : undefined}
    />
  );
}
