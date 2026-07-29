import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class DocumentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    knowledge_base_id: uuid.UUID
    original_name: str
    content_type: str | None
    file_size: int
    sha256: str
    status: str
    total_page_count: int
    ocr_page_count: int
    chunk_count: int
    error_message: str | None
    processed_at: datetime | None
    created_at: datetime


class DocumentChunkResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    document_id: uuid.UUID
    chunk_index: int
    page_number: int
    content: str
    content_hash: str
    created_at: datetime


class DocumentPagination(BaseModel):
    page: int
    page_size: int
    total: int


class DocumentListResponse(BaseModel):
    items: list[DocumentResponse]
    pagination: DocumentPagination
