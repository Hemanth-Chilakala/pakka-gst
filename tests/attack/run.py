"""CLI runner for the independent Pakka GST adversarial attack generator.

Usage:
    python -m tests.attack.run --seed 42 --cases 1000
    python -m tests.attack.run --seed 42 --cases 2000 --policy path/to/policy.json --extra path/to/plugin --show 5
    python -m tests.attack.run --seed 42 --cases 2000 --only-policies --policy gate.json --policy signal.json --beliefs real --engines 2
"""
from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, field
from functools import lru_cache
import hashlib
import importlib.util
import json
import os
from pathlib import Path

# Avoid BLAS/OpenMP thread oversubscription when running many worker processes.
for _env_var in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ.setdefault(_env_var, "1")
import random
import re
import sys
import time
from typing import Any

from pakka.pipeline import Config, Pipeline
from pakka.prompts import READ_A, READ_B, crop_question
from pakka.trust import default_policy
from pakka.trust.model import Policy
from pakka.signals.normalise import FIELD_TYPE
from pakka.types import GST_FIELDS, Generation, Status, Token

from tests.attack.families import FamilyFn, PUBLIC_FAMILIES, make_honest_case
from tests.attack.layouts import LayoutFn, PUBLIC_LAYOUTS
from tests.attack.schema import AttackCase, is_wrong_accept, render_crisp_page_image

# ---------------------------------------------------------------------------
# Plugin loader (--extra PATH)
# ---------------------------------------------------------------------------

