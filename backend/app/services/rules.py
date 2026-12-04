"""Rule-based extraction hints, normalization, skill taxonomy mapping, and confidence scoring."""

from __future__ import annotations

import json
import re
from datetime import date
from functools import lru_cache
from typing import Any

import phonenumbers

from app.config import settings
from app.schemas import ConfidenceLevel, ExperienceItem, ResumeData, SourceSpan
from app.services.extractor import ExtractedBlock

EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
URL_RE = re.compile(
    r"(?:https?://)?(?:www\.)?(?:linkedin\.com/in/[A-Za-z0-9_.-]+|github\.com/[A-Za-z0-9_.-]+|"
    r"[A-Za-z0-9.-]+\.(?:dev|io|ai|me|com|org|net)/[A-Za-z0-9_./?=&%-]*)",
    re.IGNORECASE,
)
PHONE_FALLBACK_RE = re.compile(r"(?:\+?\d[\d\s().-]{8,16}\d)")

MONTH_MAP = {
    "jan": 1,
    "january": 1,
    "feb": 2,
    "february": 2,
    "mar": 3,
    "march": 3,
    "apr": 4,
    "april": 4,
    "may": 5,
    "jun": 6,
    "june": 6,
    "jul": 7,
    "july": 7,
    "aug": 8,
    "august": 8,
    "sep": 9,
    "sept": 9,
    "september": 9,
    "oct": 10,
    "october": 10,
    "nov": 11,
    "november": 11,
    "dec": 12,
    "december": 12,
}

PRESENT_WORDS = {"present", "current", "now", "ongoing", "today"}


@lru_cache(maxsize=1)
def load_skill_taxonomy() -> tuple[dict[str, str], list[str]]:
    """Load canonical skill map (lowercase alias -> canonical name) and canonical list."""
    path = settings.skills_taxonomy_path
    if not path.exists():
        return {}, []
    raw: dict[str, list[str]] = json.loads(path.read_text(encoding="utf-8"))
    alias_to_canonical: dict[str, str] = {}
    canonicals: list[str] = []
    for canonical, aliases in raw.items():
        canonicals.append(canonical)
        alias_to_canonical[canonical.lower()] = canonical
        for alias in aliases:
            alias_to_canonical[alias.strip().lower()] = canonical
    return alias_to_canonical, canonicals


def normalize_skill(skill: str) -> str:
    """Normalize a skill alias onto the canonical taxonomy name if known."""
    cleaned = " ".join(skill.strip().split())
    if not cleaned:
        return ""
    alias_map, _ = load_skill_taxonomy()
    key = cleaned.lower()
    if key in alias_map:
        return alias_map[key]
    stripped_punct = key.strip(".,;:/()[]{}")
    if stripped_punct in alias_map:
        return alias_map[stripped_punct]
    return cleaned


def normalize_skills(skills: list[str]) -> list[str]:
    """Deduplicate and map a list of skills onto canonical names preserving order."""
    seen: set[str] = set()
    result: list[str] = []
    for item in skills:
        canonical = normalize_skill(item)
        if not canonical:
            continue
        low = canonical.lower()
        if low not in seen:
            seen.add(low)
            result.append(canonical)
    return result


def extract_skills_from_text(text: str) -> list[str]:
    """Find known taxonomy skills directly present in free text."""
    alias_map, _ = load_skill_taxonomy()
    if not text or not alias_map:
        return []
    found: list[str] = []
    seen: set[str] = set()
    # Sort longer aliases first to avoid partial matches (e.g. "react native" vs "react")
    for alias in sorted(alias_map.keys(), key=len, reverse=True):
        if len(alias) <= 1:
            continue
        pattern = r"(?<![A-Za-z0-9+#.])" + re.escape(alias) + r"(?![A-Za-z0-9+#.])"
        if re.search(pattern, text, re.IGNORECASE):
            canonical = alias_map[alias]
            low = canonical.lower()
            if low not in seen:
                seen.add(low)
                found.append(canonical)
    return found


