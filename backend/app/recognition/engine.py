"""Recognition engine: owns the in-memory index and the match→tier decision logic.

False-positive bias is the central design constraint, expressed here as:
- a high "likely" threshold (default cosine ≥ 0.90),
- a "possible" band that always carries a verify-identity warning,
- a "low confidence" band whose primary suggested action is *create new profile*, and
- an "unknown" outcome when the best score is below a floor.

The engine never auto-confirms and never auto-enrols. It only produces a *suggestion*.
"""

from __future__ import annotations

import threading
from dataclasses import dataclass
from enum import Enum

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.encryption import decrypt_embedding
from app.core.logging import get_logger
from app.models.customer import ConsentStatus, Customer
from app.models.embedding import FaceEmbedding
from app.recognition.faiss_index import Candidate, FaceIndex

log = get_logger("crs.engine")


class MatchStatus(str, Enum):
    LIKELY = "likely"
    POSSIBLE = "possible"
    LOW_CONFIDENCE = "low_confidence"
    UNKNOWN = "unknown"


@dataclass
class MatchResult:
    status: MatchStatus
    customer_id: str | None
    score: float          # cosine similarity 0..1
    confidence_pct: int   # rounded percentage for display

    @property
    def is_match(self) -> bool:
        return self.customer_id is not None and self.status is not MatchStatus.UNKNOWN


def classify(score: float, has_candidate: bool) -> MatchStatus:
    """Pure tier classification — unit tested in isolation."""
    if not has_candidate or score < settings.threshold_unknown_floor:
        return MatchStatus.UNKNOWN
    if score >= settings.threshold_likely:
        return MatchStatus.LIKELY
    if score >= settings.threshold_possible:
        return MatchStatus.POSSIBLE
    return MatchStatus.LOW_CONFIDENCE


def to_result(candidate: Candidate | None) -> MatchResult:
    score = candidate.score if candidate else 0.0
    # cosine in [-1,1]; clamp negative to 0 for display sanity.
    score = max(0.0, min(1.0, score))
    status = classify(score, candidate is not None)
    customer_id = candidate.customer_id if (candidate and status is not MatchStatus.UNKNOWN) else None
    return MatchResult(
        status=status,
        customer_id=customer_id,
        score=score,
        confidence_pct=round(score * 100),
    )


class RecognitionEngine:
    """Process-wide singleton holding the FAISS index of enrolled, consenting customers."""

    def __init__(self) -> None:
        self._index = FaceIndex(dim=512)
        self._lock = threading.RLock()
        self._loaded = False

    @property
    def index(self) -> FaceIndex:
        return self._index

    def reload(self, db: Session) -> int:
        """Rebuild the index from all embeddings of active, non-deleted, consenting
        customers. Returns the number of vectors loaded."""
        with self._lock:
            stmt = (
                select(FaceEmbedding.customer_id, FaceEmbedding.vector_encrypted)
                .join(Customer, Customer.id == FaceEmbedding.customer_id)
                .where(
                    Customer.is_deleted.is_(False),
                    Customer.consent_status == ConsentStatus.ACTIVE.value,
                )
            )
            items: list[tuple[str, list[float]]] = []
            for customer_id, blob in db.execute(stmt).all():
                try:
                    vec = decrypt_embedding(blob, aad=customer_id.encode())
                    items.append((customer_id, vec))
                except Exception as exc:  # noqa: BLE001
                    log.error("embedding_decrypt_failed", customer_id=customer_id, error=str(exc))
            self._index.rebuild(items)
            self._loaded = True
            log.info("index_reloaded", vectors=len(items), backend=self._index.backend)
            return len(items)

    def ensure_loaded(self, db: Session) -> None:
        if not self._loaded:
            self.reload(db)

    def identify(self, embedding: list[float]) -> MatchResult:
        """Search the index for the single best match and classify it."""
        candidates = self._index.search(embedding, top_k=1)
        return to_result(candidates[0] if candidates else None)


# Process-wide engine instance.
engine = RecognitionEngine()
