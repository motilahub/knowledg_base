import uuid
from collections.abc import Callable
from datetime import datetime, timezone

from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.models.document import Document
from app.models.document_chunk import DocumentChunk
from app.services.document_content import list_document_pages
from app.services.chunking import split_pages
from app.services.document_parser import ParsedPage
from app.services.embedding import create_embeddings
from app.services.vector_store import replace_document_vectors


class DocumentProcessingError(RuntimeError):
    pass


def process_document(
    document: Document,
    session: Session,
    report: Callable[[str], None] | None = None,
) -> Document:
    stored_pages = list_document_pages(document.id, session)
    if not stored_pages:
        raise DocumentProcessingError('文档尚未提取内容，请先重新提取。')
    pages = [
        ParsedPage(
            page_number=page.page_number,
            text=page.content,
            used_ocr=page.source_type == 'ocr',
        )
        for page in stored_pages
        if page.content.strip()
    ]
    if not pages:
        raise DocumentProcessingError('保存的文档内容为空，无法入库。')
    document.status = 'processing'
    document.error_message = None
    session.commit()

    try:
        if report:
            report(
                f'读取已保存内容：{len(pages)} 页，OCR 来源 {sum(page.used_ocr for page in pages)} 页。'
            )
            for page in pages:
                source = 'OCR' if page.used_ocr else '原生文本'
                report(f'\n=== 已保存内容：第 {page.page_number} 页（{source}）===\n{page.text}')
        split_chunks = split_pages(pages)
        if report:
            report(f'\n切片完成：共 {len(split_chunks)} 个知识点。')
            for chunk in split_chunks:
                report(
                    f'\n--- 切片 {chunk.chunk_index + 1} / 第 {chunk.page_number} 页 '
                    f'/ {len(chunk.content)} 字符 ---\n{chunk.content}'
                )
        document.status = 'indexing'
        session.commit()

        embeddings = create_embeddings([chunk.content for chunk in split_chunks])
        if len(embeddings) != len(split_chunks):
            raise DocumentProcessingError('Embedding 返回数量与切片数量不一致。')

        database_chunks = [
            DocumentChunk(
                id=uuid.uuid4(),
                document_id=document.id,
                chunk_index=chunk.chunk_index,
                page_number=chunk.page_number,
                content=chunk.content,
                content_hash=chunk.content_hash,
            )
            for chunk in split_chunks
        ]
        replace_document_vectors(document, database_chunks, embeddings)

        session.execute(delete(DocumentChunk).where(DocumentChunk.document_id == document.id))
        session.add_all(database_chunks)
        document.total_page_count = len(pages)
        document.ocr_page_count = sum(page.used_ocr for page in pages)
        document.chunk_count = len(database_chunks)
        document.status = 'ready'
        document.error_message = None
        document.processed_at = datetime.now(timezone.utc)
        session.commit()
        session.refresh(document)
        if report:
            report(f'\n入库完成：PostgreSQL 与 Chroma 各写入 {document.chunk_count} 个知识点。')
        return document
    except Exception as exc:
        session.rollback()
        failed_document = session.get(Document, document.id)
        if failed_document is not None:
            failed_document.status = 'failed'
            failed_document.error_message = str(exc)
            session.commit()
        if isinstance(exc, DocumentProcessingError):
            raise
        raise DocumentProcessingError(str(exc)) from exc
