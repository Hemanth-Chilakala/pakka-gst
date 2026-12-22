"""A second OCR witness built on RapidOCR and PP-OCR ONNX models (ONNX Runtime CPU, no Paddle install).

Same interface, Word type, page-pixel coordinates, and disk cache layout as `TesseractWitness`.
Models are never downloaded at run time; fetch them once with `python -m pakka.signals.download_rapid_models`.
"""
from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any

from PIL import Image

from ..reader.keys import image_sha
from .download_rapid_models import model_paths, models_ready
from .layout import Word

CONFIG = "v1-ppocrv6s-deva-ori-1280"   # part of the cache name: change it when the settings below change
LOOK = "v1-ppocrv6s-deva-look"         # the same for `look`
DET_LIMIT = 1280
MIN_SCORE = 0.30

_CJK_RE = re.compile(r"[\u3400-\u9fff\uf900-\ufaff]")
_DEVA_RE = re.compile(r"[\u0900-\u097f]")

# Process-local ONNX session cache keyed by (resolved_model_dir, threads).
_ENGINE_CACHE: dict[tuple[str, int], tuple[Any, Any, Any]] = {}


class RapidWitness:
    """Word boxes in page pixels via RapidOCR ONNX models, cached in `cache_dir` by image hash.

    Returns None when the page is not cached and either `live` is False, `rapidocr`/`onnxruntime`
    is not installed, or the pinned ONNX model files have not been downloaded locally.
    """

    def __init__(
        self,
        cache_dir: str | os.PathLike | None = None,
        live: bool = True,
        model_dir: str | os.PathLike | None = None,
        threads: int = 1,
    ):
        self.dir = Path(cache_dir) if cache_dir else None
        self.live = live
        self.model_dir = Path(model_dir) if model_dir else None
        self.threads = max(1, int(threads))

    def words(self, image: Image.Image) -> list[Word] | None:
        """All words of a page."""
        return self._cached(image, CONFIG, False)

    def look(self, image: Image.Image) -> list[Word] | None:
        """The words of a cropped region of a page."""
        return self._cached(image, LOOK, True)

    def _cached(self, image: Image.Image, config: str, is_look: bool) -> list[Word] | None:
        path = self.dir / f"{image_sha(image)}.{config}.json" if self.dir else None
        if path and path.exists():
            return [
                Word(t, (int(a), int(b), int(c), int(d)), float(conf), int(line))
                for t, a, b, c, d, conf, line in json.loads(path.read_text(encoding="utf-8"))
            ]
        if not self.live:
            return None
        words = _rapid(image, self.model_dir, self.threads, is_look=is_look)
        if path and words is not None:
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = path.with_suffix(f".{os.getpid()}.tmp")
            tmp.write_text(
                json.dumps([[w.text, *w.box, w.conf, w.line] for w in words], ensure_ascii=False, separators=(",", ":")),
                encoding="utf-8",
            )
            tmp.replace(path)
        return words


def _clamp_box(x0: float, y0: float, x1: float, y1: float, w: int, h: int) -> tuple[int, int, int, int]:
    ix0 = max(0, min(w - 1, int(x0)))
    iy0 = max(0, min(h - 1, int(y0)))
    ix1 = max(ix0 + 1, min(w, int(x1) + 1))
    iy1 = max(iy0 + 1, min(h, int(y1) + 1))
    return (ix0, iy0, ix1, iy1)


