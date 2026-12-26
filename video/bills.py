"""The bills that the video shows: which ones (bills.json), what is printed on them (the answer key of the development bills), and what Pakka did.

A bill that does not do what its shot says stops the build. Only development bills are looked up, never the ones for calibration or test."""
from __future__ import annotations

import json
import sys
from functools import lru_cache
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
if str(ROOT) not in sys.path:
    sys.path.append(str(ROOT))

from evals.judge import gst_right                                  # noqa: E402  the same rule as in the evaluation

NAMES = {"supplier_name": "supplier name", "supplier_gstin": "supplier GSTIN", "buyer_gstin": "buyer GSTIN", "invoice_no": "invoice number", "invoice_date": "date",
         "place_of_supply": "place of supply", "taxable_value": "taxable value", "cgst": "central tax", "sgst": "state tax", "igst": "integrated tax", "total": "total", "amount_in_words": "amount in words"}
AMOUNTS = ("taxable_value", "cgst", "sgst", "igst", "total")
DIGITS = "zero one two three four five six seven eight nine".split()


def folder(release: int) -> Path:
    return ROOT / "app" / ("demo_v2" if release == 2 else "demo")


def ready() -> bool:
    """Are the demo bills of version 2 there? Without them the video is a rehearsal on version 1's."""
    return (folder(2) / "index.json").is_file()


@lru_cache
def index(release: int) -> dict[str, dict]:
    return {b["doc_id"]: b for b in json.loads((folder(release) / "index.json").read_text(encoding="utf-8"))["bills"]}


@lru_cache
def result(release: int, bill: str) -> dict:
    if bill not in index(release):
        raise SystemExit(f"bills.json: {bill} is not in {folder(release).relative_to(ROOT)}")
    r = json.loads((folder(release) / index(release)[bill]["result"]).read_text(encoding="utf-8"))
    return r | {"by": {f["name"]: f for f in r["fields"]}}


@lru_cache
def key() -> dict[str, dict]:
    rows = (json.loads(x) for x in (ROOT / "bench" / "gst" / "manifests" / "fit.jsonl").read_text(encoding="utf-8").splitlines() if x.strip())
    return {r["id"]: r["fields"] for r in rows if r["split"] == "fit"}


def chosen(path: Path = HERE / "bills.json") -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def misprinted(bill: str) -> bool:
    return any(t["present"] and not t["printed_valid"] for t in key()[bill].values())


def kind(c: dict) -> str:
    """The stopped bill: is the mistake on the paper, or did Patram misread it?"""
    return "mistake" if misprinted(c["stopped"]["bill"]) else "misread"


def speak(value: str, own: dict) -> str:
    """As the voice says it. Amounts as they are; codes one by one."""
    if value in own:
        return own[value]
    plain = value.replace("₹", "").replace("Rs.", "").replace("Rs", "").strip()
    if plain.replace(",", "").replace(".", "", 1).isdigit() and "." in plain:
        return plain
    return " ".join(DIGITS[int(x)] if x in "0123456789" else "," if not x.isalnum() else x for x in plain).replace(" ,", ",")


def values(c: dict) -> dict:
    """The places {demo.*} of the script."""
    now, n = 2 if ready() else 1, c.get("spoken", {})
    s, t, f = c["stopped"], c["trained"], c["fails"]
    truth = key()[t["bill"]][t["field"]]
    own = f.get("image") is not None
    out = {"printed": truth["printed"], "before": result(1, t["bill"])["by"][t["field"]]["read_a"],
           # Without version 2's answers this is a stand-in, and the shot is stamped as a draft.
           "after": result(2, t["bill"])["by"][t["field"]]["read_a"] if now == 2 else truth["printed"],
           "trained_field": NAMES[t["field"]], "fail_field": NAMES[f["field"]], "stopped_field": NAMES[s["field"]],
           "fail_printed": f["printed"] if own else key()[f["bill"]][f["field"]]["printed"],
           "fail_accepted": f["accepted"] if own else result(now, f["bill"])["by"][f["field"]]["value"],
           "stopped_printed": key()[s["bill"]][s["field"]]["printed"], "stopped_read": result(now, s["bill"])["by"][s["field"]]["value"]}
    return out | {f"{k}_say": speak(v, n) for k, v in out.items() if not k.endswith("_field") and v}


def reason(f: dict) -> int:
    """Which reason of a held field the video points at: a failed rule before anything else."""
    want = [i for i, x in enumerate(f["reasons"]) if any(w in x for w in ("should be equal", "check digit", "but the t", "pattern"))]
    return want[0] if want else 0


