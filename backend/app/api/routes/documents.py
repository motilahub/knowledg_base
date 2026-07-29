import uuid

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.session import get_db_session
from app.models.document import Document
from app.schemas.document import DocumentResponse
from app.services.document import DocumentUploadError, save_uploaded_document

router = APIRouter()
settings = get_settings()


@router.post('/upload', response_model=DocumentResponse, status_code=status.HTTP_201_CREATED)
def upload_document(
    file: UploadFile = File(...),
    session: Session = Depends(get_db_session),
) -> Document:
    try:
        return save_uploaded_document(file, session)
    except DocumentUploadError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc


@router.get('', response_model=list[DocumentResponse])
def list_documents(
    offset: int = Query(default=0, ge=0),
    limit: int = Query(
        default=settings.document_list_default_limit,
        ge=1,
        le=settings.document_list_max_limit,
    ),
    session: Session = Depends(get_db_session),
) -> list[Document]:
    statement = (
        select(Document)
        .order_by(Document.created_at.desc())
        .offset(offset)
        .limit(limit)
    )
    return list(session.scalars(statement))


@router.get('/{document_id}', response_model=DocumentResponse)
def get_document(
    document_id: uuid.UUID,
    session: Session = Depends(get_db_session),
) -> Document:
    document = session.get(Document, document_id)
    if document is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail='文档不存在。',
        )
    return document
