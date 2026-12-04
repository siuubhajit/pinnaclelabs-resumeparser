"""Application configuration loaded from environment and optional persisted overrides."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent
PROJECT_ROOT = BACKEND_DIR.parent


class Settings(BaseSettings):
    """Runtime settings for the resume parser backend."""

    model_config = SettingsConfigDict(
        env_file=str(BACKEND_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    lm_studio_url: str = Field(default="http://localhost:1234/v1")
    lm_studio_model: str = Field(default="qwen2.5-3b-instruct")
    lm_studio_embed_model: str = Field(default="nomic-embed-text")
    lm_studio_api_key: str = Field(default="lm-studio")
    lm_studio_mode: Literal["json_schema", "json"] = Field(default="json_schema")
    lm_studio_timeout: float = Field(default=600.0)

    data_dir: str = Field(default=str(PROJECT_ROOT / "data"))
    max_upload_mb: int = Field(default=10)
    ocr_dpi: int = Field(default=220)
    ocr_min_chars_per_page: int = Field(default=50)

    # Matching heuristic weights (sum to 100)
    match_weight_skills: float = Field(default=0.50)
    match_weight_semantic: float = Field(default=0.30)
    match_weight_experience: float = Field(default=0.20)

    @property
    def resolved_data_dir(self) -> Path:
        path = Path(self.data_dir)
        if not path.is_absolute():
            path = (BACKEND_DIR / path).resolve()
        return path

    @property
    def uploads_dir(self) -> Path:
        return self.resolved_data_dir / "uploads"

    @property
    def db_path(self) -> Path:
        return self.resolved_data_dir / "resumes.db"

    @property
    def settings_override_path(self) -> Path:
        return self.resolved_data_dir / "runtime_settings.json"

    @property
    def skills_taxonomy_path(self) -> Path:
        return BACKEND_DIR / "data" / "skills.json"

    @property
    def samples_dir(self) -> Path:
        return PROJECT_ROOT / "samples"

    def ensure_dirs(self) -> None:
        self.resolved_data_dir.mkdir(parents=True, exist_ok=True)
        self.uploads_dir.mkdir(parents=True, exist_ok=True)


settings = Settings()


def load_runtime_overrides() -> None:
    """Apply persisted UI settings overrides if present."""
    override_path = settings.settings_override_path
    if not override_path.exists():
        return
    try:
        data = json.loads(override_path.read_text(encoding="utf-8"))
        for key in ("lm_studio_url", "lm_studio_model", "lm_studio_embed_model", "lm_studio_mode"):
            if key in data and isinstance(data[key], str) and data[key].strip():
                setattr(settings, key, data[key].strip())
    except (OSError, json.JSONDecodeError):
        pass


def save_runtime_overrides(updates: dict[str, str]) -> None:
    """Persist runtime LM Studio settings to the gitignored data directory."""
    settings.ensure_dirs()
    for key, value in updates.items():
        if hasattr(settings, key) and isinstance(value, str):
            setattr(settings, key, value.strip())
    payload = {
        "lm_studio_url": settings.lm_studio_url,
        "lm_studio_model": settings.lm_studio_model,
        "lm_studio_embed_model": settings.lm_studio_embed_model,
        "lm_studio_mode": settings.lm_studio_mode,
    }
    settings.settings_override_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")


load_runtime_overrides()
