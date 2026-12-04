"""Generate synthetic PDF and DOCX sample resumes for testing and demos.

Run from backend/.venv:
    python ../samples/generate_samples.py
"""

from __future__ import annotations

from pathlib import Path

import pymupdf as fitz
from docx import Document
from PIL import Image, ImageDraw, ImageFont

SAMPLES_DIR = Path(__file__).resolve().parent


def create_single_column_pdf(out_path: Path) -> None:
    """Create a clean single-column synthetic resume PDF."""
    doc = fitz.open()
    page = doc.new_page(width=612, height=792)

    lines = [
        ("Arjun Mehta", 20, True),
        ("arjun.mehta@example.dev | +91 98201 55123 | github.com/arjunmehta-dev | linkedin.com/in/arjunmehta-swe", 10, False),
        ("", 8, False),
        ("SUMMARY", 12, True),
        ("Backend and full-stack software engineer with 3.5 years of experience building FastAPI", 10, False),
        ("services, document pipelines, and React developer dashboards.", 10, False),
        ("", 8, False),
        ("SKILLS", 12, True),
        ("Python, FastAPI, React, TypeScript, JS, PostgreSQL, SQLite, Docker, PyMuPDF, Git, pytest", 10, False),
        ("", 8, False),
        ("EXPERIENCE", 12, True),
        ("Software Engineer — Northstar Systems (Jan 2023 - Present)", 10.5, True),
        ("• Built FastAPI microservices processing 12,000+ daily PDFs with 99.4% uptime.", 10, False),
        ("• Reduced document indexing latency by 42% using PyMuPDF block sorting and embeddings.", 10, False),
        ("• Implemented React + TypeScript review dashboards used by 35 internal analysts.", 10, False),
        ("", 6, False),
        ("Junior Backend Developer — Kiteworks Analytics (Jul 2021 - Dec 2022)", 10.5, True),
        ("• Designed SQLite and PostgreSQL schemas for candidate search and metadata filtering.", 10, False),
        ("• Automated pytest and GitHub Actions CI pipelines cutting regression bugs by 30%.", 10, False),
        ("", 8, False),
        ("EDUCATION", 12, True),
        ("B.Tech in Computer Science — Pune Institute of Technology (Aug 2017 - May 2021) | 8.7 CGPA", 10, False),
        ("", 8, False),
        ("PROJECTS", 12, True),
        ("LocalDoc Extractor — github.com/arjunmehta-dev/localdoc", 10.5, True),
        ("• Offline parser combining Tesseract OCR fallback with Pydantic schema validation (Python, PyMuPDF, OCR).", 10, False),
        ("", 8, False),
        ("CERTIFICATIONS", 12, True),
        ("• AWS Certified Cloud Practitioner", 10, False),
    ]

    y = 48.0
    for text, size, bold in lines:
        if not text:
            y += size
            continue
        font = "helv" if not bold else "hebo"
        page.insert_text((48, y), text, fontsize=size, fontname=font, color=(0.12, 0.12, 0.12))
        y += size + 6

    doc.save(str(out_path))
    doc.close()


def create_two_column_pdf(out_path: Path) -> None:
    """Create a synthetic two-column resume PDF to test column reading order."""
    doc = fitz.open()
    page = doc.new_page(width=612, height=792)

    # Full-width top header
    page.insert_text((42, 46), "Maya Nair", fontsize=20, fontname="hebo")
    page.insert_text(
        (42, 66),
        "maya.nair@example.dev  |  +1 415 555 0192  |  github.com/mayanair-ml",
        fontsize=10,
        fontname="helv",
    )

    # Left sidebar (x=42..200)
    left_items = [
        ("SKILLS", 11, True),
        ("Python", 9.5, False),
        ("PyTorch", 9.5, False),
        ("scikit-learn", 9.5, False),
        ("Pandas & NumPy", 9.5, False),
        ("FastAPI", 9.5, False),
        ("Docker & k8s", 9.5, False),
        ("SQL / PostgreSQL", 9.5, False),
        ("", 8, False),
        ("EDUCATION", 11, True),
        ("M.S. Data Science", 9.5, True),
        ("Riverdale University", 9.5, False),
        ("2020 - 2022 | 3.9 GPA", 9, False),
        ("", 8, False),
        ("CERTIFICATIONS", 11, True),
        ("TensorFlow Developer", 9.5, False),
    ]
    ly = 108.0
    for text, size, bold in left_items:
        if not text:
            ly += size
            continue
        page.insert_text((42, ly), text, fontsize=size, fontname="hebo" if bold else "helv")
        ly += size + 5

    # Right main column (x=235..570)
    right_items = [
        ("SUMMARY", 11, True),
        ("Machine learning engineer specializing in document NLP, semantic search,", 9.5, False),
        ("and reproducible local inference workflows.", 9.5, False),
        ("", 8, False),
        ("EXPERIENCE", 11, True),
        ("ML Engineer — ClearLedger AI (Mar 2022 - Present)", 10, True),
        ("• Trained invoice classification models reaching 94.2% F1 across 80k docs.", 9.5, False),
        ("• Deployed quantized Qwen2.5 pipelines lowering inference cost by 55%.", 9.5, False),
        ("• Built embedding similarity ranking in NumPy serving < 25ms queries.", 9.5, False),
        ("", 6, False),
        ("Data Science Intern — Beacon Health (May 2021 - Aug 2021)", 10, True),
        ("• Automated clinical text deduplication using Python and scikit-learn.", 9.5, False),
        ("• Created validation tests cutting data pipeline errors by 28%.", 9.5, False),
        ("", 8, False),
        ("PROJECTS", 11, True),
        ("PaperTrail Search — github.com/mayanair-ml/papertrail", 10, True),
        ("• Semantic search over 5,000 PDFs using nomic-embed-text and SQLite.", 9.5, False),
    ]
    ry = 108.0
    for text, size, bold in right_items:
        if not text:
            ry += size
            continue
        page.insert_text((235, ry), text, fontsize=size, fontname="hebo" if bold else "helv")
        ry += size + 5

    doc.save(str(out_path))
    doc.close()


