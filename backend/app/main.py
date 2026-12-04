"""FastAPI application routes for Resume Parser."""

from __future__ import annotations

import csv
import hashlib
import inspect
import io
import json
import shutil
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

from fastapi import BackgroundTasks, Depends, FastAPI, File, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response
from sqlalchemy.orm import Session

from app.config import save_runtime_overrides, settings
from app.db import (
    CandidateRecord,
    ParseJobRecord,
    candidate_to_response,
    get_db,
    get_session,
    init_db,
    job_to_response,
    new_id,
    query_candidates,
    utc_now_iso,
)
from app.schemas import (
    CandidateListItem,
    CandidateResponse,
    CandidateUpdateRequest,
    HealthResponse,
    JobStage,
    JobStatusResponse,
    MatchRequest,
    MatchResponse,
    SampleInfo,
    SettingsPayload,
)
from app.services.ats import compute_ats_report
from app.services.extractor import ExtractedBlock
from app.services.llm import LMStudioError, LMStudioUnavailableError, check_health
from app.services.matcher import match_candidates_to_jd
from app.services.parser import parse_resume_file
from app.services.rules import postprocess_resume

ALLOWED_EXTENSIONS = {".pdf", ".docx"}

SAMPLE_DESCRIPTIONS = {
    "single_column.pdf": "Standard single-column software engineer resume (PDF)",
    "two_column.pdf": "Two-column sidebar + experience resume testing column block sorting (PDF)",
    "scanned_resume.pdf": "Image-only scanned resume testing Tesseract OCR fallback (PDF)",
    "sample_resume.docx": "Structured Word resume with header contact details and tables (DOCX)",
}


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings.ensure_dirs()
    init_db()
    yield


_fastapi_kwargs: dict[str, object] = {
    "title": "Resume Parser API",
    "version": "0.1.0",
    "description": "Local resume parsing, verification, ATS scoring, and job matching backed by LM Studio.",
    "lifespan": lifespan,
}
if "telemetry" in inspect.signature(FastAPI.__init__).parameters:
    _fastapi_kwargs["telemetry"] = {"tracing": False, "metrics": False, "logs": False}

app = FastAPI(**_fastapi_kwargs)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _update_job(
    job_id: str,
    *,
    status: str | None = None,
    stage: JobStage | None = None,
    progress: int | None = None,
    message: str | None = None,
    warnings: list[str] | None = None,
    candidate_id: str | None = None,
    error: str | None = None,
) -> None:
    db = get_session()
    try:
        job = db.query(ParseJobRecord).filter(ParseJobRecord.job_id == job_id).first()
        if not job:
            return
        if status is not None:
            job.status = status
        if stage is not None:
            job.stage = stage
        if progress is not None:
            job.progress = progress
        if message is not None:
            job.message = message
        if warnings is not None:
            job.warnings_json = json.dumps(warnings)
        if candidate_id is not None:
            job.candidate_id = candidate_id
        if error is not None:
            job.error = error
        job.updated_at = utc_now_iso()
        db.commit()
    finally:
        db.close()


def _run_parse_job(
    job_id: str,
    file_path: Path,
    filename: str,
    file_hash: str,
    force: bool = False,
) -> None:
    """Execute the parsing pipeline in the background and persist candidate results."""

    def on_stage(stage: JobStage, progress: int, msg: str) -> None:
        _update_job(job_id, status="running", stage=stage, progress=progress, message=msg)

    try:
        result = parse_resume_file(file_path, on_stage=on_stage)
        now = utc_now_iso()

        db = get_session()
        try:
            existing = (
                db.query(CandidateRecord)
                .filter(CandidateRecord.file_hash == file_hash)
                .first()
            )
            if existing and not force:
                cand_id = existing.id
            else:
                cand_id = existing.id if existing else new_id("cand-")
                record = existing or CandidateRecord(
                    id=cand_id,
                    file_hash=file_hash,
                    created_at=now,
                )
                record.filename = filename
                record.file_type = result.file_type
                record.file_path = str(file_path)
                record.page_count = result.page_count
                record.ocr_used = result.ocr_used
                record.verified = False
                record.experience_years = result.experience_years
                record.ats_score = result.ats_report.score
                record.name = result.parsed.name
                record.email = result.parsed.email
                record.raw_text = result.raw_text
                record.parsed_json = result.parsed.model_dump_json()
                record.confidence_json = json.dumps(result.field_confidence)
                record.source_spans_json = json.dumps(
                    {k: v.model_dump() for k, v in result.source_spans.items()}
                )
                record.ats_report_json = result.ats_report.model_dump_json()
                record.layout_flags_json = json.dumps(result.layout_flags)
                record.warnings_json = json.dumps(result.warnings)
                record.updated_at = now
                if existing is None:
                    db.add(record)
                db.commit()

            _update_job(
                job_id,
                status="done",
                stage="done",
                progress=100,
                message="Parsing complete.",
                warnings=result.warnings,
                candidate_id=cand_id,
            )
        finally:
            db.close()

    except Exception as exc:
        _update_job(
            job_id,
            status="failed",
            stage="failed",
            progress=100,
            message="Parsing failed.",
            error=str(exc),
        )


