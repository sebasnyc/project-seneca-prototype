// Notes to HTML with offline KaTeX. Same math delimiters as the desktop renderer: $$…$$, \[…\], $…$, \(…\).
import MarkdownIt from 'markdown-it';
import katex from 'katex';

const md = new MarkdownIt({ html: false, linkify: true, breaks: true });

const MATH = /\$\$([\s\S]+?)\$\$|\\\[([\s\S]+?)\\\]|\\\(([\s\S]+?)\\\)|(?<![\\\w$])\$(?![\s$])([^$\n]+?)(?<!\s)\$(?![\d$])/g;
const FENCE = /(```[\s\S]*?```|`[^`\n]+`)/g;

function tex(src: string, display: boolean) {
  try { return katex.renderToString(src, { displayMode: display, throwOnError: false, output: 'html', strict: 'ignore', trust: false }); }
  catch { return `<code>${escapeHtml(src)}</code>`; }
}

export function escapeHtml(s: string) {
  return s.replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]!));
}

/** Math is rendered to placeholders before markdown so `_` and `*` inside formulas are not parsed. */
export function renderNote(markdown: string): string {
  const math: string[] = [];
  const parts = markdown.split(FENCE).map((chunk, i) => i % 2 ? chunk : chunk.replace(MATH, (_m, a, b, c, d) => {
    const display = a !== undefined || b !== undefined;
    math.push(tex((a ?? b ?? c ?? d).trim(), display));
    return `\uE000M${math.length - 1}\uE000`;
  }));
  let html = md.render(parts.join(''));
  html = html.replace(/\[\[([^\[\]\n]{1,120})\]\]/g, (_m, t) => `<span class="wikilink">${t}</span>`);
  return html.replace(/\uE000M(\d+)\uE000/g, (_m, i) => math[Number(i)]);
}

/** Inline-only rendering for quiz prompts and choices. */
export function renderInline(text: string): string {
  const math: string[] = [];
  const src = text.replace(MATH, (_m, a, b, c, d) => { math.push(tex((a ?? b ?? c ?? d).trim(), a !== undefined || b !== undefined)); return `\uE000M${math.length - 1}\uE000`; });
  return md.renderInline(src).replace(/\uE000M(\d+)\uE000/g, (_m, i) => math[Number(i)]);
}
