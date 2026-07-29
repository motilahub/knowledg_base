import uuid

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.document import Document
from app.models.document_chunk import DocumentChunk
from app.models.document_page import DocumentPage
from app.schemas.document import DocumentContentUpdate
from app.services.document_parser import parse_document
from app.services.vector_store import delete_document_vectors


class DocumentContentError(RuntimeError):
    pass


def list_document_pages(document_id: uuid.UUID, session: Session) -> list[DocumentPage]:
    statement = (
        select(DocumentPage)
        .where(DocumentPage.document_id == document_id)
        .order_by(DocumentPage.page_number.asc())
    )
    return list(session.scalars(statement))


def extract_document_content(document: Document, session: Session) -> list[DocumentPage]:
    settings = get_settings()
    document.status = 'extracting'
    document.error_message = None
    session.commit()

    try:
        path = (settings.upload_path / document.storage_key).resolve()
        upload_path = settings.upload_path.resolve()
        if not path.is_relative_to(upload_path) or not path.is_file():
            raise DocumentContentError('原始文件不存在或存储路径无效。')

        parsed_pages = parse_document(path)
        pages = [
            DocumentPage(
                document_id=document.id,
                page_number=page.page_number,
                source_type='ocr' if page.used_ocr else 'native',
                original_content=page.text,
                content=page.text,
            )
            for page in parsed_pages
        ]
        delete_document_vectors(str(document.id))
        session.execute(delete(DocumentChunk).where(DocumentChunk.document_id == document.id))
        session.execute(delete(DocumentPage).where(DocumentPage.document_id == document.id))
        session.add_all(pages)
        document.total_page_count = len(pages)
        document.ocr_page_count = sum(page.source_type == 'ocr' for page in pages)
        document.chunk_count = 0
        document.processed_at = None
        document.status = 'extracted'
        document.error_message = None
        session.commit()
        for page in pages:
            session.refresh(page)
        return pages
    except Exception as exc:
        session.rollback()
        failed_document = session.get(Document, document.id)
        if failed_document is not None:
            failed_document.status = 'failed'
            failed_document.error_message = str(exc)
            session.commit()
        if isinstance(exc, DocumentContentError):
            raise
        raise DocumentContentError(str(exc)) from exc


def update_document_content(
    document: Document,
    payload: DocumentContentUpdate,
    session: Session,
) -> list[DocumentPage]:
    pages = list_document_pages(document.id, session)
    if not pages:
        raise DocumentContentError('文档尚未提取内容，请先重新提取。')
    existing_page_numbers = {page.page_number for page in pages}
    update_page_numbers = {page.page_number for page in payload.pages}
    if existing_page_numbers != update_page_numbers:
        raise DocumentContentError('保存内容必须包含文档的全部页面。')

    content_by_page = {page.page_number: page.content for page in payload.pages}
    changed = any(page.content != content_by_page[page.page_number] for page in pages)
    if not changed:
        return pages

    delete_document_vectors(str(document.id))
    session.execute(delete(DocumentChunk).where(DocumentChunk.document_id == document.id))
    for page in pages:
        page.content = content_by_page[page.page_number]
    document.chunk_count = 0
    document.processed_at = None
    document.status = 'extracted'
    document.error_message = None
    session.commit()
    return list_document_pages(document.id, session)
