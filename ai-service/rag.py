import io
import os

import psycopg
from pgvector.psycopg import register_vector
from pypdf import PdfReader

from extractor import _get_llm_client, _run_paddle_ocr, load_pages
from schemas import ChatResponse, Citation

CHUNK_SIZE = 800
CHUNK_OVERLAP = 150

CHAT_SYSTEM_PROMPT = (
    "You are a document Q&A assistant. Answer the user's question using ONLY the provided document excerpts. "
    "Cite the 1-based page number(s) in every answer using [Page N]. "
    "If the answer is not present in the provided excerpts, reply clearly that the information is not in the document."
)


def _get_db_url() -> str:
    url = os.getenv("DATABASE_URL")
    if not url:
        raise RuntimeError("DATABASE_URL is not set in environment or .env")
    return url


def _connect() -> psycopg.Connection:
    conn = psycopg.connect(_get_db_url(), autocommit=True)
    conn.execute("CREATE EXTENSION IF NOT EXISTS vector")
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS document_chunks (
            id SERIAL PRIMARY KEY,
            document_id TEXT NOT NULL,
            page INT NOT NULL,
            content TEXT NOT NULL,
            embedding vector NOT NULL
        )
        """
    )
    register_vector(conn)
    return conn


def _embed(texts: list[str]) -> list[list[float]]:
    client, _ = _get_llm_client()
    model = os.getenv("EMBEDDING_MODEL", "text-embedding-3-small")
    response = client.embeddings.create(model=model, input=texts)
    return [item.embedding for item in response.data]


def _extract_page_texts(data: bytes, filename: str, content_type: str | None) -> list[tuple[int, str]]:
    is_pdf = (
        (content_type and content_type.lower() == "application/pdf")
        or filename.lower().endswith(".pdf")
    )
    if is_pdf:
        reader = PdfReader(io.BytesIO(data))
        texts = [(i + 1, (page.extract_text() or "").strip()) for i, page in enumerate(reader.pages)]
        if any(text for _, text in texts):
            return texts

    pages = load_pages(data, filename, content_type)
    raw = _run_paddle_ocr(pages)
    sections = raw.split("--- PAGE ")
    result: list[tuple[int, str]] = []
    for section in sections:
        section = section.strip()
        if not section:
            continue
        header, _, body = section.partition(" ---")
        try:
            page_num = int(header.strip())
        except ValueError:
            continue
        if body.strip():
            result.append((page_num, body.strip()))
    return result


def _chunk_text(text: str, size: int = CHUNK_SIZE, overlap: int = CHUNK_OVERLAP) -> list[str]:
    text = " ".join(text.split())
    if not text:
        return []
    chunks: list[str] = []
    start = 0
    while start < len(text):
        end = start + size
        chunks.append(text[start:end])
        if end >= len(text):
            break
        start = end - overlap
    return chunks


def ingest_document(
    document_id: str,
    data: bytes,
    filename: str,
    content_type: str | None,
) -> dict[str, int | str]:
    page_texts = _extract_page_texts(data, filename, content_type)
    records: list[tuple[int, str]] = []
    for page_num, text in page_texts:
        for chunk in _chunk_text(text):
            records.append((page_num, chunk))

    if not records:
        raise ValueError("No readable text found in document.")

    embeddings = _embed([content for _, content in records])

    with _connect() as conn:
        conn.execute("DELETE FROM document_chunks WHERE document_id = %s", (document_id,))
        with conn.cursor() as cur:
            for (page_num, content), embedding in zip(records, embeddings):
                cur.execute(
                    """
                    INSERT INTO document_chunks (document_id, page, content, embedding)
                    VALUES (%s, %s, %s, %s)
                    """,
                    (document_id, page_num, content, embedding),
                )

    return {
        "document_id": document_id,
        "pages": len(page_texts),
        "chunks": len(records),
    }


def ask_question(document_id: str, question: str, top_k: int = 5) -> ChatResponse:
    query_embedding = _embed([question])[0]

    with _connect() as conn:
        rows = conn.execute(
            """
            SELECT page, content
            FROM document_chunks
            WHERE document_id = %s
            ORDER BY embedding <=> %s::vector
            LIMIT %s
            """,
            (document_id, query_embedding, top_k),
        ).fetchall()

    if not rows:
        return ChatResponse(
            answer="This information is not in the document.",
            citations=[],
        )

    context = "\n\n".join(f"[Page {page}]\n{content}" for page, content in rows)
    client, model = _get_llm_client()
    completion = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": CHAT_SYSTEM_PROMPT},
            {
                "role": "user",
                "content": f"Document excerpts:\n\n{context}\n\nQuestion: {question}",
            },
        ],
        temperature=0,
    )
    answer = (completion.choices[0].message.content or "").strip()
    citations = [Citation(page=page, excerpt=content[:200]) for page, content in rows]
    return ChatResponse(answer=answer, citations=citations)
