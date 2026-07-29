import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import BigInteger, DateTime, ForeignKey, Integer, String, Text, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.document_chunk import DocumentChunk
    from app.models.document_page import DocumentPage
    from app.models.knowledge_base import KnowledgeBase


class Document(Base):
    __tablename__ = 'documents'

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    knowledge_base_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey('knowledge_bases.id', ondelete='RESTRICT'),
        nullable=False,
        index=True,
    )
    original_name: Mapped[str] = mapped_column(String(255), nullable=False)
    storage_key: Mapped[str] = mapped_column(String(512), nullable=False, unique=True)
    content_type: Mapped[str | None] = mapped_column(String(255), nullable=True)
    file_size: Mapped[int] = mapped_column(BigInteger, nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        index=True,
        default='uploaded',
        server_default='uploaded',
    )
    total_page_count: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default='0'
    )
    ocr_page_count: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default='0'
    )
    chunk_count: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default='0'
    )
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    processed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    knowledge_base: Mapped['KnowledgeBase'] = relationship(back_populates='documents')
    chunks: Mapped[list['DocumentChunk']] = relationship(
        back_populates='document',
        cascade='all, delete-orphan',
    )
    pages: Mapped[list['DocumentPage']] = relationship(
        back_populates='document',
        cascade='all, delete-orphan',
        order_by='DocumentPage.page_number',
    )