def _normalize_url(url: str) -> str:
    """Ensure URL has https:// scheme and strip trailing punctuation."""
    cleaned = url.strip().rstrip(".,;)")
    if not cleaned:
        return ""
    if not cleaned.lower().startswith(("http://", "https://")):
        cleaned = f"https://{cleaned}"
    return cleaned


def extract_rule_hints(raw_text: str) -> dict[str, Any]:
    """Extract deterministic contact hints using regex and phonenumbers."""
    emails = list(dict.fromkeys(EMAIL_RE.findall(raw_text)))

    phones: list[str] = []
    seen_digits: set[str] = set()
    for region in ("US", "IN", "GB", None):
        try:
            for match in phonenumbers.PhoneNumberMatcher(raw_text, region):
                if phonenumbers.is_possible_number(match.number):
                    formatted = phonenumbers.format_number(
                        match.number, phonenumbers.PhoneNumberFormat.INTERNATIONAL
                    )
                    digits = re.sub(r"\D", "", formatted)
                    if len(digits) >= 10 and digits not in seen_digits:
                        seen_digits.add(digits)
                        phones.append(formatted)
        except Exception:
            continue

    if not phones:
        for candidate in PHONE_FALLBACK_RE.findall(raw_text):
            digits = re.sub(r"\D", "", candidate)
            if 10 <= len(digits) <= 15 and digits not in seen_digits:
                seen_digits.add(digits)
                phones.append(" ".join(candidate.split()))

    raw_urls = URL_RE.findall(raw_text)
    links: list[str] = []
    seen_links: set[str] = set()
    email_domains = {e.split("@", 1)[1].lower() for e in emails if "@" in e}
    for raw_url in raw_urls:
        # Skip accidental domain match from inside an email address
        low_raw = raw_url.lower()
        if any(low_raw == dom or low_raw.startswith(f"{dom}/") for dom in email_domains):
            continue
        norm = _normalize_url(raw_url)
        key = norm.lower().rstrip("/")
        if norm and key not in seen_links:
            seen_links.add(key)
            links.append(norm)

    return {
        "email": emails[0] if emails else None,
        "emails": emails,
        "phone": phones[0] if phones else None,
        "phones": phones,
        "links": links,
    }


def _parse_single_date(token: str) -> tuple[int, int | None, str] | None:
    """Parse one date token into (year, month_or_none, detected_format)."""
    clean = " ".join(token.strip().replace(",", " ").split())
    if not clean:
        return None
    low = clean.lower()
    if low in PRESENT_WORDS:
        today = date.today()
        return today.year, today.month, "present"

    # YYYY-MM or YYYY/MM
    m = re.fullmatch(r"(19\d{2}|20\d{2})[-/](0?[1-9]|1[0-2])", clean)
    if m:
        return int(m.group(1)), int(m.group(2)), "iso_ym"

    # MM/YYYY or MM-YYYY
    m = re.fullmatch(r"(0?[1-9]|1[0-2])[-/](19\d{2}|20\d{2})", clean)
    if m:
        return int(m.group(2)), int(m.group(1)), "slash_my"

    # Month YYYY or Month 'YY
    m = re.fullmatch(r"([A-Za-z]+)\.?\s+'?(\d{2,4})", clean)
    if m and m.group(1).lower() in MONTH_MAP:
        year = int(m.group(2))
        if year < 100:
            year += 2000 if year <= 35 else 1900
        return year, MONTH_MAP[m.group(1).lower()], "month_year"

    # YYYY only
    m = re.fullmatch(r"(19\d{2}|20\d{2})", clean)
    if m:
        return int(m.group(1)), None, "year_only"

    return None


def _format_parsed_date(year: int, month: int | None, is_present: bool) -> str:
    if is_present:
        return "Present"
    if month is not None:
        return f"{year:04d}-{month:02d}"
    return f"{year:04d}"


