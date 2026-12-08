"""Upload, list, download and delete PDFs. Every query is scoped to the logged-in user."""
import hashlib
import uuid
from pathlib import PurePath

from fastapi import APIRouter, HTTPException, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.deps import CurrentUser, DbSession
from app.models import Document, User
from app.schemas import DocumentOut
from app.storage import storage

router = APIRouter(prefix="/documents", tags=["documents"])

READ_CHUNK = 1024 * 1024  # read uploads 1 MB at a time


def get_owned_document(db: Session, user: User, document_id: uuid.UUID) -> Document:
    """The ONE place that enforces "you can only touch your own documents".

    We filter by owner in the query itself, and return 404 (not 403) for other
    people's documents, so an attacker can't even learn that an id exists.
    """
    doc = db.scalar(
        select(Document).where(Document.id == document_id, Document.owner_id == user.id)
    )
    if doc is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Document not found")
    return doc


async def read_limited(file: UploadFile, max_bytes: int) -> bytes:
    """Reads the upload in chunks and stops as soon as it's too big,
    instead of trusting the client or loading a huge file into memory first."""
    data = bytearray()
    while chunk := await file.read(READ_CHUNK):
        data.extend(chunk)
        if len(data) > max_bytes:
            raise HTTPException(
                status.HTTP_413_CONTENT_TOO_LARGE,
                f"File is larger than {settings.max_upload_mb} MB",
            )
    return bytes(data)


@router.post("", response_model=DocumentOut, status_code=status.HTTP_201_CREATED)
async def upload_document(file: UploadFile, user: CurrentUser, db: DbSession):
    data = await read_limited(file, settings.max_upload_mb * 1024 * 1024)

    # Check the file's actual bytes, not just its name or the browser's claim.
    # Every real PDF starts with "%PDF-".
    if not data.startswith(b"%PDF-"):
        raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, "Only PDF files are supported")

    digest = hashlib.sha256(data).hexdigest()
    existing = db.scalar(
        select(Document).where(Document.owner_id == user.id, Document.sha256 == digest)
    )
    if existing:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            {"message": "You already uploaded this file", "document_id": str(existing.id)},
        )

    doc_id = uuid.uuid4()
    # The user's filename is only used for display. On disk we use ids we generated,
    # so a name like "../../secret.pdf" can never write outside the uploads folder.
    display_name = PurePath(file.filename or "document.pdf").name[:255]
    key = f"{user.id}/{doc_id}.pdf"

    storage.save(key, data)
    doc = Document(
        id=doc_id,
        owner_id=user.id,
        filename=display_name,
        storage_key=key,
        size_bytes=len(data),
        sha256=digest,
    )
    try:
        db.add(doc)
        db.commit()
    except Exception:
        # If the database write fails, don't leave an orphan file behind.
        db.rollback()
        storage.delete(key)
        raise
    db.refresh(doc)
    return doc


@router.get("", response_model=list[DocumentOut])
def list_documents(user: CurrentUser, db: DbSession):
    return db.scalars(
        select(Document).where(Document.owner_id == user.id).order_by(Document.created_at.desc())
    ).all()


@router.get("/{document_id}", response_model=DocumentOut)
def get_document(document_id: uuid.UUID, user: CurrentUser, db: DbSession):
    return get_owned_document(db, user, document_id)


@router.get("/{document_id}/file")
def download_document(document_id: uuid.UUID, user: CurrentUser, db: DbSession):
    """Streams the original PDF (the React PDF viewer will use this in Step 7)."""
    doc = get_owned_document(db, user, document_id)
    path = storage.path(doc.storage_key)
    if not path.exists():
        raise HTTPException(status.HTTP_404_NOT_FOUND, "File is missing from storage")
    return FileResponse(
        path, media_type="application/pdf", filename=doc.filename, content_disposition_type="inline"
    )


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(document_id: uuid.UUID, user: CurrentUser, db: DbSession):
    doc = get_owned_document(db, user, document_id)
    db.delete(doc)
    db.commit()
    storage.delete(doc.storage_key)
