"""Local LM Studio OpenAI-compatible client with instructor structured output and embeddings."""

from __future__ import annotations

import threading
from typing import Any, TypeVar

import httpx
import instructor
import numpy as np
from openai import APIConnectionError, APITimeoutError, OpenAI

from app.config import settings
from app.schemas import HealthResponse, JDRequirements, ResumeData


class LMStudioError(RuntimeError):
    """Base error for LM Studio inference failures."""


class LMStudioUnavailableError(LMStudioError):
    """Raised when LM Studio local server is unreachable."""


def _model_is_loaded(target: str, loaded_ids: list[str]) -> bool:
    """Match configured model name against loaded LM Studio identifiers."""
    needle = target.strip().lower()
    if not needle or not loaded_ids:
        return False
    for model_id in loaded_ids:
        hay = model_id.strip().lower()
        if hay == needle or needle in hay or hay.endswith(f"/{needle}"):
            return True
    return False


def check_health() -> HealthResponse:
    """Check whether LM Studio is reachable and whether chat and embed models are loaded."""
    base_url = settings.lm_studio_url.rstrip("/")
    models_url = f"{base_url}/models"
    try:
        resp = httpx.get(models_url, timeout=2.5)
        resp.raise_for_status()
        payload = resp.json()
        loaded = [
            str(item["id"])
            for item in payload.get("data", [])
            if isinstance(item, dict) and item.get("id")
        ]
    except Exception as exc:
        return HealthResponse(
            status="down",
            lm_studio_reachable=False,
            lm_studio_url=settings.lm_studio_url,
            chat_model=settings.lm_studio_model,
            chat_model_loaded=False,
            embed_model=settings.lm_studio_embed_model,
            embed_model_loaded=False,
            loaded_models=[],
            error=str(exc),
        )

    chat_loaded = _model_is_loaded(settings.lm_studio_model, loaded)
    embed_loaded = _model_is_loaded(settings.lm_studio_embed_model, loaded)
    status = "ok" if (chat_loaded and embed_loaded) else "degraded"
    return HealthResponse(
        status=status,
        lm_studio_reachable=True,
        lm_studio_url=settings.lm_studio_url,
        chat_model=settings.lm_studio_model,
        chat_model_loaded=chat_loaded,
        embed_model=settings.lm_studio_embed_model,
        embed_model_loaded=embed_loaded,
        loaded_models=loaded,
        error=None,
    )


_llm_lock = threading.Lock()


def _raw_openai_client() -> OpenAI:
    return OpenAI(
        base_url=settings.lm_studio_url,
        api_key=settings.lm_studio_api_key or "lm-studio",
        timeout=settings.lm_studio_timeout,
        max_retries=0,
    )


T = TypeVar("T")


def _create_structured(
    response_model: type[T],
    messages: list[dict[str, str]],
    max_retries: int = 3,
) -> T:
    """Invoke LM Studio via instructor, falling back from JSON_SCHEMA to JSON mode if needed."""
    primary_mode = (
        instructor.Mode.JSON_SCHEMA
        if settings.lm_studio_mode == "json_schema"
        else instructor.Mode.JSON
    )
    modes = [primary_mode]
    if primary_mode != instructor.Mode.JSON:
        modes.append(instructor.Mode.JSON)

    last_error: Exception | None = None
    with _llm_lock:
        for mode in modes:
            client = instructor.from_openai(_raw_openai_client(), mode=mode)
            try:
                return client.chat.completions.create(
                    model=settings.lm_studio_model,
                    response_model=response_model,
                    messages=messages,
                    max_retries=max_retries,
                    temperature=0.1,
                )
            except (APIConnectionError, APITimeoutError, httpx.ConnectError, httpx.TimeoutException) as exc:
                raise LMStudioUnavailableError(
                    "LM Studio isn't running or timed out. Start the local server at "
                    f"{settings.lm_studio_url} and retry."
                ) from exc
            except Exception as exc:
                # Connection errors wrapped by instructor/tenacity still count as unavailable
                msg = str(exc).lower()
                if "connection" in msg or "connect" in msg or "timed out" in msg:
                    raise LMStudioUnavailableError(
                        "LM Studio isn't running or timed out. Start the local server at "
                        f"{settings.lm_studio_url} and retry."
                    ) from exc
                last_error = exc

    raise LMStudioError(f"Structured extraction failed: {last_error}") from last_error


