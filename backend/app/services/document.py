import hashlib
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path

from fastapi import UploadFile
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.document import Document

UPLOAD_READ_SIZE = 1024 * 1024
DOCUMENT_STATUS_UPLOADED = 'uploaded'


class DocumentUploadError(ValueError):
    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.status_code = status_code


def save_uploaded_document(file: UploadFile, session: Session) -> Document:
    settings = get_settings()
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
            while chunk := file.file.read(UPLOAD_READ_SIZE):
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
