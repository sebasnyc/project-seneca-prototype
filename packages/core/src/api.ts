// Supabase PostgREST transport. Auth lives in the app (supabase-js); this only needs a fresh access token.
import type { RemoteRow, Transport } from './sync.ts';
import type { Vault } from './crypto.ts';

export interface ApiConfig { url: string; anonKey: string; token: () => Promise<string | null>; fetch?: typeof fetch; }

export class SyncApi implements Transport {
  constructor(private c: ApiConfig) {}

  private async req(path: string, init: RequestInit = {}) {
    const token = await this.c.token();
    if (!token) throw new Error('Sign in to sync.');
    const res = await (this.c.fetch ?? fetch)(`${this.c.url.replace(/\/$/, '')}/rest/v1/${path}`, {
      ...init,
      headers: { apikey: this.c.anonKey, Authorization: `Bearer ${token}`, 'Content-Type': 'application/json', ...(init.headers ?? {}) },
    });
    if (!res.ok) throw new Error(`Sync server returned ${res.status}: ${(await res.text()).slice(0, 200)}`);
    const text = await res.text();
    return text ? JSON.parse(text) : null;
  }

  async push(rows: RemoteRow[]) {
    await this.req('rpc/push_records', { method: 'POST', body: JSON.stringify({ rows }) });
  }

  async pull(since: number, limit: number): Promise<RemoteRow[]> {
    return this.req(`records?select=kind,id,updated_at,deleted,nonce,ciphertext,seq&seq=gt.${since}&order=seq.asc&limit=${limit}`);
  }

  async getVault(): Promise<Vault | null> {
    const rows = await this.req('vaults?select=salt,kdf,check_nonce,check_ciphertext');
    return rows?.[0] ?? null;
  }

  async createVault(v: Vault) {
    await this.req('vaults', { method: 'POST', headers: { Prefer: 'return=minimal' }, body: JSON.stringify(v) });
  }
}
