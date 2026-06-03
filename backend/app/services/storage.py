"""Local filesystem storage for profile photos and detection thumbnails.

Swap this module for an S3/GCS-backed implementation in cloud deployments; the rest of
the app only depends on ``save_image`` / ``read_image`` / ``delete``.
"""

from __future__ import annotations

import os
import uuid
from pathlib import Path

from app.core.config import settings

_BASE = Path(os.environ.get("CRS_MEDIA_ROOT", "/data/media"))


def _ensure(sub: str) -> Path:
    p = _BASE / sub
    p.mkdir(parents=True, exist_ok=True)
    return p


def save_image(data: bytes, *, sub: str, ext: str = "jpg") -> str:
    """Persist ``data`` under ``sub`` and return a relative storage path."""
    folder = _ensure(sub)
    name = f"{uuid.uuid4().hex}.{ext}"
    (folder / name).write_bytes(data)
    return f"{sub}/{name}"


def read_image(path: str) -> bytes:
    return (_BASE / path).read_bytes()


def delete(path: str) -> None:
    try:
        (_BASE / path).unlink()
    except FileNotFoundError:
        pass


# Re-export so callers don't import settings just for the dev default.
MEDIA_ROOT = _BASE
__all__ = ["save_image", "read_image", "delete", "MEDIA_ROOT", "settings"]
