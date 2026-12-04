// End-to-end encryption for sync records. Mirrors seneca_desktop/sync_core.py.
import { gcm } from '@noble/ciphers/aes';
import { scryptAsync } from '@noble/hashes/scrypt';
import type { Kind } from './records.gen.ts';
import { b64, unb64, utf8, unutf8 } from './bytes.ts';

export interface KdfParams { alg: 'scrypt'; n: number; r: number; p: number; }
export const KDF: KdfParams = { alg: 'scrypt', n: 1 << 15, r: 8, p: 1 };
export const CHECK_TEXT = 'seneca-vault-check-v1';

export function randomBytes(n: number): Uint8Array {
  const out = new Uint8Array(n);
  globalThis.crypto.getRandomValues(out);
  return out;
}

export async function deriveKey(passphrase: string, salt: Uint8Array, kdf: KdfParams = KDF): Promise<Uint8Array> {
  if (kdf.alg !== 'scrypt') throw new Error('Unsupported key derivation.');
  if (passphrase.length < 10) throw new Error('Use a sync passphrase of at least 10 characters.');
  return scryptAsync(utf8(passphrase.normalize('NFKC')), salt, { N: kdf.n, r: kdf.r, p: kdf.p, dkLen: 32 });
}

export const aad = (kind: string, id: string) => utf8(`seneca-sync-v1|${kind}|${id}`);

export interface Sealed { nonce: string; ciphertext: string; }

export function seal(key: Uint8Array, kind: Kind | 'vault', id: string, payload: unknown, nonce = randomBytes(12)): Sealed {
  const ct = gcm(key, nonce, aad(kind, id)).encrypt(utf8(JSON.stringify(payload)));
  return { nonce: b64(nonce), ciphertext: b64(ct) };
}

export function open<T = unknown>(key: Uint8Array, kind: Kind | 'vault', id: string, sealed: Sealed): T {
  let plain: Uint8Array;
  try {
    plain = gcm(key, unb64(sealed.nonce), aad(kind, id)).decrypt(unb64(sealed.ciphertext));
  } catch {
    throw new Error('A synced record could not be decrypted with this passphrase.');
  }
  return JSON.parse(unutf8(plain)) as T;
}

export interface Vault { salt: string; kdf: KdfParams; check_nonce: string; check_ciphertext: string; }

export async function createVault(passphrase: string): Promise<{ vault: Vault; key: Uint8Array }> {
  const salt = randomBytes(16);
  const key = await deriveKey(passphrase, salt);
  const check = seal(key, 'vault', 'check', CHECK_TEXT);
  return { key, vault: { salt: b64(salt), kdf: KDF, check_nonce: check.nonce, check_ciphertext: check.ciphertext } };
}

export async function unlockVault(passphrase: string, vault: Vault): Promise<Uint8Array> {
  const key = await deriveKey(passphrase, unb64(vault.salt), vault.kdf);
  try {
    if (open(key, 'vault', 'check', { nonce: vault.check_nonce, ciphertext: vault.check_ciphertext }) === CHECK_TEXT) return key;
  } catch { /* wrong passphrase */ }
  throw new Error('That sync passphrase does not match this account.');
}
