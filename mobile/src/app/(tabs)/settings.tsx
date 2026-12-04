import React, { useEffect, useState } from 'react';
import { Alert, ScrollView, Switch, Text, View } from 'react-native';
import Constants from 'expo-constants';
import { Button, Card, Label, Title, Body, ErrorText } from '../../components/ui';
import { useSyncStatus } from '../../components/hooks';
import { supabase } from '../../lib/supabase';
import { syncNow } from '../../lib/sync';
import { signOut } from '../../lib/auth';
import { getPrefs, setPrefs, type Prefs } from '../../lib/prefs';
import { enableReminders, refreshReminder, disableReminders } from '../../lib/notify';
import { c, space } from '../../lib/theme';

const TIMES = [[7, 30], [12, 0], [16, 0], [18, 30], [20, 0], [21, 30]] as const;
const label = (h: number, m: number) => new Date(2000, 0, 1, h, m).toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' });

export default function Settings() {
  const s = useSyncStatus();
  const [email, setEmail] = useState('');
  const [prefs, setP] = useState<Prefs | null>(null);
  const [error, setError] = useState('');

  useEffect(() => {
    supabase?.auth.getSession().then(({ data }) => setEmail(data.session?.user.email ?? ''));
    getPrefs().then(setP);
  }, []);

  const toggle = async (on: boolean) => {
    setError('');
    if (on && !(await enableReminders())) { setError('Notifications are blocked for Seneca in system settings.'); return; }
    setP(await setPrefs({ notify: on }));
    on ? await refreshReminder() : await disableReminders();
  };
  const setTime = async (h: number, m: number) => { setP(await setPrefs({ hour: h, minute: m })); await refreshReminder(); };

  return (
    <ScrollView contentContainerStyle={{ padding: space * 2 }}>
      <Card>
        <Label>ACCOUNT</Label>
        <Title>{email || 'Signed in'}</Title>
        <Body muted>Notes, quizzes, results and review schedules sync end-to-end encrypted with Seneca on your computer.</Body>
      </Card>
      <Card>
        <Label>SYNC</Label>
        <Body>{s.state === 'syncing' ? 'Syncing…' : s.state === 'offline' ? 'Offline. Everything you do is saved on this phone and syncs when you reconnect.' :
          s.last ? `Last synced ${new Date(s.last).toLocaleString()}` : 'Not synced yet'}</Body>
        <Body muted>{s.pending} change(s) waiting</Body>
        <ErrorText>{s.state === 'error' ? s.message : ''}</ErrorText>
        <Button title="Sync now" busy={s.state === 'syncing'} onPress={() => syncNow('manual')} />
      </Card>
      <Card>
        <Label>DAILY REVIEW REMINDER</Label>
        <View style={{ flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between' }}>
          <Body>Remind me to review</Body>
          <Switch value={!!prefs?.notify} onValueChange={toggle} trackColor={{ true: c.gold, false: c.border }} thumbColor={c.paper} />
        </View>
        <Body muted>Off by default. A local notification once a day; nothing is sent to a server.</Body>
        <ErrorText>{error}</ErrorText>
        {prefs?.notify && (
          <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: space }}>
            {TIMES.map(([h, m]) => (
              <Button key={`${h}:${m}`} title={label(h, m)} kind={prefs.hour === h && prefs.minute === m ? 'primary' : 'secondary'} onPress={() => setTime(h, m)} style={{ minWidth: 96 }} />
            ))}
          </View>
        )}
      </Card>
      <Card>
        <Label>THIS PHONE</Label>
        <Button kind="danger" title="Sign out and remove data from this phone" onPress={() =>
          Alert.alert('Sign out?', s.pending ? `${s.pending} change(s) have not synced yet and will be lost.` : 'Your data stays on your computer and in your encrypted sync.',
            [{ text: 'Cancel', style: 'cancel' }, { text: 'Sign out', style: 'destructive', onPress: () => signOut() }])} />
        <Text style={{ color: c.muted, fontSize: 12, marginTop: space }}>
          Seneca {Constants.expoConfig?.version} · © 2026 Sebastian Canales · PolyForm Noncommercial 1.0.0 · github.com/sebasnyc/project-seneca
        </Text>
      </Card>
    </ScrollView>
  );
}
