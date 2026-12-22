"""Truth and pipeline evidence side by side, one row per requested field or question. Nothing is ever dropped."""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from pakka.trust import FieldRow, View

from .truth import Page, right


@dataclass
class Frame:
    dataset: str
    k: int                       # most fields a page can have
    pages: list[Page]
    rows: list[FieldRow]
    page_of: np.ndarray          # row -> index in pages
    present: np.ndarray
    legible: np.ndarray
    valid: np.ndarray
    names: list[str]
    right: dict[str, np.ndarray]          # reading -> transcription_correct
    has: dict[str, np.ndarray]            # reading -> it gave a value
    native_ran: bool = False
    cost: dict[str, dict] = field(default_factory=dict)
    flags: list[list[str]] = field(default_factory=list)
    open: "Frame | None" = None           # the same pages with the injection defence switched off, where that was run

    def __len__(self) -> int:
        return len(self.rows)

    @property
    def group(self) -> np.ndarray:
        return np.array([self.pages[i].group for i in self.page_of])

    @property
    def role(self) -> np.ndarray:
        return np.array([self.pages[i].role for i in self.page_of])

    @property
    def condition(self) -> np.ndarray:
        return np.array([self.pages[i].condition for i in self.page_of])

    @property
    def exportable(self) -> np.ndarray:
        """Present, legible and without a known printed inconsistency."""
        return self.present & self.legible & self.valid


def _missing(page: Page, name: str) -> FieldRow:
    """The pipeline returned nothing for a requested field: it goes to a person, and it stays in every denominator."""
    empty = lambda: View(blocks={"output": ["No answer for this field."]})
    return FieldRow(page.doc_id, name, "text", empty(), empty(), error="missing_key")


def build(dataset: str, k: int, pages: list[Page], docs: dict[str, dict], cost: dict | None = None) -> Frame:
    rows, page_of, names, truth, native = [], [], [], [], []
    ran = all("native" in docs[p.doc_id] or "native_error" in docs[p.doc_id] for p in pages if p.role == "test")
    for i, p in enumerate(pages):
        d = docs[p.doc_id]
        got = {r["name"]: r for r in d["rows"]}
        for name, t in p.fields.items():
            row = FieldRow.from_json(got[name]) if name in got else _missing(p, name)
            row.cluster = p.group
            ok = lambda v: right(dataset, name, t, v)
            good = t["present"] and t["legible"] and t["valid"]
            row.safe, row.safe_before = ok(row.after.value) and good, ok(row.before.value) and good
            rows.append(row), page_of.append(i), names.append(name), truth.append(t)
            native.append((d.get("native") or {}).get(name))
    read = {"before": [r.before.value for r in rows], "after": [r.after.value for r in rows], "a": [r.read_a for r in rows],
            "native": native}
    flag = lambda key: np.array([bool(t[key]) for t in truth], bool)
    undefended = {i: {**{k: v for k, v in d.items() if k != "open_rows"}, "rows": d["open_rows"]}
                  for i, d in docs.items() if "open_rows" in d}
    return Frame(dataset, k, pages, rows, np.array(page_of, int), flag("present"), flag("legible"), flag("valid"), names,
                 {n: np.array([right(dataset, m, t, v) for m, t, v in zip(names, truth, vs)], bool) for n, vs in read.items()},
                 {n: np.array([v is not None for v in vs], bool) for n, vs in read.items()},
                 ran, cost or {}, [docs[p.doc_id].get("flags", []) for p in pages],
                 build(dataset, k, pages, docs | undefended) if undefended else None)


def split(f: Frame, role: str) -> Frame:
    keep = [i for i, p in enumerate(f.pages) if p.role == role]
    new = {old: i for i, old in enumerate(keep)}
    mask = np.isin(f.page_of, keep)
    return Frame(f.dataset, f.k, [f.pages[i] for i in keep], [r for r, m in zip(f.rows, mask) if m],
                 np.array([new[i] for i in f.page_of[mask]], int), f.present[mask], f.legible[mask], f.valid[mask],
                 [n for n, m in zip(f.names, mask) if m], {k: v[mask] for k, v in f.right.items()},
                 {k: v[mask] for k, v in f.has.items()}, f.native_ran, f.cost, [f.flags[i] for i in keep],
                 split(f.open, role) if f.open else None)


@dataclass
class Output:
    """What one system did with every row of a frame."""
    system: str
    offered: np.ndarray      # it had a value that it was allowed to accept
    accept: np.ndarray
    abstain: np.ndarray      # it reported that there is no value to read
    right: np.ndarray        # the value matches what is printed (False without a value)
    safe: np.ndarray         # right, and the field is exportable
    p: np.ndarray            # trust, 0 to 1; nan without a value
    threshold: float | None = None
    certified: bool | None = None
    note: str = ""
    stages: tuple[str, ...] = ("page",)    # model calls it needs
    policy: object = None

    @property
    def review(self) -> np.ndarray:
        return ~(self.accept | self.abstain)
