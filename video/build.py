"""Makes the submission video again from scratch.

    python video/build.py            the video, with a red RESULT MISSING for every number that is not there yet
    python video/build.py --final    the same, but stops while a number is missing
    python video/build.py --only 3 7 some shots, for a quick look
    python video/build.py --bills    which demo bills could be shown in which shot (the choice is in video/bills.json)
    python video/build.py --script   writes the spoken text into docs/VIDEO_SCRIPT.md

Needs ffmpeg and Chrome or Edge. Everything else (packages, voice clips, frames, the video) goes to local/video/ in this project.
While app/demo_v2 is not there, version 1's demo bills stand in and every shot with them is stamped as a draft.
The app is recorded as it is now: after a change of its look, run the same command again."""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
OUT = Path(os.environ.get("PAKKA_VIDEO_OUT", ROOT / "local" / "video"))
MISSING = "RESULT MISSING"
LEAD, TAIL, LIMIT, LUFS = .3, .5, 175.0, -16.0


def own_python() -> None:
    """Runs again inside local/video/venv, which it makes the first time. Nothing is installed or written elsewhere."""
    tmp = OUT / "tmp"
    tmp.mkdir(parents=True, exist_ok=True)
    os.environ |= {"TEMP": str(tmp), "TMP": str(tmp), "TMPDIR": str(tmp), "PIP_CACHE_DIR": str(OUT / "cache" / "pip"), "PYTHONUTF8": "1", "PYTHONDONTWRITEBYTECODE": "1"}
    py = OUT / "venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if Path(sys.prefix).resolve() == (OUT / "venv").resolve():
        return
    if not py.exists():
        subprocess.run([sys.executable, "-m", "venv", str(OUT / "venv")], check=True)
    want, done = (HERE / "requirements.txt").read_text(), OUT / "venv" / "installed.txt"
    if not done.exists() or done.read_text() != want:
        subprocess.run([str(py), "-m", "pip", "install", "-q", "--disable-pip-version-check", "-r", str(HERE / "requirements.txt")], check=True)
        done.write_text(want)
    raise SystemExit(subprocess.run([str(py), str(Path(__file__).resolve()), *sys.argv[1:]]).returncode)


# ---- numbers and text ---------------------------------------------------------------------------------------------------------------
def empty(d: dict, before: str = "") -> list[str]:
    return [x for k, v in d.items() if not k.startswith("_") for x in (empty(v, f"{before}{k}.") if isinstance(v, dict) else [before + k] if v is None else [])]


def side(d: dict, above: str, below: str) -> str | None:
    """'Clearly' only if the whole 95% interval is on one side of zero."""
    return None if d["low"] is None or d["high"] is None else above if d["low"] > 0 else below if d["high"] < 0 else "unclear"


def outcome(r: dict) -> str | None:
    return side(r["difference"], "ahead", "behind")


def wrong(r: dict) -> str | None:
    return side(r["wrong_difference"], "higher", "lower")


def target(r: dict) -> str | None:
    return None if r["target_met"] is None else "met" if r["target_met"] else "missed"


def certificate(r: dict) -> str | None:
    c = r["certificate"]
    assert (c["passed"], c["strict_passed"]) == (c["baseline_passed"], c["baseline_strict_passed"]), "the slide says one outcome of this test for both systems"
    return None if None in (c["passed"], c["strict_passed"]) else "none" if not c["passed"] else "both" if c["strict_passed"] else "one"


CHOICES = {"outcome": outcome, "wrong": wrong, "target": target, "certificate": certificate, "strict_target": lambda r: "both" if r["strict_missed"] else "not_both", "stopped": lambda r: r["stopped"]}


def written(shots: list[dict], r: dict) -> list[dict]:
    """The script with the numbers and the sentences that fit them."""
    def fill(text: str, gap: str) -> str:
        def one(m):
            a, b = m[1].split(".")
            v = r[a][b]
            return gap if v is None else f"{v:.1f}" if b.endswith("percent") else str(v)
        return re.sub(r"\{([\w.]+)\}", one, text)

    out = []
    for shot in shots:
        lines, silent = [], []                                     # silent: on the slide, not said
        for x in shot["lines"]:
            to = silent if x.get("silent") else lines
            hold, about = x.get("hold"), x.get("choose")
            if about:
                pick = CHOICES[about](r)
                x = x[pick] if pick else {"text": MISSING, "say": "Result missing."}
            to.append({"text": fill(x["text"], MISSING), "say": fill(x.get("say", x["text"]), "result missing")} | ({"hold": hold} if hold else {}) | ({"about": about, "short": x.get("short")} if about else {}))
        out.append(shot | {"lines": lines, "silent": silent})
    return out