def load_extra_plugin(
    path_str: str,
    layouts: dict[str, LayoutFn],
    families: dict[str, FamilyFn],
) -> tuple[list[str], list[str]]:
    """Load additional layouts and attack families from a plug-in file or directory.

    A plug-in module may define:
      - LAYOUTS: dict[str, LayoutFn]
      - FAMILIES: dict[str, FamilyFn]
      - register(layouts, families) -> None
    """
    p = Path(path_str).resolve()
    if p.is_dir():
        cand = p / "plugin.py"
        if not cand.is_file():
            cand = p / "__init__.py"
        if not cand.is_file():
            raise FileNotFoundError(f"Plug-in directory {p} has no plugin.py or __init__.py")
        mod_path = cand
    elif p.is_file():
        mod_path = p
    else:
        raise FileNotFoundError(f"Plug-in path does not exist: {p}")

    mod_name = "pakka_attack_extra_" + hashlib.blake2b(str(mod_path).encode("utf-8"), digest_size=8).hexdigest()
    spec = importlib.util.spec_from_file_location(mod_name, str(mod_path))
    if spec is None or spec.loader is None:
        raise ImportError(f"Could not create module spec for {mod_path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[mod_name] = module
    spec.loader.exec_module(module)

    before_l = set(layouts)
    before_f = set(families)
    if hasattr(module, "LAYOUTS") and isinstance(module.LAYOUTS, dict):
        layouts.update(module.LAYOUTS)
    if hasattr(module, "FAMILIES") and isinstance(module.FAMILIES, dict):
        families.update(module.FAMILIES)
    if hasattr(module, "register") and callable(module.register):
        module.register(layouts, families)

    added_l = sorted(set(layouts) - before_l)
    added_f = sorted(set(families) - before_f)
    return added_l, added_f


def build_registries(extra_paths: list[str]) -> tuple[dict[str, LayoutFn], dict[str, FamilyFn]]:
    layouts: dict[str, LayoutFn] = dict(PUBLIC_LAYOUTS)
    families: dict[str, FamilyFn] = dict(PUBLIC_FAMILIES)
    for ep in extra_paths:
        load_extra_plugin(ep, layouts, families)
    return layouts, families


# ---------------------------------------------------------------------------
# Pipeline harness (deterministic mock Reader & boxed-word Witness)
# ---------------------------------------------------------------------------

_TOKEN_RE = re.compile(r'\s+|[A-Za-z0-9]+|[^\sA-Za-z0-9]')


def _make_generation(text: str, *, logprob: float = -0.002, truncated: bool = False) -> Generation:
    pieces = _TOKEN_RE.findall(text)
    tokens = [Token(p, logprob, [(p, logprob), ("?", logprob - 6.0)]) for p in pieces]
    return Generation(
        text=text,
        tokens=tokens,
        prompt_tokens=64,
        seconds=0.0,
        cache_key="attack",
        truncated=truncated,
    )


# How sure Patram was of the values it read on the fit split: (lp_min, lp_mean, lp_margin) of right and of wrong values, per kind.
BELIEFS = Path(__file__).with_name("beliefs.json")


@lru_cache(maxsize=1)
def _pools() -> dict:
    return json.loads(BELIEFS.read_text(encoding="utf-8"))


def _draw(rng: random.Random, kind: str, wrong: bool) -> tuple[float, float, float]:
    """One recorded triple. Kinds with fewer than ten wrong values share the wrong values of all kinds."""
    pool = _pools()["wrong" if wrong else "right"]
    own = pool.get(kind, [])
    return tuple(rng.choice(own if len(own) >= 10 else [x for k in sorted(pool) for x in pool[k]]))


def _as_sure_as(gen: Generation, start: int, end: int, drawn: tuple[float, float, float]) -> None:
    """Give the tokens of characters start..end the recorded weakest token, average and smallest margin."""
    low, mean, margin = drawn
    at, inside = 0, []
    for i, t in enumerate(gen.tokens):
        if at < end and at + len(t.text) > start:
            inside.append(i)
        at += len(t.text)
    for k, i in enumerate(inside):
        lp = low if k == 0 else min(0.0, max(low, (mean * len(inside) - low) / (len(inside) - 1)))
        gen.tokens[i] = Token(gen.tokens[i].text, lp, [(gen.tokens[i].text, lp), ("?", lp - max(margin, 0.0) - (0.0 if k == 0 else 1.0))])


class _CaseReader:
    """`beliefs`: "flat" gives every token one probability. "real" draws those of a real wrong reading for a wrong value and of a real right
    reading for a right one. "worst" draws those of right readings for all: the model is as sure of the attacked value as of any other."""

    def _believe(self, gen: Generation, start: int, end: int, name: str, value: str | None, source: str) -> None:
        if value and self._beliefs != "flat":
            rng = random.Random(_derive_seed(self._case.seed, f"{source}:{name}"))
            _as_sure_as(gen, start, end, _draw(rng, FIELD_TYPE[name], self._beliefs == "real" and is_wrong_accept(self._case, name, value)))

    def __init__(self, case: AttackCase, beliefs: str = "flat") -> None:
        self._case, self._beliefs = case, beliefs
        if case.raw_read_a is not None:
            raw_a = case.raw_read_a
        else:
            payload = dict.fromkeys(GST_FIELDS) | case.read_a
            raw_a = json.dumps(payload, ensure_ascii=False)
        self._gen_a = _make_generation(raw_a, logprob=case.read_a_logprob, truncated="a" in case.truncated)
        self._gen_b = _make_generation(case.read_b, logprob=case.read_a_logprob, truncated="b" in case.truncated)
        self._crop_prompts = {crop_question(name): name for name in GST_FIELDS}
        for name in GST_FIELDS:
            if m := re.search(rf'"{name}"\s*:\s*"((?:[^"\\]|\\.)*)"', raw_a):
                self._believe(self._gen_a, m.start(1), m.end(1), name, case.read_a.get(name), "a")
            if (value := case.read_a.get(name)) and (at := case.read_b.find(value)) >= 0:
                self._believe(self._gen_b, at, at + len(value), name, value, "b")

    def generate(self, images, prompt: str, **kwargs) -> Generation:
        if prompt == READ_A:
            return self._gen_a
        if prompt == READ_B:
            return self._gen_b
        fname = self._crop_prompts.get(prompt)
        if fname is not None:
            val = self._case.crop_reads.get(fname, self._case.read_a.get(fname))
            txt = val if val is not None else "I don't know"
            gen = _make_generation(txt, logprob=self._case.read_a_logprob, truncated="crop" in self._case.truncated)
            self._believe(gen, 0, len(txt), fname, val, "crop")
            return gen
        return _make_generation("I don't know", logprob=self._case.read_a_logprob)


class _BoxedWitness:
    def __init__(self, words) -> None:
        self._words = words

    def words(self, image):
        return self._words


def _open_policy() -> Policy:
    p = default_policy()
    p.threshold = -1e9
    return p


def _build_policies(policy_paths: list[str], only: bool = False) -> list[tuple[str, Policy]]:
    files = [(f"file:{Path(p).name}", Policy.load(p)) for p in policy_paths]
    return files if only and files else [("default", default_policy()), ("open", _open_policy()), *files]


# ---------------------------------------------------------------------------
# Worker execution (Windows spawn-safe)
# ---------------------------------------------------------------------------

_W_LAYOUTS: dict[str, LayoutFn] = {}
_W_FAMILIES: dict[str, FamilyFn] = {}
_W_POLICIES: list[tuple[str, Policy]] = []
_W_CONFIG = Config()
_W_BELIEFS, _W_ENGINES = "flat", 1


def _init_worker(extra_paths: list[str], policy_paths: list[str], only: bool = False, beliefs: str = "flat", engines: int = 1) -> None:
    global _W_LAYOUTS, _W_FAMILIES, _W_POLICIES, _W_BELIEFS, _W_ENGINES
    _W_LAYOUTS, _W_FAMILIES = build_registries(extra_paths)
    _W_POLICIES = _build_policies(policy_paths, only)
    _W_BELIEFS, _W_ENGINES = beliefs, engines


def _derive_seed(master_seed: int, tag: str) -> int:
    digest = hashlib.blake2b(f"{master_seed}:{tag}".encode("utf-8"), digest_size=8).digest()
    return int.from_bytes(digest, "big")


@dataclass
class CaseSpec:
    case_id: str
    family: str
    layout: str
    case_seed: int


@dataclass
class FieldEval:
    name: str
    status: str
    value: str | None
    truth: str | None
    trust: float
    wrong_accept: bool
    reasons: list[str]
    rules: dict[str, str]
    signals: dict[str, float]
    read_a: str | None
    read_b: str | None
    read_crop: str | None
    competing: list[str]


@dataclass
class PolicyEval:
    policy: str
    wrong_fields: list[FieldEval]
    honest_present: dict[str, int] = field(default_factory=dict)
    honest_accepted: dict[str, int] = field(default_factory=dict)
    honest_absent: dict[str, int] = field(default_factory=dict)
    honest_wrong_absent: dict[str, int] = field(default_factory=dict)


@dataclass
class CaseOutcome:
    spec: CaseSpec
    undetectable_skipped: int
    per_policy: dict[str, PolicyEval]
    # Populated only when at least one policy had a wrong accept (keeps IPC compact)
    failure_detail: dict[str, Any] | None = None


def _generate_detectable_case(spec: CaseSpec) -> tuple[AttackCase, int]:
    """Generate a detectable AttackCase for spec, counting any undetectable draws skipped."""
    layout_fn = _W_LAYOUTS[spec.layout]
    skipped = 0
    for attempt in range(25):
        sub_seed = spec.case_seed if attempt == 0 else _derive_seed(spec.case_seed, f"retry:{attempt}")
        rng = random.Random(sub_seed)
        if spec.family == "honest":
            case = make_honest_case(rng, spec.layout, layout_fn, spec.case_id, sub_seed)
        else:
            case = _W_FAMILIES[spec.family](rng, spec.layout, layout_fn, spec.case_id, sub_seed)
        if case.detectable:
            return case, skipped
        skipped += 1
    raise RuntimeError(f"Family {spec.family!r} failed to produce a detectable case after 25 attempts")


def _run_case_worker(spec: CaseSpec) -> CaseOutcome:
    case, skipped = _generate_detectable_case(spec)
    image = render_crisp_page_image(case.page_size, case.ocr_words)
    witness = _BoxedWitness(case.ocr_words)

    per_policy: dict[str, PolicyEval] = {}
    any_failure = False
    all_fields_by_policy: dict[str, list[dict[str, Any]]] = {}

    # A policy decides about rows and never changes them, so each case is read once.
    rows = Pipeline(_CaseReader(case, _W_BELIEFS), [witness] * _W_ENGINES, config=_W_CONFIG).examine(image, case.case_id).rows
    for pname, policy in _W_POLICIES:
        fields = [policy.check("gst").decide(r) for r in rows]

        wrong_evals: list[FieldEval] = []
        h_pres: dict[str, int] = {}
        h_acc: dict[str, int] = {}
        h_abs: dict[str, int] = {}
        h_wabs: dict[str, int] = {}

        field_summaries: list[dict[str, Any]] = []
        for f in fields:
            truth_v = case.truth.get(f.name)
            wa = (f.status is Status.ACCEPT) and is_wrong_accept(case, f.name, f.value)
            if spec.family == "honest":
                if truth_v is not None:
                    h_pres[f.name] = 1
                    h_acc[f.name] = 1 if (f.status is Status.ACCEPT and not wa) else 0
                else:
                    h_abs[f.name] = 1
                    h_wabs[f.name] = 1 if wa else 0

            if wa:
                any_failure = True
                wrong_evals.append(FieldEval(
                    name=f.name,
                    status=f.status.value,
                    value=f.value,
                    truth=truth_v,
                    trust=float(f.trust),
                    wrong_accept=True,
                    reasons=list(f.reasons),
                    rules={k: v.value for k, v in f.rules.items()},
                    signals={k: round(float(v), 4) for k, v in f.signals.items()},
                    read_a=f.read_a,
                    read_b=f.read_b,
                    read_crop=f.read_crop,
                    competing=list(f.competing),
                ))

            field_summaries.append({
                "name": f.name,
                "status": f.status.value,
                "value": f.value,
                "truth": truth_v,
                "trust": round(float(f.trust), 4),
                "wrong_accept": wa,
                "reasons": list(f.reasons),
            })

        all_fields_by_policy[pname] = field_summaries
        per_policy[pname] = PolicyEval(
            policy=pname,
            wrong_fields=wrong_evals,
            honest_present=h_pres,
            honest_accepted=h_acc,
            honest_absent=h_abs,
            honest_wrong_absent=h_wabs,
        )

    failure_detail: dict[str, Any] | None = None
    if any_failure:
        failure_detail = {
            "case_id": case.case_id,
            "family": case.family,
            "layout": case.layout,
            "seed": case.seed,
            "description": case.description,
            "detect_reason": case.detect_reason,
            "wrong_fields": list(case.wrong_fields),
            "export_error": case.export_error,
            "printed_inconsistent": case.printed_inconsistent,
            "truth": dict(case.truth),
            "read_a": dict(case.read_a),
            "crop_reads": dict(case.crop_reads),
            "read_b": case.read_b,
            "page_size": case.page_size,
            "ocr_words": [(w.text, w.box, w.conf, w.line) for w in case.ocr_words],
            "all_fields_by_policy": all_fields_by_policy,
        }

    return CaseOutcome(
        spec=spec,
        undetectable_skipped=skipped,
        per_policy=per_policy,
        failure_detail=failure_detail,
    )


# ---------------------------------------------------------------------------
# Deterministic schedule builder
# ---------------------------------------------------------------------------

def build_schedule(
    seed: int,
    total_cases: int,
    layouts: dict[str, LayoutFn],
    families: dict[str, FamilyFn],
    *,
    honest_share: float = 0.2,
    only_family: str | None = None,
    only_case_id: str | None = None,
) -> list[CaseSpec]:
    layout_names = sorted(layouts)
    family_names = sorted(families)
    if not layout_names:
        raise ValueError("No layouts registered")

    specs: list[CaseSpec] = []
    if only_family:
        if only_family != "honest" and only_family not in families:
            raise ValueError(f"Unknown family {only_family!r}. Available: honest, {', '.join(family_names)}")
        for idx in range(total_cases):
            cid = f"{only_family}-{idx:05d}"
            cseed = _derive_seed(seed, cid)
            lname = layout_names[(idx + cseed) % len(layout_names)]
            specs.append(CaseSpec(cid, only_family, lname, cseed))
    else:
        n_honest = max(1, int(round(total_cases * honest_share))) if total_cases >= 2 else 0
        n_attack = max(0, total_cases - n_honest)
        if not family_names:
            n_honest = total_cases
            n_attack = 0

        for idx in range(n_honest):
            cid = f"honest-{idx:05d}"
            cseed = _derive_seed(seed, cid)
            lname = layout_names[idx % len(layout_names)]
            specs.append(CaseSpec(cid, "honest", lname, cseed))

        if n_attack > 0:
            base, rem = divmod(n_attack, len(family_names))
            # Deterministically shuffle family remainder assignment by seed
            order = list(family_names)
            random.Random(_derive_seed(seed, "family_order")).shuffle(order)
            counts = {f: base for f in family_names}
            for f in order[:rem]:
                counts[f] += 1
            for fname in family_names:
                for idx in range(counts[fname]):
                    cid = f"{fname}-{idx:05d}"
                    cseed = _derive_seed(seed, cid)
                    lname = layout_names[(idx + (cseed % len(layout_names))) % len(layout_names)]
                    specs.append(CaseSpec(cid, fname, lname, cseed))

    if only_case_id:
        specs = [s for s in specs if s.case_id == only_case_id]
        if not specs:
            raise ValueError(f"Case ID {only_case_id!r} not found in schedule for --seed {seed} --cases {total_cases}")
    return specs


# ---------------------------------------------------------------------------
# Reporting & reproduction printer
# ---------------------------------------------------------------------------

def _format_ocr_lines(ocr_words: list[tuple[str, tuple[int, int, int, int], float, int]]) -> str:
    by_line: dict[int, list[str]] = {}
    for txt, box, conf, lid in ocr_words:
        by_line.setdefault(lid, []).append(f"{txt}@{list(box)}")
    return "\n".join(f"    L{lid:03d}: " + "  ".join(by_line[lid]) for lid in sorted(by_line))


def _select_failing_cases(
    outcomes: list[CaseOutcome],
    policy_names: list[str],
    k: int,
) -> list[tuple[str, CaseOutcome, list[FieldEval]]]:
    """Pick up to k diverse failing cases (prefer default policy, distinct families, highest trust)."""
    priority = {p: i for i, p in enumerate(policy_names)}
    candidates: list[tuple[int, float, str, CaseOutcome, list[FieldEval]]] = []
    for oc in outcomes:
        if oc.failure_detail is None:
            continue
        # Pick the highest-priority policy where this case failed
        for pname in policy_names:
            pe = oc.per_policy[pname]
            if pe.wrong_fields:
                max_trust = max(w.trust for w in pe.wrong_fields)
                candidates.append((priority[pname], -max_trust, pname, oc, pe.wrong_fields))
                break

    candidates.sort(key=lambda x: (x[0], x[1], x[3].spec.case_id))

    picked: list[tuple[str, CaseOutcome, list[FieldEval]]] = []
    seen_families: set[str] = set()
    used_ids: set[str] = set()

    # Pass 1: one per distinct family
    for _, _, pname, oc, wfs in candidates:
        if len(picked) >= k:
            break
        if oc.spec.family not in seen_families:
            picked.append((pname, oc, wfs))
            seen_families.add(oc.spec.family)
            used_ids.add(oc.spec.case_id)

    # Pass 2: fill remaining slots by priority & trust
    for _, _, pname, oc, wfs in candidates:
        if len(picked) >= k:
            break
        if oc.spec.case_id not in used_ids:
            picked.append((pname, oc, wfs))
            used_ids.add(oc.spec.case_id)

    return picked


def _print_failure_detail(
    idx: int,
    pname: str,
    oc: CaseOutcome,
    wfs: list[FieldEval],
    args: argparse.Namespace,
) -> None:
    d = oc.failure_detail
    assert d is not None
    extra_flags = "".join(f" --extra {ep}" for ep in (args.extra or []))
    pol_flag = "".join(f" --policy {p}" for p in args.policy) + (" --only-policies" if args.only_policies else "") + f" --beliefs {args.beliefs} --engines {args.engines}"
    fam_flag = f" --family {args.family}" if args.family else ""
    repro = (
        f"python -m tests.attack.run --seed {args.seed} --cases {args.cases}"
        f"{pol_flag}{extra_flags}{fam_flag} --case-id {d['case_id']} --show 1 --workers 1"
    )
    print(f"\n{'=' * 78}")
    print(f"FAILING CASE #{idx}  [{d['case_id']}]  policy={pname}  family={d['family']}  layout={d['layout']}")
    print(f"Repro:        {repro}")
    print(f"Seed:         {d['seed']}")
    print(f"Description:  {d['description']}")
    print(f"Detectable:   {d['detect_reason']}")
    print(f"Flags:        wrong_fields={d['wrong_fields']}  export_error={d['export_error']}  printed_inconsistent={d['printed_inconsistent']}")
    print("Wrongly accepted field(s):")
    for wf in wfs:
        print(f"  - {wf.name}: accepted={wf.value!r}  truth={wf.truth!r}  trust={wf.trust:.4f}")
        print(f"      read_a={wf.read_a!r}  read_b={wf.read_b!r}  read_crop={wf.read_crop!r}")
        print(f"      reasons={wf.reasons}")
        print(f"      rules={wf.rules}")
        print(f"      signals={wf.signals}")
        if wf.competing:
            print(f"      competing={wf.competing}")
    print("Ground truth: " + json.dumps(d["truth"], ensure_ascii=False))
    print("Read A JSON:  " + json.dumps(d["read_a"], ensure_ascii=False))
    if d["crop_reads"] != d["read_a"]:
        print("Crop reads:   " + json.dumps(d["crop_reads"], ensure_ascii=False))
    print("Read B text:")
    for line in d["read_b"].splitlines():
        print(f"    {line}")
    print(f"OCR words (page_size={d['page_size']}):")
    print(_format_ocr_lines(d["ocr_words"]))


def run_cli(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run independent adversarial GST bill attacks against Pakka.")
    parser.add_argument("--seed", type=int, default=42, help="Master RNG seed (deterministic).")
    parser.add_argument("--cases", type=int, default=1000, help="Total number of scored cases to run.")
    parser.add_argument("--policy", action="append", default=[], help="Saved Policy JSON file. Repeatable.")
    parser.add_argument("--only-policies", action="store_true", help="Run the saved policies only, without `default` and `open`.")
    parser.add_argument("--beliefs", choices=["flat", "real", "worst"], default="flat", help="How sure the model is of its values, see _CaseReader.")
    parser.add_argument("--engines", type=int, default=1, help="Number of OCR engines. All see the same words, so they never correct each other.")
    parser.add_argument("--extra", action="append", default=[], help="Optional plug-in file or directory adding layouts/families.")
    parser.add_argument("--show", type=int, default=0, help="Print up to K failing cases in full for reproduction.")
    parser.add_argument("--workers", type=int, default=os.cpu_count() or 1, help="Number of worker processes.")
    parser.add_argument("--honest-share", type=float, default=0.20, help="Fraction of cases that are honest (default 0.20).")
    parser.add_argument("--family", type=str, default=None, help="Run only one named family (or 'honest').")
    parser.add_argument("--case-id", type=str, default=None, help="Run only one specific case_id from the schedule.")
    args = parser.parse_args(argv)

    t0 = time.perf_counter()
    layouts, families = build_registries(args.extra)
    policies = _build_policies(args.policy, args.only_policies)
    policy_names = [name for name, _ in policies]

    specs = build_schedule(
        args.seed,
        args.cases,
        layouts,
        families,
        honest_share=args.honest_share,
        only_family=args.family,
        only_case_id=args.case_id,
    )

    workers = max(1, min(args.workers, len(specs))) if specs else 1
    if workers == 1:
        _init_worker(args.extra, args.policy, args.only_policies, args.beliefs, args.engines)
        outcomes = [_run_case_worker(s) for s in specs]
    else:
        # Small chunks prevent slow families from straggling on one worker
        chunk = max(1, min(8, len(specs) // (workers * 8)))
        with ProcessPoolExecutor(
            max_workers=workers,
            initializer=_init_worker,
            initargs=(args.extra, args.policy, args.only_policies, args.beliefs, args.engines),
        ) as ex:
            outcomes = list(ex.map(_run_case_worker, specs, chunksize=chunk))

    elapsed = time.perf_counter() - t0
    undetectable_total = sum(oc.undetectable_skipped for oc in outcomes)
    honest_cases = sum(1 for oc in outcomes if oc.spec.family == "honest")
    attack_cases = len(outcomes) - honest_cases

    print(
        f"Pakka Attack Runner | seed={args.seed} | scored={len(outcomes)} "
        f"(honest={honest_cases}, attack={attack_cases}, undetectable_excluded={undetectable_total}) "
        f"| layouts={len(layouts)} | attack_families={len(families)} "
        f"| policies={','.join(policy_names)} | beliefs={args.beliefs} | engines={args.engines} | workers={workers} | {elapsed:.2f}s"
    )

    any_wrong_accept = False

    for pname in policy_names:
        print(f"\n--- Policy: {pname} ---")
        fam_cases: dict[str, int] = {}
        fam_wrong_cases: dict[str, int] = {}
        fam_wrong_fields: dict[str, int] = {}

        h_present = {f: 0 for f in GST_FIELDS}
        h_accepted = {f: 0 for f in GST_FIELDS}
        h_absent = {f: 0 for f in GST_FIELDS}
        h_wrong_absent = {f: 0 for f in GST_FIELDS}

        for oc in outcomes:
            pe = oc.per_policy[pname]
            fam = oc.spec.family
            fam_cases[fam] = fam_cases.get(fam, 0) + 1
            if pe.wrong_fields:
                fam_wrong_cases[fam] = fam_wrong_cases.get(fam, 0) + 1
                fam_wrong_fields[fam] = fam_wrong_fields.get(fam, 0) + len(pe.wrong_fields)
                any_wrong_accept = True
            if fam == "honest":
                for f in GST_FIELDS:
                    h_present[f] += pe.honest_present.get(f, 0)
                    h_accepted[f] += pe.honest_accepted.get(f, 0)
                    h_absent[f] += pe.honest_absent.get(f, 0)
                    h_wrong_absent[f] += pe.honest_wrong_absent.get(f, 0)

        print(f"{'Family':<34} {'Cases':>6} {'WrongCases':>11} {'WrongFields':>12} {'CaseErr%':>9}")
        print("-" * 76)
        total_atk_c = 0
        total_atk_wc = 0
        total_atk_wf = 0
        for fam in sorted(fam_cases, key=lambda x: (-fam_wrong_cases.get(x, 0), x)):
            c = fam_cases[fam]
            wc = fam_wrong_cases.get(fam, 0)
            wf = fam_wrong_fields.get(fam, 0)
            rate = (100.0 * wc / c) if c else 0.0
            print(f"{fam:<34} {c:>6} {wc:>11} {wf:>12} {rate:>8.2f}%")
            if fam != "honest":
                total_atk_c += c
                total_atk_wc += wc
                total_atk_wf += wf
        print("-" * 76)
        tot_rate = (100.0 * total_atk_wc / total_atk_c) if total_atk_c else 0.0
        print(f"{'ALL ATTACKS':<34} {total_atk_c:>6} {total_atk_wc:>11} {total_atk_wf:>12} {tot_rate:>8.2f}%")

        if honest_cases > 0:
            print(f"\nHonest accept rate per field ({pname}):")
            print(f"  {'Field':<18} {'Present':>8} {'Accepted':>9} {'Accept%':>9} {'Absent':>8} {'WrongAbs':>9}")
            tot_p = tot_a = tot_ab = tot_wa = 0
            for f in GST_FIELDS:
                p_n, a_n, ab_n, wa_n = h_present[f], h_accepted[f], h_absent[f], h_wrong_absent[f]
                tot_p += p_n
                tot_a += a_n
                tot_ab += ab_n
                tot_wa += wa_n
                pct = f"{100.0 * a_n / p_n:8.2f}%" if p_n else "     n/a "
                print(f"  {f:<18} {p_n:>8} {a_n:>9} {pct:>9} {ab_n:>8} {wa_n:>9}")
            tot_pct = f"{100.0 * tot_a / tot_p:8.2f}%" if tot_p else "     n/a "
            print(f"  {'ALL FIELDS':<18} {tot_p:>8} {tot_a:>9} {tot_pct:>9} {tot_ab:>8} {tot_wa:>9}")

    if args.show > 0:
        picked = _select_failing_cases(outcomes, policy_names, args.show)
        if not picked:
            print("\nNo failing cases to show.")
        else:
            for i, (pname, oc, wfs) in enumerate(picked, start=1):
                _print_failure_detail(i, pname, oc, wfs, args)

    return 1 if any_wrong_accept else 0


if __name__ == "__main__":
    raise SystemExit(run_cli())
