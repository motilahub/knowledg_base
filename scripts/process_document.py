#!/usr/bin/env python3
import argparse
from pathlib import Path
import sys
import uuid

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / 'backend'))

from app.db.session import SessionLocal  # noqa: E402
from app.models.document import Document  # noqa: E402
from app.models.document_chunk import DocumentChunk  # noqa: E402
from app.services.document_processing import process_document  # noqa: E402
from sqlalchemy import select  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description='解析、切片并入库指定文档。')
    parser.add_argument('document_id', type=uuid.UUID, help='documents.id')
    args = parser.parse_args()

    with SessionLocal() as session:
        document = session.get(Document, args.document_id)
        if document is None:
            raise SystemExit('文档不存在。')
        process_document(document, session, report=print)
        chunks = list(
            session.scalars(
                select(DocumentChunk)
                .where(DocumentChunk.document_id == document.id)
                .order_by(DocumentChunk.chunk_index)
            )
        )
        print('\n=== 最终入库知识点 ===')
        for chunk in chunks:
            print(
                f'\n[{chunk.chunk_index + 1}] 第 {chunk.page_number} 页 '
                f'hash={chunk.content_hash}\n{chunk.content}'
            )


if __name__ == '__main__':
    main()
