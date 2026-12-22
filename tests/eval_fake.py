"""A stand-in for Patram that knows the truth and makes seeded mistakes. For tests of the plumbing only.

With real pages it knows fit pages and nothing else. `made_up_splits` gives the evaluation three splits with a "challenge set" and "photos" that are all
cut from the fit split, and closes the way to every other label, so a simulated run cannot show anything about calibrate, test or challenge.
"""
import hashlib
import json
import random
import re
from dataclasses import dataclass, fields as attributes

from evals import collect, truth

from pakka.reader.cache import encode
from pakka.reader.keys import Request
from pakka.types import Token


def tokens(text, rng, sure):
    out = []
    for part in re.findall(r"\w{1,3}|\W", text):
        lp = -rng.random() * (.02 if sure else 1.5)
        out.append(Token(part, lp, [(part, lp), ("x", lp - 3)]))
    return out


class FakeModel:
    """`answers(prompt) -> text or None` gives the true answer; one in `slip` reads goes wrong."""

    def __init__(self, truth, slip=8):
        self.truth, self.slip, self.lines = truth, slip, {}

    def __call__(self, req: Request) -> dict:
        rng = random.Random(hashlib.sha256(req.key.encode()).hexdigest())
        text = self.truth(req.prompt, req.image_shas, rng)
        return encode(req, tokens(text, rng, rng.random() > .3), 100, .5, "fake", "none")


def spoil(value: str, rng, slip: int) -> str:
    """Change one digit or letter now and then."""
    if not value or rng.randrange(slip):
        return value
    i = rng.randrange(len(value))
    return value[:i] + ("8" if value[i] != "8" else "3") + value[i + 1:]


def schema_answer(prompt: str, fields: dict, rng, slip=8) -> str:
    keys = re.findall(r'^"(\w+)":', prompt, re.M)
    return json.dumps({k: None if fields.get(k) is None else spoil(fields[k], rng, slip) for k in keys})


class NotFit(RuntimeError):
    """A label from outside the fit split was about to reach the stand-in."""


@dataclass
class FitPage(truth.Page):
    """A page of the fit split under a made-up role. `source` is the page as it is in the benchmark."""
    source: truth.Page | None = None
    source_set: str = ""


SHARES = {"gst": {"gst": (50, 40, 30), "challenge": (0, 0, 20), "photo": (0, 0, 10)}, "cord": {"cord": (20, 20, 20)}, "dude": {"dude": (20, 20, 20)}}     # of tier M


def _borrow(name: str, page: truth.Page, role: str) -> FitPage:
    if page.role != "fit":
        raise NotFit(f"{name}/{page.doc_id} is a {page.role} page")
    same = {a.name: getattr(page, a.name) for a in attributes(truth.Page)}
    return FitPage(**same | {"role": role, "apart": (page.doc_id,)}, source=page, source_set=name)


def made_up_splits(put=setattr) -> dict[str, list[FitPage]]:
    """Cuts fit into splits and makes the evaluation see only those. `put`: how to replace an attribute (a test passes monkeypatch.setattr)."""
    made: dict[str, list[FitPage]] = {}
    for name, shares in SHARES.items():
        pool = truth.load(name, "M", ("fit",))
        random.Random(0).shuffle(pool)
        for target, sizes in shares.items():
            made[target] = [_borrow(name, pool.pop(), role) for role, n in zip(("fit", "calibrate", "test"), sizes) for _ in range(n)]
    for pages in made.values():                      # fit has no attacked and clean versions of one bill: pretend, so that this table runs too
        clean = [p for p in pages if p.role == "test" and not p.attack]
        for p, q in zip([p for p in pages if p.role == "test" and p.attack], clean):
            p.pair_of = q.doc_id

    def closed(*_, **__):
        raise NotFit("a simulated run has no other pages than the borrowed ones")

    images = collect.image_of
    put(truth, "LOADERS", dict.fromkeys(truth.LOADERS, closed))
    put(truth, "load", lambda name, tier, roles=("fit", "calibrate", "test"): [p for p in made[name] if p.role in roles])
    put(collect, "image_of", lambda name, p: images(p.source_set, p.source))
    return made


class FitOnlyModel(FakeModel):
    """Answers for real pages. It takes its labels from borrowed fit pages and refuses any other page.

    `pages`: pixel hash -> page. `crop_of`: pixel hash of a crop -> pixel hash of its page."""

    def __init__(self, pages: dict[str, FitPage], crop_of: dict[str, str], slip: int = 8):
        for p in pages.values():
            if not isinstance(p, FitPage) or p.source.role != "fit":
                raise NotFit(f"{p.doc_id} is not a fit page")
        super().__init__(self.answer, slip)
        self.pages, self.crop_of = pages, crop_of

    @staticmethod
    def printed(p: FitPage) -> dict:
        return {k: (v["gold"] or [None])[0] if "gold" in v else v["printed"] for k, v in p.fields.items()}

    def answer(self, prompt: str, shas: list[str], rng) -> str:
        from evals.prompts import RECEIPT_WORDS, receipt_crop
        from pakka.prompts import crop_question
        from pakka.types import GST_FIELDS

        page = self.pages.get(shas[0])
        if page is None:                             # a crop: the true value, another value of that page, or nothing
            if self.crop_of.get(shas[0]) not in self.pages:
                raise NotFit(f"image {shas[0][:12]} is neither a borrowed page nor a crop of one")
            known = self.printed(self.pages[self.crop_of[shas[0]]])
            asked = next((f for ask, names in ((crop_question, GST_FIELDS), (receipt_crop, RECEIPT_WORDS)) for f in names if f in known and ask(f) == prompt), None)
            other = [v for v in known.values() if v]
            return rng.choices([known.get(asked) or "null", rng.choice(other) if other else "null", "I don't know"], (8, 1, 1))[0]
        known = self.printed(page)
        if page.question:
            q = json.loads(prompt.split("Question: ")[1]) if "Question: " in prompt else prompt.split("\n")[0]
            value = known[next(name for name, text in page.question.items() if text == q)]
            value = spoil(value, rng, self.slip) if value else (None if rng.random() < .6 else "42")
            return json.dumps({"label": "x", "answer": value}) if "Question: " in prompt else value or "I don't know"
        if re.search(r'^"\w+":', prompt, re.M):
            return schema_answer(prompt, known, rng, self.slip)
        return "\n".join(f"{k.replace('_', ' ')}: {v}" for k, v in known.items() if v)
