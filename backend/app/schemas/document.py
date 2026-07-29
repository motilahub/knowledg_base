import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, model_validator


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


class DocumentPageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    document_id: uuid.UUID
    page_number: int
    source_type: str
    original_content: str
    content: str
    created_at: datetime
    updated_at: datetime


class DocumentContentResponse(BaseModel):
    document_id: uuid.UUID
    original_name: str
    status: str
    pages: list[DocumentPageResponse]


class DocumentPageUpdate(BaseModel):
    page_number: int = Field(ge=1)
    content: str


class DocumentContentUpdate(BaseModel):
    pages: list[DocumentPageUpdate] = Field(min_length=1)

    @model_validator(mode='after')
    def validate_pages(self) -> 'DocumentContentUpdate':
        page_numbers = [page.page_number for page in self.pages]
        if len(page_numbers) != len(set(page_numbers)):
            raise ValueError('页码不能重复。')
        if not any(page.content.strip() for page in self.pages):
            raise ValueError('提取内容不能为空。')
        return self


class DocumentPagination(BaseModel):
    page: int
    page_size: int
    total: int


class DocumentListResponse(BaseModel):
    items: list[DocumentResponse]
    pagination: DocumentPagination