def _enqueue_file_bytes(
    *,
    content: bytes,
    filename: str,
    suffix: str,
    force: bool,
    background_tasks: BackgroundTasks,
    db: Session,
) -> JobStatusResponse:
    max_bytes = settings.max_upload_mb * 1024 * 1024
    if len(content) == 0:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")
    if len(content) > max_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"File exceeds {settings.max_upload_mb} MB limit.",
        )

    file_hash = hashlib.sha256(content).hexdigest()
    now = utc_now_iso()

    existing = db.query(CandidateRecord).filter(CandidateRecord.file_hash == file_hash).first()
    if existing and not force:
        job_id = new_id("job-")
        job = ParseJobRecord(
            job_id=job_id,
            filename=filename,
            status="done",
            stage="done",
            progress=100,
            message="Returned saved result for identical SHA-256 file hash.",
            warnings_json=existing.warnings_json,
            cached=True,
            candidate_id=existing.id,
            created_at=now,
            updated_at=now,
        )
        db.add(job)
        db.commit()
        return job_to_response(job, candidate_row=existing)

    settings.ensure_dirs()
    stored_path = settings.uploads_dir / f"{file_hash}{suffix}"
    stored_path.write_bytes(content)

    job_id = new_id("job-")
    job = ParseJobRecord(
        job_id=job_id,
        filename=filename,
        status="pending",
        stage="queued",
        progress=5,
        message="Queued for extraction...",
        cached=False,
        created_at=now,
        updated_at=now,
    )
    db.add(job)
    db.commit()

    background_tasks.add_task(_run_parse_job, job_id, stored_path, filename, file_hash, force)
    return job_to_response(job)


@app.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    """Check whether LM Studio is reachable and chat + embedding models are loaded."""
    return check_health()


@app.get("/settings", response_model=SettingsPayload)
def get_settings() -> SettingsPayload:
    """Return active LM Studio configuration."""
    return SettingsPayload(
        lm_studio_url=settings.lm_studio_url,
        lm_studio_model=settings.lm_studio_model,
        lm_studio_embed_model=settings.lm_studio_embed_model,
        lm_studio_mode=settings.lm_studio_mode,
    )


@app.patch("/settings", response_model=SettingsPayload)
def update_settings(payload: SettingsPayload) -> SettingsPayload:
    """Update LM Studio URL and model identifiers at runtime."""
    save_runtime_overrides(
        {
            "lm_studio_url": payload.lm_studio_url,
            "lm_studio_model": payload.lm_studio_model,
            "lm_studio_embed_model": payload.lm_studio_embed_model,
            "lm_studio_mode": payload.lm_studio_mode,
        }
    )
    return get_settings()


@app.get("/samples", response_model=list[SampleInfo])
def list_samples() -> list[SampleInfo]:
    """List bundled synthetic sample resumes available for demo parsing."""
    samples_dir = settings.samples_dir
    if not samples_dir.exists():
        return []
    items: list[SampleInfo] = []
    for path in sorted(samples_dir.iterdir()):
        if path.suffix.lower() not in ALLOWED_EXTENSIONS:
            continue
        file_type: Literal["pdf", "docx"] = "docx" if path.suffix.lower() == ".docx" else "pdf"
        items.append(
            SampleInfo(
                name=path.name,
                filename=path.name,
                description=SAMPLE_DESCRIPTIONS.get(path.name, f"Synthetic sample ({file_type.upper()})"),
                file_type=file_type,
            )
        )
    return items


