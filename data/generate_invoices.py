"""Generate 40 synthetic invoice PDFs, matching ground-truth JSONs, and data/errors.json."""

from __future__ import annotations

import json
import random
from datetime import date, timedelta
from pathlib import Path
from typing import Any

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, LETTER
from reportlab.pdfgen import canvas

BASE_DIR = Path(__file__).resolve().parent
INVOICES_DIR = BASE_DIR / "invoices"
GROUND_TRUTH_DIR = BASE_DIR / "ground-truth"
ERRORS_PATH = BASE_DIR / "errors.json"

TOTAL_INVOICES = 40
SEED = 42

SUPPLIERS = [
    ("Northwind Cloud Services", "210 Market St, San Francisco, CA"),
    ("Atelier Lumiere SAS", "14 Rue de Rivoli, Paris"),
    ("Kestrel Logistics Ltd", "88 Bishopsgate, London"),
    ("Vektor Hardware GmbH", "Friedrichstrasse 95, Berlin"),
    ("BluePeak Consulting LLC", "401 Congress Ave, Austin, TX"),
    ("Solstice Design Studio", "742 Evergreen Terrace, Portland, OR"),
    ("Harborline Print Co.", "19 Dockside Rd, Boston, MA"),
    ("Meridian Data Systems", "55 King St W, Toronto"),
]

CLIENTS = [
    ("Acme Manufacturing Inc.", "100 Industrial Pkwy, Chicago, IL"),
    ("Veridian Retail Group", "22 Oxford St, London"),
    ("Helios Energy Corp.", "850 Main St, Denver, CO"),
    ("Boreal BioLabs", "300 Rene-Levesque Blvd, Montreal"),
    ("Cinder Media GmbH", "Torstrasse 40, Berlin"),
    ("Orchid Hospitality", "5 Rue du Faubourg, Lyon"),
    ("Cobalt Robotics", "1200 Innovation Dr, Seattle, WA"),
    ("Tamarind Foods Ltd", "75 Queen St, Manchester"),
]

ITEM_DESCRIPTIONS = [
    "Cloud Hosting (Monthly)",
    "API Usage Tier",
    "Software License",
    "Data Migration Service",
    "Security Audit",
    "UI/UX Consultation",
    "Support & Maintenance",
    "Hardware Module",
    "Express Freight",
    "Document Digitization",
]

CURRENCIES = {
    "USD": "$",
    "EUR": "€",
    "GBP": "£",
}

TAX_RATES = [0.0, 0.05, 0.08, 0.10, 0.15, 0.20]

PALETTES = [
    (colors.HexColor("#1E3A5F"), colors.HexColor("#EEF3F8")),
    (colors.HexColor("#1F5F5B"), colors.HexColor("#EDF6F5")),
    (colors.HexColor("#4A2C5A"), colors.HexColor("#F5F0F7")),
    (colors.HexColor("#7A2E2E"), colors.HexColor("#FBF1F1")),
    (colors.HexColor("#2D3748"), colors.HexColor("#F3F4F6")),
]

FONT_SETS = [
    ("Helvetica", "Helvetica-Bold"),
    ("Times-Roman", "Times-Bold"),
    ("Courier", "Courier-Bold"),
]

DATE_FORMATS = [
    "%Y-%m-%d",
    "%d/%m/%Y",
    "%m/%d/%Y",
    "%b %d, %Y",
]

# Fixed error specs applied to 8 deterministic invoice indices (1-based).
ERROR_SPECS: dict[int, tuple[str, str]] = {
    4: ("missing_field", "Missing invoice_number"),
    9: ("missing_field", "Missing due_date"),
    14: ("missing_field", "Missing client"),
    19: ("total_mismatch", "Total does not equal subtotal + tax (+47.50)"),
    23: ("missing_field", "Missing currency"),
    28: ("date_inconsistency", "due_date is earlier than issue_date"),
    33: ("missing_field", "Missing tax"),
    38: ("total_mismatch", "Total does not equal subtotal + tax (-23.00)"),
}


def fmt_money(value: float | None, currency: str | None) -> str:
    if value is None:
        return ""
    symbol = CURRENCIES.get(currency, "") if currency else ""
    if symbol:
        return f"{symbol}{value:,.2f}"
    return f"{value:,.2f}"


