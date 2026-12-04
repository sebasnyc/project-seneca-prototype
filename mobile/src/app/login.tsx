import React, { useEffect, useState } from 'react';
import { KeyboardAvoidingView, Platform, ScrollView, Image, View, Alert } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { Button, Card, Field, Label, Title, Body, ErrorText } from '../components/ui';
import { signInGoogle, signInEmail, unlock, signOut } from '../lib/auth';
import { supabase } from '../lib/supabase';
import { configured } from '../lib/config';
import { emitChange } from '../lib/db';
import { c, space } from '../lib/theme';

export default function Login() {
  const [step, setStep] = useState<'account' | 'passphrase'>('account');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [phrase, setPhrase] = useState('');
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState('');
  const [who, setWho] = useState('');

  useEffect(() => {
    supabase?.auth.getSession().then(({ data }) => { if (data.session) { setStep('passphrase'); setWho(data.session.user.email ?? ''); } });
  }, []);

  const run = async (name: string, fn: () => Promise<void>) => {
    setBusy(name); setError('');
    try { await fn(); } catch (e) { setError(String((e as Error)?.message ?? e)); } finally { setBusy(null); }
  };

  const afterSignIn = async () => {
    const { data } = await supabase!.auth.getSession();
    if (data.session) { setWho(data.session.user.email ?? ''); setStep('passphrase'); }
  };

  const doUnlock = () => run('unlock', async () => {
    const r = await unlock(phrase, false);
    if (r === 'missing') {
      await new Promise<void>((resolve, reject) => Alert.alert('Create a sync passphrase?',
        'This account has no sync passphrase yet. Normally you create it on your computer first. Create it here with what you typed? Seneca cannot recover a forgotten passphrase.',
        [{ text: 'Cancel', style: 'cancel', onPress: () => reject(new Error('Set up phone sync on your computer first, or create the passphrase here.')) },
         { text: 'Create', onPress: () => unlock(phrase, true).then(() => resolve(), reject) }]));
    }
    setPhrase('');
    emitChange();
  });

  if (!configured()) return (
    <SafeAreaView style={{ flex: 1, backgroundColor: c.bg, padding: space * 3, justifyContent: 'center' }}>
      <Title>Sync is not configured</Title>
      <Body muted>This build was made without a sync server. Install the release APK from the Seneca downloads page.</Body>
    </SafeAreaView>
  );

  return (
    <SafeAreaView style={{ flex: 1, backgroundColor: c.bg }}>
      <KeyboardAvoidingView behavior={Platform.OS === 'ios' ? 'padding' : undefined} style={{ flex: 1 }}>
        <ScrollView contentContainerStyle={{ padding: space * 3, paddingTop: space * 5 }} keyboardShouldPersistTaps="handled">
          <View style={{ alignItems: 'center', marginBottom: space * 3 }}>
            <Image source={require('../../assets/splash-icon.png')} style={{ width: 120, height: 120 }} accessibilityIgnoresInvertColors />
            <Label>SENECA · STUDY COMPANION</Label>
          </View>
          {step === 'account' ? (
            <Card>
              <Title>Sign in</Title>
              <Body muted>Use the same account as Seneca on your computer (Settings › Privacy & backup › Phone sync).</Body>
              <Button kind="primary" title="Continue with Google" busy={busy === 'google'} disabled={!!busy}
                onPress={() => run('google', async () => { if (await signInGoogle()) await afterSignIn(); })} style={{ marginTop: space * 2 }} />
              <Label>Or with email</Label>
              <Field placeholder="Email" keyboardType="email-address" autoComplete="email" textContentType="emailAddress" value={email} onChangeText={setEmail} />
              <Field placeholder="Password" secureTextEntry autoComplete="password" textContentType="password" value={password} onChangeText={setPassword} />
              <ErrorText>{error}</ErrorText>
              <Button title="Sign in" busy={busy === 'email'} disabled={!!busy || !email || !password}
                onPress={() => run('email', async () => { await signInEmail(email.trim(), password, false); setPassword(''); await afterSignIn(); })} />
              <Button kind="ghost" title="Create an account" disabled={!!busy || !email || password.length < 8}
                onPress={() => run('signup', async () => {
                  const r = await signInEmail(email.trim(), password, true);
                  if (r === 'confirm') setError('Check your email to confirm the account, then sign in.'); else await afterSignIn();
                })} />
            </Card>
          ) : (
            <Card>
              <Title>Unlock sync</Title>
              <Body muted>{who ? `Signed in as ${who}. ` : ''}Enter the sync passphrase you set on your computer. Your notes and quizzes are encrypted with it, so the server never sees them.</Body>
              <Field placeholder="Sync passphrase" secureTextEntry value={phrase} onChangeText={setPhrase} autoFocus onSubmitEditing={doUnlock} style={{ marginTop: space * 2 }} />
              <ErrorText>{error}</ErrorText>
              <Button kind="primary" title={busy === 'unlock' ? 'Unlocking… this takes a few seconds' : 'Unlock'} busy={busy === 'unlock'} disabled={!!busy || phrase.length < 10} onPress={doUnlock} />
              <Button kind="ghost" title="Use a different account" disabled={!!busy} onPress={() => run('out', async () => { await signOut(); setStep('account'); })} />
            </Card>
          )}
        </ScrollView>
      </KeyboardAvoidingView>
    </SafeAreaView>
  );
}
