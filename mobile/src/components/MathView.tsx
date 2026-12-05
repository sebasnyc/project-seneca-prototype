// Markdown + KaTeX rendered offline inside a WebView. Wiki links post back to the app.
import React, { useMemo, useState } from 'react';
import { Text } from 'react-native';
import { WebView } from 'react-native-webview';
import { renderNote, renderInline } from '@seneca/core';
import { KATEX_CSS } from '../lib/katexCss.gen';
import { c } from '../lib/theme';

const HAS_MATH = /\$|\\\(|\\\[|\\(?:ce|pu)\{/;

const page = (body: string, inline: boolean) => `<!doctype html><html><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; font-src data:; img-src data:; script-src 'unsafe-inline'">
<style>${KATEX_CSS}
html,body{margin:0;padding:0;background:${inline ? 'transparent' : c.bg};color:${c.ink};font:16px/1.55 -apple-system,Roboto,system-ui,sans-serif;word-wrap:break-word}
body{padding:${inline ? '0' : '4px 2px 32px'}}
h1,h2,h3{line-height:1.25;margin:1em 0 .4em} h1{font-size:1.5em} h2{font-size:1.25em}
code{font-family:monospace;background:${c.sunken};padding:1px 4px;border-radius:3px} pre{background:${c.night};color:${c.nightInk};padding:12px;overflow:auto;border-radius:4px} pre code{background:none;padding:0}
blockquote{border-left:3px solid ${c.gold};margin:0;padding-left:12px;color:${c.muted}}
a{color:${c.teal}} .wikilink{color:${c.teal};border-bottom:1px dashed ${c.teal}}
.katex-display{overflow-x:auto;overflow-y:hidden;padding:4px 0} table{border-collapse:collapse} td,th{border:1px solid ${c.border};padding:4px 8px}
</style></head><body>${body}<script>
function h(){window.ReactNativeWebView.postMessage(JSON.stringify({h:document.documentElement.scrollHeight}))}
document.addEventListener('click',function(e){var w=e.target.closest('.wikilink');if(w){window.ReactNativeWebView.postMessage(JSON.stringify({link:w.textContent}))}var a=e.target.closest('a');if(a){e.preventDefault()}});
window.onload=h;setTimeout(h,60);
</script></body></html>`;

export function NoteView({ markdown, onLink }: { markdown: string; onLink?: (title: string) => void }) {
  const html = useMemo(() => page(renderNote(markdown), false), [markdown]);
  return (
    <WebView originWhitelist={['about:blank']} source={{ html }} style={{ flex: 1, backgroundColor: c.bg }}
      javaScriptEnabled setSupportMultipleWindows={false} allowFileAccess={false}
      onShouldStartLoadWithRequest={r => r.url === 'about:blank' || r.url.startsWith('data:')}
      onMessage={e => { try { const m = JSON.parse(e.nativeEvent.data); if (m.link) onLink?.(m.link); } catch {} }} />
  );
}

/** Plain Text unless the string has math; then a self-sizing transparent WebView. */
export function MathText({ text, size = 17, bold }: { text: string; size?: number; bold?: boolean }) {
  const [height, setHeight] = useState(size * 1.8);
  const math = HAS_MATH.test(text);
  const html = useMemo(() => math ? page(`<div style="font-size:${size}px;${bold ? 'font-weight:600' : ''}">${renderInline(text)}</div>`, true) : '', [text, size, bold, math]);
  if (!math) return <Text style={{ fontSize: size, color: c.ink, fontWeight: bold ? '600' : '400', lineHeight: size * 1.4 }}>{text}</Text>;
  return (
    <WebView originWhitelist={['about:blank']} source={{ html }} scrollEnabled={false} pointerEvents="none"
      style={{ height, backgroundColor: 'transparent' }} containerStyle={{ backgroundColor: 'transparent' }}
      onMessage={e => { try { const m = JSON.parse(e.nativeEvent.data); if (m.h) setHeight(m.h + 4); } catch {} }} />
  );
}
