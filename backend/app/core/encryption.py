"""Envelope encryption for biometric embeddings and sensitive fields.

Strategy
--------
A single base64-encoded 32-byte *master key* (`ENCRYPTION_MASTER_KEY`) is supplied via
the environment / secret manager. Each value is encrypted with AES-256-GCM using a fresh
per-record 96-bit nonce. The stored ciphertext is ``nonce || ciphertext || tag`` so that
each record is self-describing and individually decryptable.

This module deliberately exposes only ``encrypt_bytes`` / ``decrypt_bytes`` and the
float-vector helpers used for embeddings. Raw embeddings must never leave the backend in
plaintext, so decryption happens only inside the recognition engine, never in a
serializer.

In production the master key should come from a KMS (AWS KMS, GCP KMS, Azure Key Vault,
or HashiCorp Vault). The ``KeyProvider`` indirection below is where that integration
plugs in; the default provider reads the env var.
"""

from __future__ import annotations

import base64
import os
import struct

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from app.core.config import settings

_NONCE_BYTES = 12


class KeyProvider:
    """Resolves the AES-256 master key. Swap for a KMS-backed provider in production."""

    def get_master_key(self) -> bytes:
        raw = settings.encryption_master_key
        if not raw:
            if settings.is_production:
                raise RuntimeError(
                    "ENCRYPTION_MASTER_KEY must be set in production."
                )
            # Deterministic dev key so local self-testing works out of the box.
            # NEVER rely on this in production — see PRIVACY.md.
            return b"crs-dev-insecure-master-key-32byt"[:32].ljust(32, b"0")
        key = base64.b64decode(raw)
        if len(key) != 32:
            raise RuntimeError("ENCRYPTION_MASTER_KEY must decode to exactly 32 bytes.")
        return key


_key_provider = KeyProvider()


def _aesgcm() -> AESGCM:
    return AESGCM(_key_provider.get_master_key())


def encrypt_bytes(plaintext: bytes, *, aad: bytes | None = None) -> bytes:
    """Encrypt ``plaintext`` → ``nonce || ciphertext+tag``."""
    nonce = os.urandom(_NONCE_BYTES)
    ct = _aesgcm().encrypt(nonce, plaintext, aad)
    return nonce + ct


def decrypt_bytes(blob: bytes, *, aad: bytes | None = None) -> bytes:
    """Inverse of :func:`encrypt_bytes`."""
    if len(blob) <= _NONCE_BYTES:
        raise ValueError("ciphertext too short")
    nonce, ct = blob[:_NONCE_BYTES], blob[_NONCE_BYTES:]
    return _aesgcm().decrypt(nonce, ct, aad)


def encrypt_str(plaintext: str, *, aad: bytes | None = None) -> bytes:
    return encrypt_bytes(plaintext.encode("utf-8"), aad=aad)


def decrypt_str(blob: bytes, *, aad: bytes | None = None) -> str:
    return decrypt_bytes(blob, aad=aad).decode("utf-8")


def encrypt_embedding(vector: list[float], *, aad: bytes | None = None) -> bytes:
    """Pack a float32 embedding and encrypt it. ``aad`` should bind it to its owner."""
    packed = struct.pack(f"<{len(vector)}f", *vector)
    return encrypt_bytes(packed, aad=aad)


def decrypt_embedding(blob: bytes, *, aad: bytes | None = None) -> list[float]:
    packed = decrypt_bytes(blob, aad=aad)
    count = len(packed) // 4
    return list(struct.unpack(f"<{count}f", packed))
