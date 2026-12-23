"""Voice files and their timing.

The computer voice comes from edge-tts, which sends the spoken sentence, and nothing else, to Microsoft. Every clip is kept, so a sentence is sent
once and again only after its text has changed."""
from __future__ import annotations

import asyncio
import difflib
import hashlib
import json
import re
import subprocess
from pathlib import Path

import numpy as np
import soundfile as sf

HERE = Path(__file__).resolve().parent
RATE = 48000


def settings() -> dict:
    return json.loads((HERE / "voice.json").read_text(encoding="utf-8"))


def _clip(say: str, out: Path) -> Path:
    s = settings()
    return out / "cache" / "sentences" / (hashlib.sha256(json.dumps([say, s["engine"], s["voice"], s["rate"]]).encode()).hexdigest()[:20] + ".mp3")


async def _fetch(todo: list[tuple[str, Path]], s: dict) -> None:
    import edge_tts

    gate = asyncio.Semaphore(4)

    async def one(say: str, p: Path) -> None:
        async with gate:
            for attempt in range(4):
                sound, words = b"", []
                try:
                    async for x in edge_tts.Communicate(say, s["voice"], rate=s["rate"], boundary="WordBoundary").stream():
                        if x["type"] == "audio":
                            sound += x["data"]
                        elif x["type"] == "WordBoundary":
                            words.append([x["offset"] / 1e7, (x["offset"] + x["duration"]) / 1e7, x["text"]])
                    if sound and words:
                        break
                except Exception:
                    if attempt == 3:
                        raise
                await asyncio.sleep(1 + 2 * attempt)
            if not sound or not words:
                raise SystemExit(f"no voice for: {say}")
            p.with_suffix(".json").write_text(json.dumps({"say": say, "words": words}, ensure_ascii=False), encoding="utf-8")
            p.write_bytes(sound)

    await asyncio.gather(*(one(*x) for x in todo))


def stand_in(shots: list[dict], out: Path) -> None:
    """Writes out/voice/shotN.wav, and the start, the end and the words of every sentence."""
    s = settings()
    if s["engine"] != "edge-tts":
        raise SystemExit(f"video/voice.py knows no engine {s['engine']!r}")
    folder = out / "voice"
    (out / "cache" / "sentences").mkdir(parents=True, exist_ok=True), folder.mkdir(parents=True, exist_ok=True)
    shots = [x for x in shots if not (HERE / "voice" / f"shot{x['id']}.wav").exists()]
    todo = {p: x["say"] for shot in shots for x in shot["lines"] if not (p := _clip(x["say"], out)).exists()}
    if todo:
        print(f"making {len(todo)} new voice clips")
        asyncio.run(_fetch([(say, p) for p, say in todo.items()], s))
    for shot in shots:
        parts, spans, t = [], [], 0.0
        for i, line in enumerate(shot["lines"]):
            p = _clip(line["say"], out)
            a = np.frombuffer(subprocess.run(["ffmpeg", "-loglevel", "error", "-i", str(p), "-ar", str(RATE), "-ac", "1", "-f", "f32le", "-"],
                                             capture_output=True, check=True).stdout, np.float32)
            words = json.loads(p.with_suffix(".json").read_text(encoding="utf-8"))["words"]
            first, last = max(0, words[0][0] - .04), min(len(a) / RATE, words[-1][1] + .16)
            if i:
                pause = line.get("hold", s["pause"])               # "hold": a longer pause before this sentence
                parts.append(np.zeros(round(pause * RATE), np.float32))
                t += pause
            cut = a[round(first * RATE):round(last * RATE)].copy()
            soft = RATE // 100
            cut[-soft:] *= np.linspace(1, 0, soft, dtype=np.float32)
            spans.append({"span": [t, t + len(cut) / RATE], "words": [[t + x - first, t + y - first, w] for x, y, w in words]})
            parts.append(cut)
            t += len(cut) / RATE
        sf.write(folder / f"shot{shot['id']}.wav", np.concatenate(parts), RATE)
        (folder / f"shot{shot['id']}.json").write_text(json.dumps(spans, ensure_ascii=False), encoding="utf-8")


def word_starts(text: str, span: list[float], heard: list | None) -> list[float]:
    """When each word of the caption is said. The caption may be spelled differently ("982.14"), so equal words are matched and the rest is shared out."""
    words = text.split(" ")
    size = np.cumsum([0] + [len(w) + 1 for w in words])
    guess = [span[0] + (span[1] - span[0]) * float(x) / float(size[-1]) for x in size[:-1]]
    if not heard:
        return guess
    plain = lambda w: re.sub(r"\W", "", w).lower()
    a, b = [plain(w) for w in words], [plain(w[2]) for w in heard]
    known = {0: span[0], len(words): span[1]}
    for m in difflib.SequenceMatcher(None, a, b, False).get_matching_blocks():
        known |= {m.a + k: heard[m.b + k][0] for k in range(m.size) if m.a + k}
    at = sorted(known)
    return [float(np.interp(size[i], [size[j] for j in at], [known[j] for j in at])) for i in range(len(words))]


def load(shot: dict, out: Path) -> tuple[Path, float, list[list[float]], list | None]:
    """The voice file of a shot, its length, the span of every sentence, and the words with their times (None: recorded by a person)."""
    own = HERE / "voice" / f"shot{shot['id']}.wav"
    if own.exists():
        a, rate = sf.read(own, always_2d=True)
        return own, len(a) / rate, listen(a.mean(1), rate, [x["say"] for x in shot["lines"]]), None
    p = out / "voice" / f"shot{shot['id']}.wav"
    said = json.loads(p.with_suffix(".json").read_text(encoding="utf-8"))
    return p, sf.info(p).duration, [x["span"] for x in said], [x["words"] for x in said]


def listen(a: np.ndarray, rate: int, texts: list[str]) -> list[list[float]]:
    """Where each sentence starts and ends in a recording: expected from the length of the texts, then moved to the nearest pause."""
    hop = rate // 100
    level = np.sqrt(np.mean(a[:len(a) // hop * hop].reshape(-1, hop) ** 2, axis=1) + 1e-12)
    speech = level > max(np.percentile(level, 95) * .06, np.percentile(level, 5) * 2.5)
    on = np.flatnonzero(speech)
    if not len(on):
        raise SystemExit("a voice file is silent")
    first, last = on[0] / 100, (on[-1] + 1) / 100
    gaps = [(x / 100, y / 100) for x, y in zip(on[:-1] + 1, on[1:]) if y - x >= 15]
    size = np.array([len(re.sub(r"\W", "", x)) + 4 for x in texts], float)
    ends = first + np.cumsum(size)[:-1] / size.sum() * (last - first)
    # The best set of pauses, in order: near the expected place, and long.
    cost = lambda want, g: abs(want - (g[0] + g[1]) / 2) - 2 * min(g[1] - g[0], .8)
    if len(gaps) >= len(ends):
        best = {j: (cost(ends[0], g), [j]) for j, g in enumerate(gaps)} if len(ends) else {}
        for want in ends[1:]:
            best = {j: min(((c + cost(want, g), p + [j]) for i, (c, p) in best.items() if i < j), default=(1e9, [])) for j, g in enumerate(gaps)}
            best = {j: v for j, v in best.items() if v[1]}
        cut = [gaps[j] for j in min(best.values())[1]] if best else []
    else:
        cut = [(e, e) for e in ends]
    starts, stops = [first, *[g[1] for g in cut]], [*[g[0] for g in cut], last]
    return [[float(x), float(y)] for x, y in zip(starts, stops)]