def _split_line_words(
    txt: str,
    score: float,
    line_box: Any,
    char_boxes: Any,
    w: int,
    h: int,
    line_idx: int,
) -> list[Word]:
    """Split a recognised line into Word objects using per-character quads from CTC positions."""
    tokens = txt.split()
    if not tokens or w < 1 or h < 1:
        return []

    nonspace_chars = (
        [(ch, sc, quad) for ch, sc, quad in char_boxes if ch and not str(ch).isspace()]
        if char_boxes
        else []
    )
    n_nonspace = sum(len(t) for t in tokens)

    out: list[Word] = []
    if nonspace_chars and len(nonspace_chars) == n_nonspace:
        pos = 0
        for tok in tokens:
            chunk = nonspace_chars[pos : pos + len(tok)]
            pos += len(tok)
            xs = [float(p[0]) for _, _, q in chunk for p in q]
            ys = [float(p[1]) for _, _, q in chunk for p in q]
            conf = round(sum(float(c) for _, c, _ in chunk) / len(chunk) * 100.0, 1)
            out.append(Word(tok, _clamp_box(min(xs), min(ys), max(xs), max(ys), w, h), conf, line_idx))
        return out

    # Fallback if character boxes are unavailable or mismatched in length: slice line box by character span.
    xs = [float(p[0]) for p in line_box]
    ys = [float(p[1]) for p in line_box]
    lx0, ly0, lx1, ly1 = min(xs), min(ys), max(xs), max(ys)
    stripped = txt.strip()
    total_len = max(1, len(stripped))
    cursor = 0
    conf_line = round(float(score) * 100.0, 1)
    for tok in tokens:
        at = stripped.find(tok, cursor)
        if at < 0:
            at = cursor
        end = at + len(tok)
        cursor = end
        wx0 = lx0 + (lx1 - lx0) * at / total_len
        wx1 = lx0 + (lx1 - lx0) * end / total_len
        out.append(Word(tok, _clamp_box(wx0, ly0, wx1, ly1, w, h), conf_line, line_idx))
    return out


def _unrotate_box(box: tuple[int, int, int, int], applied_cw: int, orig_w: int, orig_h: int) -> tuple[int, int, int, int]:
    """Invert an image rotation of `applied_cw` degrees clockwise back to original page pixels."""
    x0, y0, x1, y1 = box
    if applied_cw == 0:
        return box
    if applied_cw == 90:
        nx0, nx1, ny0, ny1 = y0, y1, orig_h - x1, orig_h - x0
    elif applied_cw == 180:
        nx0, nx1, ny0, ny1 = orig_w - x1, orig_w - x0, orig_h - y1, orig_h - y0
    elif applied_cw == 270:
        nx0, nx1, ny0, ny1 = orig_w - y1, orig_w - y0, x0, x1
    else:
        return box
    ix0 = max(0, min(orig_w - 1, int(nx0)))
    iy0 = max(0, min(orig_h - 1, int(ny0)))
    ix1 = max(ix0 + 1, min(orig_w, int(nx1)))
    iy1 = max(iy0 + 1, min(orig_h, int(ny1)))
    return (ix0, iy0, ix1, iy1)


def _is_sideways(det_boxes: Any) -> bool:
    """True when detected text boxes are overwhelmingly vertical (a page rotated 90 or 270 deg)."""
    if det_boxes is None or len(det_boxes) < 4:
        return False
    vert = horiz = 0
    for box in det_boxes:
        bw = float(box[:, 0].max() - box[:, 0].min())
        bh = float(box[:, 1].max() - box[:, 1].min())
        if bh > 1.5 * bw and bh >= 20:
            vert += 1
        elif bw > 1.5 * bh and bw >= 20:
            horiz += 1
    total = vert + horiz
    return total >= 4 and (vert / total) >= 0.65


def _page_is_upside_down(cls_eng: Any, det_boxes: Any, cropped_list: list[Any], thresh: float = 0.65) -> bool:
    sample = []
    for box, crop in zip(det_boxes, cropped_list):
        bw = float(box[:, 0].max() - box[:, 0].min())
        bh = float(box[:, 1].max() - box[:, 1].min())
        if bw >= 2.5 * bh and bw >= 40:
            sample.append(crop)
        if len(sample) >= 16:
            break
    if len(sample) < 3:
        sample = cropped_list[: min(12, len(cropped_list))]
    if not sample:
        return False
    _, cls_res = cls_eng.cls_and_rotate(sample)
    if not cls_res.cls_res:
        return False
    n180 = sum(1 for lbl, sc in cls_res.cls_res if lbl == "180" and float(sc) >= 0.75)
    return (n180 / len(cls_res.cls_res)) >= thresh


