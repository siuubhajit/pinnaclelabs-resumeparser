"""Job description matching using skill coverage, LM Studio embeddings, and experience fit."""

from __future__ import annotations

import re

import numpy as np

from app.config import settings
from app.schemas import CandidateMatchResult, CandidateResponse, MatchResponse
from app.services.ats import compute_ats_report
from app.services.llm import embed_texts, extract_jd_requirements
from app.services.rules import extract_skills_from_text, normalize_skill, normalize_skills

YEARS_RE = re.compile(r"(\d+(?:\.\d+)?)\s*\+?\s*years?(?:\s+of)?\s+(?:\w+\s+){0,2}experience", re.I)


def _chunk_text(text: str, max_words: int = 120) -> list[str]:
    """Split text into compact semantic chunks for embedding comparison."""
    paragraphs = [p.strip() for p in re.split(r"\n{2,}", text) if p.strip()]
    chunks: list[str] = []
    for para in paragraphs:
        words = para.split()
        if len(words) <= max_words:
            chunks.append(para)
        else:
            for i in range(0, len(words), max_words):
                chunks.append(" ".join(words[i : i + max_words]))
    if not chunks and text.strip():
        chunks.append(text.strip()[:1000])
    return chunks


def _resume_chunks(candidate: CandidateResponse) -> list[str]:
    """Build meaningful semantic chunks from structured resume fields + raw fallback."""
    chunks: list[str] = []
    parsed = candidate.parsed
    if parsed.summary:
        chunks.append(f"Summary: {parsed.summary}")
    if parsed.skills:
        chunks.append(f"Skills: {', '.join(parsed.skills)}")
    for exp in parsed.experience:
        bullets = " ".join(exp.bullets)
        chunks.append(f"{exp.title} at {exp.company} ({exp.dates}): {bullets}".strip())
    for proj in parsed.projects:
        tech = ", ".join(proj.tech)
        chunks.append(f"Project {proj.name} ({tech}): {proj.description or ''}".strip())
    for edu in parsed.education:
        chunks.append(f"Education: {edu.degree} {edu.field or ''} at {edu.institution}".strip())

    if not chunks and candidate.raw_text.strip():
        chunks = _chunk_text(candidate.raw_text)
    return chunks or [candidate.filename]


def _semantic_similarity_score(resume_vecs: np.ndarray, jd_vecs: np.ndarray) -> float:
    """Compute average best-match cosine similarity across JD chunks (0-100)."""
    if resume_vecs.size == 0 or jd_vecs.size == 0:
        return 0.0
    sim_matrix = resume_vecs @ jd_vecs.T  # already L2-normalized
    # Best matching resume chunk per JD chunk
    best_per_jd_chunk = np.max(sim_matrix, axis=0)
    mean_sim = float(np.mean(best_per_jd_chunk))
    clamped = max(0.0, min(1.0, mean_sim))
    return round(clamped * 100.0, 1)


def _experience_fit_score(candidate_years: float, min_years: float | None) -> float:
    """Compute experience fit score (0-100) against required minimum years."""
    if min_years is None or min_years <= 0:
        return 100.0 if candidate_years > 0 else 80.0
    if candidate_years >= min_years:
        return 100.0
    ratio = max(0.0, candidate_years / min_years)
    return round(ratio * 100.0, 1)


