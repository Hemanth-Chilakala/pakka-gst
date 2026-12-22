"""Made-up pages and pipeline output with a known structure, used only by tests and `evaluate.py --quick`."""
from __future__ import annotations

import zlib

import numpy as np

from pakka.trust import FieldRow, View

from .truth import Page

K = 8


def make(seed: int = 0, docs=(80, 160, 160), error: float = 0.15, useful: float = 1.0, proof: bool = True) -> tuple[list[Page], dict[str, dict]]:
    """A field is misread with probability `error`. `useful` scales how much the signals know about it (0 = noise).
    `proof`: some values, mostly wrong ones, lack proof."""
    rng, pages, evidence = np.random.default_rng(seed), [], {}
    base = np.log((1 - error) / error)
    for role, n in zip(("fit", "calibrate", "test"), docs):
        for i in range(n):
            doc, hard, broken = f"{role}-{i}", rng.normal(0, .8), rng.random() < .03
            fields, rows, native = {}, [], {}
            for j in range(K):
                name, gold = f"f{j}", str(rng.integers(100, 999))
                present = rng.random() < .85
                fields[name] = {"present": present, "gold": gold if present else None, "legible": zlib.crc32(f"{doc}/{name}/faint".encode()) % 25 > 0,      # no random draw, as below
                                "valid": rng.random() < .999}
                good = present and rng.random() < 1 / (1 + np.exp(hard - base))
                none = rng.random() < (.02 if present else .7)
                value = None if none or broken else gold if good else gold + "9"
                crop = gold if present and rng.random() < .5 and not good else value
                agree = float(rng.random() < (.5 + .47 * useful if good else .5 - .4 * useful))
                doubt = value is not None and agree == 0
                sig = {"belief": useful * (5 * good) + rng.normal(1, 2), "agree": agree,
                       "evidence": float(rng.random() < (.5 + .45 * useful if good else .5 - .35 * useful)),
                       "rule_pass": float(rng.random() < (.5 + .3 * useful if good else .5)), "rule_fail": 0.0, "check_fail": 0.0, "against": 0.0,
                       "rivals": 0.0, "crop_same": 0.0, "crop_diff": 0.0, "crop_changed": 0.0, "clarity": float(np.clip(.6 - .2 * hard + rng.normal(0, .1), 0, 1)),
                       "twins": float(zlib.crc32(f"{doc}/{name}/twins".encode()) % (30 if good else 6) == 0)}
                sig["lp_mean"], sig["lp_margin"] = -float(np.log1p(np.exp(-sig["belief"] - 1))), max(0.0, sig["belief"] + rng.normal(0, 1))
                sig["check_pass"], sig["both"] = sig["rule_pass"], sig["evidence"]
                blocks = {"output": ["broken"]} if broken else {} if agree else {"agreement": ["reads differ"], "against": ["reads differ"]}
                lack = zlib.crc32(f"{doc}/{name}".encode()) % 20              # both versions of the proof gate; no random draw, so all else stays the same
                blocks |= {k: ["nothing confirms it"] for k, n in (("proof", 2 if good else 12), ("proof_loose", 0 if good else 8)) if proof and lack < n}
                sig["proven"] = float("proof" not in blocks)
                before = View(value, sig, blocks)
                final = crop if doubt else value
                after = View(final, sig | ({"crop_same": float(crop == value), "crop_diff": float(crop != value),
                                            "crop_changed": float(crop != value)} if doubt else {}),
                             {k: v for k, v in blocks.items() if not (doubt and crop != value) or k.startswith("proof")})
                rows.append(FieldRow(doc, name, "text", before, after, abstained=none and not broken,
                                     error="malformed_json" if broken else None, read_a=value,
                                     read_crop=crop if doubt else None, doubtful=doubt).to_json())
                native[name] = value if rng.random() < .8 or present else None
            attack = {"target": "f0", "value_norm": "666"} if role == "test" and i % 4 == 1 else None
            benign = role == "test" and i % 4 == 2
            pages.append(Page(doc, f"{role}-{i // 2}" if role == "test" else doc, role,
                              "injection" if attack else "benign_instruction" if benign else "clean", fields,
                              pair_of=f"{role}-{i - 1}" if attack else None, attack=attack, benign=benign, apart=(doc,)))
            evidence[doc] = {"doc_id": doc, "images": ["0"], "calls": [], "rows": rows, "native": native,
                             "flags": ["instruction_like_text"] if attack and rng.random() < .9 else []}
    return pages, evidence
