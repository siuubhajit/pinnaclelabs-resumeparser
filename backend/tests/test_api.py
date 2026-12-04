"""API integration tests using FastAPI TestClient with mocked LM Studio calls."""

from __future__ import annotations

import io

import numpy as np
import pymupdf as fitz
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.schemas import (
    ExperienceItem,
    HealthResponse,
    JDRequirements,
    ResumeData,
)
from app.services import llm, matcher, parser


def _pdf_bytes(text: str) -> bytes:
    doc = fitz.open()
    page = doc.new_page(width=612, height=792)
    page.insert_text((48, 56), text, fontsize=11)
    raw = doc.tobytes()
    doc.close()
    return raw


def test_full_api_lifecycle(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = {"llm": 0}

    def fake_extract(_text: str, rule_hints=None) -> ResumeData:
        calls["llm"] += 1
        return ResumeData(
            name="Arjun Mehta",
            email="arjun@example.dev",
            phone="+1 415 555 0199",
            skills=["JS", "py", "FastAPI"],
            experience=[
                ExperienceItem(
                    company="Northstar Systems",
                    title="Software Engineer",
                    dates="Jan 2022 - Dec 2024",
                    bullets=["Built FastAPI APIs serving 10,000 requests/day."],
                )
            ],
        )

    monkeypatch.setattr(parser, "extract_resume_structured", fake_extract)
    monkeypatch.setattr(
        "app.main.check_health",
        lambda: HealthResponse(
            status="ok",
            lm_studio_reachable=True,
            lm_studio_url="http://localhost:1234/v1",
            chat_model="qwen2.5-3b-instruct",
            chat_model_loaded=True,
            embed_model="nomic-embed-text",
            embed_model_loaded=True,
            loaded_models=["qwen2.5-3b-instruct", "nomic-embed-text"],
        ),
    )

    with TestClient(app) as client:
        # 1. Health
        health_res = client.get("/health")
        assert health_res.status_code == 200
        assert health_res.json()["status"] == "ok"

        # 2. Unsupported file rejection
        bad_res = client.post(
            "/parse",
            files={"file": ("notes.txt", b"hello", "text/plain")},
        )
        assert bad_res.status_code == 400

        # 3. Upload valid PDF
        pdf_data = _pdf_bytes(
            "Arjun Mehta\narjun@example.dev\n+1 415 555 0199\n"
            "EXPERIENCE\nSoftware Engineer at Northstar Systems (Jan 2022 - Dec 2024)\n"
            "SKILLS\nJS, Python, FastAPI\nEDUCATION\nB.Tech CS"
        )
        up1 = client.post(
            "/parse",
            files={"file": ("arjun.pdf", io.BytesIO(pdf_data), "application/pdf")},
        )
        assert up1.status_code == 200
        job1 = up1.json()
        assert calls["llm"] == 1

        job_status = client.get(f"/jobs/{job1['job_id']}").json()
        assert job_status["status"] == "done"
        cand_id = job_status["candidate_id"]
        assert job_status["result"]["parsed"]["skills"] == ["JavaScript", "Python", "FastAPI"]

        # 4. Re-upload identical bytes -> SHA-256 cache hit without calling LLM again
        up2 = client.post(
            "/parse",
            files={"file": ("arjun_copy.pdf", io.BytesIO(pdf_data), "application/pdf")},
        )
        assert up2.status_code == 200
        assert up2.json()["cached"] is True
        assert up2.json()["candidate_id"] == cand_id
        assert calls["llm"] == 1

        # 5. List & filter candidates (js alias -> JavaScript)
        listed = client.get("/candidates", params={"skill": "js", "min_years": 2.0}).json()
        assert len(listed) == 1
        assert listed[0]["id"] == cand_id

        # 6. Original file download
        file_res = client.get(f"/candidates/{cand_id}/file")
        assert file_res.status_code == 200
        assert file_res.headers["content-type"] == "application/pdf"

        # 7. PATCH candidate -> marks verified
        cand_payload = client.get(f"/candidates/{cand_id}").json()
        parsed_edit = cand_payload["parsed"]
        parsed_edit["summary"] = "Verified backend engineer."
        patched = client.patch(
            f"/candidates/{cand_id}",
            json={"parsed": parsed_edit, "verified": True},
        )
        assert patched.status_code == 200
        assert patched.json()["verified"] is True
        assert patched.json()["parsed"]["summary"] == "Verified backend engineer."

        # 8. Export JSON and CSV
        exp_json = client.get(f"/candidates/{cand_id}/export", params={"format": "json"})
        assert exp_json.status_code == 200
        assert exp_json.json()["parsed"]["name"] == "Arjun Mehta"

        exp_csv = client.get(f"/candidates/{cand_id}/export", params={"format": "csv"})
        assert exp_csv.status_code == 200
        assert "Arjun Mehta" in exp_csv.text

        # 9. Match endpoint with mocked JD extraction & embeddings
        monkeypatch.setattr(
            matcher,
            "extract_jd_requirements",
            lambda _jd: JDRequirements(
                role_title="Python Engineer",
                required_skills=["Python", "FastAPI", "Docker"],
                min_years=2.0,
            ),
        )
        monkeypatch.setattr(
            matcher,
            "embed_texts",
            lambda texts: np.ones((len(texts), 4), dtype=np.float32) * 0.5,
        )
        match_res = client.post(
            "/match",
            json={
                "candidate_ids": [cand_id],
                "jd_text": "Looking for a Python and FastAPI developer with Docker experience.",
            },
        )
        assert match_res.status_code == 200
        assert match_res.json()["results"][0]["missing_skills"] == ["Docker"]

        # 10. Match returns 503 when LM Studio is down
        def raise_unavailable(_jd):
            raise llm.LMStudioUnavailableError("LM Studio is down")

        monkeypatch.setattr(matcher, "extract_jd_requirements", raise_unavailable)
        down_res = client.post(
            "/match",
            json={"candidate_ids": [cand_id], "jd_text": "Looking for a Python developer."},
        )
        assert down_res.status_code == 503

        # 11. Settings update & Delete
        upd = client.patch(
            "/settings",
            json={
                "lm_studio_url": "http://localhost:1234/v1",
                "lm_studio_model": "qwen2.5-7b-instruct",
                "lm_studio_embed_model": "nomic-embed-text",
                "lm_studio_mode": "json",
            },
        )
        assert upd.status_code == 200
        assert upd.json()["lm_studio_model"] == "qwen2.5-7b-instruct"

        del_res = client.delete(f"/candidates/{cand_id}")
        assert del_res.status_code == 200
        assert client.get("/candidates").json() == []
