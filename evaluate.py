"""Evaluate ocr and vision invoice extraction methods against ground truth."""

from __future__ import annotations

import argparse
import json
import re
import time
import urllib.error
import urllib.request
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parent
DATA_DIR = ROOT_DIR / "data"
INVOICES_DIR = DATA_DIR / "invoices"
GROUND_TRUTH_DIR = DATA_DIR / "ground-truth"
RESULTS_PATH = ROOT_DIR / "docs" / "results.md"

FIELDS = [
    "invoice_number",
    "supplier",
    "client",
    "issue_date",
    "due_date",
    "subtotal",
    "tax",
    "total",
    "currency",
]
DATE_FIELDS = {"issue_date", "due_date"}
NUMERIC_FIELDS = {"subtotal", "tax", "total"}
DATE_FORMATS = (
    "%Y-%m-%d",
    "%Y/%m/%d",
    "%d/%m/%Y",
    "%m/%d/%Y",
    "%d-%m-%Y",
    "%m-%d-%Y",
    "%b %d, %Y",
    "%B %d, %Y",
    "%d %b %Y",
    "%d %B %Y",
)
CURRENCY_SYMBOLS = {"$": "usd", "€": "eur", "£": "gbp"}


def normalize_date(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(text, fmt).date().isoformat()
        except ValueError:
            continue
    return text.lower()


def normalize_number(value: Any) -> float | None:
    if value is None:
        return None
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return round(float(value), 2)
    text = re.sub(r"[^\d.,-]", "", str(value).strip())
    if not text:
        return None
    if "," in text and "." in text:
        if text.rfind(",") > text.rfind("."):
            text = text.replace(".", "").replace(",", ".")
        else:
            text = text.replace(",", "")
    elif "," in text:
        parts = text.split(",")
        if len(parts) == 2 and len(parts[1]) == 2:
            text = text.replace(",", ".")
        else:
            text = text.replace(",", "")
    try:
        return round(float(text), 2)
    except ValueError:
        return None


def normalize_value(field: str, raw: Any) -> Any:
    if isinstance(raw, dict) and "value" in raw:
        raw = raw["value"]
    if raw is None:
        return None
    if field in DATE_FIELDS:
        return normalize_date(raw)
    if field in NUMERIC_FIELDS:
        return normalize_number(raw)
    text = " ".join(str(raw).strip().split()).lower()
    if not text:
        return None
    if field == "currency" and text in CURRENCY_SYMBOLS:
        return CURRENCY_SYMBOLS[text]
    return text


def values_match(field: str, gt_val: Any, pred_val: Any) -> bool:
    if gt_val is None or pred_val is None:
        return gt_val is None and pred_val is None
    if field in NUMERIC_FIELDS and isinstance(gt_val, float) and isinstance(pred_val, float):
        return abs(gt_val - pred_val) < 0.01
    return gt_val == pred_val


def count_pdf_pages(pdf_path: Path) -> int:
    try:
        from pypdf import PdfReader

        return max(1, len(PdfReader(str(pdf_path)).pages))
    except Exception:
        return 1


def post_extract(url: str, pdf_path: Path, method: str, timeout: float) -> dict[str, Any]:
    boundary = uuid.uuid4().hex
    pdf_bytes = pdf_path.read_bytes()

    body = bytearray()
    body.extend(f"--{boundary}\r\n".encode())
    body.extend(b'Content-Disposition: form-data; name="method"\r\n\r\n')
    body.extend(f"{method}\r\n".encode())

    body.extend(f"--{boundary}\r\n".encode())
    body.extend(
        f'Content-Disposition: form-data; name="file"; filename="{pdf_path.name}"\r\n'.encode()
    )
    body.extend(b"Content-Type: application/pdf\r\n\r\n")
    body.extend(pdf_bytes)
    body.extend(f"\r\n--{boundary}--\r\n".encode())

    req = urllib.request.Request(
        url,
        data=bytes(body),
        headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def prf1(tp: int, fp: int, fn: int) -> tuple[float, float, float]:
    precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    f1 = 2 * precision * recall / (precision + recall) if (precision + recall) > 0 else 0.0
    return precision, recall, f1


def evaluate_method(
    url: str,
    invoices: list[Path],
    method: str,
    timeout: float,
) -> dict[str, Any]:
    counts = {f: {"tp": 0, "fp": 0, "fn": 0} for f in FIELDS}
    total_pages = 0
    total_seconds = 0.0
    docs_with_error = 0

    for idx, pdf_path in enumerate(invoices, start=1):
        gt_path = GROUND_TRUTH_DIR / f"{pdf_path.stem}.json"
        gt = json.loads(gt_path.read_text(encoding="utf-8"))
        pages = count_pdf_pages(pdf_path)
        total_pages += pages

        start = time.perf_counter()
        try:
            pred = post_extract(url, pdf_path, method, timeout)
            failed = False
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
            print(f"[{method}] {idx}/{len(invoices)} {pdf_path.name}: ERROR {exc}")
            pred = {}
            failed = True
        elapsed = time.perf_counter() - start
        total_seconds += elapsed

        doc_has_error = failed
        for field in FIELDS:
            gt_val = normalize_value(field, gt.get(field))
            pred_val = normalize_value(field, pred.get(field)) if not failed else None

            if gt_val is None and pred_val is None:
                continue
            if values_match(field, gt_val, pred_val):
                counts[field]["tp"] += 1
            elif gt_val is None and pred_val is not None:
                counts[field]["fp"] += 1
                doc_has_error = True
            elif gt_val is not None and pred_val is None:
                counts[field]["fn"] += 1
                doc_has_error = True
            else:
                counts[field]["fp"] += 1
                counts[field]["fn"] += 1
                doc_has_error = True

        if doc_has_error:
            docs_with_error += 1
        if not failed:
            status = "ERR" if doc_has_error else "OK"
            print(f"[{method}] {idx}/{len(invoices)} {pdf_path.name}: {status} ({elapsed:.2f}s)")

    per_field = {}
    for field in FIELDS:
        c = counts[field]
        p, r, f1 = prf1(c["tp"], c["fp"], c["fn"])
        per_field[field] = {"precision": p, "recall": r, "f1": f1, **c}

    macro_p = sum(per_field[f]["precision"] for f in FIELDS) / len(FIELDS)
    macro_r = sum(per_field[f]["recall"] for f in FIELDS) / len(FIELDS)
    macro_f1 = sum(per_field[f]["f1"] for f in FIELDS) / len(FIELDS)
    sec_per_page = total_seconds / total_pages if total_pages > 0 else 0.0
    error_pct = (docs_with_error / len(invoices) * 100.0) if invoices else 0.0

    return {
        "method": method,
        "documents": len(invoices),
        "pages": total_pages,
        "seconds_per_page": sec_per_page,
        "error_pct": error_pct,
        "macro_precision": macro_p,
        "macro_recall": macro_r,
        "macro_f1": macro_f1,
        "per_field": per_field,
    }


def render_markdown(url: str, doc_count: int, results: list[dict[str, Any]]) -> str:
    lines = [
        "# Evaluation Results",
        "",
        f"- **Date:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        f"- **Endpoint:** `{url}`",
        f"- **Documents:** {doc_count}",
        "",
        "## Summary",
        "",
        "| Method | Macro Precision | Macro Recall | Macro F1 | Seconds / Page | Docs with Error (%) |",
        "| --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for r in results:
        lines.append(
            f"| `{r['method']}` | {r['macro_precision']:.3f} | {r['macro_recall']:.3f} | "
            f"{r['macro_f1']:.3f} | {r['seconds_per_page']:.2f} | {r['error_pct']:.1f}% |"
        )

    for r in results:
        lines.extend(
            [
                "",
                f"## Per-Field Metrics: `{r['method']}`",
                "",
                "| Field | Precision | Recall | F1 | TP | FP | FN |",
                "| --- | ---: | ---: | ---: | ---: | ---: | ---: |",
            ]
        )
        for field in FIELDS:
            m = r["per_field"][field]
            lines.append(
                f"| `{field}` | {m['precision']:.3f} | {m['recall']:.3f} | {m['f1']:.3f} | "
                f"{m['tp']} | {m['fp']} | {m['fn']} |"
            )

    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate ocr and vision invoice extraction.")
    parser.add_argument("--url", default="http://127.0.0.1:8000/extract", help="Extract endpoint URL")
    parser.add_argument("--timeout", type=float, default=120.0, help="Per-request timeout in seconds")
    parser.add_argument("--limit", type=int, default=0, help="Optional max number of invoices (0 = all)")
    args = parser.parse_args()

    invoices = sorted(INVOICES_DIR.glob("*.pdf"))
    if args.limit > 0:
        invoices = invoices[: args.limit]
    if not invoices:
        raise SystemExit(f"No invoice PDFs found in {INVOICES_DIR}")

    results = [evaluate_method(args.url, invoices, method, args.timeout) for method in ("ocr", "vision")]

    RESULTS_PATH.parent.mkdir(parents=True, exist_ok=True)
    RESULTS_PATH.write_text(render_markdown(args.url, len(invoices), results), encoding="utf-8")
    print(f"Saved evaluation results to {RESULTS_PATH}")


if __name__ == "__main__":
    main()
