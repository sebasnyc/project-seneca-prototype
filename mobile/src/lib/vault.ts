import * as SecureStore from 'expo-secure-store';
import { b64, unb64 } from '@seneca/core';

const KEY = 'seneca.sync.key.v1';
const OPTS = { keychainAccessible: SecureStore.AFTER_FIRST_UNLOCK };
let cached: Uint8Array | null = null;

export async function loadKey(): Promise<Uint8Array | null> {
  if (cached) return cached;
  const v = await SecureStore.getItemAsync(KEY, OPTS);
  cached = v ? unb64(v) : null;
  return cached;
}
export const currentKey = () => cached;
export async function saveKey(k: Uint8Array) { cached = k; await SecureStore.setItemAsync(KEY, b64(k), OPTS); }
export async function clearKey() { cached = null; await SecureStore.deleteItemAsync(KEY, OPTS); }
