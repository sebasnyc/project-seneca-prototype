import AsyncStorage from '@react-native-async-storage/async-storage';
import { createClient, type SupabaseClient } from '@supabase/supabase-js';
import { AppState } from 'react-native';
import { SUPABASE_URL, SUPABASE_ANON_KEY, configured } from './config';

export const supabase: SupabaseClient | null = configured()
  ? createClient(SUPABASE_URL, SUPABASE_ANON_KEY, {
      auth: { storage: AsyncStorage, autoRefreshToken: true, persistSession: true, detectSessionInUrl: false },
    })
  : null;

// Token refresh only while foregrounded, per supabase-js guidance for React Native.
if (supabase) {
  AppState.addEventListener('change', s => (s === 'active' ? supabase.auth.startAutoRefresh() : supabase.auth.stopAutoRefresh()));
}

export async function accessToken(): Promise<string | null> {
  if (!supabase) return null;
  const { data } = await supabase.auth.getSession();
  const s = data.session;
  if (!s) return null;
  if (s.expires_at && s.expires_at * 1000 - Date.now() < 60_000) {
    const r = await supabase.auth.refreshSession();
    return r.data.session?.access_token ?? null;
  }
  return s.access_token;
}
