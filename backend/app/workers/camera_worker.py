"""Camera ingestion worker.

Connects to a webcam (default) or an RTSP/ONVIF stream, samples frames at a configured
rate, detects + embeds faces, identifies against the recognition index, dedupes repeat
sightings, stores a thumbnail + detection event, and asks the API to broadcast it.

Run as its own process/container:

    python -m app.workers.camera_worker            # camera 0 (settings.camera_source)
    CRS_CAMERA_SOURCE=rtsp://user:pass@host/Streaming/Channels/101 python -m app.workers.camera_worker

The worker degrades gracefully: without OpenCV it cannot open a stream (it logs and
exits); without InsightFace the embedder falls back to the deterministic stub so the
end-to-end flow is still exercisable with synthetic frames in tests.
"""

from __future__ import annotations

import sys
import time
from dataclasses import dataclass, field

import numpy as np

from app.core.config import settings
from app.core.logging import configure_logging, get_logger
from app.db.session import session_scope
from app.recognition.embedder import get_embedder
from app.recognition.engine import MatchStatus, engine
from app.services import storage
from app.services.detection import create_detection_event

log = get_logger("crs.worker")


@dataclass
class _DedupeCache:
    """Suppress duplicate detections of the same customer within a cooldown window."""

    window_s: float
    _seen: dict[str, float] = field(default_factory=dict)

    def should_emit(self, key: str, now: float) -> bool:
        last = self._seen.get(key)
        if last is not None and (now - last) < self.window_s:
            return False
        self._seen[key] = now
        return True


def _broadcast(detection_id: str) -> None:
    try:
        import httpx  # local import keeps it optional

        httpx.post(
            f"{settings.api_internal_url}{settings.api_v1_prefix}/recognition/internal/broadcast",
            params={"detection_id": detection_id},
            headers={"X-Worker-Token": settings.worker_ingest_token},
            timeout=2.0,
        )
    except Exception as exc:  # noqa: BLE001 - broadcast is best-effort
        log.debug("broadcast_failed", error=str(exc))


def process_frame(frame: np.ndarray, *, camera_id: str, dedupe: _DedupeCache) -> str | None:
    """Run recognition on one frame. Returns a detection id if an event was emitted."""
    faces = get_embedder().detect_and_embed(frame)
    if not faces:
        return None
    face = max(faces, key=lambda f: f.det_score)

    # Skip faces too small to recognise reliably (false-positive bias).
    x1, y1, x2, y2 = face.bbox
    if min(x2 - x1, y2 - y1) < settings.detection_min_face_px and face.bbox != (0, 0, 1, 1):
        return None

    with session_scope() as db:
        engine.ensure_loaded(db)
        result = engine.identify(face.embedding)

        key = result.customer_id or "unknown"
        if not dedupe.should_emit(key, time.time()):
            return None

        thumb_path = None
        try:
            thumb_path = _save_thumbnail(frame, face.bbox, camera_id)
        except Exception as exc:  # noqa: BLE001
            log.debug("thumbnail_failed", error=str(exc))

        event = create_detection_event(
            db, result, camera_id=camera_id, thumbnail_path=thumb_path, commit=False
        )
        db.flush()
        detection_id = event.id
        log.info(
            "detection", camera=camera_id, status=result.status.value,
            confidence=result.confidence_pct,
            matched=result.customer_id if result.status is not MatchStatus.UNKNOWN else None,
        )
    _broadcast(detection_id)
    return detection_id


def _save_thumbnail(frame: np.ndarray, bbox: tuple[int, int, int, int], camera_id: str) -> str | None:
    try:
        import cv2  # type: ignore
    except Exception:  # noqa: BLE001
        return None
    x1, y1, x2, y2 = bbox
    crop = frame[max(0, y1):y2, max(0, x1):x2]
    if crop.size == 0:
        crop = frame
    ok, buf = cv2.imencode(".jpg", crop)
    if not ok:
        return None
    return storage.save_image(buf.tobytes(), sub=f"detections/{camera_id}")


def run(source: str | None = None, camera_id: str = "cam0") -> None:  # pragma: no cover
    configure_logging(settings.debug)
    src = source if source is not None else settings.camera_source
    try:
        import cv2  # type: ignore
    except Exception:  # noqa: BLE001
        log.error("opencv_missing", hint="install opencv-python-headless to capture frames")
        sys.exit(1)

    capture_src: int | str = int(src) if src.isdigit() else src
    cap = cv2.VideoCapture(capture_src)
    if not cap.isOpened():
        log.error("camera_open_failed", source=src)
        sys.exit(2)

    dedupe = _DedupeCache(window_s=settings.detection_dedupe_seconds)
    interval = 1.0 / max(settings.frame_sample_fps, 0.1)
    log.info("worker_started", source=src, camera_id=camera_id, fps=settings.frame_sample_fps)

    try:
        while True:
            ok, frame = cap.read()
            if not ok:
                log.warning("frame_read_failed")
                time.sleep(0.5)
                continue
            try:
                process_frame(frame, camera_id=camera_id, dedupe=dedupe)
            except Exception as exc:  # noqa: BLE001 - never let one frame kill the loop
                log.error("frame_processing_error", error=str(exc))
            time.sleep(interval)
    finally:
        cap.release()


if __name__ == "__main__":  # pragma: no cover
    run()
