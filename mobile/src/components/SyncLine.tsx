import React from 'react';
import { Text } from 'react-native';
import { useSyncStatus } from './hooks';
import { c, space } from '../lib/theme';

export function SyncLine() {
  const s = useSyncStatus();
  const text = s.state === 'syncing' ? 'Syncing…' : s.state === 'offline' ? `Offline · ${s.pending} waiting to sync` :
    s.state === 'error' ? `Sync problem: ${s.message}` : s.pending ? `${s.pending} change(s) waiting` :
    s.last ? `Synced ${new Date(s.last).toLocaleString()}` : 'Not synced yet';
  return <Text style={{ color: s.state === 'error' ? c.red : c.muted, fontSize: 13, marginBottom: space }}>{text}</Text>;
}