def fmt_date(iso_date: str | None, pattern: str) -> str:
    if iso_date is None:
        return ""
    return date.fromisoformat(iso_date).strftime(pattern)


def make_invoice(index: int, rng: random.Random) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any] | None]:
    supplier_name, supplier_addr = rng.choice(SUPPLIERS)
    client_name, client_addr = rng.choice(CLIENTS)
    currency = rng.choice(list(CURRENCIES.keys()))
    tax_rate = rng.choice([r for r in TAX_RATES if r > 0])

    issue_dt = date(2025, 1, 1) + timedelta(days=rng.randint(0, 330))
    due_dt = issue_dt + timedelta(days=rng.choice([14, 21, 30, 45, 60]))

    item_count = rng.randint(2, 5)
    chosen_descs = rng.sample(ITEM_DESCRIPTIONS, k=item_count)
    items = []
    for desc in chosen_descs:
        qty = rng.randint(1, 8)
        unit_price = round(rng.uniform(35.0, 450.0), 2)
        line_total = round(qty * unit_price, 2)
        items.append(
            {
                "description": desc,
                "qty": qty,
                "unit_price": unit_price,
                "line_total": line_total,
            }
        )

    subtotal = round(sum(item["line_total"] for item in items), 2)
    tax = round(subtotal * tax_rate, 2)
    total = round(subtotal + tax, 2)

    prefix = rng.choice(["INV", "FAC", "DM", "BILL"])
    invoice_number = f"{prefix}-{issue_dt.year}-{index:04d}"

    record: dict[str, Any] = {
        "invoice_number": invoice_number,
        "supplier": supplier_name,
        "client": client_name,
        "issue_date": issue_dt.isoformat(),
        "due_date": due_dt.isoformat(),
        "subtotal": subtotal,
        "tax": tax,
        "total": total,
        "currency": currency,
    }

    error_entry: dict[str, Any] | None = None
    if index in ERROR_SPECS:
        error_type, description = ERROR_SPECS[index]
        if index == 4:
            record["invoice_number"] = None
        elif index == 9:
            record["due_date"] = None
        elif index == 14:
            record["client"] = None
            client_addr = ""
        elif index == 19:
            record["total"] = round(total + 47.50, 2)
        elif index == 23:
            record["currency"] = None
        elif index == 28:
            record["due_date"] = (issue_dt - timedelta(days=rng.randint(7, 25))).isoformat()
        elif index == 33:
            record["tax"] = None
        elif index == 38:
            record["total"] = round(max(0.0, total - 23.00), 2)

        error_entry = {
            "file": f"invoice_{index:03d}.pdf",
            "ground_truth": f"invoice_{index:03d}.json",
            "invoice_number": record["invoice_number"],
            "error_type": error_type,
            "description": description,
        }

    meta = {
        "supplier_addr": supplier_addr,
        "client_addr": client_addr,
        "items": items,
        "tax_rate": tax_rate,
        "layout": ["classic", "sidebar", "minimal", "boxed"][(index - 1) % 4],
        "palette": rng.choice(PALETTES),
        "fonts": rng.choice(FONT_SETS),
        "date_fmt": rng.choice(DATE_FORMATS),
        "page_size": rng.choice([A4, LETTER]),
    }

    return record, meta, error_entry