def _split_date_range(date_str: str) -> list[str]:
    """Split a date range without breaking ISO YYYY-MM tokens on internal hyphens."""
    return re.split(
        r"\s+(?:-|–|—|\bto\b)\s+|\s*[–—]\s*|(?<=\b\d{4})\s*-\s*(?=(?:19|20)\d{2}\b)",
        date_str.strip(),
        maxsplit=1,
        flags=re.IGNORECASE,
    )


def normalize_date_range(date_str: str) -> tuple[str, str]:
    """Normalize a date range string and return (normalized_str, source_format_tag)."""
    if not date_str or not date_str.strip():
        return "", "empty"

    cleaned = " ".join(date_str.strip().split())
    parts = _split_date_range(cleaned)
    if len(parts) == 2:
        start = _parse_single_date(parts[0])
        end = _parse_single_date(parts[1])
        if start and end:
            s_str = _format_parsed_date(start[0], start[1], False)
            e_str = _format_parsed_date(end[0], end[1], end[2] == "present")
            return f"{s_str} - {e_str}", start[2]
    else:
        single = _parse_single_date(cleaned)
        if single:
            return _format_parsed_date(single[0], single[1], single[2] == "present"), single[2]

    return cleaned, "other"


def compute_experience_years(experience: list[ExperienceItem]) -> float:
    """Compute total non-overlapping years of experience from date ranges."""
    intervals: list[tuple[int, int]] = []
    for item in experience:
        if not item.dates:
            continue
        parts = _split_date_range(item.dates)
        if len(parts) != 2:
            continue
        start = _parse_single_date(parts[0])
        end = _parse_single_date(parts[1])
        if not start or not end:
            continue
        s_ym = start[0] * 12 + ((start[1] or 1) - 1)
        e_ym = end[0] * 12 + ((end[1] or 12) - 1)
        if e_ym >= s_ym:
            # Inclusive month span (+1 month so Jan-Dec = 12 months = 1.0 yr)
            intervals.append((s_ym, e_ym + 1))

    if not intervals:
        return 0.0

    intervals.sort()
    merged: list[tuple[int, int]] = [intervals[0]]
    for start_m, end_m in intervals[1:]:
        prev_start, prev_end = merged[-1]
        if start_m <= prev_end:
            merged[-1] = (prev_start, max(prev_end, end_m))
        else:
            merged.append((start_m, end_m))

    total_months = sum(end_m - start_m for start_m, end_m in merged)
    return round(total_months / 12.0, 1)


def _trace_in_text(value: str | None, raw_text_norm: str) -> ConfidenceLevel:
    """Assess whether an extracted string appears directly or fuzzily in raw source text."""
    if not value or not value.strip():
        return "low"
    val_norm = " ".join(value.lower().split())
    if val_norm in raw_text_norm:
        return "high"
    tokens = [t for t in re.findall(r"[a-z0-9+#.]{2,}", val_norm)]
    if not tokens:
        return "low"
    matched = sum(1 for t in tokens if t in raw_text_norm)
    ratio = matched / len(tokens)
    if ratio >= 0.75:
        return "medium"
    return "low"


def _find_source_span(snippet: str | None, blocks: list[ExtractedBlock]) -> SourceSpan | None:
    """Locate the first extracted block containing the given text snippet."""
    if not snippet or not snippet.strip() or not blocks:
        return None
    target = " ".join(snippet.lower().split())
    for block in blocks:
        block_norm = " ".join(block.text.lower().split())
        if target in block_norm:
            return SourceSpan(
                page=block.page,
                text=snippet.strip(),
                bbox=block.bbox,
                page_width=block.page_width,
                page_height=block.page_height,
            )
    # Fallback: match leading 3 words
    words = [w for w in re.findall(r"[A-Za-z0-9@.+_-]+", target) if len(w) > 2][:3]
    if words:
        for block in blocks:
            block_norm = " ".join(block.text.lower().split())
            if all(w in block_norm for w in words):
                return SourceSpan(
                    page=block.page,
                    text=snippet.strip(),
                    bbox=block.bbox,
                    page_width=block.page_width,
                    page_height=block.page_height,
                )
    return None