def extract_resume_structured(
    resume_text: str,
    rule_hints: dict[str, Any] | None = None,
) -> ResumeData:
    """Parse cleaned resume text into the strict ResumeData Pydantic schema."""
    clipped_text = resume_text[:18000]
    hint_lines: list[str] = []
    if rule_hints:
        if rule_hints.get("email"):
            hint_lines.append(f"- Detected email: {rule_hints['email']}")
        if rule_hints.get("phone"):
            hint_lines.append(f"- Detected phone: {rule_hints['phone']}")
        if rule_hints.get("links"):
            hint_lines.append(f"- Detected links: {', '.join(rule_hints['links'])}")

    hints_block = "\n".join(hint_lines) if hint_lines else "None"
    system_prompt = (
        "You are a precise resume parser. Extract structured fields strictly from the provided "
        "resume text. Never invent companies, dates, skills, or metrics that are not present in "
        "the text. Keep bullet points faithful to the original wording. Return null or empty lists "
        "for missing information."
    )
    user_prompt = (
        f"Verified regex hints (use if consistent with text):\n{hints_block}\n\n"
        f"Resume text:\n{clipped_text}"
    )

    return _create_structured(
        ResumeData,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        max_retries=3,
    )


def extract_jd_requirements(jd_text: str) -> JDRequirements:
    """Extract required skills, preferred skills, role title, and min years from a JD."""
    clipped = jd_text[:12000]
    system_prompt = (
        "Extract structured job requirements from the job description. "
        "List concrete technical and domain skills cleanly in required_skills and preferred_skills. "
        "If minimum years of experience is stated (e.g. '3+ years'), set min_years as a float."
    )
    return _create_structured(
        JDRequirements,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": clipped},
        ],
        max_retries=2,
    )


def _resolve_model_id(target: str) -> str:
    """Resolve short model aliases (e.g. nomic-embed-text) to exact loaded LM Studio ID."""
    needle = target.strip().lower()
    if not needle:
        return target
    try:
        resp = httpx.get(f"{settings.lm_studio_url.rstrip('/')}/models", timeout=2.0)
        resp.raise_for_status()
        loaded = [
            str(item["id"])
            for item in resp.json().get("data", [])
            if isinstance(item, dict) and item.get("id")
        ]
        for model_id in loaded:
            if model_id.strip().lower() == needle:
                return model_id
        for model_id in loaded:
            hay = model_id.strip().lower()
            if needle in hay or hay.endswith(f"/{needle}"):
                return model_id
    except Exception:
        pass
    return target


def embed_texts(texts: list[str]) -> np.ndarray:
    """Generate L2-normalized embeddings from LM Studio's embedding model."""
    cleaned = [t.strip() or "empty" for t in texts]
    if not cleaned:
        return np.zeros((0, 1), dtype=np.float32)

    embed_model = _resolve_model_id(settings.lm_studio_embed_model)
    client = _raw_openai_client()
    try:
        response = client.embeddings.create(
            model=embed_model,
            input=cleaned,
        )
    except (APIConnectionError, APITimeoutError, httpx.ConnectError, httpx.TimeoutException) as exc:
        raise LMStudioUnavailableError(
            "LM Studio embedding endpoint is unreachable. Ensure the embedding model "
            f"'{settings.lm_studio_embed_model}' is loaded and the server is running."
        ) from exc
    except Exception as exc:
        raise LMStudioError(f"Embedding call failed: {exc}") from exc

    vectors = np.asarray([item.embedding for item in response.data], dtype=np.float32)
    norms = np.linalg.norm(vectors, axis=1, keepdims=True)
    norms = np.where(norms == 0, 1.0, norms)
    return vectors / norms
