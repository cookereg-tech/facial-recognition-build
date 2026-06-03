"""Vector similarity index over enrolled face embeddings.

Uses FAISS ``IndexFlatIP`` (inner product on L2-normalised vectors == cosine similarity)
when ``faiss`` is importable. Falls back to a numpy brute-force search otherwise, so the
system runs in environments without the native FAISS wheel. Behaviour is identical for
the scale this project targets (≤1000 customers, a handful of embeddings each).

Each enrolled embedding maps to a ``customer_id``. A customer may contribute several
vectors (multiple photos); we keep the best (max) similarity per customer at query time.
"""

from __future__ import annotations

import threading
from dataclasses import dataclass

import numpy as np

try:  # pragma: no cover - exercised only when the native wheel is present
    import faiss  # type: ignore

    _HAS_FAISS = True
except Exception:  # noqa: BLE001
    faiss = None  # type: ignore
    _HAS_FAISS = False


@dataclass
class Candidate:
    customer_id: str
    score: float  # cosine similarity in [-1, 1], typically [0, 1] for faces


def l2_normalize(vec: np.ndarray) -> np.ndarray:
    vec = np.asarray(vec, dtype=np.float32)
    norm = np.linalg.norm(vec, axis=-1, keepdims=True)
    norm = np.where(norm == 0, 1.0, norm)
    return vec / norm


class FaceIndex:
    """Thread-safe, rebuildable similarity index."""

    def __init__(self, dim: int = 512) -> None:
        self._dim = dim
        self._lock = threading.RLock()
        self._customer_ids: list[str] = []
        self._matrix: np.ndarray = np.zeros((0, dim), dtype=np.float32)
        self._index = None  # faiss index when available

    @property
    def size(self) -> int:
        return len(self._customer_ids)

    @property
    def backend(self) -> str:
        return "faiss" if _HAS_FAISS else "numpy"

    def rebuild(self, items: list[tuple[str, list[float]]]) -> None:
        """Replace the index contents. ``items`` is ``[(customer_id, vector), ...]``."""
        with self._lock:
            self._customer_ids = [cid for cid, _ in items]
            if items:
                mat = l2_normalize(np.array([v for _, v in items], dtype=np.float32))
            else:
                mat = np.zeros((0, self._dim), dtype=np.float32)
            self._matrix = mat
            if _HAS_FAISS:
                index = faiss.IndexFlatIP(self._dim)
                if mat.shape[0]:
                    index.add(mat)
                self._index = index

    def search(self, vector: list[float] | np.ndarray, top_k: int = 5) -> list[Candidate]:
        """Return up to ``top_k`` best matches, collapsed to the best score per customer."""
        with self._lock:
            if self.size == 0:
                return []
            q = l2_normalize(np.asarray(vector, dtype=np.float32).reshape(1, -1))
            k = min(top_k * 4, self.size)  # over-fetch, then collapse per-customer
            if _HAS_FAISS and self._index is not None:
                scores, idxs = self._index.search(q, k)
                pairs = zip(idxs[0].tolist(), scores[0].tolist(), strict=False)
            else:
                sims = (self._matrix @ q[0]).astype(float)
                order = np.argsort(-sims)[:k]
                pairs = ((int(i), float(sims[i])) for i in order)

            best: dict[str, float] = {}
            for idx, score in pairs:
                if idx < 0:
                    continue
                cid = self._customer_ids[idx]
                if cid not in best or score > best[cid]:
                    best[cid] = score
            ranked = sorted(best.items(), key=lambda kv: kv[1], reverse=True)
            return [Candidate(customer_id=c, score=s) for c, s in ranked[:top_k]]
