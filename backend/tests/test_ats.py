"""Tests for ATS rule-based scoring and suggestions."""

from __future__ import annotations

from app.schemas import ExperienceItem, ResumeData
from app.services.ats import compute_ats_report


def test_strong_resume_scores_high_ats() -> None:
    parsed = ResumeData(
        name="Arjun Mehta",
        email="arjun@example.dev",
        phone="+1 415 555 0199",
        skills=["Python", "FastAPI", "React", "Docker"],
        experience=[
            ExperienceItem(
                company="Northstar Systems",
                title="Software Engineer",
                dates="2022-01 - Present",
                bullets=[
                    "Built FastAPI services handling 15,000 requests/day with 99.9% uptime.",
                    "Reduced PDF latency by 45% using PyMuPDF block sorting.",
                    "Automated pytest CI pipelines cutting regressions by 30%.",
                ],
            )
        ],
    )
    raw_text = (
        "Arjun Mehta\narjun@example.dev\n"
        "SUMMARY\nExperienced engineer.\n"
        "EXPERIENCE\nSoftware Engineer Northstar Systems Jan 2022 - Present\n"
        + (" word" * 240)
        + "\nEDUCATION\nB.Tech Computer Science\nSKILLS\nPython FastAPI React Docker"
    )
    report = compute_ats_report(parsed, raw_text=raw_text, page_count=1, ocr_used=False)
    assert report.score >= 90
    assert all(c.passed for c in report.checks)


def test_weak_resume_returns_actionable_suggestions() -> None:
    parsed = ResumeData(
        name="Test User",
        email=None,
        phone=None,
        skills=["Python"],
        experience=[
            ExperienceItem(
                company="Acme",
                title="Dev",
                dates="2023",
                bullets=["Responsible for backend tasks", "Helped team with bugs"],
            )
        ],
    )
    raw_text = "Test User\nJan 2022 05/2023\nResponsible for backend tasks"
    report = compute_ats_report(
        parsed,
        raw_text=raw_text,
        page_count=1,
        ocr_used=True,
        layout_flags={"has_tables": True, "has_columns": True},
        jd_skills=["Python", "Kubernetes", "Terraform", "Docker"],
    )
    assert report.score < 55
    failed = [c for c in report.checks if not c.passed]
    assert len(failed) >= 5
    assert all(c.suggestion for c in failed)
