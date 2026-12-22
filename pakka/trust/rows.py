"""One row per requested field: every reading, every raw signal, every reason not to trust it. No decision yet."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Iterable

from ..types import RuleOutcome


@dataclass
class View:
    """What we knew at one moment: before the crop re-read, or after it."""
    value: str | None = None
    signals: dict[str, float] = field(default_factory=dict)
    blocks: dict[str, list[str]] = field(default_factory=dict)     # signal group -> why this can never be accepted
    rules: dict[str, RuleOutcome] = field(default_factory=dict)
    notes: list[str] = field(default_factory=list)                 # plain-language doubts, most important first


@dataclass
class FieldRow:
    doc_id: str
    name: str
    kind: str                      # gstin, amount, date, name, id, state, words, text
    before: View
    after: View
    abstained: bool = False
    error: str | None = None
    read_a: str | None = None
    read_b: str | None = None
    read_crop: str | None = None
    doubtful: bool = False
    suggestion: str | None = None
    competing: list[str] = field(default_factory=list)
    box: tuple[int, int, int, int] | None = None
    cluster: str | None = None     # rows that are not independent share this: the base bill, or the document
    safe: bool | None = None       # truth, set by the benchmark: is it safe to export `after.value`?
    safe_before: bool | None = None                                # the same for `before.value`

    def to_json(self) -> dict:
        d = asdict(self)
        for v in ("before", "after"):
            d[v]["rules"] = {k: RuleOutcome(o).value for k, o in d[v]["rules"].items()}
        return d

    @classmethod
    def from_json(cls, d: dict) -> "FieldRow":
        d = dict(d)
        for v in ("before", "after"):
            view = dict(d[v])
            view["rules"] = {k: RuleOutcome(o) for k, o in view["rules"].items()}
            d[v] = View(**view)
        if d.get("box"):
            d["box"] = tuple(d["box"])
        return cls(**d)


def to_table(rows: Iterable[FieldRow], stage: str = "after") -> list[dict]:
    """Flat dictionaries for pandas or CSV: identity, readings, truth, blocks and one column per raw signal."""
    out = []
    for r in rows:
        v: View = getattr(r, stage)
        out.append(dict(doc_id=r.doc_id, cluster=r.cluster or r.doc_id, field=r.name, kind=r.kind, value=v.value,
                        read_a=r.read_a, read_b=r.read_b, read_crop=r.read_crop, abstained=r.abstained, error=r.error,
                        doubtful=r.doubtful, safe=r.safe if stage == "after" else r.safe_before,
                        blocked="+".join(sorted(v.blocks)), **{f"s_{k}": x for k, x in v.signals.items()}))
    return out
