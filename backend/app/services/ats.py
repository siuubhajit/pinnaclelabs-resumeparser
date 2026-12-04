"""Rule-based ATS feedback engine (0-100 heuristic score + actionable checklist)."""

from __future__ import annotations

import re
from typing import Any

from app.schemas import ATSCheckItem, ATSReport, ResumeData
from app.services.rules import normalize_skill

ACTION_VERBS = {
    "accelerated",
    "achieved",
    "architected",
    "automated",
    "built",
    "collaborated",
    "configured",
    "constructed",
    "coordinated",
    "created",
    "decreased",
    "delivered",
    "deployed",
    "designed",
    "developed",
    "diagnosed",
    "directed",
    "drove",
    "engineered",
    "enhanced",
    "established",
    "evaluated",
    "executed",
    "expanded",
    "facilitated",
    "generated",
    "grew",
    "guided",
    "identified",
    "implemented",
    "improved",
    "increased",
    "initiated",
    "integrated",
    "introduced",
    "launched",
    "led",
    "maintained",
    "managed",
    "mentored",
    "migrated",
    "modernized",
    "monitored",
    "negotiated",
    "optimized",
    "orchestrated",
    "organized",
    "overhauled",
    "owned",
    "partnered",
    "pioneered",
    "planned",
    "prepared",
    "presented",
    "produced",
    "programmed",
    "published",
    "rebuilt",
    "recommended",
    "redesigned",
    "reduced",
    "refactored",
    "released",
    "remediated",
    "replaced",
    "researched",
    "resolved",
    "restructured",
    "revamped",
    "scaled",
    "secured",
    "shipped",
    "simplified",
    "solved",
    "spearheaded",
    "standardized",
    "streamlined",
    "strengthened",
    "structured",
    "supervised",
    "supported",
    "tested",
    "trained",
    "transformed",
    "tuned",
    "upgraded",
    "validated",
    "wrote",
}

STANDARD_HEADING_GROUPS = {
    "experience": re.compile(
        r"^\s*(?:work\s+)?(?:experience|employment|professional\s+experience|career\s+history)\b",
        re.IGNORECASE | re.MULTILINE,
    ),
    "education": re.compile(
        r"^\s*(?:education|academic\s+background|qualifications)\b",
        re.IGNORECASE | re.MULTILINE,
    ),
    "skills": re.compile(
        r"^\s*(?:technical\s+)?(?:skills|technologies|core\s+competencies|tech\s+stack)\b",
        re.IGNORECASE | re.MULTILINE,
    ),
    "projects": re.compile(
        r"^\s*(?:projects|selected\s+projects|personal\s+projects)\b",
        re.IGNORECASE | re.MULTILINE,
    ),
}

DATE_PATTERNS = {
    "month_year": re.compile(
        r"\b(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?\s+'?\d{2,4}\b",
        re.IGNORECASE,
    ),
    "slash_my": re.compile(r"\b(?:0?[1-9]|1[0-2])/(?:19|20)\d{2}\b"),
    "iso_ym": re.compile(r"\b(?:19|20)\d{2}-(?:0[1-9]|1[0-2])\b"),
}

METRIC_RE = re.compile(
    r"(?:\b\d+(?:\.\d+)?\s*%|\$\s*\d[\d,.]*[kmb]?|\b\d+(?:\.\d+)?\s*(?:x|k|m|b|ms|s|hrs?|hours?|days?|users|requests|clients|models)\b|\b\d{2,}\+?)",
    re.IGNORECASE,
)


def _check_contact_info(parsed: ResumeData) -> ATSCheckItem:
    missing: list[str] = []
    if not parsed.name:
        missing.append("full name")
    if not parsed.email:
        missing.append("email")
    if not parsed.phone:
        missing.append("phone number")

    if not missing:
        return ATSCheckItem(
            id="contact_info",
            label="Contact Info Present",
            passed=True,
            score=15,
            max_score=15,
            message="Name, email, and phone number are clearly present.",
        )

    score = max(0, 15 - len(missing) * 5)
    return ATSCheckItem(
        id="contact_info",
        label="Contact Info Present",
        passed=False,
        score=score,
        max_score=15,
        message=f"Missing contact fields: {', '.join(missing)}.",
        suggestion=(
            "Place your full name, email, and phone number in plain body text at the top "
            "(avoid putting contact info inside images or header graphics)."
        ),
    )


def _check_standard_headings(raw_text: str, parsed: ResumeData) -> ATSCheckItem:
    matched_groups = [
        name for name, pat in STANDARD_HEADING_GROUPS.items() if pat.search(raw_text)
    ]
    core_hits = sum(1 for key in ("experience", "education", "skills") if key in matched_groups)
    # Fallback check if headings lacked newline anchoring due to OCR/formatting
    if core_hits >= 2 or len(matched_groups) >= 3:
        return ATSCheckItem(
            id="standard_headings",
            label="Standard Section Headings",
            passed=True,
            score=15,
            max_score=15,
            message=f"Detected standard headings: {', '.join(matched_groups)}.",
        )

    has_sections = bool(parsed.experience and parsed.education and parsed.skills)
    score = 8 if has_sections else max(0, len(matched_groups) * 4)
    return ATSCheckItem(
        id="standard_headings",
        label="Standard Section Headings",
        passed=False,
        score=score,
        max_score=15,
        message="Some standard ATS section headings (Experience, Education, Skills) were missing or non-standard.",
        suggestion="Use plain headings like 'Experience', 'Education', 'Skills', and 'Projects'.",
    )


