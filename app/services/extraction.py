"""Extract text and basic information from PDF, DOCX and image files."""
import io
import logging
import shutil
import zipfile
from dataclasses import dataclass

from docx import Document as DocxDocument
from PIL import Image
from pypdf import PdfReader

log = logging.getLogger(__name__)

MAX_TEXT = 200_000                    # characters kept in the database
MAX_PDF_PAGES = 200
MAX_DOCX_UNPACKED = 50 * 1024 * 1024  # guard against "zip bombs"
MAX_IMAGE_PIXELS = 40_000_000


@dataclass
class Extraction:
    text: str = ""
    page_count: int | None = None
    is_readable: bool = True
    note: str = ""


def extract(content: bytes, extension: str) -> Extraction:
    """Never raises: an unreadable file is reported in the result."""
    readers = {"pdf": _read_pdf, "docx": _read_docx,
               "jpg": _read_image, "jpeg": _read_image, "png": _read_image}
    try:
        result = readers[extension](content)
    except Exception as error:  # third-party parsers raise many unrelated types
        log.warning("Extraction failed for .%s: %s", extension, error)
        return Extraction(is_readable=False, note="File is corrupted or cannot be opened.")
    result.text = result.text.replace("\x00", "").strip()[:MAX_TEXT]
    return result


def _read_pdf(content: bytes) -> Extraction:
    reader = PdfReader(io.BytesIO(content))
    if reader.is_encrypted:
        return Extraction(is_readable=False, note="PDF is password protected.")
    pages = len(reader.pages)
    text = "\n".join((page.extract_text() or "") for page in reader.pages[:MAX_PDF_PAGES])
    note = "" if text.strip() else "No selectable text (possibly a scanned PDF)."
    return Extraction(text=text, page_count=pages, note=note)


def _read_docx(content: bytes) -> Extraction:
    with zipfile.ZipFile(io.BytesIO(content)) as archive:
        if sum(item.file_size for item in archive.infolist()) > MAX_DOCX_UNPACKED:
            return Extraction(is_readable=False, note="DOCX unpacks to an unsafe size.")
    document = DocxDocument(io.BytesIO(content))
    lines = [paragraph.text for paragraph in document.paragraphs]
    for table in document.tables:
        for row in table.rows:
            cells = [cell.text.strip() for cell in row.cells]
            # "Label | Value" rows become "Label: Value" so field checks work.
            lines.append(f"{cells[0].rstrip(':')}: {' '.join(cells[1:])}" if len(cells) > 1 else cells[0])
    return Extraction(text="\n".join(lines))


def _read_image(content: bytes) -> Extraction:
    with Image.open(io.BytesIO(content)) as image:
        if image.width * image.height > MAX_IMAGE_PIXELS:
            return Extraction(is_readable=False, note="Image dimensions are too large.")
        image.load()  # forces a full decode, which exposes truncated files
        size = f"Image {image.width} x {image.height} px."
        text, ocr_note = _ocr(image)
    return Extraction(text=text, page_count=1, note=f"{size} {ocr_note}".strip())


def _ocr(image: Image.Image):
    """Optional OCR. Works only when pytesseract and the Tesseract program are installed."""
    if shutil.which("tesseract") is None:
        return "", "OCR is not available on this system."
    try:
        import pytesseract
        return pytesseract.image_to_string(image, timeout=20), "Text read with OCR."
    except Exception as error:
        log.warning("OCR failed: %s", error)
        return "", "OCR failed."
