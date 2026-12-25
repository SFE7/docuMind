#### 📄 [DocuMind](https://github.com/SFE7/docuMind)

An invoice extraction, validation, and document Q&A platform where users upload invoice PDFs or images, extract structured fields with either OCR + LLM or Vision LLM, review rule-based warnings, edit and approve/reject results, and chat with each document with page citations. Built with a FastAPI AI service, a Spring Boot backend, an Angular web app, and PostgreSQL + pgvector.

> [!IMPORTANT]
> **This project is NOT about frontend design.**
> The Angular UI is intentionally bare-bones and minimal — it exists solely as a thin test harness to upload invoices, view extracted fields/warnings, approve or reject documents, and interact with the RAG chat. **All real focus is on the AI extraction pipeline (`ocr` vs `vision`), rule-based validation, pgvector RAG with page citations, evaluation benchmark, and Spring Boot backend orchestration.**

<p align="center">
  <img src="assets/documind-review.png" alt="DocuMind invoice review page" width="100%">
</p>

<table>
  <tr>
    <td align="center" width="33%">
      <img src="assets/documind-upload.gif" alt="DocuMind upload and async extraction" width="100%"><br>
      <sub><b>Upload & async extraction</b></sub>
    </td>
    <td align="center" width="33%">
      <img src="assets/documind-validation.gif" alt="DocuMind validation warnings and approval" width="100%"><br>
      <sub><b>Validation & review workflow</b></sub>
    </td>
    <td align="center" width="33%">
      <img src="assets/documind-chat.gif" alt="DocuMind page-cited RAG chat" width="100%"><br>
      <sub><b>Page-cited RAG chat</b></sub>
    </td>
  </tr>
</table>

**Key technologies & concepts:**
- FastAPI AI service for structured invoice extraction (`ocr` via PaddleOCR + LLM and `vision` via page images)
- Rule-based validation checks (`missing_field`, `total_mismatch`, `due_date_before_issue_date`)
- RAG chat powered by pgvector embeddings with `[Page N]` citations
- Spring Boot backend (Java 21) with async processing and PostgreSQL persistence
- Angular web frontend served by Nginx with `/api/` reverse proxying
- Gemini API via OpenAI-compatible endpoint (`gemini-3.5-flash-lite` & `gemini-embedding-001`)
- Docker Compose orchestration for all 4 services
- Synthetic dataset generator (`40` PDFs, ground-truth JSONs, `8` intentional errors) & `evaluate.py` benchmark

## Quick Start

```powershell
Copy-Item .env.example .env   # add your GEMINI_API_KEY and DB credentials
docker compose up --build
```

- Frontend: `http://localhost:4200`
- Backend API: `http://localhost:8080`
- AI Service (Swagger): `http://localhost:8000/docs`
- PostgreSQL + pgvector: `localhost:5432`

## Evaluation (`ocr` vs `vision`)

```powershell
python evaluate.py
```

Writes precision, recall, F1 per field, seconds per page, and error rate to `docs/results.md`.