def draw_items_table(
    c: canvas.Canvas,
    x: float,
    y: float,
    width: float,
    items: list[dict[str, Any]],
    currency: str | None,
    font: str,
    font_bold: str,
    accent: colors.Color,
    tint: colors.Color,
    style: str,
) -> float:
    row_h = 22
    col_desc = x + 6
    col_qty = x + width * 0.56
    col_unit = x + width * 0.72
    col_amt = x + width - 6

    if style in ("classic", "sidebar", "boxed"):
        c.setFillColor(accent)
        c.rect(x, y - row_h, width, row_h, fill=1, stroke=0)
        c.setFillColor(colors.white)
    else:
        c.setStrokeColor(accent)
        c.setLineWidth(1)
        c.line(x, y - row_h, x + width, y - row_h)
        c.setFillColor(accent)

    c.setFont(font_bold, 9)
    c.drawString(col_desc, y - 15, "Description")
    c.drawRightString(col_qty, y - 15, "Qty")
    c.drawRightString(col_unit, y - 15, "Unit Price")
    c.drawRightString(col_amt, y - 15, "Amount")
    y -= row_h

    c.setFont(font, 9)
    for i, item in enumerate(items):
        if style == "boxed" and i % 2 == 1:
            c.setFillColor(tint)
            c.rect(x, y - row_h, width, row_h, fill=1, stroke=0)
        c.setFillColor(colors.black)
        c.drawString(col_desc, y - 15, item["description"])
        c.drawRightString(col_qty, y - 15, str(item["qty"]))
        c.drawRightString(col_unit, y - 15, fmt_money(item["unit_price"], currency))
        c.drawRightString(col_amt, y - 15, fmt_money(item["line_total"], currency))

        c.setStrokeColor(colors.HexColor("#D1D5DB"))
        c.setLineWidth(0.5)
        c.line(x, y - row_h, x + width, y - row_h)
        y -= row_h

    return y


def draw_totals(
    c: canvas.Canvas,
    x_right: float,
    y: float,
    box_width: float,
    rec: dict[str, Any],
    tax_rate: float,
    font: str,
    font_bold: str,
    accent: colors.Color,
    tint: colors.Color,
    boxed: bool = False,
) -> None:
    x_left = x_right - box_width
    cur = rec["currency"]
    lines = [("Subtotal", fmt_money(rec["subtotal"], cur))]
    if rec["tax"] is not None:
        lines.append((f"Tax ({int(tax_rate * 100)}%)", fmt_money(rec["tax"], cur)))

    if boxed:
        total_h = 20 * len(lines) + 28
        c.setFillColor(tint)
        c.setStrokeColor(accent)
        c.setLineWidth(0.8)
        c.rect(x_left - 8, y - total_h + 12, box_width + 8, total_h, fill=1, stroke=1)

    c.setFont(font, 10)
    c.setFillColor(colors.black)
    for label, val in lines:
        c.drawString(x_left, y, label)
        c.drawRightString(x_right, y, val)
        y -= 18

    c.setStrokeColor(accent)
    c.setLineWidth(1.2)
    c.line(x_left, y + 10, x_right, y + 10)
    y -= 6

    c.setFont(font_bold, 12)
    c.setFillColor(accent)
    c.drawString(x_left, y, "TOTAL")
    c.drawRightString(x_right, y, fmt_money(rec["total"], cur))


