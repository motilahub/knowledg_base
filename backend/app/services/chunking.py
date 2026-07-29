from dataclasses import dataclass
import hashlib

from langchain_text_splitters import RecursiveCharacterTextSplitter

from app.core.config import get_settings
from app.services.document_parser import ParsedPage


class ChunkingError(RuntimeError):
    pass


@dataclass(frozen=True)
class TextChunk:
    chunk_index: int
    page_number: int
    content: str
    content_hash: str


def split_pages(pages: list[ParsedPage]) -> list[TextChunk]:
    settings = get_settings()
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=settings.chunk_size,
        chunk_overlap=settings.chunk_overlap,
        separators=settings.chunk_separator_list,
        keep_separator=True,
        add_start_index=True,
        strip_whitespace=False,
    )
    page_ranges: list[tuple[int, int, int]] = []
    text_parts: list[str] = []
    current_offset = 0
    for page in pages:
        if not page.text.strip():
            continue
        if text_parts:
            text_parts.append('\n\n')
            current_offset += 2
        start_offset = current_offset
        text_parts.append(page.text)
        current_offset += len(page.text)
        page_ranges.append((start_offset, current_offset, page.page_number))

    document_text = ''.join(text_parts)
    documents = splitter.create_documents([document_text]) if document_text else []
    if settings.chunk_integrity_check and document_text:
        _validate_text_coverage(document_text, documents)

    chunks: list[TextChunk] = []
    previous_end = 0
    for split_document in documents:
        content = split_document.page_content
        if not content.strip():
            continue
        start_index = split_document.metadata['start_index']
        page_number = next(
            page_number
            for _, end_offset, page_number in page_ranges
            if start_index < end_offset
        )
        if chunks and start_index >= previous_end:
            context_size = min(
                settings.chunk_overlap,
                max(settings.chunk_size - len(content), 0),
            )
            if context_size:
                content = document_text[max(0, start_index - context_size):start_index] + content
        chunks.append(
            TextChunk(
                chunk_index=len(chunks),
                page_number=page_number,
                content=content,
                content_hash=hashlib.sha256(content.encode('utf-8')).hexdigest(),
            )
        )
        previous_end = start_index + len(split_document.page_content)
    if not chunks:
        raise ChunkingError('文档未生成有效切片。')
    return chunks


def _validate_text_coverage(text: str, documents: list) -> None:
    covered = bytearray(len(text))
    for document in documents:
        start_index = document.metadata.get('start_index')
        if not isinstance(start_index, int) or start_index < 0:
            raise ChunkingError('切片缺少有效起始位置。')
        end_index = min(start_index + len(document.page_content), len(text))
        covered[start_index:end_index] = b'\x01' * (end_index - start_index)
    missing_count = sum(
        not character.isspace() and not covered[index]
        for index, character in enumerate(text)
    )
    if missing_count:
        raise ChunkingError(
            f'切片完整性校验失败，遗漏 {missing_count} 个字符。'
        )