def _load_engines(model_dir: Path | None, threads: int) -> tuple[Any, Any, Any] | None:
    if not models_ready(model_dir, verify=False):
        return None
    paths = model_paths(model_dir)
    cache_key = (str(paths["det"].parent.resolve()), threads)
    if cache_key in _ENGINE_CACHE:
        return _ENGINE_CACHE[cache_key]
    try:
        from rapidocr import OCRVersion, RapidOCR
    except ImportError:
        return None

    ort_opts = {
        "EngineConfig.onnxruntime.intra_op_num_threads": threads,
        "EngineConfig.onnxruntime.inter_op_num_threads": 1,
    }
    primary = RapidOCR(
        params={
            **ort_opts,
            "Global.use_det": True,
            "Global.use_cls": False,
            "Global.use_rec": True,
            "Global.return_word_box": True,
            "Global.return_single_char_box": True,
            "Global.max_side_len": 4000,
            "Global.min_side_len": 30,
            "Global.text_score": MIN_SCORE,
            "Global.log_level": "error",
            "Det.model_path": str(paths["det"]),
            "Det.limit_type": "max",
            "Det.limit_side_len": DET_LIMIT,
            "Rec.model_path": str(paths["rec"]),
        }
    )
    deva = RapidOCR(
        params={
            **ort_opts,
            "Global.use_det": False,
            "Global.use_cls": False,
            "Global.use_rec": True,
            "Global.return_word_box": True,
            "Global.return_single_char_box": True,
            "Global.log_level": "error",
            "Rec.model_path": str(paths["deva"]),
        }
    )
    cls_eng = RapidOCR(
        params={
            **ort_opts,
            "Global.use_det": False,
            "Global.use_cls": True,
            "Global.use_rec": False,
            "Global.log_level": "error",
            "Cls.ocr_version": OCRVersion.PPOCRV5,
            "Cls.model_path": str(paths["cls"]),
            "Cls.cls_thresh": 0.85,
        }
    )
    _ENGINE_CACHE[cache_key] = (primary, deva, cls_eng)
    return _ENGINE_CACHE[cache_key]


def _recognise_lines(
    bgr: Any,
    primary: Any,
    deva: Any,
    det_res: Any,
    op_record: dict[str, Any],
    cropped_list: list[Any],
) -> tuple[list[Word], float]:
    from rapidocr.ch_ppocr_rec.typings import TextRecOutput
    from rapidocr.utils.process_img import map_boxes_to_original, map_img_to_original

    h, w = bgr.shape[:2]
    rec_res = primary.recognize_txt(cropped_list)
    if rec_res.txts is None or len(rec_res.txts) == 0:
        return [], 0.0

    boxes = map_boxes_to_original(det_res.boxes, op_record, h, w)
    ratio_h = op_record["preprocess"]["ratio_h"]
    ratio_w = op_record["preprocess"]["ratio_w"]
    orig_crops = map_img_to_original(cropped_list, ratio_h, ratio_w)

    txts = list(rec_res.txts)
    scores = [float(s) for s in rec_res.scores]
    primary_mean_conf = sum(scores) / len(scores) if scores else 0.0
    winfos = list(rec_res.word_results) if rec_res.word_results else [None] * len(txts)

    # Secondary Devanagari pass only for lines that primary could not read cleanly as English/digits.
    deva_idxs = [
        i
        for i, (txt, sc) in enumerate(zip(txts, scores))
        if (not txt.strip())
        or sc < 0.80
        or bool(_CJK_RE.search(txt))
        or any(ord(c) > 127 and c != "₹" for c in txt)
    ]
    if deva_idxs:
        d_res = deva.recognize_txt([cropped_list[i] for i in deva_idxs])
        if d_res.txts is not None:
            for k, orig_i in enumerate(deva_idxs):
                d_txt = d_res.txts[k]
                d_sc = float(d_res.scores[k])
                p_txt = txts[orig_i]
                p_sc = scores[orig_i]
                if (
                    d_txt.strip()
                    and _DEVA_RE.search(d_txt)
                    and d_sc >= 0.55
                    and (_CJK_RE.search(p_txt) or p_sc < 0.55 or d_sc > p_sc + 0.05)
                ):
                    txts[orig_i] = d_txt
                    scores[orig_i] = d_sc
                    winfos[orig_i] = d_res.word_results[k] if d_res.word_results else None

    mean_conf = primary_mean_conf
    valid = [i for i, (t, s) in enumerate(zip(txts, scores)) if t.strip() and s >= MIN_SCORE]
    if not valid:
        return [], mean_conf

    f_boxes = boxes[valid]
    f_crops = [orig_crops[i] for i in valid]
    f_rec = TextRecOutput(
        imgs=[cropped_list[i] for i in valid],
        txts=tuple(txts[i] for i in valid),
        scores=tuple(scores[i] for i in valid),
        word_results=tuple(winfos[i] for i in valid),
    )
    if all(f_rec.word_results):
        f_rec = primary.cal_rec_boxes(f_crops, f_boxes, f_rec, return_single_char_box=True, rotated_180=None)

    words: list[Word] = []
    wres = f_rec.word_results or ()
    for line_idx, (txt, sc, box) in enumerate(zip(f_rec.txts, f_rec.scores, f_boxes)):
        chars = wres[line_idx] if line_idx < len(wres) else None
        words.extend(_split_line_words(txt, float(sc), box, chars, w, h, line_idx))
    return words, mean_conf


