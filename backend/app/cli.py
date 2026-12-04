"""CLI entrypoint for parsing a single resume file: `python -m app.cli samples/x.pdf`."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from app.services.parser import parse_resume_file


def main(argv: list[str] | None = None) -> int:
    """Parse one PDF or DOCX resume and print validated JSON to stdout."""
    parser = argparse.ArgumentParser(
        prog="python -m app.cli",
        description="Run the Resume Parser pipeline on a single PDF or DOCX file.",
    )
    parser.add_argument("file", type=Path, help="Path to a PDF or DOCX resume file")
    parser.add_argument(
        "--include-ats",
        action="store_true",
        help="Include ATS score and checklist alongside parsed fields",
    )
    args = parser.parse_args(argv)

    target = args.file.resolve()
    if not target.exists():
        print(f"Error: file not found: {target}", file=sys.stderr)
        return 1

    result = parse_resume_file(target)
    payload: dict[str, object] = {
        "file": str(target),
        "file_type": result.file_type,
        "page_count": result.page_count,
        "ocr_used": result.ocr_used,
        "experience_years": result.experience_years,
        "warnings": result.warnings,
        "parsed": result.parsed.model_dump(),
        "field_confidence": result.field_confidence,
    }
    if args.include_ats:
        payload["ats_report"] = result.ats_report.model_dump()

    print(json.dumps(payload, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
