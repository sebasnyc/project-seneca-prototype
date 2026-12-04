import React from 'react';
import { ActivityIndicator, Pressable, StyleSheet, Text, TextInput, View, type TextInputProps, type ViewStyle } from 'react-native';
import { c, font, radius, space } from '../lib/theme';

export function Button({ title, onPress, kind = 'secondary', disabled, busy, style }: {
  title: string; onPress: () => void; kind?: 'primary' | 'secondary' | 'danger' | 'ghost'; disabled?: boolean; busy?: boolean; style?: ViewStyle;
}) {
  const k = styles[kind];
  return (
    <Pressable accessibilityRole="button" onPress={onPress} disabled={disabled || busy}
      style={({ pressed }) => [styles.button, k, (disabled || busy) && styles.disabled, pressed && styles.pressed, style]}>
      {busy ? <ActivityIndicator color={kind === 'primary' ? c.ink : c.gold} /> :
        <Text style={[styles.buttonText, kind === 'danger' && { color: c.red }]}>{title}</Text>}
    </Pressable>
  );
}

export const Card = ({ children, style }: { children: React.ReactNode; style?: ViewStyle }) => (
  <View style={[styles.card, style]}>
    <View style={[styles.bracket, styles.tl]} /><View style={[styles.bracket, styles.br]} />
    {children}
  </View>
);

export const Label = ({ children }: { children: React.ReactNode }) => <Text style={styles.label}>{children}</Text>;
export const Title = ({ children }: { children: React.ReactNode }) => <Text style={styles.title}>{children}</Text>;
export const Body = ({ children, muted }: { children: React.ReactNode; muted?: boolean }) =>
  <Text style={[styles.body, muted && { color: c.muted }]}>{children}</Text>;
export const ErrorText = ({ children }: { children: React.ReactNode }) => children ? <Text style={styles.error}>{children}</Text> : null;

export const Field = (p: TextInputProps) =>
  <TextInput placeholderTextColor={c.muted} autoCapitalize="none" {...p} style={[styles.field, p.style]} />;

export const Empty = ({ title, body }: { title: string; body: string }) => (
  <View style={styles.empty}><Title>{title}</Title><Body muted>{body}</Body></View>
);

export const styles = StyleSheet.create({
  button: { minHeight: 48, borderRadius: 3, borderWidth: 1, alignItems: 'center', justifyContent: 'center', paddingHorizontal: space * 2, marginVertical: space / 2 },
  primary: { backgroundColor: c.gold, borderColor: c.goldDeep },
  secondary: { backgroundColor: c.paper, borderColor: c.strong },
  danger: { backgroundColor: c.paper, borderColor: c.red },
  ghost: { backgroundColor: 'transparent', borderColor: 'transparent' },
  disabled: { opacity: 0.5 },
  pressed: { opacity: 0.75 },
  buttonText: { color: c.ink, fontSize: font.body, fontWeight: '600' },
  card: { backgroundColor: c.paper, borderColor: c.border, borderWidth: 1, borderRadius: radius, padding: space * 2, marginBottom: space * 1.5 },
  bracket: { position: 'absolute', width: 10, height: 10, borderColor: c.gold },
  tl: { top: -1, left: -1, borderTopWidth: 2, borderLeftWidth: 2 },
  br: { bottom: -1, right: -1, borderBottomWidth: 2, borderRightWidth: 2 },
  label: { color: c.goldDeep, fontSize: font.label, letterSpacing: 1.2, textTransform: 'uppercase', fontFamily: 'monospace', marginBottom: 4 },
  title: { color: c.ink, fontSize: font.section, fontWeight: '700', marginBottom: 4 },
  body: { color: c.ink, fontSize: font.body, lineHeight: 23 },
  error: { color: c.red, fontSize: 14, marginVertical: 6 },
  field: { borderWidth: 1, borderColor: c.border, backgroundColor: c.paper, borderRadius: 3, minHeight: 48, paddingHorizontal: 12, fontSize: font.body, color: c.ink, marginVertical: 4 },
  empty: { padding: space * 3, alignItems: 'center', gap: 6 },
});
