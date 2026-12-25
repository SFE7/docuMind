# DocuMind

DocuMind is a minimal app for invoice extraction, rule-based validation, review, and page-cited RAG chat.

## Architecture

```mermaid
flowchart LR
    U["Browser (localhost:4200)"] --> FE["frontend (Angular + Nginx)"]
    FE -- "/api/*" --> BE["backend (Spring Boot :8080)"]
    BE --> DB[("db (PostgreSQL + pgvector :5432)")]
    BE --> AI["ai-service (FastAPI :8000)"]
    AI --> DB
    AI --> LLM["Gemini API (OpenAI-compatible endpoint)"]
```

- **`frontend/`** — Angular app served by Nginx. Provides the upload/document list page and the review page (document preview, editable fields, warnings, approve/reject buttons, and chat). Proxies `/api/` to `backend`.
- **`backend/`** — Spring Boot API (Java 21) backed by PostgreSQL. Orchestrates document uploads, async calls to `ai-service`, field edits, approve/reject decisions, and chat forwarding.
- **`ai-service/`** — FastAPI service providing:
  - `POST /extract` — extracts `invoice_number`, `supplier`, `client`, `issue_date`, `due_date`, `subtotal`, `tax`, `total`, and `currency` (each with a 1-based page number) using either `"ocr"` (PaddleOCR + LLM) or `"vision"` (page image sent directly to LLM), plus rule-based checks (`missing_field`, `total_mismatch`, `due_date_before_issue_date`).
  - `POST /ingest` — chunks document text per page, embeds it, and stores vectors in pgvector.
  - `POST /chat` — retrieves top matching chunks from pgvector and answers strictly from document excerpts with `[Page N]` citations.
- **`db`** — `pgvector/pgvector:pg16` storing application tables and `document_chunks` embeddings.
- **`data/`** — Synthetic invoice dataset generator (`generate_invoices.py`), 40 PDFs (`data/invoices/`), ground-truth JSONs (`data/ground-truth/`), and 8 intentional error cases (`data/errors.json`).
- **`evaluate.py`** — Compares `"ocr"` and `"vision"` against `data/ground-truth/` and writes metrics to `docs/results.md`.

## Setup

### 1. Configure environment variables

```powershell
Copy-Item .env.example .env
```

Edit `.env` and set at least:
- `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB`
- `GEMINI_API_KEY` (from Google AI Studio)
- Optionally `GEMINI_BASE_URL` (default `https://generativelanguage.googleapis.com/v1beta/openai/`), `LLM_MODEL` (default `gemini-2.5-flash`), and `EMBEDDING_MODEL` (default `gemini-embedding-001`)

### 2. Start everything with Docker Compose

```powershell
docker compose up --build
```

Services:
- Frontend UI: `http://localhost:4200`
- Backend API: `http://localhost:8080`
- AI Service (Swagger docs): `http://localhost:8000/docs`
- PostgreSQL + pgvector: `localhost:5432`

To stop:

```powershell
docker compose down
```

### 3. Generate test data (optional — already generated in `data/`)

```powershell
python data/generate_invoices.py
```

## Comparison Results (`ocr` vs `vision`)

Run the evaluation script once `ai-service` is running with a valid `GEMINI_API_KEY`:

```powershell
python evaluate.py
```

This writes the full comparison (macro precision, recall, F1, seconds per page, percentage of documents with an error, and per-field metrics) to `docs/results.md`.

| Method | Macro Precision | Macro Recall | Macro F1 | Seconds / Page | Docs with Error (%) |
| --- | ---: | ---: | ---: | ---: | ---: |
| `ocr` | _pending run_ | _pending run_ | _pending run_ | _pending run_ | _pending run_ |
| `vision` | _pending run_ | _pending run_ | _pending run_ | _pending run_ | _pending run_ |

Once `docs/results.md` is generated, copy its Summary table here.
