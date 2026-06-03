"""Face detection + ArcFace embedding generation.

The real implementation uses InsightFace's ``buffalo_l`` pack (SCRFD detector + ArcFace
recognition head). When InsightFace / onnxruntime are not installed (e.g. CI or a light
dev box), a deterministic **stub embedder** is used instead: it derives a stable
512-d unit vector from image bytes so that the same image always yields the same
embedding and different images yield different ones. This lets the entire pipeline,
API, and dashboard run without the heavy native stack — it is NOT a real face model and
must never be used to make decisions about real people.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass

import numpy as np

from app.core.config import settings
from app.core.logging import get_logger

log = get_logger("crs.embedder")

EMBED_DIM = 512


@dataclass
class DetectedFace:
    embedding: list[float]          # L2-normalised 512-d
    bbox: tuple[int, int, int, int]  # x1, y1, x2, y2
    det_score: float                 # detector confidence 0..1


class _StubEmbedder:
    """Deterministic, dependency-free fallback. See module docstring."""

    backend = "stub"

    def detect_and_embed(self, image: np.ndarray) -> list[DetectedFace]:
        h, w = (image.shape[0], image.shape[1]) if image.ndim >= 2 else (1, 1)
        digest = hashlib.sha256(np.ascontiguousarray(image).tobytes()).digest()
        return [DetectedFace(embedding=self._vec(digest), bbox=(0, 0, w, h), det_score=0.99)]

    def embed_image_bytes(self, data: bytes) -> list[DetectedFace]:
        digest = hashlib.sha256(data).digest()
        return [DetectedFace(embedding=self._vec(digest), bbox=(0, 0, 1, 1), det_score=0.99)]

    @staticmethod
    def _vec(seed: bytes) -> list[float]:
        rng = np.random.default_rng(int.from_bytes(seed[:8], "little"))
        v = rng.standard_normal(EMBED_DIM).astype(np.float32)
        v /= np.linalg.norm(v) or 1.0
        return v.tolist()


class _InsightFaceEmbedder:  # pragma: no cover - requires native stack
    backend = "insightface"

    def __init__(self) -> None:
        from insightface.app import FaceAnalysis  # type: ignore

        self._app = FaceAnalysis(
            name=settings.insightface_model, root=settings.insightface_root
        )
        # ctx_id=-1 → CPU. det_size balances latency vs small-face recall.
        self._app.prepare(ctx_id=-1, det_size=(640, 640))

    def detect_and_embed(self, image: np.ndarray) -> list[DetectedFace]:
        faces = self._app.get(image)
        out: list[DetectedFace] = []
        for f in faces:
            emb = np.asarray(f.normed_embedding, dtype=np.float32)
            x1, y1, x2, y2 = (int(c) for c in f.bbox)
            out.append(
                DetectedFace(
                    embedding=emb.tolist(),
                    bbox=(x1, y1, x2, y2),
                    det_score=float(getattr(f, "det_score", 1.0)),
                )
            )
        return out

    def embed_image_bytes(self, data: bytes) -> list[DetectedFace]:
        import cv2  # type: ignore

        arr = np.frombuffer(data, np.uint8)
        img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
        if img is None:
            return []
        return self.detect_and_embed(img)


_embedder: _StubEmbedder | _InsightFaceEmbedder | None = None


def get_embedder() -> _StubEmbedder | _InsightFaceEmbedder:
    """Lazily construct the process-wide embedder."""
    global _embedder
    if _embedder is not None:
        return _embedder
    if settings.use_stub_embedder:
        _embedder = _StubEmbedder()
    else:
        try:
            _embedder = _InsightFaceEmbedder()
            log.info("embedder_ready", backend="insightface")
        except Exception as exc:  # noqa: BLE001
            log.warning("insightface_unavailable_using_stub", error=str(exc))
            _embedder = _StubEmbedder()
    return _embedder
