// Notes to HTML with offline KaTeX + STEM (math, chemistry \ce/\pu, physics bra-ket/derivatives). Same delimiters as desktop: $$…$$, \[…\], $…$, \(…\).
import MarkdownIt from 'markdown-it';
import katex from 'katex';

const md = new MarkdownIt({ html: false, linkify: true, breaks: true });

const MATH = /\$\$([\s\S]+?)\$\$|\\\[([\s\S]+?)\\\]|\\\(([\s\S]+?)\\\)|(?<![\\\w$])\$(?![\s$])([^$\n]+?)(?<!\s)\$(?![\d$])|(\\ce\{[^{}\n]+\}|\\pu\{[^{}\n]+\})/g;
const FENCE = /(```[\s\S]*?```|`[^`\n]+`)/g;

const STEM_MACROS: Record<string, string> = {
  '\\bra': '\\left\\langle #1 \\right|',
  '\\ket': '\\left| #1 \\right\\rangle',
  '\\braket': '\\left\\langle #1 \\right\\rangle',
  '\\dv': '\\frac{\\mathrm{d}#1}{\\mathrm{d}#2}',
  '\\pdv': '\\frac{\\partial #1}{\\partial #2}',
  '\\unit': '\\,\\mathrm{#1}',
  '\\degree': '^{\\circ}',
  '\\Angstrom': '\\mathrm{\\AA}',
};

function convertChemicalExpr(expr: string): string {
  let out = expr.trim();
  out = out.replace(/<=>|<->/g, ' \\rightleftharpoons ');
  out = out.replace(/->/g, ' \\rightarrow ');
  out = out.replace(/<-/g, ' \\leftarrow ');
  out = out.replace(/\s+\^\s+/g, ' \\uparrow ');
  out = out.replace(/\s+v(?=\s|$)/g, ' \\downarrow ');
  // Hydrate / dot stoichiometry e.g. CuSO4 * 5H2O
  out = out.replace(/\s+\*\s+/g, ' \\cdot ');
  // Superscript charges like Fe^3+, SO4^2-, e^-, Cl^-
  out = out.replace(/\^(\d*[+-]|\{[^}]+\})/g, (_m, c) => {
    const inner = c.startsWith('{') && c.endsWith('}') ? c.slice(1, -1) : c;
    return `^{${inner}}`;
  });
  // Chemical element/group subscripts like H2O, CO2, SO4, (OH)2 without clobbering leading coefficients (2H2O -> 2H_2O)
  out = out.replace(/([A-Za-z\])])(\d+)/g, '$1_{$2}');
  // Render element symbols upright (match after digits like 2H2O as well as boundaries)
  out = out.replace(/(?<![A-Za-z])([A-Z][a-z]?(?:_\{[^}]+\})?(?:\^\{[^}]+\})?)/g, (token) => {
    return token.replace(/^([A-Z][a-z]?)/, '\\mathrm{$1}');
  });
  return out;
}

export function preprocessStemLatex(src: string): string {
  let out = src;
  // Expand \ce{...} and \pu{...}
  out = out.replace(/\\ce\{([^{}]+)\}/g, (_m, body) => convertChemicalExpr(body));
  out = out.replace(/\\pu\{([^{}]+)\}/g, (_m, body) => {
    const cleaned = String(body)
      .trim()
      .replace(/\*/g, ' \\cdot ')
      .replace(/\^(-?\d+)/g, '^{$1}');
    return `\\mathrm{${cleaned}}`;
  });
  return out;
}

function tex(src: string, display: boolean) {
  try {
    return katex.renderToString(preprocessStemLatex(src), {
      displayMode: display,
      throwOnError: false,
      output: 'html',
      strict: 'ignore',
      trust: false,
      macros: STEM_MACROS,
    });
  } catch {
    return `<code>${escapeHtml(src)}</code>`;
  }
}

export function escapeHtml(s: string) {
  return s.replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]!));
}

/** Math is rendered to placeholders before markdown so `_` and `*` inside formulas are not parsed. */
export function renderNote(markdown: string): string {
  const math: string[] = [];
  const parts = markdown.split(FENCE).map((chunk, i) => i % 2 ? chunk : chunk.replace(MATH, (_m, a, b, c, d, e) => {
    const display = a !== undefined || b !== undefined;
    math.push(tex((a ?? b ?? c ?? d ?? e).trim(), display));
    return `\uE000M${math.length - 1}\uE000`;
  }));
  let html = md.render(parts.join(''));
  html = html.replace(/\[\[([^\[\]\n]{1,120})\]\]/g, (_m, t) => `<span class="wikilink">${t}</span>`);
  return html.replace(/\uE000M(\d+)\uE000/g, (_m, i) => math[Number(i)]);
}

/** Inline-only rendering for quiz prompts and choices. */
export function renderInline(text: string): string {
  const math: string[] = [];
  const src = text.replace(MATH, (_m, a, b, c, d, e) => {
    math.push(tex((a ?? b ?? c ?? d ?? e).trim(), a !== undefined || b !== undefined));
    return `\uE000M${math.length - 1}\uE000`;
  });
  return md.renderInline(src).replace(/\uE000M(\d+)\uE000/g, (_m, i) => math[Number(i)]);
}
