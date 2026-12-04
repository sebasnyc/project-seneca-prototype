import AsyncStorage from '@react-native-async-storage/async-storage';

export interface Prefs { notify: boolean; hour: number; minute: number; }
const KEY = 'seneca.prefs.v1';
const DEFAULT: Prefs = { notify: false, hour: 18, minute: 30 };

export async function getPrefs(): Promise<Prefs> {
  try { return { ...DEFAULT, ...JSON.parse((await AsyncStorage.getItem(KEY)) ?? '{}') }; } catch { return DEFAULT; }
}
export async function setPrefs(p: Partial<Prefs>) {
  const next = { ...(await getPrefs()), ...p };
  await AsyncStorage.setItem(KEY, JSON.stringify(next));
  return next;
}