def _check_consistent_dates(raw_text: str, parsed: ResumeData) -> ATSCheckItem:
    found_styles = {
        style: len(pat.findall(raw_text)) for style, pat in DATE_PATTERNS.items()
    }
    active_styles = [style for style, count in found_styles.items() if count > 0]
    total_dates = sum(found_styles.values())

    if len(active_styles) <= 1 and (total_dates > 0 or not parsed.experience):
        return ATSCheckItem(
            id="consistent_dates",
            label="Consistent Date Format",
            passed=True,
            score=15,
            max_score=15,
            message="Date formatting is consistent across sections.",
        )

    if total_dates == 0 and parsed.experience:
        return ATSCheckItem(
            id="consistent_dates",
            label="Consistent Date Format",
            passed=False,
            score=5,
            max_score=15,
            message="Could not detect clear month/year dates in work history.",
            suggestion="Include consistent start and end dates like 'Jan 2022 - Mar 2024' for every role.",
        )

    return ATSCheckItem(
        id="consistent_dates",
        label="Consistent Date Format",
        passed=False,
        score=7,
        max_score=15,
        message=f"Mixed date formats detected ({', '.join(active_styles)}).",
        suggestion="Standardize all dates to one format (for example 'Jan 2022 - Present' or '2022-01 - Present').",
    )


def _check_sensible_length(raw_text: str, page_count: int) -> ATSCheckItem:
    words = len(raw_text.split())
    if 180 <= words <= 1150 and page_count <= 2:
        return ATSCheckItem(
            id="sensible_length",
            label="Sensible Length",
            passed=True,
            score=10,
            max_score=10,
            message=f"Good resume density ({words} words across {page_count} page(s)).",
        )

    if words < 180:
        msg = f"Resume text is quite short ({words} words); key details may be missing or unreadable."
        sug = "Expand role bullets with technical details, scope, and measurable results (aim for 300-800 words)."
    elif page_count > 2:
        msg = f"Resume spans {page_count} pages ({words} words), which exceeds typical 1-2 page ATS norms."
        sug = "Trim older or redundant bullets so the resume fits cleanly onto 1-2 pages."
    else:
        msg = f"Resume word count is high ({words} words), which may dilute key skills."
        sug = "Tighten bullet phrasing to keep the resume focused and scannable."

    return ATSCheckItem(
        id="sensible_length",
        label="Sensible Length",
        passed=False,
        score=5,
        max_score=10,
        message=msg,
        suggestion=sug,
    )


def _check_action_verbs(parsed: ResumeData) -> ATSCheckItem:
    bullets = [b.strip() for exp in parsed.experience for b in exp.bullets if b.strip()]
    if not bullets:
        return ATSCheckItem(
            id="action_verbs",
            label="Action-Verb Bullets",
            passed=False,
            score=0,
            max_score=15,
            message="No experience bullet points found to evaluate.",
            suggestion="Add 2-5 concise bullet points per role starting with strong action verbs.",
        )

    strong = 0
    for bullet in bullets:
        cleaned = bullet.lstrip("•-*·▪◦ ")
        first_word = re.match(r"([A-Za-z]+)", cleaned)
        if first_word and first_word.group(1).lower() in ACTION_VERBS:
            strong += 1

    ratio = strong / len(bullets)
    if ratio >= 0.60:
        return ATSCheckItem(
            id="action_verbs",
            label="Action-Verb Bullets",
            passed=True,
            score=15,
            max_score=15,
            message=f"{strong}/{len(bullets)} bullets begin with strong action verbs.",
        )

    return ATSCheckItem(
        id="action_verbs",
        label="Action-Verb Bullets",
        passed=False,
        score=max(3, int(round(15 * ratio))),
        max_score=15,
        message=f"Only {strong}/{len(bullets)} bullets start with strong action verbs.",
        suggestion="Start each bullet with past/present action verbs like 'Built', 'Reduced', 'Automated', or 'Designed'.",
    )


