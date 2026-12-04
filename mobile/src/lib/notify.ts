// Opt-in daily review reminder. Local notifications only: no push server, nothing leaves the phone.
import * as Notifications from 'expo-notifications';
import { Platform } from 'react-native';
import { getPrefs } from './prefs';
import { snapshot, dueCount } from './study';

const ID = 'seneca-daily-review';

Notifications.setNotificationHandler({
  handleNotification: async () => ({ shouldShowBanner: true, shouldShowList: true, shouldPlaySound: false, shouldSetBadge: false }),
});

export async function enableReminders(): Promise<boolean> {
  if (Platform.OS === 'android') {
    await Notifications.setNotificationChannelAsync('review', { name: 'Daily review', importance: Notifications.AndroidImportance.DEFAULT });
  }
  const current = await Notifications.getPermissionsAsync();
  const granted = current.granted || (await Notifications.requestPermissionsAsync()).granted;
  return granted;
}

export async function refreshReminder() {
  await Notifications.cancelScheduledNotificationAsync(ID).catch(() => {});
  const p = await getPrefs();
  if (!p.notify) return;
  if (!(await Notifications.getPermissionsAsync()).granted) return;
  const due = dueCount(await snapshot());
  await Notifications.scheduleNotificationAsync({
    identifier: ID,
    content: {
      title: 'Seneca · daily review',
      body: due ? `${due} card${due === 1 ? '' : 's'} due. A few minutes keeps them fresh.` : 'Your review queue is ready when you are.',
      data: { url: '/' },
    },
    trigger: { type: Notifications.SchedulableTriggerInputTypes.DAILY, hour: p.hour, minute: p.minute, channelId: 'review' },
  });
}

export async function disableReminders() { await Notifications.cancelScheduledNotificationAsync(ID).catch(() => {}); }
