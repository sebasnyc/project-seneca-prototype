// Server-side text extraction (PDF, PPTX slides, plain text / Markdown), chunking, and content hashing.

export interface SourceInput {
  id: string;
  title: string;
  kind: 'note' | 'pdf' | 'slides' | 'text';
  text?: string;
  /** Base64-encoded bytes when uploading PDF or PPTX slides to the Edge Function. */
  contentBase64?: string;
}

export interface SourceChunk {
  chunk_id: string;
  source_id: string;
  source_title: string;
  text: string;
}

const MAX_BYTES_PER_FILE = 8 * 1024 * 1024; // 8 MB
const CHUNK_TARGET_CHARS = 1200;
const CHUNK_OVERLAP_CHARS = 150;

export function decodeBase64Bytes(b64: string): Uint8Array {
  const clean = b64.replace(/^data:[^;]+;base64,/, '').replace(/\s+/g, '');
  const bin = atob(clean);
  const out = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) out[i] = bin.charCodeAt(i);
  if (out.byteLength > MAX_BYTES_PER_FILE) {
    throw new Error('Uploaded file exceeds 8 MB limit.');
  }
  return out;
}

async function inflateRaw(data: Uint8Array): Promise<Uint8Array> {
  const ds = new DecompressionStream('deflate-raw');
  const writer = ds.writable.getWriter();
  await writer.write(new Uint8Array(data));
  await writer.close();
  const buf = await new Response(ds.readable).arrayBuffer();
  return new Uint8Array(buf);
}

async function inflateZlib(data: Uint8Array): Promise<Uint8Array> {
  try {
    const ds = new DecompressionStream('deflate');
    const writer = ds.writable.getWriter();
    await writer.write(new Uint8Array(data));
    await writer.close();
    return new Uint8Array(await new Response(ds.readable).arrayBuffer());
  } catch {
    // Some PDF streams lack zlib header or use raw deflate.
    return await inflateRaw(data.subarray(2));
  }
}

function unescapePdfLiteral(raw: string): string {
  return raw
    .replace(/\\n/g, '\n')
    .replace(/\\r/g, '\r')
    .replace(/\\t/g, '\t')
    .replace(/\\\(/g, '(')
    .replace(/\\\)/g, ')')
    .replace(/\\\\/g, '\\')
    .replace(/\\([0-7]{1,3})/g, (_, oct) => String.fromCharCode(parseInt(oct, 8)));
}

function extractPdfOperators(content: string): string {
  const parts: string[] = [];
  // Match text-showing operators: (text) Tj, [(a) -20 (b)] TJ
  const tjRe = /\((?:\\.|[^\\()])*\)\s*Tj/g;
  const arrRe = /\[((?:[^\[\]]|\((?:\\.|[^\\()])*\))*)\]\s*TJ/g;
  for (const m of content.matchAll(tjRe)) {
    const inner = m[0].replace(/\)\s*Tj$/, '').slice(1);
    parts.push(unescapePdfLiteral(inner));
  }
  for (const m of content.matchAll(arrRe)) {
    const group = m[1];
    const sub: string[] = [];
    for (const s of group.matchAll(/\((?:\\.|[^\\()])*\)/g)) {
      sub.push(unescapePdfLiteral(s[0].slice(1, -1)));
    }
    if (sub.length) parts.push(sub.join(''));
  }
  return parts.join(' ');
}

/**
 * Pure TypeScript/WebStream PDF text extractor for Edge Runtime (supports uncompressed & FlateDecode streams).
 */
export async function extractPdfText(bytes: Uint8Array): Promise<string> {
  const latin1 = new TextDecoder('latin1').decode(bytes);
  if (!latin1.includes('%PDF-')) throw new Error('Invalid PDF header.');
  const segments: string[] = [];
  const streamRe = /<<([\s\S]*?)>>\s*stream\r?\n([\s\S]*?)\r?\n?endstream/g;

  for (const match of latin1.matchAll(streamRe)) {
    const dict = match[1];
    const startOffset = (match.index ?? 0) + match[0].indexOf('stream') + 6;
    const rawBodyStart = latin1[startOffset] === '\r' && latin1[startOffset + 1] === '\n'
      ? startOffset + 2
      : latin1[startOffset] === '\n' || latin1[startOffset] === '\r'
        ? startOffset + 1
        : startOffset;
    const endIdx = latin1.indexOf('endstream', rawBodyStart);
    if (endIdx < 0) continue;
    let bodyBytes = bytes.subarray(rawBodyStart, endIdx);
    // Trim trailing CR/LF before endstream
    while (bodyBytes.length > 0 && (bodyBytes[bodyBytes.length - 1] === 10 || bodyBytes[bodyBytes.length - 1] === 13)) {
      bodyBytes = bodyBytes.subarray(0, bodyBytes.length - 1);
    }

    let decoded = '';
    if (/\/FlateDecode\b/.test(dict)) {
      try {
        const plain = await inflateZlib(bodyBytes);
        decoded = new TextDecoder('latin1').decode(plain);
      } catch {
        continue;
      }
    } else {
      decoded = new TextDecoder('latin1').decode(bodyBytes);
    }

    if (decoded.includes('BT') || decoded.includes('Tj') || decoded.includes('TJ')) {
      const text = extractPdfOperators(decoded).replace(/\s+/g, ' ').trim();
      if (text) segments.push(text);
    }
  }

  const combined = segments.join('\n\n').trim();
  if (!combined) {
    throw new Error('Could not extract selectable text from PDF (scanned image PDFs need OCR first).');
  }
  return combined;
}

