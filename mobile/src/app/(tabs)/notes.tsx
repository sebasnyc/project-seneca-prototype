import React, { useMemo, useState } from 'react';
import { SectionList, Pressable, Text, View } from 'react-native';
import { router } from 'expo-router';
import { Card, Field, Label, Empty } from '../../components/ui';
import { useSnapshot } from '../../components/hooks';
import { subjectName } from '../../lib/study';
import { SyncLine } from '../../components/SyncLine';
import { c, space } from '../../lib/theme';

export default function Notes() {
  const snap = useSnapshot();
  const [q, setQ] = useState('');
  const sections = useMemo(() => {
    if (!snap) return [];
    const needle = q.trim().toLowerCase();
    const notes = snap.notes.filter(n => !needle || n.title.toLowerCase().includes(needle) || n.body.toLowerCase().includes(needle) || n.tags.some(t => t.toLowerCase().includes(needle)));
    const groups = new Map<string, typeof notes>();
    for (const n of notes) { const k = subjectName(snap.subjects, n.subject); groups.set(k, [...(groups.get(k) ?? []), n]); }
    return [...groups.entries()].sort(([a], [b]) => a.localeCompare(b))
      .map(([title, data]) => ({ title, data: data.sort((a, b) => b.updated_at.localeCompare(a.updated_at)) }));
  }, [snap, q]);
  return (
    <SectionList
      contentContainerStyle={{ padding: space * 2 }}
      sections={sections}
      keyExtractor={n => n.id}
      stickySectionHeadersEnabled={false}
      ListHeaderComponent={<View><SyncLine /><Field placeholder="Search notes" value={q} onChangeText={setQ} clearButtonMode="while-editing" /></View>}
      renderSectionHeader={({ section }) => <View style={{ marginTop: space * 2 }}><Label>{section.title}</Label></View>}
      renderItem={({ item }) => (
        <Pressable onPress={() => router.push({ pathname: '/note/[id]', params: { id: item.id } })}>
          <Card style={{ paddingVertical: space * 1.5 }}>
            <Text style={{ fontSize: 16, fontWeight: '600', color: c.ink }}>{item.title}</Text>
            <Text numberOfLines={2} style={{ color: c.muted, marginTop: 2 }}>{item.body.replace(/[#*_`>$\\]/g, '').slice(0, 160) || 'Empty note'}</Text>
          </Card>
        </Pressable>
      )}
      ListEmptyComponent={snap ? <Empty title={q ? 'No matches' : 'No notes yet'} body={q ? 'Try another word.' : 'Notes from Seneca on your computer appear here after sync.'} /> : undefined}
    />
  );
}
