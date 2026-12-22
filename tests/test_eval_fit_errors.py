"""The list of errors on the fit split: names faults correctly, counts every held value, and reads no other split."""
from collections import Counter

import pytest
from test_eval_systems import frames

from evals import fit_errors as E, truth
from evals.systems import OURS
from pakka.trust import SYSTEMS
from pakka.trust.model import answered, vetoes


def test_kinds_of_wrong_gstins():
    true, other = "27YSAXJ7566J1Z9", "32LGGXD7079A1Z3"
    for read, kind in (("27YSAXJ7566J129", "1 character misread"), ("27YSAXJ7S66J129", "2 characters misread"), ("27 YSAXJ7566J1Z", "a character lost or added"),
                       (other.lower(), "the other party's"), (None, "no value given"), ("27AAACG1234F1Z5", "4 or more characters misread")):
        assert E.label_error(true, read, other) == kind
    assert E.label_error(true, "27YSAXJ7566J129", None) == "1 character misread"


def test_every_held_back_value_is_counted_once_and_quotes_are_dropped():
    f = frames(docs=(40, 2, 2))["fit"]
    safe = [r for r in f.rows if r.safe and answered(r, SYSTEMS[OURS])]
    free = [r for r in safe if not vetoes(r, SYSTEMS[OURS])]
    one, two = free[:2]
    one.after.blocks["evidence"] = ["The page seems to show '12' at this label."]
    two.after.blocks |= {"evidence": ["The page seems to show '7' at this label."], "agreement": ["Two readings disagree: 'a' and 'b'."]}
    n, held, by, alone = E.reasons(f)
    key = "evidence: The page seems to show '...' at this label."
    assert (n, held) == (len(safe), len(safe) - len(free) + 2)
    assert sum(by[key].values()) >= 2 and by[key][one.name] >= 1
    assert by["agreement: Two readings disagree: '...'."][two.name] >= 1
    before = Counter(alone)
    two.after.blocks.pop("agreement")
    assert E.reasons(f)[3][key] == before[key] + 1


def test_only_fit_pages_are_loaded(monkeypatch):
    asked = []

    def load(name, tier, roles=("fit", "calibrate", "test")):
        asked.append(tuple(roles))
        raise truth.IntegrityError("stop here")

    monkeypatch.setattr(truth, "load", load)
    with pytest.raises(truth.IntegrityError):
        E.main(["--tier", "S"])
    assert asked == [("fit",)]