def _recognise_single_crop(bgr: Any, primary: Any, deva: Any) -> list[Word]:
    """Direct recognition fallback when a tight single-line `look` crop yields no detection boxes."""
    import numpy as np
    from rapidocr.ch_ppocr_rec.typings import TextRecOutput

    h, w = bgr.shape[:2]
    rec_res = primary.recognize_txt([bgr])
    if rec_res.txts is None or len(rec_res.txts) == 0:
        return []
    txt = rec_res.txts[0]
    sc = float(rec_res.scores[0])
    winfo = rec_res.word_results[0] if rec_res.word_results else None

    if (not txt.strip()) or sc < 0.80 or bool(_CJK_RE.search(txt)) or any(ord(c) > 127 and c != "₹" for c in txt):
        d_res = deva.recognize_txt([bgr])
        if d_res.txts:
            d_txt, d_sc = d_res.txts[0], float(d_res.scores[0])
            if d_txt.strip() and _DEVA_RE.search(d_txt) and d_sc >= 0.55 and (
                _CJK_RE.search(txt) or sc < 0.55 or d_sc > sc + 0.05
            ):
                txt, sc = d_txt, d_sc
                winfo = d_res.word_results[0] if d_res.word_results else None

    if not txt.strip() or sc < MIN_SCORE:
        return []
    box = np.array([[0.0, 0.0], [float(w), 0.0], [float(w), float(h)], [0.0, float(h)]], dtype=np.float32)
    chars = None
    if winfo is not None:
        f_rec = TextRecOutput(imgs=[bgr], txts=(txt,), scores=(sc,), word_results=(winfo,))
        f_rec = primary.cal_rec_boxes([bgr], np.array([box]), f_rec, return_single_char_box=True, rotated_180=None)
        if f_rec.word_results:
            chars = f_rec.word_results[0]
    return _split_line_words(txt, sc, box, chars, w, h, 0)


