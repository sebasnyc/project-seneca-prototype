"""E2EE sync bridge between SENECA Desktop and the Supabase `phone_sync` (`vaults` + `records`) protocol.

Protocol matches packages/core/src/crypto.ts and packages/core/src/api.ts:
- Key derivation: scrypt (N=32768, r=8, p=1, dklen=32) over NFKC-normalized passphrase (>= 10 chars)
- AEAD: AES-256-GCM with 12-byte random nonce and AAD = `seneca-sync-v1|<kind>|<id>`
- Vault check record: kind='vault', id='check', plaintext='"seneca-vault-check-v1"' (JSON-encoded string)
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
import unicodedata
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

KDF_PARAMS = {"alg": "scrypt", "n": 32768, "r": 8, "p": 1}
SCRYPT_MAXMEM = 64 * 1024 * 1024
CHECK_TEXT = "seneca-vault-check-v1"
RECORD_KINDS = ("subject", "note", "deck", "attempt", "review")


def _load_aesgcm():
    try:
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM  # type: ignore
        return AESGCM
    except ImportError as exc:
        raise RuntimeError(
            "The `cryptography` package is required for E2EE phone sync (AES-256-GCM)."
        ) from exc


def _b64e(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")


def _b64d(text: str) -> bytes:
    return base64.b64decode(text.encode("ascii"))


def normalize_passphrase(passphrase: str) -> str:
    normalized = unicodedata.normalize("NFKC", passphrase)
    if len(normalized) < 10:
        raise ValueError("Sync passphrase must be at least 10 characters.")
    return normalized


def derive_key(passphrase: str, salt_b64: str, kdf: dict[str, Any] | None = None) -> bytes:
    cfg = kdf or KDF_PARAMS
    if cfg.get("alg") != "scrypt":
        raise ValueError(f"Unsupported KDF algorithm: {cfg.get('alg')}")
    normalized = normalize_passphrase(passphrase)
    salt = _b64d(salt_b64)
    return hashlib.scrypt(
        normalized.encode("utf-8"),
        salt=salt,
        n=int(cfg["n"]),
        r=int(cfg["r"]),
        p=int(cfg["p"]),
        maxmem=SCRYPT_MAXMEM,
        dklen=32,
    )


def build_aad(kind: str, record_id: str) -> bytes:
    return f"seneca-sync-v1|{kind}|{record_id}".encode("utf-8")


def seal_record(key: bytes, kind: str, record_id: str, payload: Any, nonce: bytes | None = None) -> tuple[str, str]:
    aesgcm_cls = _load_aesgcm()
    iv = nonce if nonce is not None else os.urandom(12)
    plaintext = json.dumps(payload, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    ct = aesgcm_cls(key).encrypt(iv, plaintext, build_aad(kind, record_id))
    return _b64e(iv), _b64e(ct)


def open_record(key: bytes, kind: str, record_id: str, nonce_b64: str, ciphertext_b64: str) -> Any:
    aesgcm_cls = _load_aesgcm()
    iv = _b64d(nonce_b64)
    ct = _b64d(ciphertext_b64)
    plaintext = aesgcm_cls(key).decrypt(iv, ct, build_aad(kind, record_id))
    return json.loads(plaintext.decode("utf-8"))


@dataclass(slots=True)
class VaultPayload:
    salt: str
    kdf: dict[str, Any]
    check_nonce: str
    check_ciphertext: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "salt": self.salt,
            "kdf": self.kdf,
            "check_nonce": self.check_nonce,
            "check_ciphertext": self.check_ciphertext,
        }


def create_vault(passphrase: str) -> tuple[VaultPayload, bytes]:
    salt_b64 = _b64e(os.urandom(16))
    key = derive_key(passphrase, salt_b64, KDF_PARAMS)
    check_nonce, check_ct = seal_record(key, "vault", "check", CHECK_TEXT)
    return (
        VaultPayload(
            salt=salt_b64,
            kdf=dict(KDF_PARAMS),
            check_nonce=check_nonce,
            check_ciphertext=check_ct,
        ),
        key,
    )


def unlock_vault(passphrase: str, vault: dict[str, Any] | VaultPayload) -> bytes:
    data = vault.to_dict() if isinstance(vault, VaultPayload) else vault
    key = derive_key(passphrase, data["salt"], data.get("kdf"))
    try:
        decoded = open_record(key, "vault", "check", data["check_nonce"], data["check_ciphertext"])
    except Exception as exc:
        raise ValueError("Wrong sync passphrase.") from exc
    if decoded != CHECK_TEXT:
        raise ValueError("Wrong sync passphrase.")
    return key


class PhoneSyncClient:
    """Client wrapping AccountClient to talk to the E2EE `vaults` + `records` endpoints."""

    def __init__(self, account_client: Any, device_name: str = "desktop"):
        self.account = account_client
        self.device_name = device_name

    def _token(self) -> str:
        session = getattr(self.account, "session", None)
        if not session:
            raise RuntimeError("Sign in to sync.")
        if isinstance(session, dict):
            token = session.get("access_token")
        else:
            token = getattr(session, "access_token", None)
        if not token:
            raise RuntimeError("Sign in to sync.")
        return str(token)

    def _request(self, path: str, data: Any = None, extra_headers: dict[str, str] | None = None) -> Any:
        method = "POST" if data is not None else "GET"
        try:
            return self.account.request(path, data=data, method=method, token=self._token())
        except TypeError:
            # AccountClient.request(path, data=None, token=None, form=False) infers POST from non-None data.
            return self.account.request(path, data=data, token=self._token())

    def get_vault(self) -> dict[str, Any] | None:
        rows = self._request("/rest/v1/vaults?select=salt,kdf,check_nonce,check_ciphertext")
        if isinstance(rows, list) and rows:
            return rows[0]
        return None

    def create_vault(self, vault: VaultPayload) -> None:
        self._request("/rest/v1/vaults", data=vault.to_dict())

    def ensure_vault(self, passphrase: str) -> bytes:
        existing = self.get_vault()
        if existing is not None:
            return unlock_vault(passphrase, existing)
        vault, key = create_vault(passphrase)
        try:
            self.create_vault(vault)
        except Exception:
            # Empty 201 JSON parse on minimal response still creates vault on server; confirm via get_vault.
            if self.get_vault() is None:
                raise
        return key

    def push_encrypted(self, rows: list[dict[str, Any]]) -> None:
        if not rows:
            return
        self.account.rpc("push_records", {"rows": rows})

    def pull_encrypted(self, since_seq: int = 0, limit: int = 200) -> list[dict[str, Any]]:
        path = (
            "/rest/v1/records"
            f"?select=kind,id,updated_at,deleted,nonce,ciphertext,seq,device"
            f"&seq=gt.{int(since_seq)}&order=seq.asc&limit={int(limit)}"
        )
        rows = self._request(path)
        return list(rows or [])

    def sync_workspace_records(
        self,
        key: bytes,
        records: list[tuple[str, str, dict[str, Any], str | None]],
    ) -> int:
        """Encrypt and push a list of `(kind, record_id, body_dict, updated_at_iso)` items."""
        now_iso = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
        wire_rows: list[dict[str, Any]] = []
        for kind, record_id, body, updated_at in records:
            if kind not in RECORD_KINDS:
                raise ValueError(f"Unsupported record kind: {kind}")
            nonce_b64, ct_b64 = seal_record(key, kind, record_id, body)
            wire_rows.append(
                {
                    "kind": kind,
                    "id": record_id,
                    "updated_at": updated_at or now_iso,
                    "deleted": False,
                    "nonce": nonce_b64,
                    "ciphertext": ct_b64,
                    "device": self.device_name,
                }
            )
        self.push_encrypted(wire_rows)
        return len(wire_rows)