def render_pdf(pdf_path: Path, rec: dict[str, Any], meta: dict[str, Any]) -> None:
    page_w, page_h = meta["page_size"]
    accent, tint = meta["palette"]
    font, font_bold = meta["fonts"]
    date_fmt = meta["date_fmt"]
    layout = meta["layout"]
    cur = rec["currency"]

    c = canvas.Canvas(str(pdf_path), pagesize=(page_w, page_h))
    margin = 46

    if layout == "classic":
        c.setFillColor(accent)
        c.rect(0, page_h - 95, page_w, 95, fill=1, stroke=0)
        c.setFillColor(colors.white)
        c.setFont(font_bold, 18)
        c.drawString(margin, page_h - 45, rec["supplier"])
        c.setFont(font, 9)
        c.drawString(margin, page_h - 64, meta["supplier_addr"])
        c.setFont(font_bold, 22)
        c.drawRightString(page_w - margin, page_h - 45, "INVOICE")
        if rec["invoice_number"] is not None:
            c.setFont(font, 10)
            c.drawRightString(page_w - margin, page_h - 66, f"No. {rec['invoice_number']}")

        y = page_h - 135
        c.setFillColor(colors.black)
        if rec["client"] is not None:
            c.setFont(font_bold, 9)
            c.drawString(margin, y, "BILL TO")
            c.setFont(font_bold, 11)
            c.drawString(margin, y - 16, rec["client"])
            c.setFont(font, 9)
            c.drawString(margin, y - 30, meta["client_addr"])

        rx = page_w - margin - 180
        c.setFont(font, 9)
        c.drawString(rx, y, f"Issue Date: {fmt_date(rec['issue_date'], date_fmt)}")
        if rec["due_date"] is not None:
            c.drawString(rx, y - 15, f"Due Date: {fmt_date(rec['due_date'], date_fmt)}")
        if cur is not None:
            c.drawString(rx, y - 30, f"Currency: {cur}")

        y = draw_items_table(c, margin, y - 70, page_w - 2 * margin, meta["items"], cur, font, font_bold, accent, tint, layout)
        draw_totals(c, page_w - margin, y - 28, 190, rec, meta["tax_rate"], font, font_bold, accent, tint)

    elif layout == "sidebar":
        side_w = 175
        c.setFillColor(accent)
        c.rect(0, 0, side_w, page_h, fill=1, stroke=0)

        c.setFillColor(colors.white)
        c.setFont(font_bold, 15)
        c.drawString(22, page_h - 55, "INVOICE")
        c.setFont(font_bold, 10)
        c.drawString(22, page_h - 95, "FROM")
        c.setFont(font, 9)
        c.drawString(22, page_h - 112, rec["supplier"][:26])
        c.drawString(22, page_h - 126, meta["supplier_addr"][:26])

        sy = page_h - 180
        if rec["invoice_number"] is not None:
            c.setFont(font_bold, 9)
            c.drawString(22, sy, "INVOICE #")
            c.setFont(font, 9)
            c.drawString(22, sy - 14, rec["invoice_number"])
            sy -= 38

        c.setFont(font_bold, 9)
        c.drawString(22, sy, "ISSUE DATE")
        c.setFont(font, 9)
        c.drawString(22, sy - 14, fmt_date(rec["issue_date"], date_fmt))
        sy -= 38

        if rec["due_date"] is not None:
            c.setFont(font_bold, 9)
            c.drawString(22, sy, "DUE DATE")
            c.setFont(font, 9)
            c.drawString(22, sy - 14, fmt_date(rec["due_date"], date_fmt))
            sy -= 38

        if cur is not None:
            c.setFont(font_bold, 9)
            c.drawString(22, sy, "CURRENCY")
            c.setFont(font, 9)
            c.drawString(22, sy - 14, cur)

        mx = side_w + 30
        mw = page_w - mx - margin
        y = page_h - 70
        c.setFillColor(colors.black)
        if rec["client"] is not None:
            c.setFont(font_bold, 9)
            c.setFillColor(accent)
            c.drawString(mx, y, "BILLED TO")
            c.setFillColor(colors.black)
            c.setFont(font_bold, 12)
            c.drawString(mx, y - 18, rec["client"])
            c.setFont(font, 9)
            c.drawString(mx, y - 32, meta["client_addr"])

        y = draw_items_table(c, mx, y - 75, mw, meta["items"], cur, font, font_bold, accent, tint, layout)
        draw_totals(c, mx + mw, y - 30, 185, rec, meta["tax_rate"], font, font_bold, accent, tint, boxed=True)

    elif layout == "minimal":
        y = page_h - 60
        c.setFillColor(colors.black)
        c.setFont(font_bold, 24)
        c.drawString(margin, y, "Invoice")
        if rec["invoice_number"] is not None:
            c.setFont(font, 11)
            c.drawRightString(page_w - margin, y + 4, rec["invoice_number"])

        c.setStrokeColor(accent)
        c.setLineWidth(1.5)
        c.line(margin, y - 12, page_w - margin, y - 12)

        y -= 42
        c.setFont(font_bold, 9)
        c.drawString(margin, y, "Supplier")
        c.setFont(font, 10)
        c.drawString(margin, y - 15, rec["supplier"])
        c.setFont(font, 8.5)
        c.drawString(margin, y - 28, meta["supplier_addr"])

        mid_x = page_w * 0.45
        if rec["client"] is not None:
            c.setFont(font_bold, 9)
            c.drawString(mid_x, y, "Client")
            c.setFont(font, 10)
            c.drawString(mid_x, y - 15, rec["client"])
            c.setFont(font, 8.5)
            c.drawString(mid_x, y - 28, meta["client_addr"])

        y -= 56
        meta_parts = [f"Issued: {fmt_date(rec['issue_date'], date_fmt)}"]
        if rec["due_date"] is not None:
            meta_parts.append(f"Due: {fmt_date(rec['due_date'], date_fmt)}")
        if cur is not None:
            meta_parts.append(f"Currency: {cur}")
        c.setFont(font, 9)
        c.drawString(margin, y, "    |    ".join(meta_parts))

        y = draw_items_table(c, margin, y - 26, page_w - 2 * margin, meta["items"], cur, font, font_bold, accent, tint, layout)
        draw_totals(c, page_w - margin, y - 30, 185, rec, meta["tax_rate"], font, font_bold, accent, tint)

    else:  # boxed
        y = page_h - 55
        c.setFillColor(accent)
        c.setFont(font_bold, 20)
        c.drawString(margin, y, rec["supplier"])
        c.setFont(font, 9)
        c.setFillColor(colors.black)
        c.drawString(margin, y - 16, meta["supplier_addr"])
        c.setFillColor(accent)
        c.setFont(font_bold, 18)
        c.drawRightString(page_w - margin, y, "INVOICE")

        y -= 48
        box_h = 38
        total_w = page_w - 2 * margin
        cells = [
            ("INVOICE NO.", rec["invoice_number"] or ""),
            ("ISSUE DATE", fmt_date(rec["issue_date"], date_fmt)),
            ("DUE DATE", fmt_date(rec["due_date"], date_fmt)),
            ("CURRENCY", cur or ""),
        ]
        cell_w = total_w / len(cells)
        for i, (label, val) in enumerate(cells):
            cx = margin + i * cell_w
            c.setFillColor(tint)
            c.setStrokeColor(accent)
            c.setLineWidth(0.7)
            c.rect(cx, y - box_h, cell_w, box_h, fill=1, stroke=1)
            c.setFillColor(accent)
            c.setFont(font_bold, 7.5)
            c.drawString(cx + 8, y - 13, label)
            c.setFillColor(colors.black)
            c.setFont(font, 9)
            c.drawString(cx + 8, y - 28, val)

        y -= box_h + 20
        if rec["client"] is not None:
            c.setStrokeColor(colors.HexColor("#CBD5E1"))
            c.rect(margin, y - 48, total_w * 0.55, 48, fill=0, stroke=1)
            c.setFont(font_bold, 8)
            c.setFillColor(accent)
            c.drawString(margin + 10, y - 14, "CLIENT")
            c.setFillColor(colors.black)
            c.setFont(font_bold, 10)
            c.drawString(margin + 10, y - 28, rec["client"])
            c.setFont(font, 8.5)
            c.drawString(margin + 10, y - 40, meta["client_addr"])

        y = draw_items_table(c, margin, y - 72, total_w, meta["items"], cur, font, font_bold, accent, tint, layout)
        draw_totals(c, page_w - margin, y - 28, 190, rec, meta["tax_rate"], font, font_bold, accent, tint, boxed=True)

    c.setFont(font, 8)
    c.setFillColor(colors.HexColor("#6B7280"))
    c.drawCentredString(page_w / 2, 28, f"Thank you for your business — {rec['supplier']}")
    c.save()


def main() -> None:
    INVOICES_DIR.mkdir(parents=True, exist_ok=True)
    GROUND_TRUTH_DIR.mkdir(parents=True, exist_ok=True)

    rng = random.Random(SEED)
    errors: list[dict[str, Any]] = []

    for i in range(1, TOTAL_INVOICES + 1):
        record, meta, error_entry = make_invoice(i, rng)
        stem = f"invoice_{i:03d}"
        render_pdf(INVOICES_DIR / f"{stem}.pdf", record, meta)
        (GROUND_TRUTH_DIR / f"{stem}.json").write_text(
            json.dumps(record, indent=2) + "\n",
            encoding="utf-8",
        )
        if error_entry is not None:
            errors.append(error_entry)

    ERRORS_PATH.write_text(json.dumps(errors, indent=2) + "\n", encoding="utf-8")
    print(f"Generated {TOTAL_INVOICES} invoices in {INVOICES_DIR}")
    print(f"Generated {TOTAL_INVOICES} ground-truth files in {GROUND_TRUTH_DIR}")
    print(f"Wrote {len(errors)} error entries to {ERRORS_PATH}")


if __name__ == "__main__":
    main()
