import { useCallback, useEffect, useState } from 'react';
import { onChange } from '../lib/db';
import { snapshot, type Snapshot } from '../lib/study';
import { getStatus, watchStatus, type SyncStatus } from '../lib/sync';

export function useSnapshot(): Snapshot | null {
  const [s, set] = useState<Snapshot | null>(null);
  const load = useCallback(() => { snapshot().then(set).catch(() => {}); }, []);
  useEffect(() => { load(); return onChange(load); }, [load]);
  return s;
}

export function useSyncStatus(): SyncStatus {
  const [s, set] = useState(getStatus());
  useEffect(() => watchStatus(set), []);
  return s;
}
