"""SQLite database setup, ORM models, and query helpers using SQLAlchemy."""

from __future__ import annotations

import json
import uuid
from collections.abc import Generator
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

from sqlalchemy import Boolean, Float, Integer, String, Text, create_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker

from app.config import settings
from app.schemas import (
    ATSReport,
    CandidateListItem,
    CandidateResponse,
    ConfidenceLevel,
    JobStage,
    JobStatus,
    JobStatusResponse,
    ResumeData,
    SourceSpan,
)
from app.services.rules import normalize_skill


class Base(DeclarativeBase):
    """SQLAlchemy declarative base."""


class CandidateRecord(Base):
    """Stored parsed candidate record."""

    __tablename__ = "candidates"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    file_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    filename: Mapped[str] = mapped_column(String(255))
    file_type: Mapped[str] = mapped_column(String(16))
    file_path: Mapped[str] = mapped_column(String(1024))
    page_count: Mapped[int] = mapped_column(Integer, default=1)
    ocr_used: Mapped[bool] = mapped_column(Boolean, default=False)
    verified: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    experience_years: Mapped[float] = mapped_column(Float, default=0.0, index=True)
    ats_score: Mapped[int] = mapped_column(Integer, default=0, index=True)
    name: Mapped[str | None] = mapped_column(String(255), nullable=True, index=True)
    email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    raw_text: Mapped[str] = mapped_column(Text, default="")
    parsed_json: Mapped[str] = mapped_column(Text)
    confidence_json: Mapped[str] = mapped_column(Text, default="{}")
    source_spans_json: Mapped[str] = mapped_column(Text, default="{}")
    ats_report_json: Mapped[str] = mapped_column(Text, default="{}")
    layout_flags_json: Mapped[str] = mapped_column(Text, default="{}")
    warnings_json: Mapped[str] = mapped_column(Text, default="[]")
    created_at: Mapped[str] = mapped_column(String(64), index=True)
    updated_at: Mapped[str] = mapped_column(String(64))


class ParseJobRecord(Base):
    """Background parsing job status record."""

    __tablename__ = "parse_jobs"

    job_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    filename: Mapped[str] = mapped_column(String(255))
    status: Mapped[str] = mapped_column(String(24), default="pending")
    stage: Mapped[str] = mapped_column(String(32), default="queued")
    progress: Mapped[int] = mapped_column(Integer, default=0)
    message: Mapped[str] = mapped_column(String(512), default="Queued")
    warnings_json: Mapped[str] = mapped_column(Text, default="[]")
    cached: Mapped[bool] = mapped_column(Boolean, default=False)
    candidate_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[str] = mapped_column(String(64))
    updated_at: Mapped[str] = mapped_column(String(64))


_engine = None
_SessionLocal: sessionmaker[Session] | None = None


def configure_database(db_path: Path | None = None) -> None:
    """Initialize or reconfigure the SQLite engine (useful for tests)."""
    global _engine, _SessionLocal
    target_path = db_path or settings.db_path
    target_path.parent.mkdir(parents=True, exist_ok=True)
    _engine = create_engine(
        f"sqlite:///{target_path}",
        connect_args={"check_same_thread": False},
        future=True,
    )
    _SessionLocal = sessionmaker(bind=_engine, autoflush=False, autocommit=False, future=True)
    Base.metadata.create_all(bind=_engine)


def init_db() -> None:
    """Ensure database engine and tables are initialized."""
    if _engine is None or _SessionLocal is None:
        configure_database()
    else:
        Base.metadata.create_all(bind=_engine)


