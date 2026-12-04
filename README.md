<p align="left">
  <img src="docs/icon.png" alt="Resume Parser Icon" width="76" />
</p>

# Resume Parser

A privacy-first resume parsing, verification, ATS feedback, and job matching web application running locally with **FastAPI**, **React + Material UI (Gruvbox)**, **PyMuPDF**, **Tesseract OCR**, and **LM Studio**.

No candidate data ever leaves your machine.

---

## Architecture Overview

See [docs/architecture.md](docs/architecture.md) for the full pipeline diagram.

- **Extraction**: `PyMuPDF` (`pymupdf`) with vertical gutter column sorting and bounding-box tracking, `python-docx` (headers, paragraphs, and tables in reading order), and `pytesseract` + `pdf2image` (with PyMuPDF pixmap fallback) for scanned PDFs.
- **Structured Extraction**: Local **LM Studio** OpenAI-compatible server (`http://127.0.0.1:1234/v1`) enforced with `instructor` (`Mode.JSON_SCHEMA`, automatic fallback to `Mode.JSON`) and `Pydantic v2`.
- **Rule Pass & Post-processing**: Regex + `phonenumbers` contact parsing, date normalization, `backend/data/skills.json` taxonomy mapping, interval-merged experience years, and field-level `high` / `medium` / `low` confidence scoring.
- **Storage**: SQLAlchemy on local SQLite (`data/resumes.db`, gitignored) with SHA-256 upload deduplication.
- **Frontend**: React + TypeScript + Vite + Material UI with custom dark/light Gruvbox theme, `TanStack Query`, `react-pdf` source preview + field highlight overlays, and all 5 screens (`Upload`, `Review`, `Candidates`, `Match`, `Settings`).

---

## LM Studio Setup

1. Install **LM Studio** and download two models in the **Discover** tab:
   - Chat model: e.g. `qwen2.5-3b-instruct`, `llama-3.2-3b-instruct`, or `dolphin3.0-llama3.1-8b` (set **Parallel = 1** for faster single-resume throughput)
   - Embedding model: e.g. `nomic-embed-text` (`text-embedding-nomic-embed-text-v1.5`)
2. Open the **Developer** tab, load both models, and start the local server (`http://127.0.0.1:1234`).
3. Set the chat model's **context length to at least `8192`** so resumes + JSON schema never truncate.
4. Copy `backend/.env.example` to `backend/.env` and set your loaded model identifiers:

```env
LM_STUDIO_URL=http://127.0.0.1:1234/v1
LM_STUDIO_MODEL=qwen2.5-3b-instruct
LM_STUDIO_EMBED_MODEL=nomic-embed-text
LM_STUDIO_MODE=json_schema
LM_STUDIO_TIMEOUT=600
```

> Note: `.env`, `data/runtime_settings.json`, and `/data/` are excluded in `.gitignore` so personal resumes and local databases are never committed. Settings saved in the UI override `.env` via `data/runtime_settings.json`.

---

## Running Locally

### 1. Backend

```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload --port 8000
```

Interactive OpenAPI docs are available at `http://127.0.0.1:8000/docs`.

#### CLI Mode (Stage 1)

```bash
cd backend
python -m app.cli ../samples/single_column.pdf --include-ats
```

### 2. Frontend

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`.

### 3. Synthetic Samples

Generate synthetic PDF/DOCX samples (single-column, two-column, scanned image PDF, and DOCX with tables):

```bash
cd backend
python ../samples/generate_samples.py
```

---

## Heuristic ATS Score & Job Matching Weights

- **ATS Feedback (0–100)**: Rule-based checklist scoring contact info (15), standard section headings (15), consistent date format (15), sensible length (10), action-verb bullets (15), quantified achievements (15), and layout/parsing integrity (15), plus optional JD keyword coverage when matching against a job description. **These weights are project heuristics**, intended as transparent guidance rather than an external vendor score.
- **Job Matching (0–100)**: Combines **50% skill coverage** (matched / required taxonomy skills), **30% semantic similarity** (cosine similarity in `numpy` over LM Studio chunk embeddings), and **20% experience fit** (interval-merged years vs. required minimum).

---

## Evaluation & Tests

Run unit and API tests (LLM calls mocked — runs in CI without LM Studio):

```bash
cd backend
ruff check app tests
pytest -v
```

Run the 20-resume evaluation harness (`eval/run_eval.py`):

```bash
cd backend
# Deterministic baseline check:
python ../eval/run_eval.py --mode mock

# Benchmark a loaded LM Studio model:
python ../eval/run_eval.py --mode lm_studio --model qwen2.5-3b-instruct
```

### Model Benchmark Table (Stage 5)

| Model | Resumes ($N$) | Field Accuracy | Notes |
| --- | --- | --- | --- |
| `qwen2.5-3b-instruct` | 20 | _Run `--mode lm_studio` locally_ | Recommended fast baseline (8192 ctx) |
| `qwen2.5-7b-instruct` | 20 | _Run `--mode lm_studio` locally_ | Higher recall on nested experience |
| `llama-3.2-3b-instruct` | 20 | _Run `--mode lm_studio` locally_ | Lightweight alternative |

---

## Project Structure

```text
├── backend/
│   ├── app/
│   │   ├── main.py            # FastAPI routes
│   │   ├── schemas.py         # Pydantic v2 models
│   │   ├── config.py          # Settings & runtime overrides
│   │   ├── db.py              # SQLAlchemy SQLite models & queries
│   │   ├── cli.py             # Single-file CLI runner
│   │   └── services/          # extractor, ocr, rules, llm, parser, ats, matcher
│   ├── data/skills.json       # Canonical skill taxonomy & aliases
│   └── tests/                 # pytest unit & API tests
├── frontend/
│   ├── public/                # App icon (icon.png, favicon.ico)
│   └── src/                   # Gruvbox MUI theme, AppShell, components, 5 pages
├── eval/                      # 20 labeled synthetic resumes + run_eval.py
├── samples/                   # Synthetic PDF & DOCX samples + generator
└── docs/                      # Architecture diagram, mock JSON, icon
```
