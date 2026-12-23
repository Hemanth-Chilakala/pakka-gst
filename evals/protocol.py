"""The order of events, on record: first the plan, then the calibrate split, then the test.

Step 1, `python evaluate.py --freeze-plan --tier M`, reads the fit split only. It writes evals/frozen_plan.json, which is
then committed: weights, ordered thresholds and bets of every system, configuration, hashes of the prompts, of the code
and of every split, the hash of the fit data, and the commit it was made from. It refuses while signals of any other split
exist in the cache, or while the code has uncommitted changes.

Step 2, `python evaluate.py`, certifies and tests with the weights and thresholds in that file. It stops if the code, a
prompt, the configuration, a split or the fit data is not what the file records, or if the plan recomputed from the fit
data is another one.
"""
from __future__ import annotations

import hashlib
import json
import subprocess
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path

from pakka import prompts as P, trust
from pakka.pipeline import TOPK, Config
from pakka.trust import GATE_VERSION
from pakka.types import GST_FIELDS

from . import config, ocr, prompts as E, truth
from .frame import Frame
from .truth import IntegrityError

# Not part of the decision. The engines only answer requests, and every answer is stored under the hash of its request.
# The planner and the look at the fit split make no result. Tables and figures may be reworded after the freeze; that is reported, not refused.
ENGINES = {f"pakka/reader/{n}.py" for n in ("batch", "gate", "http", "jobs", "kaggle", "local", "merge", "probe", "probe_b", "probe_lower", "run", "validate", "vllm_engine")}
OUTSIDE = ENGINES | {"evals/plan.py", "evals/tune.py", "evals/fit_errors.py", "evals/odds.py"}
DISPLAY = {"evals/report.py", "evals/figures.py"}
TOLERANCE = 1e-6                 # the same fit data gives the same plan to about 1e-12 on Linux and Windows


# ------------------------------------------------------------------------------------------------ what is recorded
def _sha(data: bytes | str) -> str:
    return hashlib.sha256(data.encode() if isinstance(data, str) else data.replace(b"\r\n", b"\n")).hexdigest()