def create_scanned_pdf(out_path: Path) -> None:
    """Create a rasterized image-only PDF with zero selectable text to trigger OCR."""
    width, height = 1240, 1754
    img = Image.new("RGB", (width, height), color=(252, 252, 250))
    draw = ImageDraw.Draw(img)
    font_title = ImageFont.load_default(size=34)
    font_head = ImageFont.load_default(size=24)
    font_body = ImageFont.load_default(size=20)

    lines = [
        ("Rohan Kulkarni", font_title),
        ("rohan.kulkarni@example.dev | +91 98110 22334 | linkedin.com/in/rohankulkarni", font_body),
        ("", font_body),
        ("SUMMARY", font_head),
        ("DevOps and backend engineer focused on Linux automation, Docker, and CI/CD.", font_body),
        ("", font_body),
        ("SKILLS", font_head),
        ("Python, Linux, Docker, Kubernetes, Terraform, AWS, Git, CI/CD, PostgreSQL", font_body),
        ("", font_body),
        ("EXPERIENCE", font_head),
        ("Platform Engineer - CloudForge Labs (Jan 2022 - Present)", font_body),
        ("- Automated GitHub Actions pipelines across 24 microservices, cutting deploy time by 40%.", font_body),
        ("- Managed Kubernetes clusters handling 15,000 requests per minute with 99.9% SLA.", font_body),
        ("", font_body),
        ("EDUCATION", font_head),
        ("B.E. Information Technology - Mumbai Tech Institute (2017 - 2021)", font_body),
    ]

    y = 90
    for text, fnt in lines:
        if text:
            draw.text((80, y), text, fill=(25, 25, 25), font=fnt)
        y += 44 if fnt == font_body else 52

    tmp_png = out_path.with_suffix(".tmp.png")
    img.save(tmp_png)
    try:
        doc = fitz.open()
        page = doc.new_page(width=612, height=792)
        page.insert_image(page.rect, filename=str(tmp_png))
        doc.save(str(out_path))
        doc.close()
    finally:
        tmp_png.unlink(missing_ok=True)


def create_sample_docx(out_path: Path) -> None:
    """Create a synthetic DOCX resume containing header contact details and tables."""
    doc = Document()
    header = doc.sections[0].header
    header.paragraphs[0].text = "Elena Vance | elena.vance@example.dev | +1 206 555 0148"

    doc.add_heading("Elena Vance", level=1)
    doc.add_paragraph("https://github.com/elenavance-fe | https://linkedin.com/in/elenavance")

    doc.add_heading("Summary", level=2)
    doc.add_paragraph(
        "Frontend and TypeScript engineer with 4 years of experience building accessible React "
        "design systems, Material UI workspaces, and high-throughput data tables."
    )

    doc.add_heading("Skills", level=2)
    skills_table = doc.add_table(rows=2, cols=2)
    skills_table.cell(0, 0).text = "Frontend"
    skills_table.cell(0, 1).text = "React, TypeScript, JS, Material UI, Vite, TanStack Query"
    skills_table.cell(1, 0).text = "Backend & Tooling"
    skills_table.cell(1, 1).text = "Python, FastAPI, SQLite, Playwright, Git, Docker"

    doc.add_heading("Experience", level=2)
    doc.add_paragraph("Senior Frontend Engineer — MetricGrid Corp (Feb 2022 - Present)")
    doc.add_paragraph("• Architected a Material UI design system adopted across 6 product teams.", style="List Bullet")
    doc.add_paragraph("• Improved table rendering throughput by 60% for 10,000+ candidate rows.", style="List Bullet")

    doc.add_paragraph("Frontend Developer — Harbor Studio (Jun 2020 - Jan 2022)")
    doc.add_paragraph("• Built React + TypeScript dashboards integrated with REST APIs.", style="List Bullet")
    doc.add_paragraph("• Increased automated UI test coverage from 35% to 88%.", style="List Bullet")

    doc.add_heading("Education", level=2)
    edu_table = doc.add_table(rows=1, cols=3)
    edu_table.cell(0, 0).text = "Pacific State University"
    edu_table.cell(0, 1).text = "B.S. Computer Science"
    edu_table.cell(0, 2).text = "2016 - 2020"

    doc.save(str(out_path))


def main() -> None:
    SAMPLES_DIR.mkdir(parents=True, exist_ok=True)
    create_single_column_pdf(SAMPLES_DIR / "single_column.pdf")
    create_two_column_pdf(SAMPLES_DIR / "two_column.pdf")
    create_scanned_pdf(SAMPLES_DIR / "scanned_resume.pdf")
    create_sample_docx(SAMPLES_DIR / "sample_resume.docx")
    print("Generated synthetic samples in", SAMPLES_DIR)


if __name__ == "__main__":
    main()
