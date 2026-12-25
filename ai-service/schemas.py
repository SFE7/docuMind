from typing import Generic, Optional, TypeVar

from pydantic import BaseModel, Field

T = TypeVar("T")


class FieldValue(BaseModel, Generic[T]):
    value: Optional[T] = Field(
        default=None,
        description="Extracted value, or null if not present in the document.",
    )
    page: Optional[int] = Field(
        default=None,
        description="1-based page number where the value was found, or null if missing.",
    )


class InvoiceExtraction(BaseModel):
    invoice_number: FieldValue[str] = Field(default_factory=FieldValue)
    supplier: FieldValue[str] = Field(default_factory=FieldValue)
    client: FieldValue[str] = Field(default_factory=FieldValue)
    issue_date: FieldValue[str] = Field(
        default_factory=FieldValue,
        description="ISO date YYYY-MM-DD if determinable.",
    )
    due_date: FieldValue[str] = Field(
        default_factory=FieldValue,
        description="ISO date YYYY-MM-DD if determinable.",
    )
    subtotal: FieldValue[float] = Field(default_factory=FieldValue)
    tax: FieldValue[float] = Field(default_factory=FieldValue)
    total: FieldValue[float] = Field(default_factory=FieldValue)
    currency: FieldValue[str] = Field(
        default_factory=FieldValue,
        description="ISO 4217 currency code such as USD, EUR, GBP.",
    )


class ValidationIssue(BaseModel):
    code: str
    field: str
    message: str


class ExtractResponse(InvoiceExtraction):
    issues: list[ValidationIssue] = Field(default_factory=list)


class ChatRequest(BaseModel):
    document_id: str
    question: str


class Citation(BaseModel):
    page: int
    excerpt: str


class ChatResponse(BaseModel):
    answer: str
    citations: list[Citation] = Field(default_factory=list)
