from datetime import date
from typing import Optional

from schemas import InvoiceExtraction, ValidationIssue

REQUIRED_FIELDS = (
    "invoice_number",
    "supplier",
    "client",
    "issue_date",
    "due_date",
    "subtotal",
    "tax",
    "total",
    "currency",
)


def _is_missing(value: object) -> bool:
    if value is None:
        return True
    if isinstance(value, str) and not value.strip():
        return True
    return False


def _parse_iso_date(value: Optional[str]) -> Optional[date]:
    if not value:
        return None
    try:
        return date.fromisoformat(value.strip())
    except ValueError:
        return None


def run_checks(extraction: InvoiceExtraction) -> list[ValidationIssue]:
    issues: list[ValidationIssue] = []

    for field in REQUIRED_FIELDS:
        val = getattr(extraction, field).value
        if _is_missing(val):
            issues.append(
                ValidationIssue(
                    code="missing_field",
                    field=field,
                    message=f"Missing required field: {field}",
                )
            )

    subtotal = extraction.subtotal.value
    tax = extraction.tax.value
    total = extraction.total.value
    if subtotal is not None and tax is not None and total is not None:
        expected = round(subtotal + tax, 2)
        if abs(expected - total) > 0.01:
            issues.append(
                ValidationIssue(
                    code="total_mismatch",
                    field="total",
                    message=f"subtotal ({subtotal:.2f}) + tax ({tax:.2f}) = {expected:.2f} != total ({total:.2f})",
                )
            )

    issue_dt = _parse_iso_date(extraction.issue_date.value)
    due_dt = _parse_iso_date(extraction.due_date.value)
    if issue_dt is not None and due_dt is not None and due_dt < issue_dt:
        issues.append(
            ValidationIssue(
                code="due_date_before_issue_date",
                field="due_date",
                message=f"due_date ({due_dt.isoformat()}) is before issue_date ({issue_dt.isoformat()})",
            )
        )

    return issues