@app.post("/samples/{sample_name}/parse", response_model=JobStatusResponse)
def parse_sample(
    sample_name: str,
    background_tasks: BackgroundTasks,
    force: bool = Query(default=False),
    db: Session = Depends(get_db),
) -> JobStatusResponse:
    """Upload and parse a bundled synthetic sample resume."""
    safe_name = Path(sample_name).name
    sample_path = settings.samples_dir / safe_name
    if not sample_path.exists() or sample_path.suffix.lower() not in ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=404, detail=f"Sample '{safe_name}' not found.")

    content = sample_path.read_bytes()
    return _enqueue_file_bytes(
        content=content,
        filename=safe_name,
        suffix=sample_path.suffix.lower(),
        force=force,
        background_tasks=background_tasks,
        db=db,
    )


@app.post("/parse", response_model=JobStatusResponse)
async def parse_upload(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    force: bool = Query(default=False),
    db: Session = Depends(get_db),
) -> JobStatusResponse:
    """Accept a PDF or DOCX upload, check SHA-256 deduplication, and enqueue parsing."""
    filename = Path(file.filename or "resume.pdf").name
    suffix = Path(filename).suffix.lower()
    if suffix not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail="Unsupported file type. Upload a .pdf or .docx resume.",
        )

    content = await file.read()
    return _enqueue_file_bytes(
        content=content,
        filename=filename,
        suffix=suffix,
        force=force,
        background_tasks=background_tasks,
        db=db,
    )


