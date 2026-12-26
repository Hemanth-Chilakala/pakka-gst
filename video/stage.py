"""One shot: drives a real page, and turns what it did into frames.

The page is captured at 2x after every change. Pointer, zoom and fades are added between captures, so that the same input always gives the
same smooth video, however busy the computer is."""
from __future__ import annotations

import subprocess
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

W, H, BAND, FPS = 1920, 1080, 120, 30        # the band below the picture belongs to the captions, so they never cover content
PH = H - BAND
VIEW = (1600, 800)                           # the page, in CSS pixels
DPR = 2.4                                    # captured at 3840 x 1920
INK, PAPER, RED = (18, 42, 38), (255, 255, 255), (255, 92, 92)
MISSING = "RESULT MISSING"
SEEN = "e => { const b = e.getBoundingClientRect(), h = document.elementFromPoint(b.x + b.width / 2, b.y + b.height / 2); return !!h && (e.contains(h) || h.contains(e)); }"


def ease(x: float) -> float:
    x = min(1.0, max(0.0, x))
    return x * x * x * (x * (6 * x - 15) + 10)


class Stage:
    def __init__(self, cues: list[float], length: float, folder: Path):
        self.cues, self.length, self.folder, self.t = cues, length, folder, 0.0
        self.page = None
        self.shots: list[tuple[float, float, Path]] = []            # time, fade, picture
        self.cams: list[tuple[float, float, tuple]] = [(0.0, 0.0, (VIEW[0] / 2, VIEW[1] / 2, VIEW[0]))]
        self.moves: list[tuple[float, float, tuple]] = []
        self.clicks: list[float] = []
        self.pointer: list[tuple[float, bool]] = [(0.0, False)]
        self.marks: list[list] = []                                 # start, end, box on the page, words
        self.late: list[str] = []
        folder.mkdir(parents=True, exist_ok=True)

    # ---- directions -------------------------------------------------------------------------------------------------------------
    def cue(self, i: int, offset: float = 0.0) -> None:
        """Wait for sentence i (from 0). Being behind is reported: picture and voice would no longer match."""
        want = self.cues[i] + offset
        if self.t > want + .5:
            self.late.append(f"sentence {i + 1}: picture is {self.t - want:.1f} s late")
        self.t = max(self.t, want)

    def wait(self, seconds: float) -> None:
        self.t += seconds

    def use(self, page, pointer: bool, fade: float = .45) -> None:
        self.page = page
        self.pointer.append((self.t, pointer))
        self.cams.append((self.t, 0.0, (VIEW[0] / 2, VIEW[1] / 2, VIEW[0])))
        self.snap(fade)

    def snap(self, fade: float = .3) -> None:
        self.page.wait_for_timeout(350)
        path = self.folder / f"{len(self.shots):02d}.png"
        self.page.screenshot(path=str(path), animations="disabled", caret="hide")
        self.shots.append((self.t, fade, path))

    def step(self, n: int, fade: float = .4) -> None:
        """The next part of a slide."""
        self.page.evaluate("n => window.step(n)", n)
        self.snap(fade)

    def box(self, *targets) -> tuple[float, float, float, float]:
        got = [t.bounding_box() if hasattr(t, "bounding_box") else dict(zip(("x", "y", "width", "height"), t)) for t in targets]
        if any(g is None for g in got):
            raise RuntimeError("an element of this shot is not on the page")
        x0, y0 = min(g["x"] for g in got), min(g["y"] for g in got)
        return x0, y0, max(g["x"] + g["width"] for g in got), max(g["y"] + g["height"] for g in got)

    def zoom(self, *targets, pad: float = 40, dur: float = 1.5, most: float = 2.4) -> None:
        """Runs while the script goes on. Without a target: back to the whole page."""
        if targets:
            x0, y0, x1, y1 = self.box(*targets)
            w = min(VIEW[0], max(x1 - x0 + 2 * pad, 2 * (y1 - y0 + 2 * pad), VIEW[0] / most))
            cx = min(VIEW[0] - w / 2, max(w / 2, (x0 + x1) / 2))
            cy = min(VIEW[1] - w / 4, max(w / 4, (y0 + y1) / 2))
            cam = (cx, cy, w)
        else:
            cam = (VIEW[0] / 2, VIEW[1] / 2, VIEW[0])
        self.cams.append((self.t, dur, cam))

    def move(self, target, dur: float = .9, at: tuple[float, float] = (.5, .5)) -> None:
        if hasattr(target, "evaluate") and not target.evaluate(SEEN):
            raise RuntimeError(f"not in sight, so nothing can be pointed at: {target}")
        x0, y0, x1, y1 = self.box(target)
        x, y = x0 + (x1 - x0) * at[0], y0 + (y1 - y0) * at[1]
        if not self.moves:
            self.moves.append((self.t, 0.0, (VIEW[0] * .55, VIEW[1] * .72)))
        self.moves.append((self.t, dur, (x, y)))
        self.t += dur
        self.page.mouse.move(x, y)
        self.snap(.12)

    def click(self, fade: float = .35) -> None:
        self.t += .15
        self.clicks.append(self.t)
        self.page.mouse.down()
        self.page.mouse.up()
        self.t += .12
        self.page.wait_for_timeout(500)                             # the app scrolls smoothly by itself
        self.snap(fade)

    def mark(self, target, words: str = "", pad: float = 5) -> None:
        """A red frame around something, until unmark(). Drawn by the video, not by the app."""
        x0, y0, x1, y1 = self.box(target)
        self.marks.append([self.t, 1e9, (x0 - pad, y0 - pad, x1 + pad, y1 + pad), words])

    def unmark(self) -> None:
        for m in self.marks:
            m[1] = min(m[1], self.t)

    # ---- frames -----------------------------------------------------------------------------------------------------------------
    @staticmethod
    def _along(keys: list, t: float, zoom: bool):
        now = keys[0][2]
        for start, dur, goal in keys:
            if t < start:
                break
            p = 1.0 if dur == 0 else ease((t - start) / dur)
            if zoom:
                w = now[2] * (goal[2] / now[2]) ** p
                q = p if abs(goal[2] - now[2]) < 1 else (w - now[2]) / (goal[2] - now[2])
                now = (now[0] + (goal[0] - now[0]) * q, now[1] + (goal[1] - now[1]) * q, w)
            else:
                now = tuple(a + (b - a) * p for a, b in zip(now, goal))
        return now

    def render(self, out: Path, captions: list[tuple[float, float, str]], stamp: str | None) -> None:
        cap = Captions(captions, stamp)
        n = round(self.length * FPS)
        enc = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                                "-vf", "scale=out_color_matrix=bt709:out_range=tv", "-c:v", "libx264", "-preset", "fast", "-crf", "17", "-threads", "4",
                                "-pix_fmt", "yuv420p", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
                                "-movflags", "+faststart", str(out)], stdin=subprocess.PIPE)
        pictures: dict[Path, np.ndarray] = {}
        last_key, raw = None, b""
        for i in range(n):
            t = i / FPS
            k = max((j for j, s in enumerate(self.shots) if s[0] <= t + 1e-6), default=0)
            start, fade, path = self.shots[k]
            mix = 1.0 if k == 0 or fade == 0 else ease((t - start) / fade)
            cam = self._along(self.cams, t, True)
            before = self._along([c for c in self.cams if c[0] < start] or self.cams[:1], t, True) if mix < 1 else cam
            shown = [v for s, v in self.pointer if s <= t + 1e-6][-1]
            at = self._along(self.moves, t, False) if shown and self.moves and t >= self.moves[0][0] else None
            ring = next((t - c for c in self.clicks if 0 <= t - c < .45), None)
            marks = [(m[2], m[3], round(min(1.0, (t - m[0]) / .2, (m[1] - t) / .2), 2)) for m in self.marks if m[0] < t < m[1]]
            key = (k, mix, cam, at, ring, cap.at(t), tuple(marks))
            if key != last_key:
                want = {path} | ({self.shots[k - 1][2]} if mix < 1 else set())
                pictures = {p: pictures[p] if p in pictures else cv2.imread(str(p)) for p in want}
                pic = self._view(pictures[path], cam)
                if mix < 1:
                    pic = cv2.addWeighted(pic, mix, self._view(pictures[self.shots[k - 1][2]], before), 1 - mix, 0)
                for m in marks:
                    self._mark(pic, *m, cam, cap.font)
                if at:
                    self._pointer(pic, at, cam, ring)
                raw, last_key = np.vstack([cap.stamped(pic), cap.band(t)]).tobytes(), key
            enc.stdin.write(raw)
        enc.stdin.close()
        if enc.wait():
            raise RuntimeError("ffmpeg could not write the shot")

    @staticmethod
    def _view(img: np.ndarray, cam: tuple) -> np.ndarray:
        cx, cy, w = cam
        s = w * DPR / W                                             # picture pixels per output pixel
        x0, y0 = (cx - w / 2) * DPR, (cy - w / 4) * DPR
        m = np.array([[s, 0, x0 + (s - 1) / 2], [0, s, y0 + (s - 1) / 2]])
        return cv2.warpAffine(img, m, (W, PH), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP, borderMode=cv2.BORDER_REPLICATE)

    @staticmethod
    def _mark(pic: np.ndarray, box: tuple, words: str, seen: float, cam: tuple, font) -> None:
        k, (cx, cy, w) = W / cam[2], cam
        x0, y0, x1, y1 = (round((v - c) * k) for v, c in zip(box, (cx - w / 2, cy - w / 4) * 2))
        layer = pic.copy()
        cv2.rectangle(layer, (x0, y0), (x1, y1), (28, 28, 185), 6, cv2.LINE_AA)
        if words:
            im = Image.new("RGB", (round(font.getlength(words)) + 32, 56), (185, 28, 28))
            ImageDraw.Draw(im).text((16, 27), words, PAPER, font, anchor="lm")
            a = np.asarray(im)[:, :, ::-1]
            y, x = (y0 + y1) // 2 - 28, x1 + 16             # to the right, where bills are empty
            if x + a.shape[1] > W or not 0 <= y <= PH - 56:
                raise RuntimeError(f"the words of a mark do not fit into the picture: {words}")
            layer[y:y + 56, x:x + a.shape[1]] = a
        cv2.addWeighted(layer, seen, pic, 1 - seen, 0, pic)

    @staticmethod
    def _pointer(pic: np.ndarray, at: tuple, cam: tuple, ring: float | None) -> None:
        cx, cy, w = cam
        k = W / w
        x, y = (at[0] - cx + w / 2) * k, (at[1] - cy + w / 4) * k
        if ring is not None:
            layer = pic.copy()
            cv2.circle(layer, (round(x), round(y)), round(14 + 70 * ring), (94, 107, 15), 5, cv2.LINE_AA)
            cv2.addWeighted(layer, 1 - ring / .45, pic, ring / .45, 0, pic)
        shape = np.array([(0, 0), (0, 17), (3.9, 13.4), (6.4, 19.2), (8.9, 18.1), (6.4, 12.5), (11.8, 12.5)]) * 2.1 + (x, y)
        p = [np.round(shape * 16).astype(np.int32)]
        cv2.fillPoly(pic, p, (36, 31, 26), cv2.LINE_AA, 4)
        cv2.polylines(pic, p, True, (255, 255, 255), 3, cv2.LINE_AA, 4)