def _canonical(x) -> str:
    return json.dumps(x, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def code() -> dict[str, str]:
    root = config.ROOT
    files = [*root.glob("pakka/**/*.py"), *root.glob("evals/*.py"), *root.glob("bench/public/*.py"), root / "evaluate.py",
             root / "bench/gst/text.py", root / "bench/gst/gstin.py"]
    names = sorted(f.relative_to(root).as_posix() for f in files)
    return {n: _sha((root / n).read_bytes()) for n in names if n not in OUTSIDE}


def prompts() -> dict[str, str]:
    """Hash of every prompt text, as it is sent."""
    q = "{question}"
    texts = {"read_a": P.READ_A, "read_b": P.READ_B, "qa_direct": P.qa_direct(q), "qa_grounded": P.qa_grounded(q),
             "receipt_a": E.RECEIPT_A, "gst_native": E.GST_NATIVE, "receipt_native": E.RECEIPT_NATIVE, "qa_native": E.qa_native(q),
             **{f"crop_{f}": P.crop_question(f) for f in GST_FIELDS}, **{f"receipt_crop_{f}": E.receipt_crop(f) for f in E.RECEIPT_WORDS}}
    return {k: _sha(v) for k, v in texts.items()}


def settings(tier: str) -> dict:
    out = {"target": config.TARGET, "errors": config.ERRORS, "sizes": {n: t[tier] for n, t in config.TIERS.items()}, "bootstrap_samples": config.SAMPLES,
           "most_fields_per_page": {n: config.k_of(n, tier) for n in ("gst", *config.BORROWED, "dude", "cord")},
           "pipeline": asdict(Config()), "ocr": ocr.settings(), "top_tokens": TOPK,
           "token_limits": {"read_a": P.READ_A_TOKENS, "read_b": P.READ_B_TOKENS, "crop": P.CROP_TOKENS, "lower": P.LOWER_TOKENS, "qa": P.QA_TOKENS,
                            "qa_grounded": P.QA_GROUNDED_TOKENS, "receipt_a": E.RECEIPT_TOKENS, "receipt_b": E.RECEIPT_B_TOKENS}}
    return json.loads(json.dumps(out, default=str))


def made() -> dict:
    """What decides about the rows of a page. Stored with every page of evidence, which counts only as long as all of it is the same."""
    now = settings(config.DEFAULT_TIER)              # those below do not depend on the tier
    return {"code": _sha(_canonical({k: v for k, v in code().items() if k not in DISPLAY})), "gate": GATE_VERSION, "prompts": _sha(_canonical(prompts())),
            "settings": _sha(_canonical({k: now[k] for k in ("pipeline", "ocr", "top_tokens", "token_limits")}))}


def splits(names) -> dict[str, str]:
    """Hash of every manifest, truth labels included. The page images are tied to it by their own hashes. The files are hashed as bytes; nothing in them is looked at."""
    out = {}
    for n in names:
        if n in ("cord", "dude"):
            from bench.public.subsets import MANIFESTS, split_file

            out[n] = truth._file_hash(MANIFESTS / f"{n}.json")
            out |= {f"{n}/{role}": truth._file_hash(split_file(n, role)) for role in config.ROLES}
        elif n == "photo":                           # its photos are frozen after the plan; what is fixed here is which ones are asked for
            out["photo/declared"] = truth._file_hash(config.PHOTO / "declared.json")
        else:
            for role in ("test",) if n in config.BORROWED else config.ROLES:
                out[f"{n}/{role}"] = truth._file_hash(truth.gst_manifest(n, role))
    return out


def fit_data(f: Frame) -> str:
    """Hash of exactly what the weights and thresholds are made from: signals, readings and their truth labels."""
    return _sha(_canonical([[r.to_json() for r in g.rows] for g in (f, f.kept) if g is not None]))


# ------------------------------------------------------------------------------------------------ is the evidence complete?
def gate_active(f: Frame) -> None:
    """Accept only with positive proof (SPEC section 3, step 8). A gate that never ran looks like a gate that found proof, so every
    value must say which it was. Checked before anything is fitted, certified or scored."""
    if "proof" not in trust.BLOCK_GROUPS or not all("proof" in trust.SYSTEMS[s].blocks for s in ("ours", "ours_no_crop")):
        raise IntegrityError("the proof gate is not active: \"proof\" is not among the vetoes of Pakka")
    for r in f.rows:
        for v in (r.before, r.after):
            if v.value is None:
                continue
            at, proven = f"{f.dataset}/{r.doc_id}, {r.name}", v.signals.get("proven")
            if proven not in (0.0, 1.0):
                raise IntegrityError(f"{at}: the value has no proof signal, so the proof gate did not run. Collect the signals again with the current code.")
            if empty := [k for k, why in v.blocks.items() if not why or not all(why)]:
                raise IntegrityError(f"{at}: the veto {empty[0]!r} is recorded without a reason. It would hold nothing back, so this record is broken.")
            if bool(proven) == ("proof" in v.blocks) or ("proof_loose" in v.blocks and proven):
                raise IntegrityError(f"{at}: the proof signal and the proof veto contradict each other")
            loose = v.signals.get("proven_loose")
            if f.dataset == "cord" and loose not in (0.0, 1.0) or loose is not None and bool(loose) == ("proof_loose" in v.blocks):
                raise IntegrityError(f"{at}: the record does not say whether the second version of the proof ran, or its veto says something else")
    for other in (f.open, f.kept):
        if other is not None:
            gate_active(other)


def one_engine(costs: dict[str, dict]) -> tuple[str, str]:
    """(engine and number type, model revision) behind all answers. Engines differ in some answers, so a released result never mixes them."""
    found: dict[str, list[str]] = {}
    for name, cost in costs.items():
        for engine, roles in cost["_engines"].items():
            found.setdefault(engine, []).extend(f"{name}/{role}: {n}" for role, n in roles.items())
    if len(found) != 1:
        raise IntegrityError("the model answers come from more than one engine or number type. One result set needs exactly one:\n  "
                             + "\n  ".join(f"{e} ({', '.join(w)})" for e, w in sorted(found.items())))
    revisions = sorted({r for cost in costs.values() for r in cost["_revisions"]})
    if len(revisions) != 1:
        raise IntegrityError(f"the model answers come from more than one model revision: {', '.join(revisions)}")
    return next(iter(found)), revisions[0]


# ------------------------------------------------------------------------------------------------ git
def _git(*args: str) -> str | None:
    try:
        r = subprocess.run(["git", "-C", str(config.ROOT), *args], capture_output=True, text=True, encoding="utf-8")
    except OSError:
        return None
    return r.stdout.strip() if r.returncode == 0 else None


def commit() -> str:
    """The commit the plan is made from. The recorded files must be exactly the committed ones."""
    head = _git("rev-parse", "HEAD")
    if head is None:
        raise IntegrityError("the plan records the commit it was made from, so it can only be frozen inside the git repository")
    if dirty := _git("status", "--porcelain", "--", "pakka", "evals", "evaluate.py", "bench"):
        raise IntegrityError(f"commit these files before freezing the plan:\n{dirty}")
    return head


def history(plan: dict, path: Path) -> str:
    """What git can say about the order. The hashes are checked in any case; this is the extra evidence."""
    if _git("rev-parse", "HEAD") is None:
        return "There is no git history here, so the order of commits was not checked."
    known = _git("merge-base", "--is-ancestor", plan["commit"], "HEAD") is not None
    line = f"Commit {plan['commit'][:10]} is {'in' if known else 'NOT in'} the history of this copy. "
    at = _git("log", "-1", "--format=%h of %cI", "--", str(path))
    if not at or _git("status", "--porcelain", "--", str(path)):
        return line + "The plan file itself is NOT committed as it is here."
    return line + f"The plan file was last committed in {at}."


# ------------------------------------------------------------------------------------------------ step 1
def only_fit(name: str, docs: dict, pages) -> None:
    if other := set(docs) - {p.doc_id for p in pages}:
        raise IntegrityError(f"{name}: the cache already holds signals of {len(other)} pages outside the fit split of this tier. A plan made now would "
                             "not prove that it came first. Freeze the plan before anything else is collected.")


def write(path: Path, tier: str, made_from: str, frames: dict[str, Frame], decided: dict[str, dict]) -> dict:
    """`frames`: the fit split of each set. `decided`: what `run.plan` made of them."""
    if path.exists():
        raise IntegrityError(f"{config.show(path)} exists: a plan is frozen once. If it must be replaced before the calibrate split is opened, "
                             "delete it yourself and commit that, so that the history shows it.")
    apart = {}                                       # what is made apart from the results, and only checked there
    if "gst" in frames:
        from . import attacks, photos

        photos.declared()
        apart = {"attacks": attacks.declared()}
    engine, revision = one_engine({n: f.cost for n, f in frames.items()})
    plan = {"what": "Made from the fit split only, before the calibrate split was opened. See evals/protocol.py.",
            "commit": made_from, "frozen_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "tier": tier, "engine": engine, "model_revision": revision,
            "settings": settings(tier), "prompts": prompts(), "code": code(), "splits": splits([*frames, *filter(truth.available, ["challenge"]), "photo"] if "gst" in frames else frames),
            "sets": {n: {"fit_pages": len(f.pages), "fit_values": len(f), "fit_data": fit_data(f), "fit_contents": f.cost["_contents"]["fit"], **decided[n]} for n, f in frames.items()}, **apart}
    text = json.dumps(plan, indent=1, ensure_ascii=False, allow_nan=False)
    path.write_text(text + "\n", encoding="utf-8", newline="\n")
    return plan


# ------------------------------------------------------------------------------------------------ step 2
def read(path: Path) -> dict:
    if not path.exists():
        raise IntegrityError(f"{config.show(path)} does not exist. Freeze the plan on the fit split first: python evaluate.py --freeze-plan")
    return json.loads(path.read_text(encoding="utf-8")) | {"sha256": truth._file_hash(path), "path": config.show(path)}


def pipeline_config(path: Path | None = None, **changes) -> Config:
    """The settings that the frozen policy for bills belongs to, for the app and any live run. Read from the plan, so nobody has to remember them.
    Code that cannot import `evals` reads the same thing: plan["sets"]["gst"]["version"]["config"]."""
    return Config.live(**{**read(path or config.PLAN)["sets"]["gst"]["version"]["config"], **changes})


def _changed(kind: str, old: dict, new: dict) -> list[str]:
    keys = [k for k in sorted({*old, *new}) if old.get(k) != new.get(k)]
    return [f"{kind}: {', '.join(keys[:8])}{' ...' if len(keys) > 8 else ''}"] if keys else []


def _stop(plan: dict, found: list[str]) -> None:
    if found:
        raise IntegrityError(f"this is not what was frozen in {plan['path']} (commit {plan['commit'][:10]}). Different now:\n  " + "\n  ".join(found))


def amendments(plan_sha: str) -> list[dict]:
    """Crashes repaired after the plan was frozen (amend.py, docs/DATA.md). Each one names the exact file before and after."""
    if not config.AMENDED.exists():
        return []
    committed(config.AMENDED, "Commit it together with the repair.")
    out = json.loads(config.AMENDED.read_text(encoding="utf-8"))
    if any(a["plan"] != plan_sha for a in out):
        raise IntegrityError(f"{config.show(config.AMENDED)} belongs to another plan")
    return out


def amended(was: dict[str, str], plan_sha: str) -> dict[str, str]:
    """The recorded code with those repairs. A file that differs in any other way still stops."""
    was = dict(was)
    for a in amendments(plan_sha):
        for name, (old, new) in a["files"].items():
            if was.get(name) == old:
                was[name] = new
    return was


def check(plan: dict, tier: str) -> list[str]:
    """Code, prompts, settings and splits. Returns the display files that changed, which is allowed but reported."""
    if tier != plan["tier"]:
        raise IntegrityError(f"the plan was frozen for tier {plan['tier']}, not {tier}")
    now, was = code(), amended(plan["code"], plan["sha256"])
    apart = lambda d: {k: v for k, v in d.items() if k not in DISPLAY}
    names = sorted({k.split("/")[0] for k in plan["splits"]})
    _stop(plan, [*_changed("code", apart(was), apart(now)), *_changed("prompts", plan["prompts"], prompts()),
                 *_changed("settings", plan["settings"], settings(tier)), *_changed("splits", plan["splits"], splits(names))])
    return [k for k in sorted(DISPLAY) if was.get(k) != now.get(k)]


def committed(path: Path, why: str) -> None:
    if Path(path).is_relative_to(config.ROOT) and _git("rev-parse", "HEAD") is not None:       # a copy without git cannot tell
        if not _git("log", "-1", "--format=%h", "--", str(path)) or _git("status", "--porcelain", "--", str(path)):
            raise IntegrityError(f"{config.show(path)} is not committed as it is here. {why}")


def require(tier: str, roles) -> None:
    """Before any page outside the fit split is loaded, queued or answered: a plan exists, it is committed, and it is still the one for
    this code, these prompts, settings and splits."""
    if not set(roles) - {"fit"}:
        return
    plan = read(config.PLAN)
    committed(config.PLAN, "Commit the frozen plan before the calibrate or test split is opened.")
    check(plan, tier)


def check_fit(plan: dict, name: str, f: Frame) -> dict[str, dict]:
    """The fit data behind the plan is the fit data here. Returns this set's part of the plan."""
    if name not in plan["sets"]:
        raise IntegrityError(f"{name}: the frozen plan has no part for this set")
    was = plan["sets"][name]
    if fit_data(f) != was["fit_data"]:
        _stop(plan, [f"the fit data of {name}"])
    if f.cost["_contents"]["fit"] != was["fit_contents"]:
        _stop(plan, [f"the stored answers or OCR words behind the fit data of {name}"])
    return was


def check_engine(plan: dict, costs: dict[str, dict]) -> None:
    now, was = one_engine(costs), (plan["engine"], plan["model_revision"])
    _stop(plan, [f"{k}: {a}, frozen with {b}" for k, a, b in zip(("the engine", "the model revision"), now, was) if a != b])


def differs(a, b) -> bool:
    """Up to rounding, which is not the same on every machine."""
    if isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)):
        return len(a) != len(b) or any(map(differs, a, b))
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() != b.keys() or any(differs(a[k], b[k]) for k in a)
    if isinstance(a, float) or isinstance(b, float):
        return a is None or b is None or not abs(a - b) <= TOLERANCE
    return a != b