def _is_valid_phone(phone: str | None) -> bool:
    if not phone:
        return False
    for region in ("US", "IN", "GB", None):
        try:
            parsed = phonenumbers.parse(phone, region)
            if phonenumbers.is_possible_number(parsed):
                return True
        except Exception:
            continue
    return bool(re.fullmatch(r"\+?[\d\s().-]{10,20}", phone.strip()))


def _aggregate_confidence(levels: list[ConfidenceLevel]) -> ConfidenceLevel:
    if not levels or all(lvl == "low" for lvl in levels):
        return "low"
    if all(lvl == "high" for lvl in levels):
        return "high"
    return "medium"


def postprocess_resume(
    parsed: ResumeData,
    raw_text: str,
    blocks: list[ExtractedBlock],
    rule_hints: dict[str, Any] | None = None,
) -> tuple[ResumeData, dict[str, ConfidenceLevel], dict[str, SourceSpan], float]:
    """Merge rule hints, normalize dates/skills, compute confidence & source spans."""
    hints = rule_hints if rule_hints is not None else extract_rule_hints(raw_text)
    raw_text_norm = " ".join(raw_text.lower().split())

    # Fill/verify contact fields with deterministic rule pass
    email = parsed.email.strip() if parsed.email else None
    if (not email or not EMAIL_RE.fullmatch(email)) and hints.get("email"):
        email = hints["email"]

    phone = parsed.phone.strip() if parsed.phone else None
    if (not phone or not _is_valid_phone(phone)) and hints.get("phone"):
        phone = hints["phone"]

    merged_links: list[str] = []
    seen_links: set[str] = set()
    for link in list(parsed.links) + list(hints.get("links", [])):
        norm = _normalize_url(link)
        key = norm.lower().rstrip("/")
        if norm and key not in seen_links:
            seen_links.add(key)
            merged_links.append(norm)

    # Normalize skills via taxonomy + add explicit taxonomy matches if LLM missed them
    normalized_skills = normalize_skills(parsed.skills)
    if not normalized_skills:
        normalized_skills = extract_skills_from_text(raw_text)

    # Normalize experience & education dates and project tech tags
    normalized_exp: list[ExperienceItem] = []
    for exp in parsed.experience:
        norm_dates, _ = normalize_date_range(exp.dates)
        normalized_exp.append(
            ExperienceItem(
                company=exp.company.strip(),
                title=exp.title.strip(),
                dates=norm_dates or exp.dates.strip(),
                bullets=[b.strip() for b in exp.bullets if b.strip()],
            )
        )

    normalized_edu = []
    for edu in parsed.education:
        norm_dates, _ = normalize_date_range(edu.dates or "")
        normalized_edu.append(
            edu.model_copy(
                update={
                    "institution": edu.institution.strip(),
                    "degree": edu.degree.strip(),
                    "field": edu.field.strip() if edu.field else None,
                    "dates": (norm_dates or edu.dates) if edu.dates else None,
                    "grade": edu.grade.strip() if edu.grade else None,
                }
            )
        )

    normalized_projects = []
    for proj in parsed.projects:
        normalized_projects.append(
            proj.model_copy(
                update={
                    "name": proj.name.strip(),
                    "description": proj.description.strip() if proj.description else None,
                    "tech": normalize_skills(proj.tech),
                    "link": _normalize_url(proj.link) if proj.link else None,
                }
            )
        )

    cleaned = ResumeData(
        name=parsed.name.strip() if parsed.name else None,
        email=email,
        phone=phone,
        links=merged_links,
        summary=parsed.summary.strip() if parsed.summary else None,
        skills=normalized_skills,
        experience=normalized_exp,
        education=normalized_edu,
        projects=normalized_projects,
        certifications=[c.strip() for c in parsed.certifications if c.strip()],
    )

    cert_traces = [_trace_in_text(c, raw_text_norm) for c in cleaned.certifications]
    cert_conf = _aggregate_confidence(cert_traces)

    skill_hits = sum(1 for s in cleaned.skills if s.lower() in raw_text_norm)
    skills_conf: ConfidenceLevel = (
        "low"
        if not cleaned.skills or skill_hits == 0
        else ("high" if skill_hits >= max(1, len(cleaned.skills) // 2) else "medium")
    )

    link_hits = sum(
        1
        for lnk in cleaned.links
        if lnk.replace("https://", "").replace("http://", "").lower() in raw_text_norm
    )
    links_conf: ConfidenceLevel = (
        "low"
        if not cleaned.links or link_hits == 0
        else ("high" if link_hits == len(cleaned.links) else "medium")
    )

    # Confidence scoring
    confidence: dict[str, ConfidenceLevel] = {
        "name": _trace_in_text(cleaned.name, raw_text_norm),
        "email": (
            "high"
            if cleaned.email
            and EMAIL_RE.fullmatch(cleaned.email)
            and cleaned.email.lower() in raw_text_norm
            else ("medium" if cleaned.email and EMAIL_RE.fullmatch(cleaned.email) else "low")
        ),
        "phone": (
            "high"
            if cleaned.phone and _is_valid_phone(cleaned.phone)
            else _trace_in_text(cleaned.phone, raw_text_norm)
        ),
        "links": links_conf,
        "summary": _trace_in_text(cleaned.summary, raw_text_norm),
        "skills": skills_conf,
        "certifications": cert_conf,
    }

    spans: dict[str, SourceSpan] = {}
    for key, snippet in (
        ("name", cleaned.name),
        ("email", cleaned.email),
        ("phone", cleaned.phone),
        ("summary", cleaned.summary[:80] if cleaned.summary else None),
    ):
        span = _find_source_span(snippet, blocks)
        if span:
            spans[key] = span

    if cleaned.links:
        link_span = _find_source_span(
            cleaned.links[0].replace("https://", "").replace("http://", ""), blocks
        )
        if link_span:
            spans["links"] = link_span

    if cleaned.skills:
        skill_span = _find_source_span(cleaned.skills[0], blocks)
        if skill_span:
            spans["skills"] = skill_span

    exp_levels: list[ConfidenceLevel] = []
    for idx, exp in enumerate(cleaned.experience):
        c_conf = _trace_in_text(exp.company, raw_text_norm)
        t_conf = _trace_in_text(exp.title, raw_text_norm)
        confidence[f"experience.{idx}.company"] = c_conf
        confidence[f"experience.{idx}.title"] = t_conf
        confidence[f"experience.{idx}.dates"] = "medium" if exp.dates else "low"
        if c_conf == "high" and t_conf == "high":
            exp_levels.append("high")
        elif c_conf == "low" and t_conf == "low":
            exp_levels.append("low")
        else:
            exp_levels.append("medium")
        span = _find_source_span(exp.company or exp.title, blocks)
        if span:
            spans[f"experience.{idx}"] = span
            spans[f"experience.{idx}.company"] = span
    confidence["experience"] = _aggregate_confidence(exp_levels)

    edu_levels: list[ConfidenceLevel] = []
    for idx, edu in enumerate(cleaned.education):
        i_conf = _trace_in_text(edu.institution, raw_text_norm)
        confidence[f"education.{idx}.institution"] = i_conf
        confidence[f"education.{idx}.degree"] = _trace_in_text(edu.degree, raw_text_norm)
        edu_levels.append(i_conf)
        span = _find_source_span(edu.institution or edu.degree, blocks)
        if span:
            spans[f"education.{idx}"] = span
    confidence["education"] = _aggregate_confidence(edu_levels)

    proj_levels: list[ConfidenceLevel] = []
    for idx, proj in enumerate(cleaned.projects):
        n_conf = _trace_in_text(proj.name, raw_text_norm)
        confidence[f"projects.{idx}.name"] = n_conf
        proj_levels.append(n_conf)
        span = _find_source_span(proj.name, blocks)
        if span:
            spans[f"projects.{idx}"] = span
    confidence["projects"] = _aggregate_confidence(proj_levels)

    exp_years = compute_experience_years(cleaned.experience)
    return cleaned, confidence, spans, exp_years
