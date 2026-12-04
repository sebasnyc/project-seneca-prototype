// When sync runs: app start, foreground, reconnect, shortly after local changes, and the background task.
import NetInfo from '@react-native-community/netinfo';
import { AppState } from 'react-native';
import { SyncApi, SyncEngine, type SyncResult } from '@seneca/core';
import { SUPABASE_URL, SUPABASE_ANON_KEY, configured } from './config';
import { accessToken } from './supabase';
import { getStore, emitChange, onChange } from './db';
import { loadKey, currentKey } from './vault';
import { refreshReminder } from './notify';

export interface SyncStatus { state: 'idle' | 'syncing' | 'offline' | 'error' | 'locked'; message: string; last: string | null; pending: number; }
let status: SyncStatus = { state: 'idle', message: '', last: null, pending: 0 };
const watchers = new Set<(s: SyncStatus) => void>();
const set = (p: Partial<SyncStatus>) => { status = { ...status, ...p }; watchers.forEach(w => w(status)); };
export const getStatus = () => status;
export const watchStatus = (fn: (s: SyncStatus) => void) => { watchers.add(fn); return () => { watchers.delete(fn); }; };

export const api = () => new SyncApi({ url: SUPABASE_URL, anonKey: SUPABASE_ANON_KEY, token: accessToken });
let engine: SyncEngine | null = null;
let online = true;

async function getEngine() {
  if (!engine) engine = new SyncEngine(await getStore(), api(), currentKey, 'phone');
  return engine;
}

export async function syncNow(reason = 'manual'): Promise<SyncResult | null> {
  const store = await getStore();
  set({ pending: await store.pendingCount(), last: await store.meta('last_sync') });
  if (!configured()) return null;
  if (!(await loadKey())) { set({ state: 'locked', message: 'Enter your sync passphrase.' }); return null; }
  if (!online && reason !== 'manual') { set({ state: 'offline', message: 'Offline. Your answers are saved on this phone.' }); return null; }
  set({ state: 'syncing', message: '' });
  try {
    const r = await (await getEngine()).sync();
    set({ state: 'idle', message: '', pending: await store.pendingCount(), last: await store.meta('last_sync') });
    if (r.applied) emitChange();
    await refreshReminder();
    return r;
  } catch (e) {
    const msg = String((e as Error)?.message ?? e);
    const offline = /network|fetch|timed out|offline/i.test(msg) || !online;
    set({ state: offline ? 'offline' : 'error', message: offline ? 'Offline. Your answers are saved on this phone.' : msg, pending: await store.pendingCount() });
    return null;
  }
}

let timer: ReturnType<typeof setTimeout> | null = null;
let started = false;

export function startSyncTriggers() {
  if (started) return;
  started = true;
  NetInfo.addEventListener(s => {
    const was = online;
    online = Boolean(s.isConnected && s.isInternetReachable !== false);
    if (!was && online) syncNow('reconnect');
    if (!online) set({ state: 'offline', message: 'Offline. Your answers are saved on this phone.' });
  });
  AppState.addEventListener('change', s => { if (s === 'active') syncNow('foreground'); });
  onChange(() => {
    if (timer) clearTimeout(timer);
    timer = setTimeout(() => syncNow('change'), 2500);
    getStore().then(async s => set({ pending: await s.pendingCount() }));
  });
  syncNow('start');
}

export function resetEngine() { engine = null; }
