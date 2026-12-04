"""Field-level evaluation harness for comparing local LM Studio models on labeled resumes.

Usage (from backend/):
    python ../eval/run_eval.py --mode mock
    python ../eval/run_eval.py --mode lm_studio --model qwen2.5-3b-instruct
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.config import settings  # noqa: E402
from app.schemas import EducationItem, ExperienceItem, ResumeData  # noqa: E402
from app.services.llm import extract_resume_structured  # noqa: E402
from app.services.rules import (  # noqa: E402
    extract_rule_hints,
    extract_skills_from_text,
    normalize_skill,
    postprocess_resume,
)

DATASET_PATH = Path(__file__).resolve().parent / "dataset.json"


def _heuristic_mock_parse(text: str) -> ResumeData:
    """Offline deterministic baseline extractor used for --mode mock smoke runs."""
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    hints = extract_rule_hints(text)
    skills = extract_skills_from_text(text)

    companies: list[ExperienceItem] = []
    institutions: list[EducationItem] = []
    for ln in lines:
        if " - " in ln and ("(" in ln and ")" in ln):
            head = ln.split("(", 1)[0].strip()
            parts = head.split(" - ", 1)
            if any(k in ln.lower() for k in ("university", "institute", "college", "tech")):
                institutions.append(EducationItem(institution=parts[1].strip(), degree=parts[0].strip()))
            else:
                companies.append(ExperienceItem(title=parts[0].strip(), company=parts[1].strip(), dates=""))

    return ResumeData(
        name=lines[0] if lines else None,
        email=hints.get("email"),
        phone=hints.get("phone"),
        links=hints.get("links", []),
        skills=skills,
        experience=companies,
        education=institutions,
    )


def _skill_f1(predicted: list[str], expected: list[str]) -> float:
    pred_set = {normalize_skill(s).lower() for s in predicted}
    exp_set = {normalize_skill(s).lower() for s in expected}
    if not exp_set and not pred_set:
        return 1.0
    if not exp_set or not pred_set:
        return 0.0
    tp = len(pred_set & exp_set)
    prec = tp / len(pred_set)
    rec = tp / len(exp_set)
    return (2 * prec * rec / (prec + rec)) if (prec + rec) > 0 else 0.0


def _list_recall(pred_items: list[str], expected_items: list[str]) -> float:
    if not expected_items:
        return 1.0
    pred_joined = " | ".join(p.lower() for p in pred_items)
    hits = sum(1 for item in expected_items if item.lower() in pred_joined)
    return hits / len(expected_items)


def evaluate(mode: str, model: str | None) -> int:
    if model:
        settings.lm_studio_model = model

    dataset = json.loads(DATASET_PATH.read_text(encoding="utf-8"))
    scores = {
        "name": [],
        "email": [],
        "phone": [],
        "skills_f1": [],
        "companies": [],
        "institutions": [],
    }

    for sample in dataset:
        text = sample["text"]
        exp = sample["expected"]
        hints = extract_rule_hints(text)

        if mode == "mock":
            raw_pred = _heuristic_mock_parse(text)
        else:
            raw_pred = extract_resume_structured(text, rule_hints=hints)

        pred, _conf, _spans, _yrs = postprocess_resume(
            raw_pred, raw_text=text, blocks=[], rule_hints=hints
        )

        scores["name"].append(
            1.0 if (pred.name or "").strip().lower() == exp["name"].lower() else 0.0
        )
        scores["email"].append(
            1.0 if (pred.email or "").strip().lower() == exp["email"].lower() else 0.0
        )
        pred_digits = "".join(ch for ch in (pred.phone or "") if ch.isdigit())
        exp_digits = "".join(ch for ch in exp["phone"] if ch.isdigit())
        scores["phone"].append(1.0 if pred_digits and pred_digits.endswith(exp_digits[-10:]) else 0.0)
        scores["skills_f1"].append(_skill_f1(pred.skills, exp["skills"]))
        scores["companies"].append(
            _list_recall([e.company for e in pred.experience], exp["companies"])
        )
        scores["institutions"].append(
            _list_recall([ed.institution for ed in pred.education], exp["institutions"])
        )

    n = len(dataset)
    summary = {k: round((sum(v) / n) * 100.0, 1) for k, v in scores.items()}
    overall = round(sum(summary.values()) / len(summary), 1)

    print(f"Evaluation mode: {mode} | Model: {settings.lm_studio_model} | N={n}")
    for metric, pct in summary.items():
        print(f"  {metric:14s}: {pct:5.1f}%")
    print(f"  overall_macro : {overall:5.1f}%")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="Evaluate resume extraction field accuracy.")
    ap.add_argument("--mode", choices=["mock", "lm_studio"], default="mock")
    ap.add_argument("--model", default=None, help="Override LM_STUDIO_MODEL for benchmarking")
    args = ap.parse_args()
    return evaluate(args.mode, args.model)


if __name__ == "__main__":
    raise SystemExit(main())
