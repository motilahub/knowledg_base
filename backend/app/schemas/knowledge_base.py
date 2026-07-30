import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class KnowledgeBaseCreate(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=1000)


class KnowledgeBaseUpdate(KnowledgeBaseCreate):
    pass


class KnowledgeBaseResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    description: str | None
    document_count: int = 0
    created_at: datetime
    updated_at: datetime


class KnowledgeBasePagination(BaseModel):
    page: int
    page_size: int
    total: int


class KnowledgeBaseListResponse(BaseModel):
    items: list[KnowledgeBaseResponse]
    pagination: KnowledgeBasePagination
