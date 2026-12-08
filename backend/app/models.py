"""Database tables, written as Python classes (the ORM maps them to SQL)."""
import uuid
from datetime import datetime
from enum import StrEnum

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


class User(Base):
    __tablename__ = "users"

    # UUIDs instead of 1, 2, 3... so nobody can guess other users' ids.
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    email: Mapped[str] = mapped_column(String(320), unique=True, index=True)
    # We only ever store a slow, salted hash of the password, never the password itself.
    hashed_password: Mapped[str] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    documents: Mapped[list["Document"]] = relationship(
        back_populates="owner", cascade="all, delete-orphan"
    )


class DocumentStatus(StrEnum):
    """A document's journey through the processing pipeline (Step 3 moves it along)."""

    QUEUED = "queued"          # uploaded, waiting for the background worker
    PROCESSING = "processing"  # worker is extracting text / creating embeddings
    READY = "ready"            # searchable
    FAILED = "failed"          # something went wrong; see `error`


class Document(Base):
    __tablename__ = "documents"
    # The same user can't upload the exact same file twice (detected by content hash).
    __table_args__ = (UniqueConstraint("owner_id", "sha256", name="uq_documents_owner_sha256"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    # Every document belongs to exactly one user. If the user is deleted, so are their documents.
    owner_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    filename: Mapped[str] = mapped_column(String(255))  # original name, for display only
    storage_key: Mapped[str] = mapped_column(String(512))  # where the file lives in storage
    size_bytes: Mapped[int] = mapped_column(Integer)
    sha256: Mapped[str] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(20), default=DocumentStatus.QUEUED)
    page_count: Mapped[int | None] = mapped_column(Integer)  # filled in by Step 3
    error: Mapped[str | None] = mapped_column(Text)
    # Background-job bookkeeping (Step 3)
    attempts: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    processing_started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    owner: Mapped[User] = relationship(back_populates="documents")
    chunks: Mapped[list["Chunk"]] = relationship(
        back_populates="document", cascade="all, delete-orphan", order_by="Chunk.chunk_index"
    )


class Chunk(Base):
    """A small passage of a document. Search and citations work at this level."""

    __tablename__ = "chunks"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    document_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("documents.id", ondelete="CASCADE"), index=True
    )
    # Stored again here (denormalized) so search can filter by owner directly,
    # making "only search my own documents" cheap and hard to get wrong.
    owner_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    chunk_index: Mapped[int] = mapped_column(Integer)  # order within the document
    page_number: Mapped[int] = mapped_column(Integer)  # 1-based, used for citations
    text: Mapped[str] = mapped_column(Text)

    document: Mapped[Document] = relationship(back_populates="chunks")
