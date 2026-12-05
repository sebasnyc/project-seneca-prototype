import '../lib/polyfills';
import '../lib/background';
import React, { useEffect, useState } from 'react';
import { Stack, useRouter, useSegments } from 'expo-router';
import { StatusBar } from 'expo-status-bar';
import * as Notifications from 'expo-notifications';
import { SafeAreaProvider } from 'react-native-safe-area-context';
import { supabase } from '../lib/supabase';
import { loadKey } from '../lib/vault';
import { startSyncTriggers } from '../lib/sync';
import { registerBackgroundSync } from '../lib/background';
import { onChange } from '../lib/db';
import { c } from '../lib/theme';

type Gate = 'loading' | 'signedOut' | 'locked' | 'ready';

export default function Root() {
  const [gate, setGate] = useState<Gate>('loading');
  const router = useRouter();
  const segments = useSegments();

  useEffect(() => {
    const check = async () => {
      const session = supabase ? (await supabase.auth.getSession()).data.session : null;
      if (!session) return setGate('signedOut');
      setGate((await loadKey()) ? 'ready' : 'locked');
    };
    check();
    const sub = supabase?.auth.onAuthStateChange(() => { check(); });
    const off = onChange(check);
    return () => { sub?.data.subscription.unsubscribe(); off(); };
  }, []);

  useEffect(() => {
    if (gate === 'loading') return;
    const inLogin = segments[0] === 'login';
    if (gate !== 'ready' && !inLogin) router.replace('/login');
    if (gate === 'ready') {
      if (inLogin) router.replace('/');
      startSyncTriggers();
      registerBackgroundSync().catch(() => {});
    }
  }, [gate, segments]);

  useEffect(() => {
    const sub = Notifications.addNotificationResponseReceivedListener(() => router.replace('/'));
    return () => sub.remove();
  }, []);

  return (
    <SafeAreaProvider>
      <StatusBar style="dark" />
      <Stack screenOptions={{ headerStyle: { backgroundColor: c.bg }, headerTintColor: c.ink, headerShadowVisible: false, contentStyle: { backgroundColor: c.bg } }}>
        <Stack.Screen name="(tabs)" options={{ headerShown: false }} />
        <Stack.Screen name="login" options={{ headerShown: false }} />
        <Stack.Screen name="note/[id]" options={{ title: 'Note' }} />
        <Stack.Screen name="quiz/[id]" options={{ title: 'Practice' }} />
        <Stack.Screen name="quiz/session" options={{ title: 'Quiz Session' }} />
        <Stack.Screen name="quiz/generate" options={{ title: 'Generate Quiz' }} />
      </Stack>
    </SafeAreaProvider>
  );
}
