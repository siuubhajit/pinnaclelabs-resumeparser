# Architecture

```mermaid
flowchart LR
    U[React + MUI Gruvbox UI] -->|POST /parse| API[FastAPI Backend]
    API -->|SHA-256 check| DB[(SQLite)]
    API -->|Background Job| EX[PyMuPDF / python-docx]
    EX -->|Low text layer| OCR[Tesseract OCR Fallback]
    EX --> RP[Rule Pass: regex + phonenumbers]
    OCR --> RP
    RP --> LLM[LM Studio Chat + instructor]
    LLM --> POST[Post-processing: skills.json + dates + confidence]
    POST --> ATS[Heuristic ATS Scorer]
    POST --> DB
    U -->|POST /match| MATCH[Job Matching: Skills 50% + Embeddings 30% + Exp 20%]
    MATCH --> LLM_E[LM Studio Embeddings + NumPy Cosine]
```

## Pipeline Summary

1. **Upload check**: Validates `.pdf` / `.docx` extension and file size limit, then hashes bytes with SHA-256 so duplicate uploads immediately return the stored candidate.
2. **Block-sorted extraction**: Uses PyMuPDF with vertical gutter detection so two-column resumes do not interleave across columns, and `python-docx` walking paragraphs and tables in document order.
3. **OCR fallback**: Detects image-only PDFs (< 50 selectable chars/page) and renders pages with `pdf2image` (falling back to PyMuPDF pixmaps if Poppler is absent) before calling `pytesseract`.
4. **Rule-based pass + LM Studio**: Extracts emails, international phone numbers (`phonenumbers`), and links deterministically, then invokes LM Studio through `instructor` (`JSON_SCHEMA`, automatically falling back to `JSON` mode if needed).
5. **Post-processing & confidence**: Normalizes skills via `backend/data/skills.json`, standardizes date formats, merges overlapping experience spans, and computes `high` / `medium` / `low` confidence plus PDF coordinate `source_spans`.
6. **ATS & JD Matching**: Generates a transparent 0–100 heuristic ATS checklist and scores candidates against pasted job descriptions using 50% skill coverage, 30% NumPy cosine similarity on LM Studio embeddings, and 20% experience fit.
