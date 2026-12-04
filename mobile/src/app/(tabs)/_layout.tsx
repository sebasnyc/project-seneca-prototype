import React from 'react';
import { Tabs } from 'expo-router';
import { Text } from 'react-native';
import { c } from '../../lib/theme';

const icon = (glyph: string) => ({ color }: { color: unknown }) => <Text style={{ color: String(color), fontSize: 18, fontFamily: 'monospace' }}>{glyph}</Text>;

export default function TabsLayout() {
  return (
    <Tabs screenOptions={{
      headerStyle: { backgroundColor: c.bg }, headerShadowVisible: false, headerTintColor: c.ink,
      tabBarStyle: { backgroundColor: c.paper, borderTopColor: c.border }, tabBarActiveTintColor: c.goldDeep, tabBarInactiveTintColor: c.muted,
      sceneStyle: { backgroundColor: c.bg },
    }}>
      <Tabs.Screen name="index" options={{ title: 'Today', tabBarIcon: icon('◎') }} />
      <Tabs.Screen name="notes" options={{ title: 'Notes', tabBarIcon: icon('▤') }} />
      <Tabs.Screen name="quizzes" options={{ title: 'Quizzes', tabBarIcon: icon('◇') }} />
      <Tabs.Screen name="settings" options={{ title: 'Settings', tabBarIcon: icon('⚙') }} />
    </Tabs>
  );
}