def _build_suggestions(
    candidate: CandidateResponse,
    matched_skills: list[str],
    missing_skills: list[str],
    semantic_score: float,
    experience_score: float,
    min_years: float | None,
) -> list[str]:
    suggestions: list[str] = []
    if missing_skills:
        top_missing = ", ".join(missing_skills[:5])
        suggestions.append(
            f"Address missing JD skills ({top_missing}) by adding genuine projects or relevant experience bullets."
        )
    else:
        suggestions.append("Strong required skill overlap — emphasize top matching skills in your summary.")

    if min_years and candidate.experience_years < min_years:
        gap = round(min_years - candidate.experience_years, 1)
        suggestions.append(
            f"JD asks for {min_years:g}+ years while parsed experience is {candidate.experience_years:g} yrs "
            f"(~{gap:g} yr gap); highlight relevant internships, freelance, or deep project work."
        )
    elif experience_score >= 95:
        suggestions.append("Experience duration meets or exceeds the target requirement.")

    if semantic_score < 60:
        suggestions.append(
            "Tailor experience bullet wording toward the responsibilities and domain language used in the JD."
        )

    failed_ats = [c for c in candidate.ats_report.checks if not c.passed and c.suggestion]
    if failed_ats:
        suggestions.append(f"ATS tip: {failed_ats[0].suggestion}")

    return suggestions[:4]


def match_candidates_to_jd(
    candidates: list[CandidateResponse],
    jd_text: str,
) -> MatchResponse:
    """Score and rank candidates against a pasted job description."""
    reqs = extract_jd_requirements(jd_text)

    # Combine LLM-extracted required skills with taxonomy matches found in the JD
    jd_required = normalize_skills(list(reqs.required_skills) + extract_skills_from_text(jd_text))
    min_years = reqs.min_years
    if min_years is None:
        m = YEARS_RE.search(jd_text)
        if m:
            min_years = float(m.group(1))

    jd_chunks = _chunk_text(jd_text)
    jd_vecs = embed_texts(jd_chunks)

    w_skill = settings.match_weight_skills
    w_sem = settings.match_weight_semantic
    w_exp = settings.match_weight_experience
    total_w = w_skill + w_sem + w_exp
    if total_w <= 0:
        w_skill, w_sem, w_exp, total_w = 0.5, 0.3, 0.2, 1.0

    results: list[CandidateMatchResult] = []
    for cand in candidates:
        cand_skills_norm = {normalize_skill(s).lower() for s in cand.parsed.skills}
        cand_skills_norm |= {
            normalize_skill(t).lower() for p in cand.parsed.projects for t in p.tech
        }
        raw_tax = {s.lower() for s in extract_skills_from_text(cand.raw_text)}
        cand_all = cand_skills_norm | raw_tax

        matched_skills = [s for s in jd_required if s.lower() in cand_all]
        missing_skills = [s for s in jd_required if s.lower() not in cand_all]

        if jd_required:
            skill_score = round((len(matched_skills) / len(jd_required)) * 100.0, 1)
        else:
            skill_score = 100.0 if cand.parsed.skills else 50.0

        res_chunks = _resume_chunks(cand)
        res_vecs = embed_texts(res_chunks)
        semantic_score = _semantic_similarity_score(res_vecs, jd_vecs)
        experience_score = _experience_fit_score(cand.experience_years, min_years)

        overall = round(
            (w_skill * skill_score + w_sem * semantic_score + w_exp * experience_score) / total_w,
            1,
        )

        ats_with_jd = compute_ats_report(
            parsed=cand.parsed,
            raw_text=cand.raw_text,
            page_count=cand.page_count,
            ocr_used=cand.ocr_used,
            jd_skills=jd_required,
        )
        suggestions = _build_suggestions(
            cand,
            matched_skills=matched_skills,
            missing_skills=missing_skills,
            semantic_score=semantic_score,
            experience_score=experience_score,
            min_years=min_years,
        )

        results.append(
            CandidateMatchResult(
                candidate_id=cand.id,
                candidate_name=cand.parsed.name or cand.filename,
                overall_score=overall,
                skill_score=skill_score,
                semantic_score=semantic_score,
                experience_score=experience_score,
                matched_skills=matched_skills,
                missing_skills=missing_skills,
                suggestions=suggestions,
                ats_with_jd=ats_with_jd,
            )
        )

    results.sort(key=lambda r: r.overall_score, reverse=True)
    return MatchResponse(
        jd_role=reqs.role_title,
        jd_required_skills=jd_required,
        jd_min_years=min_years,
        results=results,
    )
