"""Tests for PDF (single-column, two-column, scanned) and DOCX text extraction."""

from __future__ import annotations

from pathlib import Path

import pymupdf as fitz
from docx import Document

from app.services.extractor import extract_document


def test_single_column_pdf_extraction(tmp_path: Path) -> None:
    pdf_path = tmp_path / "single.pdf"
    doc = fitz.open()
    page = doc.new_page(width=612, height=792)
    page.insert_text((48, 50), "Jane Doe", fontsize=18)
    page.insert_text((48, 80), "jane.doe@example.com | +1 415 555 0100", fontsize=10)
    page.insert_text((48, 120), "EXPERIENCE", fontsize=12)
    page.insert_text((48, 145), "Backend Engineer at Acme Corp (2021 - Present)", fontsize=10)
    doc.save(str(pdf_path))
    doc.close()

    res = extract_document(pdf_path)
    assert res.file_type == "pdf"
    assert res.page_count == 1
    assert not res.needs_ocr
    assert "Jane Doe" in res.raw_text
    assert "Acme Corp" in res.raw_text
    assert len(res.blocks) >= 3
    assert res.blocks[0].bbox is not None


def test_two_column_pdf_does_not_interleave(tmp_path: Path) -> None:
    pdf_path = tmp_path / "two_col.pdf"
    doc = fitz.open()
    page = doc.new_page(width=612, height=792)
    page.insert_text((42, 46), "Maya Nair", fontsize=18)
    # Left sidebar blocks
    page.insert_text((42, 110), "SKILLS_SECTION", fontsize=11)
    page.insert_text((42, 140), "Python", fontsize=10)
    page.insert_text((42, 170), "PyTorch", fontsize=10)
    page.insert_text((42, 200), "EDUCATION_SECTION", fontsize=11)
    page.insert_text((42, 230), "M.S. Data Science", fontsize=10)
    # Right main column blocks at overlapping y positions
    page.insert_text((250, 110), "EXPERIENCE_SECTION", fontsize=11)
    page.insert_text((250, 140), "ML Engineer at ClearLedger", fontsize=10)
    page.insert_text((250, 170), "Deployed local embeddings", fontsize=10)
    page.insert_text((250, 200), "PROJECTS_SECTION", fontsize=11)
    page.insert_text((250, 230), "PaperTrail Search", fontsize=10)
    doc.save(str(pdf_path))
    doc.close()

    res = extract_document(pdf_path)
    assert res.layout_flags["has_columns"] is True
    # Left column must finish before right column begins
    assert res.raw_text.index("M.S. Data Science") < res.raw_text.index("EXPERIENCE_SECTION")
    assert res.raw_text.index("ML Engineer") < res.raw_text.index("PaperTrail Search")


def test_scanned_image_pdf_triggers_ocr_flag(tmp_path: Path) -> None:
    pdf_path = tmp_path / "scanned.pdf"
    doc = fitz.open()
    doc.new_page(width=612, height=792)
    doc.save(str(pdf_path))
    doc.close()

    res = extract_document(pdf_path)
    assert res.needs_ocr is True


def test_docx_extracts_header_paragraphs_and_tables_in_order(tmp_path: Path) -> None:
    docx_path = tmp_path / "sample.docx"
    doc = Document()
    doc.sections[0].header.paragraphs[0].text = "Elena Vance | elena@example.dev"
    doc.add_paragraph("Summary: Frontend Engineer")
    tbl = doc.add_table(rows=1, cols=2)
    tbl.cell(0, 0).text = "React"
    tbl.cell(0, 1).text = "TypeScript"
    doc.add_paragraph("Experience: MetricGrid")
    doc.save(str(docx_path))

    res = extract_document(docx_path)
    assert res.file_type == "docx"
    assert not res.needs_ocr
    assert res.layout_flags["has_tables"] is True
    assert "elena@example.dev" in res.raw_text
    assert res.raw_text.index("Summary: Frontend Engineer") < res.raw_text.index("React | TypeScript")
    assert res.raw_text.index("React | TypeScript") < res.raw_text.index("Experience: MetricGrid")
