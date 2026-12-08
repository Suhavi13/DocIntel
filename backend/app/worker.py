"""Background worker. Run with: python -m app.worker

Uses Postgres itself as the job queue: documents with status "queued" are jobs.
`SELECT ... FOR UPDATE SKIP LOCKED` lets several workers run side by side
without ever grabbing the same document, and with no extra infrastructure
(no Redis/RabbitMQ) to run.
"""
import logging
import signal
import time
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, or_, select, update
from sqlalchemy.orm import Session

from app.config import settings
from app.db import SessionLocal
from app.models import Chunk, Document, DocumentStatus
from app.processing import ProcessingError, chunk_pages, extract_pages
from app.storage import storage

log = logging.getLogger("worker")


def requeue_stuck(db: Session) -> int:
    """If a worker crashed mid-job, its document would sit in "processing" forever.
    Put such documents back in the queue (they'll fail for good after max_attempts)."""
    cutoff = datetime.now(UTC) - timedelta(minutes=settings.stuck_after_minutes)
    result = db.execute(
        update(Document)
        .where(Document.status == DocumentStatus.PROCESSING, Document.processing_started_at < cutoff)
        .values(status=DocumentStatus.QUEUED)
    )
    db.commit()
    return result.rowcount


def claim_next(db: Session) -> Document | None:
    """Atomically takes the oldest queued document and marks it as ours."""
    doc = db.scalar(
        select(Document)
        .where(Document.status == DocumentStatus.QUEUED)
        .order_by(Document.created_at)
        .limit(1)
        .with_for_update(skip_locked=True)  # skip rows another worker has locked
    )
    if doc is None:
        db.rollback()
        return None
    doc.status = DocumentStatus.PROCESSING
    doc.attempts += 1
    doc.processing_started_at = datetime.now(UTC)
    doc.error = None
    db.commit()
    return doc


def process_document(db: Session, doc: Document) -> None:
    """Extracts, chunks and saves one document, recording success or failure."""
    try:
        pages = extract_pages(storage.path(doc.storage_key))
        pieces = chunk_pages(pages, settings.chunk_size, settings.chunk_overlap)
        if not pieces:
            raise ProcessingError(
                "No text found. This may be a scanned PDF (images only), which isn't supported yet"
            )
        # Replace any chunks from an earlier attempt, so retries are safe to repeat
        # (an "idempotent" job).
        db.execute(delete(Chunk).where(Chunk.document_id == doc.id))
        db.add_all(
            Chunk(
                document_id=doc.id,
                owner_id=doc.owner_id,
                chunk_index=i,
                page_number=p.page_number,
                text=p.text,
            )
            for i, p in enumerate(pieces)
        )
        doc.page_count = len(pages)
        doc.status = DocumentStatus.READY
        db.commit()
        log.info("Processed %s: %d pages, %d chunks", doc.id, len(pages), len(pieces))
    except ProcessingError as e:
        # The file itself is bad: retrying won't help.
        db.rollback()
        mark_failed(db, doc, str(e))
    except Exception:
        # Unexpected (e.g. DB hiccup): retry later, up to max_attempts.
        db.rollback()
        log.exception("Error processing %s (attempt %d)", doc.id, doc.attempts)
        if doc.attempts >= settings.max_attempts:
            mark_failed(db, doc, "Processing failed after several attempts")
        else:
            doc.status = DocumentStatus.QUEUED
            db.commit()


def mark_failed(db: Session, doc: Document, message: str) -> None:
    doc.status = DocumentStatus.FAILED
    doc.error = message
    db.commit()
    log.warning("Failed %s: %s", doc.id, message)


def run_once() -> bool:
    """Processes one document if there is one. Returns True if it did any work."""
    with SessionLocal() as db:
        doc = claim_next(db)
        if doc is None:
            return False
        process_document(db, doc)
        return True


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    stopping = False

    def stop(*_):
        nonlocal stopping
        stopping = True
        log.info("Shutting down after the current job...")

    signal.signal(signal.SIGINT, stop)
    signal.signal(signal.SIGTERM, stop)

    log.info("Worker started. Waiting for documents...")
    with SessionLocal() as db:
        if n := requeue_stuck(db):
            log.info("Re-queued %d stuck document(s)", n)
    while not stopping:
        try:
            worked = run_once()
        except Exception:
            log.exception("Worker loop error; retrying shortly")
            worked = False
        if not worked:
            time.sleep(settings.worker_poll_seconds)


if __name__ == "__main__":
    main()
