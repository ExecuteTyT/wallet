"""AES-GCM encryption for at-rest secrets (ЮKassa creds today).

Key comes from `INTEGRATION_ENC_KEY` env. Format `base64:<32-byte-key>` or
raw base64-encoded 32 bytes. Loss of the key = re-enter creds.
"""

from __future__ import annotations

import base64
import json
import os
from typing import Any

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from hisab.config import get_settings


def _key() -> bytes:
    raw = get_settings().integration_enc_key
    if raw.startswith("base64:"):
        raw = raw[len("base64:") :]
    try:
        k = base64.b64decode(raw)
    except Exception as exc:
        raise RuntimeError("INTEGRATION_ENC_KEY is not valid base64") from exc
    if len(k) != 32:
        raise RuntimeError("INTEGRATION_ENC_KEY must decode to 32 bytes (AES-256)")
    return k


def encrypt_json(payload: dict[str, Any]) -> bytes:
    """Serialize as JSON + AES-GCM(nonce||ciphertext)."""
    aes = AESGCM(_key())
    nonce = os.urandom(12)
    pt = json.dumps(payload, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    ct = aes.encrypt(nonce, pt, associated_data=None)
    return nonce + ct


def decrypt_json(blob: bytes) -> dict[str, Any]:
    if len(blob) < 13:
        raise ValueError("ciphertext too short")
    aes = AESGCM(_key())
    nonce, ct = blob[:12], blob[12:]
    pt = aes.decrypt(nonce, ct, associated_data=None)
    return json.loads(pt.decode("utf-8"))