def compare(name: str, frozen: dict | None, now: dict | None) -> None:
    """The plan recomputed from the fit data must be the frozen one."""
    if frozen is None or now is None:
        bad = [] if frozen is now else ["whether it has any signal on this set"]
    else:
        bad = [k for k in sorted({*frozen, *now}) if differs(frozen.get(k), now.get(k))]
    if bad:
        raise IntegrityError(f"{name}: the plan recomputed from the fit data is not the frozen one. Different: {', '.join(bad)}")


def released(costs: dict[str, dict]) -> tuple[str, dict]:
    """The stored answers and OCR words behind the results, as a table and as data. The evidence was checked against each of them before this is called."""
    found = {f"{n}/{r}": c for n, cost in costs.items() for r, c in cost["_contents"].items()}
    whole = _sha(_canonical({k: c for k, c in found.items() if not k.endswith("/fit")}))
    rows = [f"| {k} | " + " | ".join(f"{c[x]['number']:,} | `{c[x]['sha256'][:16]}`" for x in ("answers", "words")) + " |" for k, c in found.items()]
    text = "\n".join(["**What was scored.** Every answer of the model and every file of OCR words behind these numbers was compared with the hash of its content that was noted when "
                      f"the signals were made. Of everything outside the fit split together: sha256 `{whole}`. Anyone who runs `python evaluate.py` on the published cache gets these "
                      "hashes only if the published answers are the scored ones. Full hashes: `main_run.json` (`photos/photos_run.json` for the photos).", "",
                      "| Split | Answers | sha256 | Files of OCR words | sha256 |", "|---|---:|---|---:|---|", *rows])
    return text, {"outside_fit": whole, "splits": found}


def describe(plan: dict, path: Path, display: list[str]) -> str:
    n = {k: v["fit_pages"] for k, v in plan["sets"].items()}
    return (f"**Order of events.** Weights, thresholds, their order and bet sizes of every system come from `{plan['path']}` (sha256 {plan['sha256'][:12]}), made on "
            f"{plan['frozen_at']} from commit {plan['commit'][:10]} and from the fit split only ({', '.join(f'{k} {v} pages' for k, v in n.items())}). "
            "Code, prompts, settings, splits and fit data match that file, and the plan recomputed from the fit data here is the same. "
            f"All model answers come from one engine, {plan['engine']}, and one model revision, {plan['model_revision'][:10]}. "
            + history(plan, path) + (f" Changed since then, for display only: {', '.join(display)}." if display else "")
            + "".join(f" **Repaired after the plan was frozen** ({a['at']}; {', '.join(a['files'])}): {a['why']} All {a['pages']} pages of signals stored by then came out the same afterwards."
                      for a in amendments(plan["sha256"])))