def _check_quantified_achievements(parsed: ResumeData) -> ATSCheckItem:
    bullets = [b.strip() for exp in parsed.experience for b in exp.bullets if b.strip()]
    if not bullets:
        return ATSCheckItem(
            id="quantified_achievements",
            label="Numbers in Achievements",
            passed=False,
            score=0,
            max_score=15,
            message="No achievement bullets found to inspect for metrics.",
            suggestion="Include numbers (%, latency reduction, user count, revenue, or team size) in bullets.",
        )

    quantified = sum(1 for b in bullets if METRIC_RE.search(b))
    ratio = quantified / len(bullets)
    if quantified >= 2 and ratio >= 0.35:
        return ATSCheckItem(
            id="quantified_achievements",
            label="Numbers in Achievements",
            passed=True,
            score=15,
            max_score=15,
            message=f"{quantified}/{len(bullets)} bullets include measurable numbers or metrics.",
        )

    return ATSCheckItem(
        id="quantified_achievements",
        label="Numbers in Achievements",
        passed=False,
        score=max(3, int(round(15 * min(1.0, ratio / 0.35)))),
        max_score=15,
        message=f"Only {quantified}/{len(bullets)} bullets include concrete metrics.",
        suggestion="Quantify outcomes wherever possible (e.g. 'cut API p95 latency by 35%' or 'served 10k+ daily users').",
    )


def _check_parsing_integrity(
    raw_text: str,
    ocr_used: bool,
    layout_flags: dict[str, Any],
) -> ATSCheckItem:
    issues: list[str] = []
    penalty = 0

    if ocr_used:
        issues.append("PDF had no selectable text and required OCR")
        penalty += 9
    if layout_flags.get("has_tables"):
        issues.append("table structures detected that older ATS parsers may scramble")
        penalty += 6
    if layout_flags.get("has_columns"):
        issues.append("multi-column layout detected (verify reading order)")
        penalty += 4
    if "\ufffd" in raw_text:
        issues.append("unreadable replacement characters detected")
        penalty += 5

    # Check if excessive short orphan lines hint at scrambled column/table extraction
    lines = [ln.strip() for ln in raw_text.splitlines() if ln.strip()]
    if len(lines) >= 15:
        very_short = sum(1 for ln in lines if len(ln.split()) <= 2)
        if very_short / len(lines) > 0.55:
            issues.append("many fragmented short lines suggest table or column breakup")
            penalty += 5

    score = max(0, 15 - penalty)
    if not issues:
        return ATSCheckItem(
            id="parsing_integrity",
            label="Layout & Parsing Integrity",
            passed=True,
            score=15,
            max_score=15,
            message="Clean single-flow text layer with no scrambled columns or image-only blocks.",
        )

    return ATSCheckItem(
        id="parsing_integrity",
        label="Layout & Parsing Integrity",
        passed=score >= 11,
        score=score,
        max_score=15,
        message="Potential ATS parsing hazards: " + "; ".join(issues) + ".",
        suggestion=(
            "Export as a clean text-selectable single-column PDF or standard DOCX without "
            "layout tables or text inside images."
        ),
    )


def _check_jd_keywords(
    parsed: ResumeData,
    raw_text: str,
    jd_skills: list[str],
) -> ATSCheckItem:
    normalized_jd = [normalize_skill(s) for s in jd_skills if s.strip()]
    unique_jd: list[str] = []
    seen: set[str] = set()
    for skill in normalized_jd:
        if skill.lower() not in seen:
            seen.add(skill.lower())
            unique_jd.append(skill)

    candidate_set = {normalize_skill(s).lower() for s in parsed.skills}
    raw_lower = raw_text.lower()
    matched = [s for s in unique_jd if s.lower() in candidate_set or s.lower() in raw_lower]
    missing = [s for s in unique_jd if s not in matched]

    coverage = (len(matched) / len(unique_jd)) if unique_jd else 1.0
    score = int(round(20 * coverage))
    if coverage >= 0.60:
        return ATSCheckItem(
            id="jd_keyword_coverage",
            label="JD Keyword Coverage",
            passed=True,
            score=score,
            max_score=20,
            message=f"Matched {len(matched)}/{len(unique_jd)} target JD skills ({int(round(coverage * 100))}%).",
        )

    return ATSCheckItem(
        id="jd_keyword_coverage",
        label="JD Keyword Coverage",
        passed=False,
        score=score,
        max_score=20,
        message=f"Matched {len(matched)}/{len(unique_jd)} JD skills; missing: {', '.join(missing[:6])}.",
        suggestion="Incorporate missing required skills you genuinely have into your Skills section and bullets.",
    )


def compute_ats_report(
    parsed: ResumeData,
    raw_text: str,
    page_count: int = 1,
    ocr_used: bool = False,
    layout_flags: dict[str, Any] | None = None,
    jd_skills: list[str] | None = None,
) -> ATSReport:
    """Compute the heuristic 0-100 ATS score and detailed checklist."""
    flags = layout_flags or {}
    checks = [
        _check_contact_info(parsed),
        _check_standard_headings(raw_text, parsed),
        _check_consistent_dates(raw_text, parsed),
        _check_sensible_length(raw_text, page_count),
        _check_action_verbs(parsed),
        _check_quantified_achievements(parsed),
        _check_parsing_integrity(raw_text, ocr_used, flags),
    ]
    if jd_skills:
        checks.append(_check_jd_keywords(parsed, raw_text, jd_skills))

    earned = sum(c.score for c in checks)
    maximum = sum(c.max_score for c in checks)
    normalized_score = int(round((earned / maximum) * 100)) if maximum > 0 else 0

    return ATSReport(
        score=max(0, min(100, normalized_score)),
        checks=checks,
    )