def get_session() -> Session:
    """Create a new SQLAlchemy session."""
    if _SessionLocal is None:
        init_db()
    assert _SessionLocal is not None
    return _SessionLocal()


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency yielding a managed database session."""
    db = get_session()
    try:
        yield db
    finally:
        db.close()


def utc_now_iso() -> str:
    """Return current UTC ISO-8601 timestamp."""
    return datetime.now(UTC).isoformat().replace("+00:00", "Z")


def new_id(prefix: str = "") -> str:
    """Generate a compact unique identifier."""
    token = uuid.uuid4().hex[:12]
    return f"{prefix}{token}" if prefix else token


def candidate_to_response(row: CandidateRecord) -> CandidateResponse:
    """Convert an ORM CandidateRecord to the API CandidateResponse schema."""
    parsed = ResumeData.model_validate_json(row.parsed_json)
    raw_conf = json.loads(row.confidence_json or "{}")
    confidence: dict[str, ConfidenceLevel] = dict(raw_conf)
    raw_spans = json.loads(row.source_spans_json or "{}")
    source_spans = {k: SourceSpan.model_validate(v) for k, v in raw_spans.items()}
    ats_report = ATSReport.model_validate_json(row.ats_report_json)
    warnings = json.loads(row.warnings_json or "[]")
    file_type: Literal["pdf", "docx"] = "docx" if row.file_type == "docx" else "pdf"

    return CandidateResponse(
        id=row.id,
        file_hash=row.file_hash,
        filename=row.filename,
        file_type=file_type,
        page_count=row.page_count,
        ocr_used=row.ocr_used,
        verified=row.verified,
        experience_years=row.experience_years,
        parsed=parsed,
        field_confidence=confidence,
        source_spans=source_spans,
        ats_report=ats_report,
        raw_text=row.raw_text,
        warnings=warnings,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def candidate_to_list_item(row: CandidateRecord) -> CandidateListItem:
    """Convert an ORM CandidateRecord into a summary table item."""
    parsed = ResumeData.model_validate_json(row.parsed_json)
    file_type: Literal["pdf", "docx"] = "docx" if row.file_type == "docx" else "pdf"
    latest_title = parsed.experience[0].title if parsed.experience else None
    return CandidateListItem(
        id=row.id,
        filename=row.filename,
        file_type=file_type,
        verified=row.verified,
        ocr_used=row.ocr_used,
        experience_years=row.experience_years,
        ats_score=row.ats_score,
        name=parsed.name or row.name,
        email=parsed.email or row.email,
        skills=parsed.skills,
        latest_title=latest_title,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def job_to_response(
    row: ParseJobRecord,
    candidate_row: CandidateRecord | None = None,
) -> JobStatusResponse:
    """Convert a ParseJobRecord to JobStatusResponse."""
    warnings = json.loads(row.warnings_json or "[]")
    status: JobStatus = row.status  # type: ignore[assignment]
    stage: JobStage = row.stage  # type: ignore[assignment]
    return JobStatusResponse(
        job_id=row.job_id,
        filename=row.filename,
        status=status,
        stage=stage,
        progress=row.progress,
        message=row.message,
        warnings=warnings,
        cached=row.cached,
        candidate_id=row.candidate_id,
        result=candidate_to_response(candidate_row) if candidate_row is not None else None,
        error=row.error,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def query_candidates(
    db: Session,
    *,
    skill: str | None = None,
    min_years: float | None = None,
    q: str | None = None,
    verified: bool | None = None,
    sort_by: Literal["created_at", "name", "experience_years", "ats_score"] = "created_at",
    order: Literal["asc", "desc"] = "desc",
) -> list[CandidateListItem]:
    """Filter and sort stored candidates."""
    stmt = db.query(CandidateRecord)
    if min_years is not None:
        stmt = stmt.filter(CandidateRecord.experience_years >= min_years)
    if verified is not None:
        stmt = stmt.filter(CandidateRecord.verified.is_(verified))

    rows = stmt.all()
    target_skill = normalize_skill(skill).lower() if skill and skill.strip() else None
    needle = q.strip().lower() if q and q.strip() else None

    filtered: list[CandidateListItem] = []
    for row in rows:
        parsed = ResumeData.model_validate_json(row.parsed_json)
        if target_skill:
            cand_skills = {normalize_skill(s).lower() for s in parsed.skills}
            proj_skills = {
                normalize_skill(t).lower() for p in parsed.projects for t in p.tech
            }
            if target_skill not in (cand_skills | proj_skills):
                continue

        if needle:
            haystack_parts = [
                row.filename,
                parsed.name or "",
                parsed.email or "",
                parsed.summary or "",
                " ".join(parsed.skills),
                " ".join(f"{e.company} {e.title} {' '.join(e.bullets)}" for e in parsed.experience),
                " ".join(f"{ed.institution} {ed.degree} {ed.field or ''}" for ed in parsed.education),
                row.raw_text,
            ]
            if needle not in " ".join(haystack_parts).lower():
                continue

        filtered.append(candidate_to_list_item(row))

    reverse = order == "desc"
    if sort_by == "name":
        filtered.sort(key=lambda item: (item.name or item.filename).lower(), reverse=reverse)
    elif sort_by == "experience_years":
        filtered.sort(key=lambda item: item.experience_years, reverse=reverse)
    elif sort_by == "ats_score":
        filtered.sort(key=lambda item: item.ats_score, reverse=reverse)
    else:
        filtered.sort(key=lambda item: item.created_at, reverse=reverse)

    return filtered
