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


class RuleOutcome(str, Enum):
    PASS = "pass"
    FAIL = "fail"
    NOT_APPLICABLE = "not_applicable"
    UNAVAILABLE = "unavailable"   # an input the rule needs was not read


@dataclass
class Token:
    text: str
    logprob: float
    topk: list[tuple[str, float]] = field(default_factory=list)
    id: int | None = None


@dataclass
class Generation:
    text: str
    tokens: list[Token]
    prompt_tokens: int
    seconds: float
    cache_key: str
    truncated: bool = False       # stopped by max_new_tokens, not by an end token
    backend: str = ""             # e.g. "transformers-cpu"
    dtype: str = ""               # e.g. "bf16"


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
    # Audit trail: enough to show whether each step helped or harmed.
    read_a: str | None = None         # value from the schema read, never overwritten
    read_b: str | None = None         # value from the second, different read
    read_crop: str | None = None      # value from the crop re-read, if one was made
    status_before_crop: Status | None = None
    suggestion: str | None = None     # rule-consistent alternative, shown to the reviewer only
    competing: list[str] = field(default_factory=list)   # other plausible values near other labels
    rules: dict[str, RuleOutcome] = field(default_factory=dict)
    error: str | None = None          # "malformed_json", "missing_key", "truncated", ...


@dataclass
class DocResult:
    doc_id: str
    fields: list[FieldResult]
    flags: list[str] = field(default_factory=list)
    calls: int = 0
    tokens: int = 0
    seconds: float = 0.0
    certified: bool = False         # the policy is certified and the page was examined exactly as in the measurement (`Policy.setup`)
