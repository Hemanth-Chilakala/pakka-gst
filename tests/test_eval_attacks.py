"""The attack generator as a table: same numbers every time, only on the declared generator, and apart from the results."""
import json
from dataclasses import replace

import pytest

import evaluate
from evals import attacks, config, protocol
from evals.truth import IntegrityError
from pakka.trust import SYSTEMS, default_policy


@pytest.fixture
def home(tmp_path, monkeypatch):
    """Policies that accept every score: only their vetoes hold something back."""
    (tmp_path / "out" / "policies").mkdir(parents=True)
    policy = default_policy()
    policy.threshold = -1e9
    policy.save(tmp_path / "out" / "policies" / "gst_ours.json")
    blind = replace(policy, model=replace(policy.model, system=replace(SYSTEMS["ours"], name="token_rules", blocks=())))
    blind.save(tmp_path / "out" / "policies" / "gst_token_rules.json")
    monkeypatch.setattr(config, "PLAN", tmp_path / "plan.json")
    monkeypatch.setattr(protocol, "require", lambda *a: None)
    monkeypatch.setattr(protocol, "check", lambda *a: [])
    monkeypatch.setattr(attacks, "SEEDS", (1, 2))
    monkeypatch.setattr(attacks, "CASES", 25)
    config.PLAN.write_text(json.dumps({"attacks": attacks.declared()}))
    return tmp_path / "out"


def ask(home, workers="3"):
    return evaluate.main(["--attacks", "--tier", "S", "--out", str(home), "--workers", workers])


def test_the_table_is_the_same_every_time_and_leaves_the_results_alone(home, capsys):
    assert ask(home) == 1 and "the main results come first" in capsys.readouterr().err
    (home / "gst.md").write_text("main")
    (home / "main_run.json").write_text(json.dumps({"plan": protocol.read(config.PLAN)["sha256"], "files": evaluate.main_files(home)}))
    assert ask(home) == 0
    text, first = capsys.readouterr().out, (home / "attacks" / "attacks.json").read_bytes()
    assert "synthetic, known to the developers" in text and "A safety check, not a benchmark" in text and "at most 2%" not in text
    rows = json.loads(first)["rows"]
    assert {(r["system"], r["beliefs"], r["seed"]) for r in rows} == {(s, b, n) for s in ("ours", "token_rules") for b in ("real", "worst") for n in (1, 2)}
    assert all(r["traps"] == 20 and r["honest_bills"] == 5 and r["honest_values"] >= r["honest_accepted"] for r in rows)
    assert all(sum(n for n, _ in r["families"].values()) == r["wrong_bills"] and sum(d for _, d in r["families"].values()) == 20 for r in rows)
    wrong = {s: sum(r["wrong_bills"] for r in rows if r["system"] == s) for s in ("ours", "token_rules")}
    assert wrong["ours"] == 0 < wrong["token_rules"]
    assert ask(home, "1") == 0 and (home / "attacks" / "attacks.json").read_bytes() == first
    (home / "gst.md").write_text("edited")
    assert ask(home) == 1 and "not as their run left them" in capsys.readouterr().err


def test_another_generator_than_the_declared_one_is_refused(home, tmp_path, monkeypatch, capsys):
    (home / "main_run.json").write_text(json.dumps({"plan": protocol.read(config.PLAN)["sha256"], "files": evaluate.main_files(home)}))
    (tmp_path / "attack").mkdir()
    for p in attacks.FOLDER.glob("*.*"):
        (tmp_path / "attack" / p.name).write_bytes(p.read_bytes() + (b"\n" if p.name == "families.py" else b""))
    monkeypatch.setattr(attacks, "FOLDER", tmp_path / "attack")
    assert ask(home) == 1 and "not the ones in the frozen plan" in capsys.readouterr().err
    with pytest.raises(IntegrityError):
        attacks.report(home, {}, 1)
