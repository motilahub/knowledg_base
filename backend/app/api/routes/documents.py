import uuid

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Response, UploadFile, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.session import get_db_session
from app.models.document import Document
from app.models.document_chunk import DocumentChunk
from app.schemas.document import (
    DocumentChunkResponse,
    DocumentContentResponse,
    DocumentContentUpdate,
    DocumentListResponse,
    DocumentPagination,
    DocumentResponse,
)
from app.services.document import DocumentUploadError, delete_document, save_uploaded_document
from app.services.document_content import (
    DocumentContentError,
    extract_document_content,
    list_document_pages,
    update_document_content,
)
from app.services.document_processing import DocumentProcessingError, process_document

router = APIRouter()
settings = get_settings()


@router.post('/upload', response_model=DocumentResponse, status_code=status.HTTP_201_CREATED)
def upload_document(
    file: UploadFile = File(...),
    knowledge_base_id: uuid.UUID = Form(...),
    session: Session = Depends(get_db_session),
) -> Document:
    try:
        document = save_uploaded_document(file, knowledge_base_id, session)
        try:
            extract_document_content(document, session)
        except DocumentContentError:
            pass
        session.refresh(document)
        return document
    except DocumentUploadError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc


@router.get('', response_model=DocumentListResponse)
def list_documents(
    knowledge_base_id: uuid.UUID | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(
        default=settings.document_list_default_limit,
        ge=1,
        le=settings.document_list_max_limit,
    ),
    keyword: str | None = Query(default=None, max_length=128),
    document_status: str | None = Query(default=None, max_length=32, alias='status'),
    session: Session = Depends(get_db_session),
) -> DocumentListResponse:
    statement = select(Document)
    count_statement = select(func.count(Document.id))
    if knowledge_base_id is not None:
        statement = statement.where(Document.knowledge_base_id == knowledge_base_id)
        count_statement = count_statement.where(
            Document.knowledge_base_id == knowledge_base_id
        )
    normalized_keyword = keyword.strip() if keyword else ''
    if normalized_keyword:
        keyword_filter = Document.original_name.ilike(f'%{normalized_keyword}%')
        statement = statement.where(keyword_filter)
        count_statement = count_statement.where(keyword_filter)
    if document_status:
        statement = statement.where(Document.status == document_status)
        count_statement = count_statement.where(Document.status == document_status)
    total = session.scalar(count_statement) or 0
    statement = (
        statement.order_by(Document.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    return DocumentListResponse(
        items=list(session.scalars(statement)),
        pagination=DocumentPagination(page=page, page_size=page_size, total=total),
    )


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


@router.get('/{document_id}/content', response_model=DocumentContentResponse)
def get_document_content(
    document_id: uuid.UUID,
    session: Session = Depends(get_db_session),
) -> DocumentContentResponse:
    document = session.get(Document, document_id)
    if document is None:
        raise HTTPException(status_code=404, detail='文档不存在。')
    return DocumentContentResponse(
        document_id=document.id,
        original_name=document.original_name,
        status=document.status,
        pages=list_document_pages(document.id, session),
    )


@router.put('/{document_id}/content', response_model=DocumentContentResponse)
def save_document_content(
    document_id: uuid.UUID,
    payload: DocumentContentUpdate,
    session: Session = Depends(get_db_session),
) -> DocumentContentResponse:
    document = session.get(Document, document_id)
    if document is None:
        raise HTTPException(status_code=404, detail='文档不存在。')
    if document.status in {'extracting', 'processing', 'indexing'}:
        raise HTTPException(status_code=409, detail='文档正在处理中，不能编辑。')
    try:
        pages = update_document_content(document, payload, session)
    except DocumentContentError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return DocumentContentResponse(
        document_id=document.id,
        original_name=document.original_name,
        status=document.status,
        pages=pages,
    )


@router.post('/{document_id}/extract', response_model=DocumentContentResponse)
def retry_document_extraction(
    document_id: uuid.UUID,
    session: Session = Depends(get_db_session),
) -> DocumentContentResponse:
    document = session.get(Document, document_id)
    if document is None:
        raise HTTPException(status_code=404, detail='文档不存在。')
    if document.status in {'extracting', 'processing', 'indexing'}:
        raise HTTPException(status_code=409, detail='文档正在处理中，请勿重复提交。')
    try:
        pages = extract_document_content(document, session)
    except DocumentContentError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return DocumentContentResponse(
        document_id=document.id,
        original_name=document.original_name,
        status=document.status,
        pages=pages,
    )


@router.post('/{document_id}/process', response_model=DocumentResponse)
def process_uploaded_document(
    document_id: uuid.UUID,
    session: Session = Depends(get_db_session),
) -> Document:
    document = session.get(Document, document_id)
    if document is None:
        raise HTTPException(status_code=404, detail='文档不存在。')
    if document.status in {'extracting', 'processing', 'indexing'}:
        raise HTTPException(status_code=409, detail='文档正在处理中，请勿重复提交。')
    try:
        return process_document(document, session)
    except DocumentProcessingError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get('/{document_id}/chunks', response_model=list[DocumentChunkResponse])
def list_document_chunks(
    document_id: uuid.UUID,
    session: Session = Depends(get_db_session),
) -> list[DocumentChunk]:
    if session.get(Document, document_id) is None:
        raise HTTPException(status_code=404, detail='文档不存在。')
    statement = (
        select(DocumentChunk)
        .where(DocumentChunk.document_id == document_id)
        .order_by(DocumentChunk.chunk_index.asc())
    )
    return list(session.scalars(statement))


@router.delete('/{document_id}', status_code=status.HTTP_204_NO_CONTENT)
def remove_document(
    document_id: uuid.UUID,
    session: Session = Depends(get_db_session),
) -> Response:
    document = session.get(Document, document_id)
    if document is None:
        raise HTTPException(status_code=404, detail='文档不存在。')
    if document.status in {'extracting', 'processing', 'indexing'}:
        raise HTTPException(status_code=409, detail='文档正在处理中，不能删除。')
    delete_document(document, session)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
