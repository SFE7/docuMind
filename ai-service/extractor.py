import base64
import io
import os
from typing import Literal

import numpy as np
import pypdfium2 as pdfium
from dotenv import load_dotenv
from openai import OpenAI
from PIL import Image

from schemas import InvoiceExtraction

load_dotenv()

ExtractionMethod = Literal["ocr", "vision"]

SYSTEM_PROMPT = (
    "Extract invoice fields from the provided document. "
    "Return each field with its value and the 1-based page number where it appears. "
    "If a field is missing from the document, set both value and page to null. "
    "Format dates as YYYY-MM-DD and currency as an ISO 4217 code (e.g. USD, EUR, GBP). "
    "Do not invent or calculate missing values."
)

_ocr_engine = None


def _get_ocr_engine():
    global _ocr_engine
    if _ocr_engine is None:
        os.environ.setdefault("FLAGS_use_mkldnn", "0")
        os.environ.setdefault("FLAGS_enable_pir_api", "0")
        os.environ.setdefault("PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK", "True")
        from paddleocr import PaddleOCR

        _ocr_engine = PaddleOCR(
            use_doc_orientation_classify=False,
            use_doc_unwarping=False,
            use_textline_orientation=False,
            lang="en",
            enable_mkldnn=False,
        )
    return _ocr_engine


def _get_llm_client() -> tuple[OpenAI, str]:
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY is not set in environment or .env")
    base_url = os.getenv(
        "GEMINI_BASE_URL",
        "https://generativelanguage.googleapis.com/v1beta/openai/",
    )
    model = os.getenv("LLM_MODEL", "gemini-3.5-flash-lite")
    return OpenAI(api_key=api_key, base_url=base_url), model


def load_pages(data: bytes, filename: str, content_type: str | None) -> list[Image.Image]:
    is_pdf = (
        (content_type and content_type.lower() == "application/pdf")
        or filename.lower().endswith(".pdf")
    )
    if is_pdf:
        pdf = pdfium.PdfDocument(data)
        try:
            return [pdf[i].render(scale=2.0).to_pil().convert("RGB") for i in range(len(pdf))]
        finally:
            pdf.close()

    image = Image.open(io.BytesIO(data)).convert("RGB")
    return [image]


def _run_paddle_ocr(pages: list[Image.Image]) -> str:
    ocr = _get_ocr_engine()
    sections: list[str] = []

    for page_num, img in enumerate(pages, start=1):
        arr = np.array(img)
        lines: list[str] = []

        if hasattr(ocr, "predict"):
            results = ocr.predict(arr)
            for res in results:
                rec_texts = res.get("rec_texts") if isinstance(res, dict) else getattr(res, "rec_texts", None)
                if rec_texts:
                    lines.extend(str(t) for t in rec_texts)
        else:
            results = ocr.ocr(arr, cls=True)
            for block in results or []:
                for entry in block or []:
                    if len(entry) >= 2 and entry[1]:
                        lines.append(str(entry[1][0]))

        sections.append(f"--- PAGE {page_num} ---\n" + "\n".join(lines))

    return "\n\n".join(sections)


def _image_to_data_url(img: Image.Image) -> str:
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    encoded = base64.b64encode(buf.getvalue()).decode("ascii")
    return f"data:image/png;base64,{encoded}"


def extract_invoice(
    data: bytes,
    filename: str,
    content_type: str | None,
    method: ExtractionMethod,
) -> InvoiceExtraction:
    pages = load_pages(data, filename, content_type)
    if not pages:
        raise ValueError("Document contains no pages.")

    client, model = _get_llm_client()

    if method == "ocr":
        ocr_text = _run_paddle_ocr(pages)
        user_content: str | list[dict] = (
            "Extract the invoice fields from this OCR text:\n\n" + ocr_text
        )
    else:
        user_content = [
            {
                "type": "text",
                "text": "Extract the invoice fields from these document page images (ordered from page 1).",
            }
        ]
        for page_num, img in enumerate(pages, start=1):
            user_content.append({"type": "text", "text": f"Page {page_num}:"})
            user_content.append(
                {
                    "type": "image_url",
                    "image_url": {"url": _image_to_data_url(img)},
                }
            )

    completion = client.beta.chat.completions.parse(
        model=model,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_content},
        ],
        response_format=InvoiceExtraction,
        temperature=0,
    )

    parsed = completion.choices[0].message.parsed
    if parsed is None:
        raise RuntimeError("LLM returned no structured output.")
    return parsed