def _rapid(image: Image.Image, model_dir: Path | None, threads: int, is_look: bool) -> list[Word] | None:
    try:
        import cv2
        import numpy as np
    except ImportError:
        return None

    engines = _load_engines(model_dir, threads)
    if engines is None:
        return None
    primary, deva, cls_eng = engines

    orig_w, orig_h = image.size
    if orig_w < 1 or orig_h < 1:
        return []
    bgr = np.ascontiguousarray(np.asarray(image.convert("RGB"))[:, :, ::-1])

    if is_look:
        # Tight crops smaller than RapidOCR's min_side_len=30 need minimal white margin so detection runs.
        pad_x = max(0, (36 - orig_w + 1) // 2) if orig_w < 36 else 0
        pad_y = max(0, (36 - orig_h + 1) // 2) if orig_h < 36 else 0
        work = (
            cv2.copyMakeBorder(bgr, pad_y, pad_y, pad_x, pad_x, cv2.BORDER_CONSTANT, value=(255, 255, 255))
            if (pad_x or pad_y)
            else bgr
        )
        img_in, op_rec = primary.preprocess_img(work)
        try:
            cropped_list, det_res = primary.detect_and_crop(img_in, op_rec)
        except Exception:
            det_res = None
            cropped_list = []
        if det_res is None or det_res.boxes is None or len(det_res.boxes) == 0:
            return _recognise_single_crop(bgr, primary, deva)
        words, _ = _recognise_lines(work, primary, deva, det_res, op_rec, cropped_list)
        if not words:
            return _recognise_single_crop(bgr, primary, deva)
        if pad_x or pad_y:
            words = [
                Word(
                    wd.text,
                    _clamp_box(wd.box[0] - pad_x, wd.box[1] - pad_y, wd.box[2] - pad_x - 1, wd.box[3] - pad_y - 1, orig_w, orig_h),
                    wd.conf,
                    wd.line,
                )
                for wd in words
            ]
        return words

    # Full-page OCR with page-level orientation detection (0 / 90 / 180 / 270 deg).
    img_in, op_rec = primary.preprocess_img(bgr)
    try:
        cropped_list, det_res = primary.detect_and_crop(img_in, op_rec)
    except Exception:
        return []
    if det_res.boxes is None or len(det_res.boxes) == 0:
        return []

    if _is_sideways(det_res.boxes):
        cand = cv2.rotate(bgr, cv2.ROTATE_90_COUNTERCLOCKWISE)
        img_c, op_c = primary.preprocess_img(cand)
        try:
            crops_c, det_c = primary.detect_and_crop(img_c, op_c)
        except Exception:
            det_c = None
            crops_c = []
        if det_c is not None and det_c.boxes is not None and len(det_c.boxes) > 0:
            if _page_is_upside_down(cls_eng, det_c.boxes, crops_c, thresh=0.50):
                rot_bgr = cv2.rotate(bgr, cv2.ROTATE_90_CLOCKWISE)
                img_r, op_r = primary.preprocess_img(rot_bgr)
                crops_r, det_r = primary.detect_and_crop(img_r, op_r)
                if det_r.boxes is None or len(det_r.boxes) == 0:
                    return []
                words, _ = _recognise_lines(rot_bgr, primary, deva, det_r, op_r, crops_r)
                applied = 90
            else:
                words, _ = _recognise_lines(cand, primary, deva, det_c, op_c, crops_c)
                applied = 270
            return [Word(wd.text, _unrotate_box(wd.box, applied, orig_w, orig_h), wd.conf, wd.line) for wd in words]

    words, mean_conf = _recognise_lines(bgr, primary, deva, det_res, op_rec, cropped_list)

    # Page-level upside-down check (~15 ms on <=16 wide lines); only keep the flip if primary confidence rises.
    if _page_is_upside_down(cls_eng, det_res.boxes, cropped_list, thresh=0.65):
        rot180 = cv2.rotate(bgr, cv2.ROTATE_180)
        img_180, op_180 = primary.preprocess_img(rot180)
        try:
            crops_180, det_180 = primary.detect_and_crop(img_180, op_180)
        except Exception:
            det_180 = None
            crops_180 = []
        if det_180 is not None and det_180.boxes is not None and len(det_180.boxes) > 0:
            words_180, conf_180 = _recognise_lines(rot180, primary, deva, det_180, op_180, crops_180)
            if conf_180 > mean_conf + 0.05:
                return [
                    Word(wd.text, _unrotate_box(wd.box, 180, orig_w, orig_h), wd.conf, wd.line)
                    for wd in words_180
                ]

    return words


def _fill(args: tuple[str, str, str | None]) -> bool:
    path, cache, model_dir = args
    with Image.open(path) as im:
        return RapidWitness(cache, model_dir=model_dir).words(im.convert("RGB")) is not None


def main(argv: list[str] | None = None) -> int:
    """python -m pakka.signals.witness_rapid IMAGES_FOLDER --cache cache/witness_rapid --procs 3"""
    import argparse
    from multiprocessing import Pool

    ap = argparse.ArgumentParser(description=main.__doc__)
    ap.add_argument("folder", type=Path)
    ap.add_argument("--cache", default="cache/witness_rapid")
    ap.add_argument("--models", default=None, help="Directory holding the pinned ONNX models")
    ap.add_argument("--procs", type=int, default=3)
    a = ap.parse_args(argv)
    files = sorted(str(p) for p in a.folder.rglob("*") if p.suffix.lower() in (".png", ".jpg", ".jpeg"))
    with Pool(a.procs) as pool:
        done = list(pool.imap_unordered(_fill, [(f, a.cache, a.models) for f in files]))
    print(f"{sum(done)} of {len(files)} pages read")
    return 0 if all(done) else 1


if __name__ == "__main__":
    raise SystemExit(main())
