"""Extract text from uploaded PDF and DOCX resume files."""

from __future__ import annotations

import re
from pathlib import Path

from PyPDF2 import PdfReader
from docx import Document
from docx.oxml.table import CT_Tbl
from docx.oxml.text.paragraph import CT_P
from docx.table import Table
from docx.text.paragraph import Paragraph


class ResumeParseError(Exception):
    """Raised when a resume file cannot be read or has no usable text."""


def extract_text(file_path: str | Path) -> str:
    """Return cleaned text extracted from a PDF or DOCX file."""
    path = Path(file_path)
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        raw = _extract_pdf(path)
    elif suffix == ".docx":
        raw = _extract_docx(path)
    else:
        raise ResumeParseError("Unsupported file type. Please upload a PDF or DOCX file.")
    return clean_resume_text(raw)


def _extract_pdf(path: Path) -> str:
    try:
        reader = PdfReader(str(path))
    except Exception as exc:  # PyPDF2 raises several exception types.
        raise ResumeParseError(
            "We could not open this PDF. It may be damaged or not a real PDF file."
        ) from exc

    if getattr(reader, "is_encrypted", False):
        try:
            unlocked = reader.decrypt("")
        except Exception as exc:
            raise ResumeParseError(
                "This PDF is password protected. Remove the password and upload it again."
            ) from exc
        if not unlocked:
            raise ResumeParseError(
                "This PDF is password protected. Remove the password and upload it again."
            )

    try:
        pages = []
        for page in reader.pages:
            pages.append(page.extract_text() or "")
    except Exception as exc:
        raise ResumeParseError(
            "We could not read the text from this PDF. Try saving it again as a PDF or DOCX file."
        ) from exc

    return "\n".join(pages)


def _extract_docx(path: Path) -> str:
    try:
        document = Document(str(path))
    except Exception as exc:
        raise ResumeParseError(
            "We could not open this DOCX file. It may be damaged or not a real Word document."
        ) from exc

    parts: list[str] = []

    # Contact details are often placed in the document header.
    header_lines: list[str] = []
    seen_headers: set[str] = set()
    try:
        for section in document.sections:
            for paragraph in section.header.paragraphs:
                text = paragraph.text.strip()
                if text and text not in seen_headers:
                    seen_headers.add(text)
                    header_lines.append(text)
    except Exception:
        # A missing or unusual header should never block the main content.
        header_lines = []
    if header_lines:
        parts.extend(header_lines)

    try:
        for block in _iter_block_items(document):
            if isinstance(block, Paragraph):
                text = _paragraph_text(block)
                if text:
                    parts.append(text)
            elif isinstance(block, Table):
                parts.extend(_table_lines(block))
    except Exception as exc:
        raise ResumeParseError(
            "We could not read the content of this DOCX file. Try saving it again as a new DOCX or PDF file."
        ) from exc

    return "\n".join(parts)


def _paragraph_text(paragraph: Paragraph) -> str:
    """Return paragraph text, adding a visible bullet for Word list paragraphs.

    Word stores bullets as formatting, not as text. Adding the bullet lets the
    formatting rules count list items in DOCX files the same way as in PDFs.
    """
    text = paragraph.text.strip()
    if not text:
        return ""
    try:
        style_name = (paragraph.style.name if paragraph.style is not None else "") or ""
        style_lower = style_name.lower()
        p_pr = paragraph._p.pPr
        has_numbering = p_pr is not None and p_pr.numPr is not None
        is_list_style = style_lower.startswith("list bullet") or style_lower.startswith("list number")
        if is_list_style or has_numbering:
            return "• " + text
    except Exception:
        pass
    return text


def _iter_block_items(parent):
    """Yield paragraphs and tables in document order."""
    parent_elm = parent.element.body
    for child in parent_elm.iterchildren():
        if isinstance(child, CT_P):
            yield Paragraph(child, parent)
        elif isinstance(child, CT_Tbl):
            yield Table(child, parent)


def _table_lines(table: Table) -> list[str]:
    lines: list[str] = []
    seen_cells: set[int] = set()
    for row in table.rows:
        cells: list[str] = []
        for cell in row.cells:
            # Merged cells can repeat in python-docx. Keep each cell once.
            key = id(cell._tc)
            if key in seen_cells:
                continue
            seen_cells.add(key)
            text = " ".join(filter(None, (_paragraph_text(p) for p in cell.paragraphs)))
            if text:
                cells.append(text)
        if cells:
            lines.append(" | ".join(cells))
    return lines


def clean_resume_text(text: str) -> str:
    """Normalize line endings and whitespace without removing useful structure."""
    if not text:
        return ""
    text = str(text)
    text = text.replace("\x00", " ")
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = text.replace("\u00a0", " ").replace("\u200b", "").replace("\ufeff", "")
    # Some PDFs extract the bullet glyph as the control character 0x7f.
    text = text.replace("\x7f", "•")
    text = text.replace("\t", " ")

    cleaned_lines: list[str] = []
    blank_run = 0
    for raw_line in text.split("\n"):
        line = re.sub(r"[ ]{2,}", " ", raw_line).strip()
        if line:
            cleaned_lines.append(line)
            blank_run = 0
        else:
            blank_run += 1
            if blank_run <= 1 and cleaned_lines:
                cleaned_lines.append("")
    return "\n".join(cleaned_lines).strip()
