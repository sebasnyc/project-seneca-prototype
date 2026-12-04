import { GoogleSignin, isSuccessResponse, isErrorWithCode, statusCodes } from '@react-native-google-signin/google-signin';
import { createVault, unlockVault } from '@seneca/core';
import { supabase } from './supabase';
import { GOOGLE_WEB_CLIENT_ID, GOOGLE_IOS_CLIENT_ID } from './config';
import { api, resetEngine } from './sync';
import { saveKey, clearKey } from './vault';
import { getStore, emitChange } from './db';
import { unregisterBackgroundSync } from './background';
import { disableReminders } from './notify';

let googleReady = false;
const need = () => { if (!supabase) throw new Error('Sync is not configured in this build.'); return supabase; };

export async function signInGoogle() {
  const sb = need();
  if (!GOOGLE_WEB_CLIENT_ID) throw new Error('Google sign-in is not configured in this build. Use email instead.');
  if (!googleReady) { GoogleSignin.configure({ webClientId: GOOGLE_WEB_CLIENT_ID, iosClientId: GOOGLE_IOS_CLIENT_ID || undefined }); googleReady = true; }
  try {
    await GoogleSignin.hasPlayServices({ showPlayServicesUpdateDialog: true });
    const res = await GoogleSignin.signIn();
    if (!isSuccessResponse(res)) return false;
    if (!res.data.idToken) throw new Error('Google did not return an ID token.');
    const { error } = await sb.auth.signInWithIdToken({ provider: 'google', token: res.data.idToken });
    if (error) throw error;
    return true;
  } catch (e) {
    if (isErrorWithCode(e) && e.code === statusCodes.IN_PROGRESS) return false;
    throw e;
  }
}

export async function signInEmail(email: string, password: string, create: boolean) {
  const sb = need();
  const { data, error } = create ? await sb.auth.signUp({ email, password }) : await sb.auth.signInWithPassword({ email, password });
  if (error) throw error;
  if (create && !data.session) return 'confirm';
  return 'ok';
}

/** 'created' when this account had no vault yet; otherwise unlocks the existing one. */
export async function unlock(passphrase: string, allowCreate: boolean): Promise<'ok' | 'created' | 'missing'> {
  const v = await api().getVault();
  if (!v) {
    if (!allowCreate) return 'missing';
    const { vault, key } = await createVault(passphrase);
    await api().createVault(vault);
    await saveKey(key);
    return 'created';
  }
  await saveKey(await unlockVault(passphrase, v));
  return 'ok';
}

export async function signOut() {
  await unregisterBackgroundSync().catch(() => {});
  await disableReminders();
  await clearKey();
  await (await getStore()).wipe();
  resetEngine();
  try { if (googleReady) await GoogleSignin.signOut(); } catch {}
  await supabase?.auth.signOut();
  emitChange();
}
