"""Enrolment service: turn consented profile photos into encrypted embeddings.

Enrolment is ALWAYS an explicit, consent-gated action initiated by staff — there is no
code path that creates a customer or embedding automatically. See PRIVACY.md.
"""

from __future__ import annotations

import numpy as np
from sqlalchemy.orm import Session

from app.core.encryption import encrypt_embedding
from app.core.logging import get_logger
from app.models.customer import ConsentStatus, Customer
from app.models.embedding import FaceEmbedding
from app.models.photo import CustomerPhoto
from app.recognition.embedder import get_embedder
from app.recognition.engine import engine
from app.services import storage

log = get_logger("crs.enrollment")


class NoFaceDetected(Exception):
    """Raised when a submitted photo contains no detectable face."""


def add_photo_with_embedding(
    db: Session, customer: Customer, image_bytes: bytes, *, source: str = "upload"
) -> tuple[CustomerPhoto, FaceEmbedding]:
    """Store a photo, generate its embedding, encrypt and persist it.

    Does NOT commit — the caller controls the transaction so consent + photos + audit
    land atomically.
    """
    faces = get_embedder().embed_image_bytes(image_bytes)
    if not faces:
        raise NoFaceDetected("No face detected in the supplied image.")
    # Use the largest / highest-confidence face.
    face = max(faces, key=lambda f: f.det_score)

    path = storage.save_image(image_bytes, sub=f"customers/{customer.id}")
    photo = CustomerPhoto(customer_id=customer.id, storage_path=path, source=source)
    db.add(photo)
    db.flush()  # assign photo.id

    vec = np.asarray(face.embedding, dtype=np.float32).tolist()
    emb = FaceEmbedding(
        customer_id=customer.id,
        photo_id=photo.id,
        vector_encrypted=encrypt_embedding(vec, aad=customer.id.encode()),
        dim=len(vec),
        model=get_embedder().backend,
    )
    db.add(emb)
    db.flush()
    return photo, emb


def reload_index_if_active(db: Session, customer: Customer) -> None:
    """Refresh the in-memory index after enrolment changes for a consenting customer."""
    if customer.consent_status == ConsentStatus.ACTIVE.value and not customer.is_deleted:
        engine.reload(db)