def captions(lines: list[dict], spans: list[list[float]], heard: list | None) -> list[tuple[float, float, str]]:
    """Two lines at most. A long sentence becomes several captions, cut at punctuation where possible."""
    from voice import word_starts

    out = []
    for n, (line, (a, b)) in enumerate(zip(lines, spans)):
        words = line["text"].split(" ")
        when = [*word_starts(line["text"], [a, b], heard and heard[n]), b]
        parts = -(-len(line["text"]) // 118)
        cuts, size = [0], len(line["text"]) / parts
        for i in range(1, parts):
            at = [len(" ".join(words[:k])) for k in range(len(words) + 1)]
            cuts.append(min(range(cuts[-1] + 1, len(words)), key=lambda k: abs(at[k] - i * size) - 14 * (words[k - 1][-1] in ".,:?")
                            + 99 * (words[k - 1] == "RESULT")))
        for i, j in zip(cuts, [*cuts[1:], len(words)]):
            t0, t1 = when[i], when[j]
            out.append((t0 + LEAD - (.08 if i == 0 else 0), t1 + LEAD + (.25 if j == len(words) else 0), " ".join(words[i:j])))
    # A caption stays until the next one when the pause is short.
    return [(a, out[k + 1][0] if k + 1 < len(out) and out[k + 1][0] - b < .6 else b, x) for k, (a, b, x) in enumerate(out)]


# ---- one shot -----------------------------------------------------------------------------------------------------------------------
def slide_data(r: dict, script: list[dict]) -> dict:
    import bills

    c, now = bills.chosen(), 2 if bills.ready() else 1

    def crop(release: int, x: dict) -> dict:
        if x.get("image"):
            return {"image": (ROOT / x["image"]).as_uri()} | {k: x[k] for k in ("width", "box", "accepted_box", "view", "note")}
        b = bills.index(release)[x["bill"]]
        return {"image": (bills.folder(release) / b["image"]).as_uri(), "width": b["width"], "box": bills.key()[x["bill"]][x["field"]]["box"], "note": "A synthetic development bill, not from the test"}

    f = bills.result(now, c["stopped"]["bill"])["by"][c["stopped"]["field"]]
    one = json.loads((ROOT / "results" / "gst.json").read_text(encoding="utf-8"))["stats"]["ours"]
    figure = ROOT / r["figure"] if r["figure"] else None
    names = json.loads((HERE / "voice.json").read_text(encoding="utf-8"))
    own = all((HERE / "voice" / f"shot{x['id']}.wav").exists() for x in script)
    return {"results": r, "demo": r["demo"], "crops": {"trained": crop(1, c["trained"]), "fails": crop(now, c["fails"])},
            "stopped": f | {"why": f["reasons"][bills.reason(f)], "seen": f["signals"]["evidence"] == f["signals"]["both"] == 1},
            "version1": {"wrong": int(one["wrong_rate"]["num"]), "accepted": int(one["wrong_rate"]["den"]), "strict": int(one["strict_rate"]["num"])},
            "short": {x["about"]: x["short"] for s in script for x in s["lines"] + s["silent"] if x.get("about")},
            "figure": figure.as_uri() if figure and figure.exists() else None, "voice": "" if own else names["credit"]}


def stamp(shot: int, r: dict, trial: bool, ready: bool) -> str | None:
    """What of this shot is not final, written on the picture."""
    if shot == 7:
        return "DRAFT: TRIAL NUMBERS, NOT RESULTS" if trial else f"DRAFT: {MISSING}" if empty({k: v for k, v in r.items() if k not in ("demo", "repository_url")}) else None
    if shot == 9:
        return None if r["repository_url"] else "DRAFT: LINK MISSING"
    if ready or shot == 6:
        return None
    return "DRAFT: STAND-IN VALUE" if shot == 4 else "DRAFT: BILLS OF VERSION 1"


def wait_for(url: str, server: subprocess.Popen) -> bytes:
    for _ in range(120):
        if server.poll() is not None:
            break
        try:
            return urllib.request.urlopen(url, timeout=5).read()
        except OSError:
            time.sleep(.25)
    raise SystemExit("the app did not start: python -m app --version 2 --demo")


def one_shot(shot: dict, r: dict, script: list[dict], mark: str | None) -> None:
    from playwright.sync_api import sync_playwright

    import bills
    import shots
    import voice
    from stage import DPR, VIEW, Stage

    n = shot["id"]
    _, seconds, spans, heard = voice.load(shot, OUT)
    length = LEAD + seconds + shot.get("tail", TAIL)
    folder = OUT / "frames" / f"shot{n}"
    shutil.rmtree(folder, ignore_errors=True)
    s = Stage([a + LEAD for a, _ in spans], length, folder)
    s.figure = shot.get("figure", False)
    with socket.socket() as k:
        k.bind(("127.0.0.1", 0))
        port = k.getsockname()[1]
    data, url = slide_data(r, script), f"http://127.0.0.1:{port}"
    server = subprocess.Popen([sys.executable, "-B", "-m", "app", "--version", "2", "--demo", "--demo-dir", str(bills.folder(2 if bills.ready() else 1)), "--port", str(port)], cwd=ROOT, stdout=subprocess.DEVNULL)
    try:
        bills.check(bills.chosen(), json.loads(wait_for(url + "/api/state", server)))
        with sync_playwright() as p:
            for channel in ("chrome", "msedge", None):
                try:
                    browser = p.chromium.launch(channel=channel)
                    break
                except Exception:
                    if channel is None:
                        raise
            context = browser.new_context(viewport={"width": VIEW[0], "height": VIEW[1]}, device_scale_factor=DPR, locale="en-IN")

            def app():
                page = context.new_page()
                page.goto(url)
                page.locator("#bill-list-body tr").first.wait_for()
                page.wait_for_timeout(300)
                return page

            def slide(name):
                page = context.new_page()
                page.goto((HERE / "slides" / "slides.html").as_uri())
                page.evaluate("([n, d]) => window.show(n, d)", [name, data])
                return page

            shots.SHOTS[n](s, slide, app)
            browser.close()
    finally:
        server.kill()
    if s.t > length:
        s.late.append(f"the last action ends {s.t - length:.1f} s after the shot")
    s.render(OUT / "shots" / f"shot{n}.mp4", captions(shot["lines"], spans, heard), mark)
    for x in s.late:
        print(f"shot {n}: {x}", flush=True)


# ---- the whole video ----------------------------------------------------------------------------------------------------------------
def ffmpeg(*args) -> str:
    done = subprocess.run(["ffmpeg", "-y", "-hide_banner", *map(str, args)], capture_output=True, text=True, encoding="utf-8")
    if done.returncode:
        raise SystemExit(done.stderr[-2000:])
    return done.stderr


def level(shot: dict) -> Path:
    """The voice of a shot at the common loudness, padded to the length of its picture."""
    import numpy as np
    import soundfile as sf

    import voice

    src, seconds, _, _ = voice.load(shot, OUT)
    clean = voice.settings()["filter"]
    base = f"{clean},loudnorm=I={LUFS}:TP=-1.5:LRA=11"
    m = json.loads(re.findall(r"\{[^{}]*\}", ffmpeg("-nostats", "-i", src, "-af", base + ":print_format=json", "-f", "null", "-"))[-1])
    out = OUT / "shots" / f"shot{shot['id']}.wav"
    total = round((LEAD + seconds + shot.get("tail", TAIL)) * 30) / 30
    ffmpeg("-i", src, "-af", f"{base}:measured_I={m['input_i']}:measured_TP={m['input_tp']}:measured_LRA={m['input_lra']}:measured_thresh={m['input_thresh']}:offset={m['target_offset']}:linear=true,"
           "aresample=48000", "-ac", 2, out)
    # Exactly as many samples as the picture needs: a small difference in every shot would add up until voice and picture no longer match.
    a, rate = sf.read(out, dtype="float32")
    full = np.zeros((round(total * rate), 2), np.float32)
    at = round(LEAD * rate)
    a = a[:len(full) - at]
    full[at:at + len(a)] = a
    sf.write(out, full, rate)
    return out


def srt(entries: list[tuple[float, float, str]]) -> str:
    def clock(t):
        ms = round(t * 1000)
        return f"{ms // 3600000:02}:{ms // 60000 % 60:02}:{ms // 1000 % 60:02},{ms % 1000:03}"
    return "\n".join(f"{i}\n{clock(a)} --> {clock(b)}\n{x}\n" for i, (a, b, x) in enumerate(entries, 1))


def write_script(shots: list[dict]) -> None:
    """The table in docs/VIDEO_SCRIPT.md, so that a person can read it aloud."""
    path = ROOT / "docs" / "VIDEO_SCRIPT.md"
    rows = ["| Shot | On screen | Spoken |", "|---|---|---|"]
    for s in shots:
        rows.append(f"| {s['id']}. {s['title']} | {s['screen']} | {' '.join(x['text'] for x in s['lines'])} |")
    text = path.read_text(encoding="utf-8")
    a, b = "<!-- script: made by python video/build.py --script -->", "<!-- end of script -->"
    head, rest = text.split(a)
    path.write_text(head + a + "\n" + "\n".join(rows) + "\n" + b + rest.split(b)[1], encoding="utf-8", newline="\n")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--final", action="store_true")
    ap.add_argument("--join", action="store_true", help="only join the shots made last time (the voice must be the same)")
    ap.add_argument("--script", action="store_true")
    ap.add_argument("--bills", action="store_true")
    ap.add_argument("--only", nargs="+", type=int)
    ap.add_argument("--results", type=Path, default=HERE / "results.json", help="another file, to try the layout; the video is then marked as a trial")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--shot", type=int, help=argparse.SUPPRESS)
    a = ap.parse_args()
    sys.path.insert(0, str(HERE))
    if a.bills:
        import bills
        print(bills.candidates())
        return 0
    raw = json.loads((HERE / "script.json").read_text(encoding="utf-8"))["shots"]
    r = json.loads(a.results.read_text(encoding="utf-8"))
    trial = a.results.resolve() != (HERE / "results.json").resolve()
    import bills

    chosen_bills, ready = bills.chosen(), bills.ready()
    gaps = ([] if ready else ["app/demo_v2 (make it with: python -m app.build_real_demo --version 2)"]) + empty(r) + ([f"figure ({r['figure']} is not there)"] if r["figure"] and not (ROOT / r["figure"]).exists() else [])
    if a.final and (gaps or trial or a.only):
        print("NOT MADE. --final needs the whole video, video/results.json and every number in it. Missing:\n  " + "\n  ".join(gaps or ["-"]))
        return 1
    bills.check(chosen_bills)
    r |= {"demo": bills.values(chosen_bills), "stopped": bills.kind(chosen_bills)}
    script = written(raw, r)
    if a.script:
        write_script(script)
        return 0
    if a.shot:
        one_shot(next(s for s in script if s["id"] == a.shot), r, script, stamp(a.shot, r, trial, ready))
        return 0

    import voice

    start = time.time()
    own_python_env = [sys.executable, str(Path(__file__).resolve()), "--results", str(a.results)]
    chosen = [s for s in script if not a.only or s["id"] in a.only]
    (OUT / "shots").mkdir(parents=True, exist_ok=True)
    voice.stand_in(chosen, OUT)
    print(f"voice ready after {time.time() - start:.0f} s")
    with ThreadPoolExecutor(a.workers) as pool:
        codes = [] if a.join else list(pool.map(lambda s: subprocess.run([*own_python_env, "--shot", str(s["id"])]).returncode, chosen))
    if any(codes):
        print("Failed shots:", [s["id"] for s, c in zip(chosen, codes) if c])
        return 1
    name = "pakka_final" if a.final else "pakka_trial" if trial else "pakka_draft"
    name += "_shots_" + "_".join(map(str, a.only)) if a.only else ""
    entries, t, own = [], 0.0, []
    for s in chosen:
        _, seconds, spans, heard = voice.load(s, OUT)
        entries += [(t + x, t + y, z) for x, y, z in captions(s["lines"], spans, heard)]
        own += [s["id"]] * (heard is None)
        t += round((LEAD + seconds + s.get("tail", TAIL)) * 30) / 30
    (OUT / f"{name}.srt").write_text(srt(entries), encoding="utf-8")
    with ThreadPoolExecutor(4) as pool:
        wavs = list(pool.map(level, chosen))
    lists = []
    for kind, files in (("v", [OUT / "shots" / f"shot{s['id']}.mp4" for s in chosen]), ("a", wavs)):
        lists.append(OUT / "shots" / f"{name}_{kind}.txt")
        lists[-1].write_text("".join(f"file '{p.name}'\n" for p in files), encoding="utf-8")
    film = OUT / f"{name}.mp4"
    ffmpeg("-f", "concat", "-i", lists[0], "-f", "concat", "-i", lists[1], "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
           "-map_metadata", "-1", "-metadata", "title=Pakka", "-movflags", "+faststart", film)
    print(f"{film}\nlength {int(t // 60)}:{t % 60:04.1f}, made in {time.time() - start:.0f} s. Voice by a person: shots {own or 'none'}. Still open: {len(gaps)}")
    if t > LIMIT:
        print("TOO LONG: our own limit is 2:55")
        return 1
    return 0


if __name__ == "__main__":
    own_python()
    raise SystemExit(main())
