from fastapi import FastAPI, File, Form, HTTPException, UploadFile

from checks import run_checks
from extractor import ExtractionMethod, extract_invoice
from rag import ask_question, ingest_document
from schemas import ChatRequest, ChatResponse, ExtractResponse

app = FastAPI(title="DocuMind AI Service")

ALLOWED_EXTENSIONS = (".pdf", ".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tiff", ".tif")


def _validate_upload(file: UploadFile) -> tuple[str, str]:
    filename = file.filename or ""
    content_type = file.content_type or ""
    is_supported = (
        filename.lower().endswith(ALLOWED_EXTENSIONS)
        or content_type == "application/pdf"
        or content_type.startswith("image/")
    )
    if not is_supported:
        raise HTTPException(
            status_code=400,
            detail="Unsupported file type. Upload a PDF or image.",
        )
    return filename, content_type


@app.post("/extract", response_model=ExtractResponse)
async def extract(
    file: UploadFile = File(...),
    method: ExtractionMethod = Form("ocr"),
) -> ExtractResponse:
    filename, content_type = _validate_upload(file)
    data = await file.read()
    if not data:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")

    try:
        extraction = extract_invoice(data, filename, content_type, method)
        issues = run_checks(extraction)
        return ExtractResponse(**extraction.model_dump(), issues=issues)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.post("/ingest")
async def ingest(
    file: UploadFile = File(...),
    document_id: str = Form(...),
) -> dict[str, int | str]:
    filename, content_type = _validate_upload(file)
    data = await file.read()
    if not data:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")

    try:
        return ingest_document(document_id, data, filename, content_type)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest) -> ChatResponse:
    try:
        return ask_question(request.document_id, request.question)
    except RuntimeError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
