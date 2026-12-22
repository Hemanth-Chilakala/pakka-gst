"""Shared contract. Change only through the orchestrator (see SPEC.md, section 6)."""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Protocol, Sequence, runtime_checkable

from PIL.Image import Image

GST_FIELDS = (
    "supplier_name", "supplier_gstin", "buyer_gstin", "invoice_no", "invoice_date",
    "place_of_supply", "taxable_value", "cgst", "sgst", "igst", "total", "amount_in_words",
)


class Status(str, Enum):
    ACCEPT = "accept"
    REVIEW = "review"
    ABSTAIN = "abstain"


@dataclass
class Token:
    text: str
    logprob: float
    topk: list[tuple[str, float]] = field(default_factory=list)


@dataclass
class Generation:
    text: str
    tokens: list[Token]
    prompt_tokens: int
    seconds: float
    cache_key: str


class MissingGeneration(LookupError):
    """Raised by the replay reader on a cache miss, after it has queued the request."""


@runtime_checkable
class Reader(Protocol):
    def generate(self, images: Sequence[Image], prompt: str, *,
                 max_new_tokens: int = 512, topk: int = 5) -> Generation: ...


@dataclass
class FieldResult:
    name: str
    value: str | None
    status: Status
    trust: float
    reasons: list[str] = field(default_factory=list)
    signals: dict[str, float] = field(default_factory=dict)
    box: tuple[int, int, int, int] | None = None


@dataclass
class DocResult:
    doc_id: str
    fields: list[FieldResult]
    flags: list[str] = field(default_factory=list)
    calls: int = 0
    tokens: int = 0
    seconds: float = 0.0
