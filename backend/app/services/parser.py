"""End-to-end resume parsing pipeline combining extraction, OCR, rules, LLM, and ATS."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal

from app.schemas import ATSReport, ConfidenceLevel, JobStage, ResumeData, SourceSpan
from app.services.ats import compute_ats_report
from app.services.extractor import extract_document
from app.services.llm import extract_resume_structured
from app.services.ocr import OCRError, run_ocr_on_pdf
from app.services.rules import extract_rule_hints, postprocess_resume

ProgressCallback = Callable[[JobStage, int, str], None]


@dataclass
class PipelineResult:
    """Complete output of parsing one resume file."""

    file_type: Literal["pdf", "docx"]
    page_count: int
    ocr_used: bool
    raw_text: str
    parsed: ResumeData
    field_confidence: dict[str, ConfidenceLevel]
    source_spans: dict[str, SourceSpan]
    ats_report: ATSReport
    experience_years: float
    layout_flags: dict[str, Any] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)


def parse_resume_file(
    file_path: Path,
    on_stage: ProgressCallback | None = None,
) -> PipelineResult:
    """Run the full extraction -> OCR fallback -> rules -> LM Studio -> validation pipeline."""
    warnings: list[str] = []

    def report(stage: JobStage, progress: int, msg: str) -> None:
        if on_stage is not None:
            on_stage(stage, progress, msg)

    report("extract", 15, "Extracting text blocks from document...")
    extraction = extract_document(file_path)
    raw_text = extraction.raw_text
    blocks = extraction.blocks
    ocr_used = False

    report("ocr_check", 35, "Checking whether OCR fallback is required...")
    if extraction.needs_ocr and extraction.file_type == "pdf":
        warnings.append("Couldn't read selectable text from this PDF, trying OCR.")
        report("ocr_check", 45, "Running Tesseract OCR fallback on scanned pages...")
        try:
            ocr_text, ocr_blocks = run_ocr_on_pdf(file_path)
            if ocr_text:
                raw_text = ocr_text
                blocks = ocr_blocks
                ocr_used = True
            else:
                warnings.append("OCR produced no readable text.")
        except OCRError as exc:
            if not raw_text.strip():
                raise
            warnings.append(str(exc))

    if not raw_text.strip():
        raise ValueError("No readable text could be extracted from the uploaded file.")

    report("structure", 65, "Running rule-based hints and LM Studio structured extraction...")
    hints = extract_rule_hints(raw_text)
    llm_result = extract_resume_structured(raw_text, rule_hints=hints)

    report("validate", 85, "Normalizing skills/dates, scoring confidence, and running ATS checks...")
    cleaned, confidence, source_spans, exp_years = postprocess_resume(
        llm_result,
        raw_text=raw_text,
        blocks=blocks,
        rule_hints=hints,
    )
    ats_report = compute_ats_report(
        parsed=cleaned,
        raw_text=raw_text,
        page_count=extraction.page_count,
        ocr_used=ocr_used,
        layout_flags=extraction.layout_flags,
    )

    return PipelineResult(
        file_type=extraction.file_type,
        page_count=extraction.page_count,
        ocr_used=ocr_used,
        raw_text=raw_text,
        parsed=cleaned,
        field_confidence=confidence,
        source_spans=source_spans,
        ats_report=ats_report,
        experience_years=exp_years,
        layout_flags=extraction.layout_flags,
        warnings=warnings,
    )