def check(c: dict, state: dict | None = None) -> None:
    """What the script says about the bills must be true, in the stored answers and (state) in the app that is recorded."""
    now = 2 if ready() else 1
    shown = {b["doc_id"]: {f["name"]: f for f in b["fields"]} for b in state["bills"]} if state else {b: result(now, b)["by"] for b in index(now)}
    s, t, f = c["stopped"], c["trained"], c["fails"]
    v = values(c)
    held = shown[s["bill"]][s["field"]]
    said = [
        ("the bills are real model output", not any(result(now, b).get("simulated") for b in index(now))),
        (f"stopped: {s['bill']} {s['field']} is held, with a reason, and marked on the bill", held["status"] == "review" and bool(held["reasons"]) and bool(held["box"])),
        (f"passes: {c['passes']} has 12 accepted fields", [x["status"] for x in shown[c["passes"]].values()] == ["accept"] * 12),
        (f"passes: {c['passes']} has no wrong value", all(gst_right(n, key()[c["passes"]][n], x["value"]) for n, x in shown[c["passes"]].items())),
        (f"trained: {t['bill']} {t['field']} is legible, read wrong by original Patram and right with the adapter",
         bool(key()[t["bill"]][t["field"]]["legible"]) and not gst_right(t["field"], key()[t["bill"]][t["field"]], v["before"]) and gst_right(t["field"], key()[t["bill"]][t["field"]], v["after"])),
    ]
    if kind(c) == "mistake":
        both = [key()[s["bill"]][x]["printed"] for x in ("cgst", "sgst")]
        said += [("stopped: the script names 982.14 and 582.14; for another misprinted bill change shot 1", both == ["982.14", "582.14"] and s["field"] == "sgst"),
                 ("stopped: the app says that the two taxes should be equal", any("should be equal" in x for x in held["reasons"]))]
    else:
        said.append((f"stopped: Patram misread {s['field']}", held["value"] is not None and not gst_right(s["field"], key()[s["bill"]][s["field"]], held["value"])))
    if f.get("image"):
        said.append((f"fails: {f['bill']} {f['field']} is in the error list of the scored run, as bills.json says",
                     all(x in (ROOT / "results_v2" / "adapted" / "gst.md").read_text(encoding="utf-8") for x in (f["bill"], f["printed"], f["accepted"]))))
    else:
        x = shown[f["bill"]][f["field"]]
        said.append((f"fails: {f['bill']} {f['field']} is accepted, wrong, and marked on the bill",
                     x["status"] == "accept" and bool(x["box"]) and not gst_right(f["field"], key()[f["bill"]][f["field"]], x["value"])))
    if wrong := [text for text, ok in said if not ok]:
        raise SystemExit("The app does not show what the script says. Choose other bills in video/bills.json (python video/build.py --bills lists them):\n  " + "\n  ".join(wrong))


def candidates() -> str:
    """Every demo bill that could take each part, so that the choice is a matter of a minute."""
    now, out = 2 if ready() else 1, {k: [] for k in ("stopped", "passes", "trained", "fails")}
    for b in index(now):
        fields, truth = result(now, b)["by"], key()[b]
        if all(x["status"] == "accept" and gst_right(n, truth[n], x["value"]) for n, x in fields.items()):
            out["passes"].append(b)
        for n, x in fields.items():
            t = truth[n]
            if not t["present"]:
                continue
            old, right = result(1, b)["by"][n]["read_a"], lambda y: gst_right(n, t, y)
            row = f"{b} {n}: printed {t['printed']}" + ("" if t["legible"] else " (not legible by our rule)")
            if x["status"] == "review" and x["box"] and x["value"] and (not t["printed_valid"] or not right(x["value"])):
                out["stopped"].append(row + f", read {x['value']}{'' if t['printed_valid'] else ', MISPRINTED'}; {x['reasons'][reason(x)] if x['reasons'] else 'no reason'}")
            if x["status"] == "accept" and not right(x["value"]):
                out["fails"].append(row + f", accepted {x['value']}" + ("" if x["box"] else "; NOT MARKED on the bill, cannot be used"))
            if t["legible"] and old and not right(old) and (now == 1 or right(x["read_a"])):
                out["trained"].append(row + f", original Patram {old}, " + (f"with adapter {x['read_a']}" if now == 2 else "adapter not known yet"))
    first = lambda row: row.split()[1].rstrip(":") not in AMOUNTS if " " in row else False       # amounts first: shorter to say
    head = f"From {folder(now).relative_to(ROOT).as_posix()}" + ("" if now == 2 else ": VERSION 1, only a rehearsal")
    return head + "".join(f"\n\n{k}\n  " + ("\n  ".join(sorted(v, key=first)) or "none") for k, v in out.items())