function readU16(b: Uint8Array, i: number): number { return b[i] | (b[i + 1] << 8); }
function readU32(b: Uint8Array, i: number): number { return (b[i] | (b[i + 1] << 8) | (b[i + 2] << 16) | (b[i + 3] << 24)) >>> 0; }

function decodeXmlEntities(xml: string): string {
  return xml
    .replace(/&amp;/g, '&')
    .replace(/&lt;/g, '<')
    .replace(/&gt;/g, '>')
    .replace(/&quot;/g, '"')
    .replace(/&apos;/g, "'");
}

/**
 * Pure TypeScript ZIP reader + PPTX slide XML text extractor (`ppt/slides/slide*.xml`).
 */
export async function extractSlidesText(bytes: Uint8Array): Promise<string> {
  if (bytes.length < 4 || bytes[0] !== 0x50 || bytes[1] !== 0x4b) {
    throw new Error('Slides file must be a valid .pptx archive.');
  }
  const slides: { num: number; text: string }[] = [];
  let offset = 0;
  const td = new TextDecoder('utf-8', { fatal: false });

  while (offset + 30 <= bytes.length) {
    const sig = readU32(bytes, offset);
    if (sig !== 0x04034b50) break;
    const method = readU16(bytes, offset + 8);
    const compSize = readU32(bytes, offset + 18);
    const nameLen = readU16(bytes, offset + 26);
    const extraLen = readU16(bytes, offset + 28);
    const nameStart = offset + 30;
    const dataStart = nameStart + nameLen + extraLen;
    const dataEnd = dataStart + compSize;
    if (dataEnd > bytes.length) break;

    const name = td.decode(bytes.subarray(nameStart, nameStart + nameLen));
    const slideMatch = /^ppt\/slides\/slide(\d+)\.xml$/i.exec(name);
    if (slideMatch && compSize > 0) {
      const comp = bytes.subarray(dataStart, dataEnd);
      const plain = method === 0 ? comp : method === 8 ? await inflateRaw(comp) : null;
      if (plain) {
        const xml = td.decode(plain);
        const texts: string[] = [];
        for (const m of xml.matchAll(/<a:t[^>]*>([\s\S]*?)<\/a:t>/g)) {
          const piece = decodeXmlEntities(m[1]).trim();
          if (piece) texts.push(piece);
        }
        if (texts.length) {
          slides.push({ num: Number(slideMatch[1]), text: `Slide ${slideMatch[1]}: ${texts.join(' ')}` });
        }
      }
    }
    offset = dataEnd;
  }

  slides.sort((a, b) => a.num - b.num);
  const out = slides.map(s => s.text).join('\n\n').trim();
  if (!out) throw new Error('No readable text found in PPTX slides.');
  return out;
}

export function normalizeText(raw: string): string {
  return raw.replace(/\r\n/g, '\n').replace(/\u0000/g, '').replace(/[ \t]+/g, ' ').replace(/\n{3,}/g, '\n\n').trim();
}

export async function extractSourceText(src: SourceInput): Promise<string> {
  if (src.kind === 'pdf') {
    if (src.contentBase64) return normalizeText(await extractPdfText(decodeBase64Bytes(src.contentBase64)));
    if (src.text) return normalizeText(src.text);
    throw new Error(`Missing PDF payload for ${src.title}`);
  }
  if (src.kind === 'slides') {
    if (src.contentBase64) return normalizeText(await extractSlidesText(decodeBase64Bytes(src.contentBase64)));
    if (src.text) return normalizeText(src.text);
    throw new Error(`Missing slides payload for ${src.title}`);
  }
  const text = normalizeText(src.text ?? '');
  if (!text) throw new Error(`Empty text source: ${src.title}`);
  return text;
}

export function chunkText(sourceId: string, sourceTitle: string, text: string): SourceChunk[] {
  const clean = normalizeText(text);
  if (!clean) return [];
  const chunks: SourceChunk[] = [];
  let start = 0;
  let idx = 1;
  while (start < clean.length) {
    let end = Math.min(clean.length, start + CHUNK_TARGET_CHARS);
    if (end < clean.length) {
      const brk = clean.lastIndexOf('\n', end);
      if (brk > start + 400) end = brk;
      else {
        const space = clean.lastIndexOf(' ', end);
        if (space > start + 400) end = space;
      }
    }
    const slice = clean.slice(start, end).trim();
    if (slice) {
      chunks.push({
        chunk_id: `${sourceId}#c${idx}`,
        source_id: sourceId,
        source_title: sourceTitle,
        text: slice,
      });
      idx++;
    }
    if (end >= clean.length) break;
    start = Math.max(end - CHUNK_OVERLAP_CHARS, start + 1);
  }
  return chunks;
}

export async function sha256Hex(value: string): Promise<string> {
  const digest = await globalThis.crypto.subtle.digest('SHA-256', new TextEncoder().encode(value));
  return Array.from(new Uint8Array(digest), b => b.toString(16).padStart(2, '0')).join('');
}

export async function computeQuizContentHash(
  sources: Array<{ id: string; text: string }>,
  opts: { count: number; types: string[]; focusTopic?: string; model: string },
): Promise<string> {
  const canonical = JSON.stringify({
    sources: [...sources]
      .map(s => ({ id: s.id, text: normalizeText(s.text) }))
      .sort((a, b) => a.id.localeCompare(b.id)),
    count: opts.count,
    types: [...opts.types].sort(),
    focusTopic: (opts.focusTopic ?? '').trim().toLowerCase(),
    model: opts.model,
  });
  return await sha256Hex(canonical);
}
