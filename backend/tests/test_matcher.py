"""Tests for JD matching weights, skill coverage, numpy cosine similarity, and ranking."""

from __future__ import annotations

import numpy as np
import pytest

from app.schemas import ATSReport, CandidateResponse, ExperienceItem, JDRequirements, ResumeData
from app.services import matcher


def _make_candidate(
    cid: str,
    name: str,
    skills: list[str],
    years: float,
    summary: str,
) -> CandidateResponse:
    return CandidateResponse(
        id=cid,
        file_hash=f"hash-{cid}",
        filename=f"{cid}.pdf",
        file_type="pdf",
        page_count=1,
        ocr_used=False,
        verified=True,
        experience_years=years,
        parsed=ResumeData(
            name=name,
            email=f"{cid}@example.dev",
            summary=summary,
            skills=skills,
            experience=[
                ExperienceItem(
                    company="TechCorp",
                    title="Engineer",
                    dates="2021-01 - 2024-01",
                    bullets=["Built Python FastAPI pipelines."],
                )
            ],
        ),
        ats_report=ATSReport(score=85, checks=[]),
        raw_text=f"{name} {' '.join(skills)} {summary}",
        created_at="2026-12-04T00:00:00Z",
        updated_at="2026-12-04T00:00:00Z",
    )


def test_matcher_ranks_candidates_with_50_30_20_weights(monkeypatch: pytest.MonkeyPatch) -> None:
    strong = _make_candidate(
        "c1",
        "Strong Fit",
        ["Python", "FastAPI", "Docker", "PostgreSQL"],
        years=4.0,
        summary="Backend API specialist with FastAPI and Docker.",
    )
    partial = _make_candidate(
        "c2",
        "Partial Fit",
        ["Python"],
        years=1.5,
        summary="Frontend hobbyist learning scripting.",
    )

    monkeypatch.setattr(
        matcher,
        "extract_jd_requirements",
        lambda _jd: JDRequirements(
            role_title="Backend Engineer",
            required_skills=["Python", "FastAPI", "Docker", "PostgreSQL"],
            min_years=3.0,
        ),
    )

    def fake_embed(texts: list[str]) -> np.ndarray:
        vecs = []
        for t in texts:
            low = t.lower()
            if "fastapi" in low or "backend" in low or "docker" in low:
                v = np.array([1.0, 0.0, 0.0], dtype=np.float32)
            else:
                v = np.array([0.0, 1.0, 0.0], dtype=np.float32)
            vecs.append(v / np.linalg.norm(v))
        return np.vstack(vecs)

    monkeypatch.setattr(matcher, "embed_texts", fake_embed)

    res = matcher.match_candidates_to_jd(
        [partial, strong],
        "Hiring Backend Engineer with 3+ years experience in Python, FastAPI, Docker, PostgreSQL.",
    )
    assert res.jd_role == "Backend Engineer"
    assert len(res.results) == 2
    assert res.results[0].candidate_id == "c1"
    assert res.results[0].overall_score > res.results[1].overall_score
    assert res.results[0].skill_score == 100.0
    assert res.results[0].experience_score == 100.0
    assert res.results[1].experience_score == 50.0
    assert set(res.results[1].missing_skills) == {"FastAPI", "Docker", "PostgreSQL"}
