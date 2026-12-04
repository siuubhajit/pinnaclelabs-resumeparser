"""Tests for rule hints, skill taxonomy normalization, dates, and confidence labels."""

from __future__ import annotations

from app.schemas import ExperienceItem, ResumeData
from app.services.extractor import ExtractedBlock
from app.services.rules import (
    compute_experience_years,
    extract_rule_hints,
    normalize_date_range,
    normalize_skill,
    normalize_skills,
    postprocess_resume,
)


def test_skill_taxonomy_normalizes_aliases() -> None:
    assert normalize_skill("JS") == "JavaScript"
    assert normalize_skill("Javascript") == "JavaScript"
    assert normalize_skill("javascript") == "JavaScript"
    assert normalize_skill("k8s") == "Kubernetes"
    assert normalize_skills(["JS", "javascript", "Python", "py", "CustomTool"]) == [
        "JavaScript",
        "Python",
        "CustomTool",
    ]


def test_rule_hints_extract_email_phone_and_links() -> None:
    text = (
        "Arjun Mehta\n"
        "Email: arjun.mehta@example.dev | Phone: +1 415 555 0199\n"
        "Links: https://github.com/arjun-dev linkedin.com/in/arjunmehta\n"
    )
    hints = extract_rule_hints(text)
    assert hints["email"] == "arjun.mehta@example.dev"
    assert hints["phone"] is not None
    assert "415" in hints["phone"]
    assert "https://github.com/arjun-dev" in hints["links"]
    assert "https://linkedin.com/in/arjunmehta" in hints["links"]
    # Email domain must not bleed into links
    assert all("example.dev" not in lnk for lnk in hints["links"])


def test_date_normalization_and_non_overlapping_experience() -> None:
    norm, fmt = normalize_date_range("Jan 2022 - Mar 2024")
    assert norm == "2022-01 - 2024-03"
    assert fmt == "month_year"

    norm_present, _ = normalize_date_range("06/2023 - current")
    assert norm_present == "2023-06 - Present"

    # Two overlapping roles: 2021-01..2022-12 (24m) and 2022-01..2023-12 (24m) -> 36m total = 3.0 yrs
    years = compute_experience_years(
        [
            ExperienceItem(company="A", title="Eng", dates="2021-01 - 2022-12", bullets=[]),
            ExperienceItem(company="B", title="Eng", dates="2022-01 - 2023-12", bullets=[]),
        ]
    )
    assert years == 3.0


def test_postprocess_assigns_confidence_levels_and_spans() -> None:
    raw = (
        "Arjun Mehta\n"
        "arjun@example.dev | +1 415 555 0199\n"
        "Skills: Python, JS, FastAPI\n"
        "Software Engineer at Northstar Systems (2022-01 - 2023-12)"
    )
    blocks = [
        ExtractedBlock(text="Arjun Mehta", page=1, bbox=[10, 10, 120, 30], page_width=612, page_height=792),
        ExtractedBlock(text="Northstar Systems", page=1, bbox=[10, 90, 200, 110], page_width=612, page_height=792),
    ]
    llm_output = ResumeData(
        name="Arjun Mehta",
        email=None,  # should be filled from rule pass
        skills=["JS", "py"],
        experience=[
            ExperienceItem(
                company="Northstar Systems",
                title="Software Engineer",
                dates="Jan 2022 - Dec 2023",
                bullets=[],
            )
        ],
        certifications=["Hallucinated Cert XYZ"],
    )

    cleaned, conf, spans, years = postprocess_resume(llm_output, raw_text=raw, blocks=blocks)
    assert cleaned.email == "arjun@example.dev"
    assert cleaned.skills == ["JavaScript", "Python"]
    assert years == 2.0
    assert conf["name"] == "high"
    assert conf["email"] == "high"
    assert conf["phone"] == "high"
    assert conf["projects"] == "low"
    assert conf["certifications"] == "low"
    assert "name" in spans and spans["name"].bbox == [10, 10, 120, 30]
