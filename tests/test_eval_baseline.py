"""Guard: shared code may not quietly weaken the baseline that Pakka is compared with.

`test_eval_baseline.json.gz` holds, for every requested value of the fit split, exactly what token_rules uses: its signals, its vetoes and the
truth label. No text of any page. Two checks:

1. The trust code turns these rows into the recorded result. Runs everywhere.
2. Reading the pages again with the current code gives the same rows. Needs the fit pages and the released answers, so it runs on the VM only.

If a change is meant to move the baseline, record it again, and say so in the commit:   PYTHONPATH=. python tests/test_eval_baseline.py
"""
import gzip
import json
import os
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from pathlib import Path

import numpy as np
import pytest

from evals import config, fit_errors, truth
from evals.frame import build
from evals.systems import PRIMARY_BASELINE, cross_validated, loosest
from pakka import prompts
from pakka.trust import SYSTEMS, FieldRow, View

HERE = Path(__file__).with_suffix(".json.gz")
RELEASE = Path(os.environ.get("PAKKA_RELEASE", "~/work/D/release")).expanduser()
BASE = SYSTEMS[PRIMARY_BASELINE]
SETS = ("gst", "cord", "dude")


def compact(f) -> list[list]:
    """What the baseline sees of each value."""
    out = []
    for r, legible, name in zip(f.rows, f.legible, f.names):
        v = r.before
        x = [None if v.value is None or v.signals.get(s) is None else round(float(v.signals[s]), 6) for s in BASE.features]
        out.append([r.doc_id, name, r.cluster, r.kind, bool(r.abstained), v.value is not None, x, [b for b in BASE.blocks if v.blocks.get(b)], bool(r.safe_before), bool(legible)])
    return out


def result(rows: list[list]) -> dict:
    """Accepted, wrong and strict errors at the target and with every score accepted, as in the fit report."""
    class Rows:
        pass

    f = Rows()
    f.rows = []
    for doc, name, cluster, kind, abstained, has, x, held, safe, _ in rows:
        view = View("x" if has else None, {s: v for s, v in zip(BASE.features, x) if v is not None}, {b: ["held"] for b in held})
        f.rows.append(FieldRow(doc, name, kind, view, view, abstained=abstained, cluster=cluster, safe=safe, safe_before=safe))
    f.legible = np.array([r[-1] for r in rows], bool)
    _, score, free, wrong, strict = cross_validated(BASE, f)
    counts = lambda on: [int(on.sum()), int(wrong[on].sum()), int(strict[on].sum())]
    t = loosest(score, free, wrong, config.TARGET)
    return {"requested": len(rows), "at_target": counts(free & (score >= t)) if t is not None else [0, 0, 0], "open": counts(free)}


def _page(name: str, words: str, page) -> tuple[dict, Counter]:
    """One page with the wording of Read B whose answers the record was made from."""
    import evals.receipts
    import pakka.pipeline

    pakka.pipeline.READ_B = evals.receipts.READ_B = words
    return fit_errors.one(name, str(RELEASE), False, page)


def read_again(words: str) -> dict[str, list[list]]:
    out = {}
    with ProcessPoolExecutor(2) as pool:
        for name in SETS:
            pages = truth.load(name, "M", ("fit",))
            docs = {d["doc_id"]: d for d, _ in pool.map(partial(_page, name, words), pages, chunksize=2)}
            out[name] = compact(build(name, config.k_of(name, "M"), pages, docs))
    return out


def record() -> dict:
    return json.loads(gzip.decompress(HERE.read_bytes()))


def test_the_baseline_has_the_signals_and_vetoes_that_were_recorded():
    was = record()
    assert list(BASE.features) == was["features"] and list(BASE.blocks) == was["blocks"] and BASE.stage == "before"


@pytest.mark.parametrize("name", SETS)
def test_the_trust_code_gives_the_baseline_its_recorded_result(name):
    was = record()
    assert result(was["rows"][name]) == was["results"][name]


@pytest.mark.skipif(not (RELEASE / "transformers-cuda-fp16.jsonl.gz").exists(), reason="needs the fit pages and the released answers")
def test_reading_the_fit_pages_again_gives_the_baseline_the_same_rows():
    was = record()
    now = read_again(was["read_b"])
    for name in SETS:
        a, b = was["rows"][name], now[name]
        assert [r[:2] for r in a] == [r[:2] for r in b], name
        near = lambda x, y: all((p is None) == (q is None) and (p is None or abs(p - q) < 1e-4) for p, q in zip(x, y))
        other = [i for i, (p, q) in enumerate(zip(a, b)) if p[2:6] != q[2:6] or p[7:] != q[7:] or not near(p[6], q[6])]
        fields = dict(Counter(a[i][1] for i in other).most_common(8)) if name != "dude" else ""
        assert not other, f"{name}: {len(other)} of {len(a)} rows of the baseline changed {fields}; result was {was['results'][name]}, is {result(b)}"


if __name__ == "__main__":
    words = record()["read_b"] if HERE.exists() and os.environ.get("KEEP_READ_B") else prompts.READ_B
    rows = read_again(words)
    body = {"features": list(BASE.features), "blocks": list(BASE.blocks), "read_b": words, "results": {k: result(v) for k, v in rows.items()}, "rows": rows}
    HERE.write_bytes(gzip.compress(json.dumps(body, separators=(",", ":")).encode(), mtime=0))
    print(body["results"], f"{HERE.stat().st_size / 1024:.0f} KB")
