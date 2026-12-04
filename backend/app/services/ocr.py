"""OCR fallback for scanned PDFs using pdf2image/PyMuPDF and pytesseract."""

from __future__ import annotations

from pathlib import Path

import pymupdf as fitz
import pytesseract
from pdf2image import convert_from_path
from PIL import Image

from app.config import settings
from app.services.extractor import ExtractedBlock


class OCRError(RuntimeError):
    """Raised when OCR cannot be completed (e.g., Tesseract binary unavailable)."""


def _render_pdf_pages(pdf_path: Path, dpi: int) -> list[Image.Image]:
    """Render PDF pages via pdf2image (Poppler), falling back to PyMuPDF pixmaps."""
    try:
        images = convert_from_path(str(pdf_path), dpi=dpi)
        if images:
            return images
    except Exception:
        # Poppler is often missing on Windows; PyMuPDF renders pages natively.
        pass

    rendered: list[Image.Image] = []
    with fitz.open(str(pdf_path)) as doc:
        for page in doc:
            pix = page.get_pixmap(dpi=dpi)
            mode = "RGBA" if pix.alpha else "RGB"
            img = Image.frombytes(mode, (pix.width, pix.height), pix.samples)
            if mode == "RGBA":
                img = img.convert("RGB")
            rendered.append(img)
    return rendered


def run_ocr_on_pdf(
    pdf_path: Path,
    dpi: int | None = None,
) -> tuple[str, list[ExtractedBlock]]:
    """Render PDF pages to images and extract text via Tesseract OCR."""
    target_dpi = dpi or settings.ocr_dpi
    images = _render_pdf_pages(pdf_path, target_dpi)
    if not images:
        return "", []

    blocks: list[ExtractedBlock] = []
    page_texts: list[str] = []

    for page_idx, image in enumerate(images, start=1):
        try:
            text = pytesseract.image_to_string(image)
        except pytesseract.TesseractNotFoundError as exc:
            raise OCRError(
                "Tesseract OCR binary was not found on PATH. "
                "Install Tesseract OCR to parse scanned PDFs."
            ) from exc
        except Exception as exc:
            raise OCRError(f"OCR failed on page {page_idx}: {exc}") from exc

        cleaned_lines = [line.strip() for line in text.splitlines() if line.strip()]
        if cleaned_lines:
            page_text = "\n".join(cleaned_lines)
            page_texts.append(page_text)
            for line in cleaned_lines:
                blocks.append(
                    ExtractedBlock(
                        text=line,
                        page=page_idx,
                        page_width=float(image.width),
                        page_height=float(image.height),
                    )
                )

    return "\n\n".join(page_texts).strip(), blocks
