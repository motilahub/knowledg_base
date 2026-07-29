from dataclasses import dataclass
from pathlib import Path
import unicodedata

import fitz
import numpy as np
from docx import Document as DocxDocument
from openpyxl import load_workbook
from PIL import Image

from app.core.config import get_settings
from app.services.ocr import recognize_image


class DocumentParseError(RuntimeError):
    pass


@dataclass(frozen=True)
class ParsedPage:
    page_number: int
    text: str
    used_ocr: bool = False


def parse_document(path: Path) -> list[ParsedPage]:
    extension = path.suffix.lower()
    settings = get_settings()
    if extension not in settings.document_process_supported_extension_set:
        raise DocumentParseError(f'暂不支持解析 {extension or "无扩展名"} 文件。')
    parsers = {
        '.pdf': _parse_pdf,
        '.docx': _parse_docx,
        '.xlsx': _parse_xlsx,
        '.txt': _parse_text,
        '.png': _parse_image,
        '.jpg': _parse_image,
        '.jpeg': _parse_image,
    }
    pages = parsers[extension](path)
    if len(pages) > settings.document_process_max_pages:
        raise DocumentParseError(
            f'文档页数超过处理上限 {settings.document_process_max_pages}。'
        )
    if not any(page.text.strip() for page in pages):
        raise DocumentParseError('文档中未解析出有效文本。')
    return pages


def _parse_pdf(path: Path) -> list[ParsedPage]:
    settings = get_settings()
    pages: list[ParsedPage] = []
    with fitz.open(path) as pdf:
        if pdf.page_count > settings.document_process_max_pages:
            raise DocumentParseError(
                f'PDF 页数超过处理上限 {settings.document_process_max_pages}。'
            )
        scale = settings.pdf_render_dpi / 72
        for page_index, page in enumerate(pdf):
            native_text = page.get_text('text').strip()
            if _is_usable_text(native_text):
                pages.append(ParsedPage(page_index + 1, native_text))
                continue

            pixmap = page.get_pixmap(
                matrix=fitz.Matrix(scale, scale),
                colorspace=fitz.csRGB,
                alpha=False,
            )
            image = Image.frombytes('RGB', (pixmap.width, pixmap.height), pixmap.samples)
            ocr_text = _ocr_text(np.asarray(image))
            if ocr_text and (not native_text or len(ocr_text) >= len(native_text)):
                pages.append(ParsedPage(page_index + 1, ocr_text, used_ocr=True))
            else:
                pages.append(ParsedPage(page_index + 1, native_text))
    return pages


def _parse_docx(path: Path) -> list[ParsedPage]:
    document = DocxDocument(path)
    blocks = [paragraph.text for paragraph in document.paragraphs if paragraph.text.strip()]
    for table in document.tables:
        for row in table.rows:
            values = [cell.text.strip() for cell in row.cells]
            if any(values):
                blocks.append('\t'.join(values))
    return [ParsedPage(1, '\n'.join(blocks))]


def _parse_xlsx(path: Path) -> list[ParsedPage]:
    workbook = load_workbook(path, read_only=True, data_only=True)
    try:
        pages = []
        for page_number, worksheet in enumerate(workbook.worksheets, start=1):
            rows = []
            for row in worksheet.iter_rows(values_only=True):
                values = ['' if value is None else str(value) for value in row]
                if any(value.strip() for value in values):
                    rows.append('\t'.join(values).rstrip())
            text = f'工作表：{worksheet.title}\n' + '\n'.join(rows)
            pages.append(ParsedPage(page_number, text.strip()))
        return pages
    finally:
        workbook.close()


def _parse_text(path: Path) -> list[ParsedPage]:
    settings = get_settings()
    for encoding in settings.text_file_encoding_list:
        try:
            return [ParsedPage(1, path.read_text(encoding=encoding))]
        except UnicodeDecodeError:
            continue
    raise DocumentParseError('TXT 文件编码不受支持。')


def _parse_image(path: Path) -> list[ParsedPage]:
    with Image.open(path) as image:
        text = _ocr_text(np.asarray(image.convert('RGB')))
    return [ParsedPage(1, text, used_ocr=True)]


def _ocr_text(image: np.ndarray) -> str:
    min_confidence = get_settings().ocr_min_confidence
    lines = recognize_image(image)
    return '\n'.join(
        str(line['text']).strip()
        for line in lines
        if float(line['confidence']) >= min_confidence and str(line['text']).strip()
    )


def _is_usable_text(text: str) -> bool:
    settings = get_settings()
    compact_text = ''.join(character for character in text if not character.isspace())
    if len(compact_text) < settings.text_min_chars_per_page:
        return False
    invalid_count = sum(
        character == '\ufffd' or unicodedata.category(character) in {'Cc', 'Cs'}
        for character in compact_text
    )
    return invalid_count / len(compact_text) <= settings.text_max_invalid_char_ratio