@app.get("/jobs/{job_id}", response_model=JobStatusResponse)
def get_job(job_id: str, db: Session = Depends(get_db)) -> JobStatusResponse:
    """Poll parsing job stage, progress, and final candidate result."""
    job = db.query(ParseJobRecord).filter(ParseJobRecord.job_id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found.")

    candidate_row = None
    if job.candidate_id:
        candidate_row = (
            db.query(CandidateRecord)
            .filter(CandidateRecord.id == job.candidate_id)
            .first()
        )
    return job_to_response(job, candidate_row=candidate_row)


@app.get("/candidates", response_model=list[CandidateListItem])
def list_candidates(
    skill: str | None = Query(default=None),
    min_years: float | None = Query(default=None, ge=0),
    q: str | None = Query(default=None),
    verified: bool | None = Query(default=None),
    sort_by: Literal["created_at", "name", "experience_years", "ats_score"] = Query(
        default="created_at"
    ),
    order: Literal["asc", "desc"] = Query(default="desc"),
    db: Session = Depends(get_db),
) -> list[CandidateListItem]:
    """List parsed candidates filtered by skill, minimum years, or free text."""
    return query_candidates(
        db,
        skill=skill,
        min_years=min_years,
        q=q,
        verified=verified,
        sort_by=sort_by,
        order=order,
    )


@app.get("/candidates/{candidate_id}", response_model=CandidateResponse)
def get_candidate(candidate_id: str, db: Session = Depends(get_db)) -> CandidateResponse:
    """Fetch a single candidate's full structured data, confidence, spans, and ATS report."""
    row = db.query(CandidateRecord).filter(CandidateRecord.id == candidate_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Candidate not found.")
    return candidate_to_response(row)


@app.get("/candidates/{candidate_id}/file")
def get_candidate_file(candidate_id: str, db: Session = Depends(get_db)) -> FileResponse:
    """Serve the original uploaded PDF or DOCX file for preview or download."""
    row = db.query(CandidateRecord).filter(CandidateRecord.id == candidate_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Candidate not found.")
    path = Path(row.file_path)
    if not path.exists():
        raise HTTPException(status_code=404, detail="Original file not found on disk.")
    media_type = (
        "application/pdf"
        if row.file_type == "pdf"
        else "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    )
    return FileResponse(path=path, media_type=media_type, filename=row.filename)


@app.patch("/candidates/{candidate_id}", response_model=CandidateResponse)
def update_candidate(
    candidate_id: str,
    payload: CandidateUpdateRequest,
    db: Session = Depends(get_db),
) -> CandidateResponse:
    """Save reviewer edits, recalculate confidence and ATS score, and mark verified."""
    row = db.query(CandidateRecord).filter(CandidateRecord.id == candidate_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Candidate not found.")

    existing_spans = json.loads(row.source_spans_json or "{}")
    fallback_blocks = [
        ExtractedBlock(
            text=v.get("text", ""),
            page=v.get("page", 1),
            bbox=v.get("bbox"),
            page_width=v.get("page_width"),
            page_height=v.get("page_height"),
        )
        for v in existing_spans.values()
        if isinstance(v, dict)
    ]

    cleaned, confidence, spans, exp_years = postprocess_resume(
        payload.parsed,
        raw_text=row.raw_text,
        blocks=fallback_blocks,
    )
    layout_flags = json.loads(row.layout_flags_json or "{}")
    ats_report = compute_ats_report(
        parsed=cleaned,
        raw_text=row.raw_text,
        page_count=row.page_count,
        ocr_used=row.ocr_used,
        layout_flags=layout_flags,
    )

    row.parsed_json = cleaned.model_dump_json()
    row.name = cleaned.name
    row.email = cleaned.email
    row.experience_years = exp_years
    row.ats_score = ats_report.score
    row.verified = payload.verified
    row.confidence_json = json.dumps(confidence)
    # Preserve existing coordinate spans while adding any newly found spans
    merged_spans = {**existing_spans, **{k: v.model_dump() for k, v in spans.items()}}
    row.source_spans_json = json.dumps(merged_spans)
    row.ats_report_json = ats_report.model_dump_json()
    row.updated_at = utc_now_iso()
    db.commit()
    db.refresh(row)
    return candidate_to_response(row)


@app.delete("/candidates/{candidate_id}")
def delete_candidate(candidate_id: str, db: Session = Depends(get_db)) -> dict[str, object]:
    """Delete one candidate record and clean up its file if unreferenced."""
    row = db.query(CandidateRecord).filter(CandidateRecord.id == candidate_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Candidate not found.")
    file_path = Path(row.file_path)
    db.delete(row)
    db.commit()

    still_used = (
        db.query(CandidateRecord)
        .filter(CandidateRecord.file_path == str(file_path))
        .first()
    )
    if not still_used and file_path.exists():
        file_path.unlink(missing_ok=True)
    return {"deleted": True, "id": candidate_id}


@app.delete("/candidates")
def delete_all_data(db: Session = Depends(get_db)) -> dict[str, object]:
    """Delete all stored candidates, jobs, and uploaded files."""
    count = db.query(CandidateRecord).count()
    db.query(ParseJobRecord).delete()
    db.query(CandidateRecord).delete()
    db.commit()
    if settings.uploads_dir.exists():
        shutil.rmtree(settings.uploads_dir, ignore_errors=True)
        settings.uploads_dir.mkdir(parents=True, exist_ok=True)
    return {"deleted": True, "count": count}


@app.post("/match", response_model=MatchResponse)
def match_candidates(payload: MatchRequest, db: Session = Depends(get_db)) -> MatchResponse:
    """Score and rank selected candidates against a job description."""
    rows = (
        db.query(CandidateRecord)
        .filter(CandidateRecord.id.in_(payload.candidate_ids))
        .all()
    )
    if not rows:
        raise HTTPException(status_code=404, detail="No matching candidates found.")

    by_id = {row.id: candidate_to_response(row) for row in rows}
    ordered = [by_id[cid] for cid in payload.candidate_ids if cid in by_id]

    try:
        return match_candidates_to_jd(ordered, payload.jd_text)
    except LMStudioUnavailableError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except LMStudioError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@app.get("/candidates/{candidate_id}/export")
def export_candidate(
    candidate_id: str,
    format: Literal["json", "csv"] = Query(default="json"),
    db: Session = Depends(get_db),
) -> Response:
    """Export a candidate's parsed data and ATS score as JSON or CSV."""
    row = db.query(CandidateRecord).filter(CandidateRecord.id == candidate_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Candidate not found.")

    cand = candidate_to_response(row)
    stem = Path(cand.filename).stem

    if format == "json":
        payload = cand.model_dump(exclude={"raw_text"})
        return Response(
            content=json.dumps(payload, indent=2, ensure_ascii=False),
            media_type="application/json",
            headers={"Content-Disposition": f'attachment; filename="{stem}.json"'},
        )

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "id",
            "name",
            "email",
            "phone",
            "links",
            "verified",
            "experience_years",
            "ats_score",
            "skills",
            "experience",
            "education",
            "projects",
            "certifications",
        ]
    )
    writer.writerow(
        [
            cand.id,
            cand.parsed.name or "",
            cand.parsed.email or "",
            cand.parsed.phone or "",
            "; ".join(cand.parsed.links),
            cand.verified,
            cand.experience_years,
            cand.ats_report.score,
            "; ".join(cand.parsed.skills),
            " | ".join(f"{e.title} @ {e.company} ({e.dates})" for e in cand.parsed.experience),
            " | ".join(
                f"{ed.degree} {ed.field or ''} @ {ed.institution} ({ed.dates or ''})"
                for ed in cand.parsed.education
            ),
            " | ".join(p.name for p in cand.parsed.projects),
            "; ".join(cand.parsed.certifications),
        ]
    )
    return Response(
        content=buf.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{stem}.csv"'},
    )
