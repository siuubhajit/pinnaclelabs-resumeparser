"""Shared pytest fixtures creating isolated temp SQLite storage per test."""

from __future__ import annotations

from pathlib import Path

import pytest

from app.config import settings
from app.db import configure_database


@pytest.fixture(autouse=True)
def isolated_storage(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Redirect uploads, runtime settings, and SQLite DB to a temporary directory."""
    data_dir = tmp_path / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(settings, "data_dir", str(data_dir))
    monkeypatch.setattr(settings, "lm_studio_url", "http://localhost:1234/v1")
    monkeypatch.setattr(settings, "lm_studio_model", "qwen2.5-3b-instruct")
    monkeypatch.setattr(settings, "lm_studio_embed_model", "nomic-embed-text")
    monkeypatch.setattr(settings, "lm_studio_mode", "json_schema")
    configure_database(data_dir / "test_resumes.db")
    yield data_dir
