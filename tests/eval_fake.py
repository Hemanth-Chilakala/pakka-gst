"""A stand-in for Patram that knows the truth and makes seeded mistakes. For tests of the plumbing only."""
import hashlib
import json
import random
import re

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
