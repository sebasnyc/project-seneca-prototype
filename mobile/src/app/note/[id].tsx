import React, { useEffect, useState } from 'react';
import { KeyboardAvoidingView, Platform, View, Text, Alert } from 'react-native';
import { Stack, router, useLocalSearchParams } from 'expo-router';
import type { Note } from '@seneca/core';
import { NoteView } from '../../components/MathView';
import { Button, Field } from '../../components/ui';
import { useSnapshot } from '../../components/hooks';
import { saveNote } from '../../lib/study';
import { c, space } from '../../lib/theme';

export default function NoteScreen() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const snap = useSnapshot();
  const note = snap?.notes.find(n => n.id === id) as Note | undefined;
  const [editing, setEditing] = useState(false);
  const [title, setTitle] = useState('');
  const [body, setBody] = useState('');
  useEffect(() => { if (note && !editing) { setTitle(note.title); setBody(note.body); } }, [note?.updated_at, editing]);

  if (!snap) return null;
  if (!note) return <View style={{ padding: space * 3 }}><Text style={{ color: c.muted }}>This note is no longer available.</Text></View>;

  const openLink = (t: string) => {
    const target = snap.notes.find(n => n.title.toLowerCase() === t.toLowerCase() && n.subject === note.subject) ?? snap.notes.find(n => n.title.toLowerCase() === t.toLowerCase());
    if (target) router.push({ pathname: '/note/[id]', params: { id: target.id } });
    else Alert.alert('Not synced', `No note titled “${t}” is on this phone.`);
  };

  return (
    <KeyboardAvoidingView style={{ flex: 1, backgroundColor: c.bg }} behavior={Platform.OS === 'ios' ? 'padding' : undefined} keyboardVerticalOffset={90}>
      <Stack.Screen options={{ title: editing ? 'Edit note' : note.title,
        headerRight: () => editing
          ? <Button kind="ghost" title="Save" onPress={async () => { await saveNote(note, title, body); setEditing(false); }} />
          : <Button kind="ghost" title="Edit" onPress={() => setEditing(true)} /> }} />
      {editing ? (
        <View style={{ flex: 1, padding: space * 2 }}>
          <Field value={title} onChangeText={setTitle} maxLength={120} autoCapitalize="sentences" style={{ fontWeight: '600' }} />
          <Field value={body} onChangeText={setBody} multiline textAlignVertical="top" autoCapitalize="sentences" maxLength={40000}
            style={{ flex: 1, paddingTop: 12, fontFamily: 'monospace', fontSize: 15 }} />
          <Text style={{ color: c.muted, fontSize: 12 }}>Markdown and $math$ supported. Your computer keeps the previous version in the note's history.</Text>
          <Button kind="ghost" title="Discard changes" onPress={() => setEditing(false)} />
        </View>
      ) : (
        <View style={{ flex: 1, paddingHorizontal: space * 2 }}>
          <NoteView markdown={note.body ? note.body : '_Empty note_'} onLink={openLink} />
        </View>
      )}
    </KeyboardAvoidingView>
  );
}
