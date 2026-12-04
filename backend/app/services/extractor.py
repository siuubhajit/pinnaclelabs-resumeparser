"""Document text extraction for PDF (PyMuPDF) and DOCX (python-docx)."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal

import pymupdf as fitz
from docx import Document
from docx.oxml.table import CT_Tbl
from docx.oxml.text.paragraph import CT_P
from docx.table import Table
from docx.text.paragraph import Paragraph

from app.config import settings


@dataclass
class ExtractedBlock:
    """Single extracted text block with optional PDF coordinates."""

    text: str
    page: int = 1
    bbox: list[float] | None = None
    page_width: float | None = None
    page_height: float | None = None


@dataclass
class ExtractionResult:
    """Result returned by PDF/DOCX extraction before or after OCR."""

    raw_text: str
    page_count: int
    file_type: Literal["pdf", "docx"]
    blocks: list[ExtractedBlock] = field(default_factory=list)
    needs_ocr: bool = False
    layout_flags: dict[str, Any] = field(default_factory=dict)


def _find_column_gutter(
    blocks: list[tuple[float, float, float, float, str]],
    page_width: float,
) -> float | None:
    """Return a vertical x-split if blocks form a genuine multi-column layout."""
    if len(blocks) < 4 or page_width <= 0:
        return None

    best_split: float | None = None
    best_score = -1

    # Search candidate column boundaries from 28% to 68% of page width
    for step in range(28, 70, 2):
        split_x = page_width * (step / 100.0)
        left = [b for b in blocks if b[2] <= split_x + 8.0]
        right = [b for b in blocks if b[0] >= split_x - 8.0]
        crossing = [b for b in blocks if b[0] < split_x - 8.0 and b[2] > split_x + 8.0]

        if len(left) < 2 or len(right) < 2:
            continue
        if len(crossing) > max(1, int(len(blocks) * 0.2)):
            continue

        # Require actual vertical overlap so right-aligned dates on single lines don't trigger
        left_min_y = min(b[1] for b in left)
        left_max_y = max(b[3] for b in left)
        right_min_y = min(b[1] for b in right)
        right_max_y = max(b[3] for b in right)
        vertical_overlap = min(left_max_y, right_max_y) - max(left_min_y, right_min_y)
        if vertical_overlap < 40.0:
            continue

        score = (len(left) + len(right)) - (len(crossing) * 4)
        if score > best_score:
            best_score = score
            best_split = split_x

    return best_split


def _sort_page_blocks(
    raw_blocks: list[tuple[float, float, float, float, str]],
    page_width: float,
    page_height: float,
) -> tuple[list[tuple[float, float, float, float, str]], bool, bool]:
    """Sort PDF blocks in natural reading order, handling two-column layouts."""
    if not raw_blocks:
        return [], False, False

    split_x = _find_column_gutter(raw_blocks, page_width)
    if split_x is None:
        sorted_single = sorted(raw_blocks, key=lambda b: (round(b[1], 1), round(b[0], 1)))
        table_suspected = _detect_table_fragmentation(sorted_single)
        return sorted_single, False, table_suspected

    # Separate spanning header/footer bands from side-by-side column content
    headers: list[tuple[float, float, float, float, str]] = []
    left_col: list[tuple[float, float, float, float, str]] = []
    right_col: list[tuple[float, float, float, float, str]] = []
    footers: list[tuple[float, float, float, float, str]] = []

    for b in raw_blocks:
        is_crossing = b[0] < split_x - 8.0 and b[2] > split_x + 8.0
        if is_crossing and b[1] < page_height * 0.25:
            headers.append(b)
        elif is_crossing and b[1] > page_height * 0.80:
            footers.append(b)
        elif b[2] <= split_x + 8.0:
            left_col.append(b)
        elif b[0] >= split_x - 8.0:
            right_col.append(b)
        elif b[1] < page_height * 0.45:
            headers.append(b)
        else:
            left_col.append(b)

    ordered = (
        sorted(headers, key=lambda b: (b[1], b[0]))
        + sorted(left_col, key=lambda b: (b[1], b[0]))
        + sorted(right_col, key=lambda b: (b[1], b[0]))
        + sorted(footers, key=lambda b: (b[1], b[0]))
    )
    table_suspected = _detect_table_fragmentation(raw_blocks)
    return ordered, True, table_suspected


def _detect_table_fragmentation(blocks: list[tuple[float, float, float, float, str]]) -> bool:
    """Detect many short blocks sharing identical horizontal rows (table cells)."""
    if len(blocks) < 8:
        return False
    rows: dict[int, int] = {}
    for _x0, y0, _x1, _y1, text in blocks:
        if len(text.strip()) <= 45:
            bucket = int(round(y0 / 6.0))
            rows[bucket] = rows.get(bucket, 0) + 1
    multi_cell_rows = sum(1 for count in rows.values() if count >= 3)
    return multi_cell_rows >= 3


def extract_pdf(file_path: Path) -> ExtractionResult:
    """Extract ordered text blocks from a PDF using PyMuPDF."""
    blocks: list[ExtractedBlock] = []
    page_texts: list[str] = []
    two_column_pages = 0
    table_suspected_pages = 0

    with fitz.open(str(file_path)) as doc:
        page_count = len(doc)
        for page_idx, page in enumerate(doc, start=1):
            rect = page.rect
            raw = page.get_text("blocks")
            text_blocks = [
                (float(b[0]), float(b[1]), float(b[2]), float(b[3]), str(b[4]).strip())
                for b in raw
                if len(b) >= 7 and b[6] == 0 and str(b[4]).strip()
            ]
            ordered, is_two_col, has_table = _sort_page_blocks(
                text_blocks, float(rect.width), float(rect.height)
            )
            if is_two_col:
                two_column_pages += 1
            if has_table:
                table_suspected_pages += 1

            page_lines: list[str] = []
            for x0, y0, x1, y1, text in ordered:
                cleaned = "\n".join(line.rstrip() for line in text.splitlines() if line.strip())
                if not cleaned:
                    continue
                page_lines.append(cleaned)
                blocks.append(
                    ExtractedBlock(
                        text=cleaned,
                        page=page_idx,
                        bbox=[round(x0, 2), round(y0, 2), round(x1, 2), round(y1, 2)],
                        page_width=round(float(rect.width), 2),
                        page_height=round(float(rect.height), 2),
                    )
                )
            if page_lines:
                page_texts.append("\n".join(page_lines))

    raw_text = "\n\n".join(page_texts).strip()
    non_ws = len("".join(raw_text.split()))
    avg_chars = non_ws / max(page_count, 1)
    needs_ocr = avg_chars < settings.ocr_min_chars_per_page or non_ws < 60

    return ExtractionResult(
        raw_text=raw_text,
        page_count=max(page_count, 1),
        file_type="pdf",
        blocks=blocks,
        needs_ocr=needs_ocr,
        layout_flags={
            "has_columns": two_column_pages > 0,
            "two_column_pages": two_column_pages,
            "has_tables": table_suspected_pages > 0,
            "table_suspected_pages": table_suspected_pages,
            "non_ws_chars": non_ws,
        },
    )


def _extract_table_lines(table: Table) -> list[str]:
    """Extract clean lines from a DOCX table while deduplicating merged cells."""
    lines: list[str] = []
    for row in table.rows:
        seen_cells: set[int] = set()
        values: list[str] = []
        for cell in row.cells:
            cell_id = id(cell._tc)
            if cell_id in seen_cells:
                continue
            seen_cells.add(cell_id)
            cell_text = " ".join(p.text.strip() for p in cell.paragraphs if p.text.strip())
            if cell_text:
                values.append(cell_text)
        if values:
            lines.append(" | ".join(values))
    return lines


def extract_docx(file_path: Path) -> ExtractionResult:
    """Extract text from a DOCX file in document order, including headers and tables."""
    doc = Document(str(file_path))
    blocks: list[ExtractedBlock] = []
    lines: list[str] = []
    seen_header_lines: set[str] = set()
    table_count = 0

    # Headers often store candidate name and contact details
    for section in doc.sections:
        for para in section.header.paragraphs:
            txt = para.text.strip()
            if txt and txt not in seen_header_lines:
                seen_header_lines.add(txt)
                lines.append(txt)
                blocks.append(ExtractedBlock(text=txt, page=1))

    # Walk body children in exact reading order
    for child in doc.element.body.iterchildren():
        if isinstance(child, CT_P):
            para = Paragraph(child, doc)
            txt = para.text.strip()
            if txt:
                lines.append(txt)
                blocks.append(ExtractedBlock(text=txt, page=1))
        elif isinstance(child, CT_Tbl):
            table_count += 1
            table = Table(child, doc)
            for row_line in _extract_table_lines(table):
                lines.append(row_line)
                blocks.append(ExtractedBlock(text=row_line, page=1))

    raw_text = "\n".join(lines).strip()
    non_ws = len("".join(raw_text.split()))
    estimated_pages = max(1, (len(raw_text) // 2800) + 1)

    return ExtractionResult(
        raw_text=raw_text,
        page_count=estimated_pages,
        file_type="docx",
        blocks=blocks,
        needs_ocr=False,
        layout_flags={
            "has_columns": False,
            "has_tables": table_count > 0,
            "table_count": table_count,
            "has_header_contact": bool(seen_header_lines),
            "non_ws_chars": non_ws,
        },
    )


def extract_document(file_path: Path) -> ExtractionResult:
    """Dispatch extraction by file extension."""
    suffix = file_path.suffix.lower()
    if suffix == ".pdf":
        return extract_pdf(file_path)
    if suffix == ".docx":
        return extract_docx(file_path)
    raise ValueError(f"Unsupported file extension: {suffix}")
