"""Optional OCR for ID scanning (e.g. reading a name off a presented ID to pre-fill the
enrolment form). Disabled by default (``OCR_ENABLED=false``).

PRIVACY NOTE: scanning identity documents collects additional sensitive personal
information. Only use this on documents the customer voluntarily presents as part of the
consented enrolment flow, and store only the minimum necessary (we return text, we do
not persist the ID image here).
"""

from __future__ import annotations

from dataclasses import dataclass

from app.core.config import settings
from app.core.logging import get_logger

log = get_logger("crs.ocr")


@dataclass
class OcrResult:
    text: str
    fields: dict[str, str]


class OcrDisabled(Exception):
    pass


_ocr_engine = None


def _get_ocr():  # pragma: no cover - requires paddleocr at runtime
    """Lazily construct and cache the PaddleOCR engine."""
    global _ocr_engine
    if _ocr_engine is None:
        from paddleocr import PaddleOCR  # type: ignore

        _ocr_engine = PaddleOCR(use_angle_cls=True, lang="en", show_log=False)
    return _ocr_engine


def scan_id_document(image_bytes: bytes) -> OcrResult:
    """Run OCR over an ID image. Raises ``OcrDisabled`` unless the feature is on."""
    if not settings.ocr_enabled:
        raise OcrDisabled("OCR is disabled. Set OCR_ENABLED=true to enable ID scanning.")

    try:  # pragma: no cover - requires paddleocr at runtime
        import cv2  # type: ignore
        import numpy as np  # type: ignore

        ocr = _get_ocr()
        arr = np.frombuffer(image_bytes, np.uint8)
        img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
        lines = ocr.ocr(img, cls=True)
        texts = [w[1][0] for block in lines for w in block] if lines else []
        text = "\n".join(texts)
        return OcrResult(text=text, fields=_extract_fields(texts))
    except OcrDisabled:
        raise
    except Exception as exc:  # noqa: BLE001
        log.error("ocr_failed", error=str(exc))
        raise RuntimeError("OCR processing failed") from exc


def _extract_fields(lines: list[str]) -> dict[str, str]:
    """Very small heuristic field extractor; a real deployment would use a template per
    document type. Kept intentionally minimal."""
    fields: dict[str, str] = {}
    for line in lines:
        upper = line.upper()
        if "NAME" in upper and ":" in line:
            fields["name"] = line.split(":", 1)[1].strip()
    return fields