class Captions:
    """Burnt-in captions, in their own band."""

    def __init__(self, captions: list, stamp: str | None):
        self.captions, self.cache = captions, {}
        fonts = Path("C:/Windows/Fonts")
        found = next((p for p in (fonts / "seguisb.ttf", Path("/usr/share/fonts/truetype/noto/NotoSans-SemiBold.ttf"),
                                  Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")) if p.exists()), None)
        if not found:
            raise SystemExit("No font for the captions: add one in video/stage.py")
        self.font, self.small = ImageFont.truetype(str(found), 37), ImageFont.truetype(str(found), 26)
        self.stamp = stamp

    def at(self, t: float) -> str:
        return next((x for a, b, x in self.captions if a <= t < b), "")

    def band(self, t: float) -> np.ndarray:
        text = self.at(t)
        if text not in self.cache:
            im = Image.new("RGB", (W, BAND), INK)
            d = ImageDraw.Draw(im)
            lines = wrap(text, lambda s: d.textlength(s, self.font), W - 260)
            y = BAND / 2 - (len(lines) - 1) * 24
            for line in lines:
                x = (W - d.textlength(line, self.font)) / 2
                parts = line.split(MISSING)
                for j, part in enumerate(parts):
                    d.text((x, y), part, PAPER, self.font, anchor="lm")
                    x += d.textlength(part, self.font)
                    if j < len(parts) - 1:
                        d.text((x, y), MISSING, RED, self.font, anchor="lm")
                        x += d.textlength(MISSING, self.font)
                y += 48
            self.cache[text] = np.asarray(im)[:, :, ::-1]
        return self.cache[text]

    def stamped(self, pic: np.ndarray) -> np.ndarray:
        if self.stamp:
            im = Image.new("RGB", (round(self.small.getlength(self.stamp)) + 40, 46), (176, 24, 24))
            ImageDraw.Draw(im).text((20, 23), self.stamp, PAPER, self.small, anchor="lm")
            a = np.asarray(im)[:, :, ::-1]
            pic[14:14 + a.shape[0], W - 20 - a.shape[1]:W - 20] = a
        return pic


def wrap(text: str, width, limit: float) -> list[str]:
    if width(text) <= limit:
        return [text]
    words = text.replace(MISSING, MISSING.replace(" ", "\0")).split(" ")
    cut = min(range(1, len(words)), key=lambda i: abs(width(" ".join(words[:i])) - width(" ".join(words[i:]))))
    return [" ".join(part).replace("\0", " ") for part in (words[:cut], words[cut:])]
