"""Truth and pipeline evidence side by side, one row per requested field or question. Nothing is ever dropped."""
from __future__ import annotations

from dataclasses import dataclass, field, replace

import numpy as np

from pakka.trust import FieldRow, View

from .truth import Page, right

OTHER_ROWS = ("open_rows", "kept_rows", "open_kept_rows")     # the same page run with another setting, see evidence.py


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
    failed: dict[str, np.ndarray] = field(default_factory=dict)      # reading -> cut-off, malformed or missing output
    kept: "Frame | None" = None           # the same pages when a crop re-read may not replace a value, where that differs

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

    def strict_rows(self) -> list[FieldRow]:
        """The same rows, labelled by the strict definition: a field that is not legible is never safe."""
        return [r if ok else replace(r, safe=False, safe_before=False) for r, ok in zip(self.rows, self.legible)]


def _missing(page: Page, name: str) -> FieldRow:
    """The pipeline returned nothing for a requested field: it goes to a person, and it stays in every denominator."""
    empty = lambda: View(blocks={"output": ["No answer for this field."]})
    return FieldRow(page.doc_id, name, "text", empty(), empty(), error="missing_key")


def build(dataset: str, k: int, pages: list[Page], docs: dict[str, dict], cost: dict | None = None) -> Frame:
    rows, page_of, names, truth, native, native_failed = [], [], [], [], [], []
    ran = all("native" in docs[p.doc_id] for p in pages if p.role == "test")
    for i, p in enumerate(pages):
        d = docs[p.doc_id]
        got = {r["name"]: r for r in d["rows"]}
        for name, t in p.fields.items():
            row = FieldRow.from_json(got[name]) if name in got else _missing(p, name)
            row.cluster = p.group
            usable = row.error is None                 # a cut-off or malformed answer is a model failure, even if a value could be rescued
            ok = lambda v: right(dataset, name, t, v)
            good = t["present"] and t["valid"]          # the headline definition; the strict one also needs t["legible"], see `strict_rows`
            row.safe, row.safe_before = usable and ok(row.after.value) and good, usable and ok(row.before.value) and good
            rows.append(row), page_of.append(i), names.append(name), truth.append(t)
            native.append(d.get("native", {}).get(name))
            native_failed.append(name in d.get("native_failed", ()))
    read = {k: [getattr(r, k).value if r.error is None else None for r in rows] for k in ("before", "after")}
    read["native"] = [None if bad else v for v, bad in zip(native, native_failed)]
    failed = {k: np.array([r.error is not None for r in rows], bool) for k in ("before", "after")} | {"native": np.array(native_failed, bool)}
    flag = lambda key: np.array([bool(t[key]) for t in truth], bool)
    bare = lambda d: {k: v for k, v in d.items() if k not in OTHER_ROWS}
    kept = {i: bare(d) | {"rows": d.get("kept_rows", d["rows"])} | ({"open_rows": d.get("open_kept_rows", d["open_rows"])} if "open_rows" in d else {})
            for i, d in docs.items()} if any("kept_rows" in docs[p.doc_id] or "open_kept_rows" in docs[p.doc_id] for p in pages) else None
    undefended = {i: bare(d) | {"rows": d.get("open_rows", d["rows"])} for i, d in docs.items()} if any("open_rows" in docs[p.doc_id] for p in pages) else None
    return Frame(dataset, k, pages, rows, np.array(page_of, int), flag("present"), flag("legible"), flag("valid"), names,
                 {n: np.array([right(dataset, m, t, v) for m, t, v in zip(names, truth, vs)], bool) for n, vs in read.items()},
                 {n: np.array([v is not None for v in vs], bool) for n, vs in read.items()},
                 ran, cost or {}, [docs[p.doc_id].get("flags", []) for p in pages],
                 build(dataset, k, pages, undefended, cost) if undefended else None, failed, build(dataset, k, pages, kept, cost) if kept else None)


def split(f: Frame, role: str) -> Frame:
    keep = [i for i, p in enumerate(f.pages) if p.role == role]
    new = {old: i for i, old in enumerate(keep)}
    mask = np.isin(f.page_of, keep)
    return Frame(f.dataset, f.k, [f.pages[i] for i in keep], [r for r, m in zip(f.rows, mask) if m],
                 np.array([new[i] for i in f.page_of[mask]], int), f.present[mask], f.legible[mask], f.valid[mask],
                 [n for n, m in zip(f.names, mask) if m], {k: v[mask] for k, v in f.right.items()},
                 {k: v[mask] for k, v in f.has.items()}, f.native_ran, f.cost, [f.flags[i] for i in keep],
                 split(f.open, role) if f.open is not None else None, {k: v[mask] for k, v in f.failed.items()},
                 split(f.kept, role) if f.kept is not None else None)


@dataclass
class Output:
    """What one system did with every row of a frame."""
    system: str
    offered: np.ndarray      # it had a value that it was allowed to accept
    accept: np.ndarray
    abstain: np.ndarray      # it reported that there is no value to read
    right: np.ndarray        # the value matches what is printed (False without a value)
    safe: np.ndarray         # right, and the page does not contradict itself there: accepting anything else is a wrong accept
    p: np.ndarray            # trust, 0 to 1; nan without a value
    threshold: float | None = None
    certified: bool | None = None
    note: str = ""
    stages: tuple[str, ...] = ("page",)    # model calls it needs
    policy: object = None
    strict: np.ndarray | None = None       # safe, and the field is legible: the strict definition
    strict_certificate: object = None      # the same plan tested on calibrate with the strict definition

    def __post_init__(self):
        if self.strict is None:
            self.strict = self.safe

    @property
    def review(self) -> np.ndarray:
        return ~(self.accept | self.abstain)
