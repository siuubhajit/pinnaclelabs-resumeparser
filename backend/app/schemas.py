"""Shared Pydantic v2 schemas (Stage 0 API and extraction contract)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

ConfidenceLevel = Literal["high", "medium", "low"]
JobStage = Literal["queued", "extract", "ocr_check", "structure", "validate", "done", "failed"]
JobStatus = Literal["pending", "running", "done", "failed"]


class ExperienceItem(BaseModel):
    """Single work experience entry."""

    company: str = ""
    title: str = ""
    dates: str = ""
    bullets: list[str] = Field(default_factory=list)


class EducationItem(BaseModel):
    """Single education entry."""

    institution: str = ""
    degree: str = ""
    field: str | None = None
    dates: str | None = None
    grade: str | None = None


class ProjectItem(BaseModel):
    """Single project entry."""

    name: str = ""
    description: str | None = None
    tech: list[str] = Field(default_factory=list)
    link: str | None = None


class ResumeData(BaseModel):
    """Core structured resume schema enforced on the local LLM via instructor."""

    name: str | None = None
    email: str | None = None
    phone: str | None = None
    links: list[str] = Field(default_factory=list)
    summary: str | None = None
    skills: list[str] = Field(default_factory=list)
    experience: list[ExperienceItem] = Field(default_factory=list)
    education: list[EducationItem] = Field(default_factory=list)
    projects: list[ProjectItem] = Field(default_factory=list)
    certifications: list[str] = Field(default_factory=list)


class SourceSpan(BaseModel):
    """Traceability link from a parsed field back to source text/coordinates."""

    page: int = 1
    text: str
    bbox: list[float] | None = None
    page_width: float | None = None
    page_height: float | None = None


class ATSCheckItem(BaseModel):
    """Single heuristic check inside the ATS report."""

    id: str
    label: str
    passed: bool
    score: int
    max_score: int
    message: str
    suggestion: str | None = None


class ATSReport(BaseModel):
    """Rule-based ATS score and actionable checklist."""

    score: int = Field(ge=0, le=100)
    checks: list[ATSCheckItem] = Field(default_factory=list)
    heuristic_note: str = (
        "Heuristic score weighted across formatting, structure, quantified impact, "
        "and parsing integrity; weights are project heuristics, not an external vendor score."
    )


class CandidateResponse(BaseModel):
    """Full stored candidate record returned by the API."""

    id: str
    file_hash: str
    filename: str
    file_type: Literal["pdf", "docx"]
    page_count: int = 1
    ocr_used: bool = False
    verified: bool = False
    experience_years: float = 0.0
    parsed: ResumeData
    field_confidence: dict[str, ConfidenceLevel] = Field(default_factory=dict)
    source_spans: dict[str, SourceSpan] = Field(default_factory=dict)
    ats_report: ATSReport
    raw_text: str = ""
    warnings: list[str] = Field(default_factory=list)
    created_at: str
    updated_at: str


class CandidateListItem(BaseModel):
    """Lightweight summary row for the Candidates table."""

    id: str
    filename: str
    file_type: Literal["pdf", "docx"]
    verified: bool
    ocr_used: bool
    experience_years: float
    ats_score: int
    name: str | None = None
    email: str | None = None
    skills: list[str] = Field(default_factory=list)
    latest_title: str | None = None
    created_at: str
    updated_at: str


class CandidateUpdateRequest(BaseModel):
    """Payload for PATCH /candidates/{id}."""

    parsed: ResumeData
    verified: bool = True


class JobStatusResponse(BaseModel):
    """Background parsing job progress and optional completed result."""

    job_id: str
    filename: str
    status: JobStatus
    stage: JobStage
    progress: int = Field(ge=0, le=100)
    message: str
    warnings: list[str] = Field(default_factory=list)
    cached: bool = False
    candidate_id: str | None = None
    result: CandidateResponse | None = None
    error: str | None = None
    created_at: str
    updated_at: str


class HealthResponse(BaseModel):
    """LM Studio connectivity and loaded model status."""

    status: Literal["ok", "degraded", "down"]
    lm_studio_reachable: bool
    lm_studio_url: str
    chat_model: str
    chat_model_loaded: bool
    embed_model: str
    embed_model_loaded: bool
    loaded_models: list[str] = Field(default_factory=list)
    error: str | None = None


class JDRequirements(BaseModel):
    """Structured requirements extracted from a pasted job description."""

    role_title: str | None = None
    required_skills: list[str] = Field(default_factory=list)
    preferred_skills: list[str] = Field(default_factory=list)
    min_years: float | None = None


class MatchRequest(BaseModel):
    """Request body for POST /match."""

    candidate_ids: list[str] = Field(min_length=1)
    jd_text: str = Field(min_length=10)


class CandidateMatchResult(BaseModel):
    """Detailed match breakdown for a single candidate against a JD."""

    candidate_id: str
    candidate_name: str | None = None
    overall_score: float = Field(ge=0, le=100)
    skill_score: float = Field(ge=0, le=100)
    semantic_score: float = Field(ge=0, le=100)
    experience_score: float = Field(ge=0, le=100)
    matched_skills: list[str] = Field(default_factory=list)
    missing_skills: list[str] = Field(default_factory=list)
    suggestions: list[str] = Field(default_factory=list)
    ats_with_jd: ATSReport | None = None


class MatchResponse(BaseModel):
    """Ranked JD matching results across one or more candidates."""

    jd_role: str | None = None
    jd_required_skills: list[str] = Field(default_factory=list)
    jd_min_years: float | None = None
    results: list[CandidateMatchResult] = Field(default_factory=list)


class SettingsPayload(BaseModel):
    """Runtime settings update payload."""

    lm_studio_url: str
    lm_studio_model: str
    lm_studio_embed_model: str
    lm_studio_mode: Literal["json_schema", "json"] = "json_schema"


class SampleInfo(BaseModel):
    """Metadata for a bundled synthetic sample resume."""

    name: str
    filename: str
    description: str
    file_type: Literal["pdf", "docx"]
