import hashlib
import logging
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path

from fastapi import UploadFile
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.document import Document
from app.models.knowledge_base import KnowledgeBase
from app.services.vector_store import delete_document_vectors

DOCUMENT_STATUS_UPLOADED = 'uploaded'
logger = logging.getLogger(__name__)


class DocumentUploadError(ValueError):
    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.status_code = status_code


def save_uploaded_document(
    file: UploadFile,
    knowledge_base_id: uuid.UUID,
    session: Session,
) -> Document:
    settings = get_settings()
    if session.get(KnowledgeBase, knowledge_base_id) is None:
        raise DocumentUploadError('知识库不存在。', status_code=404)
    original_name = Path(file.filename or '').name
    if not original_name:
        raise DocumentUploadError('文件名不能为空。')
    if len(original_name) > 255:
        raise DocumentUploadError('文件名不能超过 255 个字符。')

    extension = Path(original_name).suffix.lower()
    if extension not in settings.allowed_document_extension_set:
        allowed = '、'.join(sorted(settings.allowed_document_extension_set))
        raise DocumentUploadError(f'不支持该文件类型，允许上传：{allowed}。')

    now = datetime.now(timezone.utc)
    storage_directory = settings.upload_path / now.strftime('%Y/%m')
    storage_directory.mkdir(parents=True, exist_ok=True)
    stored_name = f'{uuid.uuid4().hex}{extension}'
    storage_key = str(Path(now.strftime('%Y/%m')) / stored_name)
    final_path = storage_directory / stored_name
    temporary_path = final_path.with_suffix(f'{final_path.suffix}.part')

    digest = hashlib.sha256()
    file_size = 0
    try:
        with temporary_path.open('xb') as target:
            while chunk := file.file.read(settings.document_upload_read_size_bytes):
                file_size += len(chunk)
                if file_size > settings.max_upload_size_bytes:
                    raise DocumentUploadError(
                        f'文件不能超过 {settings.max_upload_size_mb} MB。',
                        status_code=413,
                    )
                digest.update(chunk)
                target.write(chunk)
        if file_size == 0:
            raise DocumentUploadError('不能上传空文件。')
        os.replace(temporary_path, final_path)
    except Exception:
        temporary_path.unlink(missing_ok=True)
        raise

    document = Document(
        knowledge_base_id=knowledge_base_id,
        original_name=original_name,
        storage_key=storage_key,
        content_type=file.content_type,
        file_size=file_size,
        sha256=digest.hexdigest(),
        status=DOCUMENT_STATUS_UPLOADED,
    )
    try:
        session.add(document)
        session.commit()
        session.refresh(document)
    except SQLAlchemyError:
        session.rollback()
        final_path.unlink(missing_ok=True)
        raise
    return document


def delete_document(document: Document, session: Session) -> None:
    settings = get_settings()
    upload_path = settings.upload_path.resolve()
    file_path = (settings.upload_path / document.storage_key).resolve()
    delete_document_vectors(str(document.id))
    try:
        session.delete(document)
        session.commit()
    except SQLAlchemyError:
        session.rollback()
        raise
    if file_path.is_relative_to(upload_path):
        try:
            file_path.unlink(missing_ok=True)
        except OSError:
            logger.warning('删除文档原文件失败：%s', file_path, exc_info=True)
