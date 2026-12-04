const A = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/';

export function b64(bytes: Uint8Array): string {
  let s = '';
  for (let i = 0; i < bytes.length; i += 3) {
    const n = (bytes[i] << 16) | ((bytes[i + 1] ?? 0) << 8) | (bytes[i + 2] ?? 0);
    s += A[(n >> 18) & 63] + A[(n >> 12) & 63] + (i + 1 < bytes.length ? A[(n >> 6) & 63] : '=') + (i + 2 < bytes.length ? A[n & 63] : '=');
  }
  return s;
}

export function unb64(s: string): Uint8Array {
  const clean = s.replace(/=+$/, '');
  if (/[^A-Za-z0-9+/]/.test(clean)) throw new Error('Invalid base64.');
  const out = new Uint8Array(Math.floor((clean.length * 3) / 4));
  let bits = 0, acc = 0, j = 0;
  for (const c of clean) {
    acc = (acc << 6) | A.indexOf(c); bits += 6;
    if (bits >= 8) { bits -= 8; out[j++] = (acc >> bits) & 255; }
  }
  return out;
}

// Hermes may lack TextDecoder; fall back to a small UTF-8 codec.
export const utf8 = (s: string): Uint8Array => {
  if (typeof TextEncoder !== 'undefined') return new TextEncoder().encode(s);
  const bin = unescape(encodeURIComponent(s));
  return Uint8Array.from(bin, c => c.charCodeAt(0));
};
export const unutf8 = (b: Uint8Array): string => {
  if (typeof TextDecoder !== 'undefined') return new TextDecoder().decode(b);
  let bin = '';
  for (let i = 0; i < b.length; i += 0x8000) bin += String.fromCharCode(...b.subarray(i, i + 0x8000));
  return decodeURIComponent(escape(bin));
};
export const hex = (b: Uint8Array) => Array.from(b, x => x.toString(16).padStart(2, '0')).join('');
export const unhex = (s: string) => new Uint8Array(s.match(/../g)!.map(x => parseInt(x, 16)));

/** Canonical sync timestamp: UTC, millisecond precision, Z suffix. Same as Python stamp(). */
export const stamp = (d: Date = new Date()) => d.toISOString();
