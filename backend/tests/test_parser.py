"""Tests for pipeline parsing, OCR fallback, CLI execution, and instructor JSON fallback."""

from __future__ import annotations

import json
from pathlib import Path

import instructor
import pymupdf as fitz
import pytest

from app import cli
from app.schemas import EducationItem, ExperienceItem, ResumeData
from app.services import llm, parser


def test_parse_resume_pipeline_triggers_ocr_for_scanned_pdf(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    pdf_path = tmp_path / "scanned.pdf"
    doc = fitz.open()
    doc.new_page(width=612, height=792)
    doc.save(str(pdf_path))
    doc.close()

    monkeypatch.setattr(
        "pytesseract.image_to_string",
        lambda _img: (
            "Rohan Kulkarni\nrohan@example.dev\n+91 98110 22334\nPython, Docker, Linux\n"
            "Platform Engineer - CloudForge (Jan 2022 - Present)"
        ),
    )
    monkeypatch.setattr(
        parser,
        "extract_resume_structured",
        lambda _text, rule_hints=None: ResumeData(
            name="Rohan Kulkarni",
            email="rohan@example.dev",
            skills=["Python", "docker", "linux"],
            experience=[
                ExperienceItem(
                    company="CloudForge",
                    title="Platform Engineer",
                    dates="Jan 2022 - Present",
                    bullets=["Automated CI/CD pipelines cutting deploy time by 40%."],
                )
            ],
        ),
    )

    stages: list[str] = []
    res = parser.parse_resume_file(pdf_path, on_stage=lambda s, _p, _m: stages.append(s))
    assert res.ocr_used is True
    assert any("OCR" in w for w in res.warnings)
    assert res.parsed.skills == ["Python", "Docker", "Linux"]
    assert stages == ["extract", "ocr_check", "ocr_check", "structure", "validate"]


def test_instructor_falls_back_from_json_schema_to_json(monkeypatch: pytest.MonkeyPatch) -> None:
    attempted_modes: list[instructor.Mode] = []

    class FakeCompletions:
        def __init__(self, mode: instructor.Mode):
            self.mode = mode

        def create(self, **_kwargs):
            attempted_modes.append(self.mode)
            if self.mode == instructor.Mode.JSON_SCHEMA:
                raise ValueError("json_schema response_format is unsupported by this model")
            return ResumeData(
                name="Priya Sharma",
                skills=["Python"],
                education=[EducationItem(institution="IIT", degree="B.Tech")],
            )

    class FakeChat:
        def __init__(self, mode: instructor.Mode):
            self.completions = FakeCompletions(mode)

    class FakeClient:
        def __init__(self, mode: instructor.Mode):
            self.chat = FakeChat(mode)

    monkeypatch.setattr(llm, "_raw_openai_client", lambda: object())
    monkeypatch.setattr(instructor, "from_openai", lambda _c, mode: FakeClient(mode))

    res = llm.extract_resume_structured("Priya Sharma\nPython\nIIT B.Tech")
    assert res.name == "Priya Sharma"
    assert attempted_modes == [instructor.Mode.JSON_SCHEMA, instructor.Mode.JSON]


def test_cli_prints_valid_json(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    pdf_path = tmp_path / "resume.pdf"
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((50, 50), "Sam Lee\nsam@example.dev\nPython FastAPI")
    doc.save(str(pdf_path))
    doc.close()

    monkeypatch.setattr(
        parser,
        "extract_resume_structured",
        lambda _text, rule_hints=None: ResumeData(name="Sam Lee", skills=["py", "fastapi"]),
    )

    code = cli.main([str(pdf_path), "--include-ats"])
    assert code == 0
    out = json.loads(capsys.readouterr().out)
    assert out["parsed"]["name"] == "Sam Lee"
    assert out["parsed"]["email"] == "sam@example.dev"
    assert out["parsed"]["skills"] == ["Python", "FastAPI"]
    assert "ats_report" in out
