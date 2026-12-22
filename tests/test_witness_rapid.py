"""Tests for RapidWitness (pakka.signals.witness_rapid) and pinned model downloads."""
from __future__ import annotations

import builtins
import hashlib
import inspect
import io
import json
import sys
import urllib.request
from pathlib import Path

import pytest
from PIL import Image, ImageDraw

from pakka.reader.keys import image_sha
from pakka.signals.download_rapid_models import (
    MODELS,
    ChecksumError,
    ModelSpec,
    fetch_model,
    models_ready,
)
from pakka.signals.layout import Word
from pakka.signals.witness import TesseractWitness
from pakka.signals.witness_rapid import (
    CONFIG,
    LOOK,
    RapidWitness,
    _ENGINE_CACHE,
    _clamp_box,
    _split_line_words,
    _unrotate_box,
)


def _sample_page(width: int = 800, height: int = 400) -> Image.Image:
    im = Image.new("RGB", (width, height), "white")
    draw = ImageDraw.Draw(im)
    draw.text((40, 40), "TAX INVOICE", fill="black", font_size=32)
    draw.text((40, 110), "GSTIN: 27AAAXA1234A1Z5", fill="black", font_size=26)
    draw.text((40, 170), "Invoice No: TI/2403/25-26", fill="black", font_size=26)
    draw.text((40, 230), "Date: 03/03/2026", fill="black", font_size=26)
    draw.text((40, 290), "Grand Total: 33,570.00", fill="black", font_size=28)
    return im


def _engine_available() -> bool:
    try:
        import cv2  # noqa: F401
        import onnxruntime  # noqa: F401
        import rapidocr  # noqa: F401
    except ImportError:
        return False
    return models_ready()


# ------------------------------------------------------------------------------------- interface & cache
def test_interface_matches_tesseract_witness(tmp_path):
    t_sig = list(inspect.signature(TesseractWitness.__init__).parameters)
    r_sig = list(inspect.signature(RapidWitness.__init__).parameters)
    # RapidWitness accepts the exact same leading positional/keyword args (cache_dir, live) as TesseractWitness.
    assert r_sig[:3] == t_sig[:3] == ["self", "cache_dir", "live"]

    rw = RapidWitness(tmp_path, live=False)
    assert callable(rw.words)
    assert callable(rw.look)
    im = _sample_page(200, 100)
    assert rw.words(im) is None
    assert rw.look(im) is None


def test_cache_replay_without_engine_installed(tmp_path, monkeypatch):
    im = _sample_page(400, 200)
    sha = image_sha(im)
    expected_words = [
        Word("TAX", (10, 12, 70, 38), 99.1, 0),
        Word("INVOICE", (82, 12, 210, 38), 98.4, 0),
        Word("33,570.00", (10, 80, 150, 108), 97.5, 1),
    ]
    expected_look = [Word("33,570.00", (4, 6, 140, 32), 99.0, 0)]

    # Populate disk cache in the exact same wire format as TesseractWitness.
    (tmp_path / f"{sha}.{CONFIG}.json").write_text(
        json.dumps([[w.text, *w.box, w.conf, w.line] for w in expected_words]),
        encoding="utf-8",
    )
    (tmp_path / f"{sha}.{LOOK}.json").write_text(
        json.dumps([[w.text, *w.box, w.conf, w.line] for w in expected_look]),
        encoding="utf-8",
    )

    # Block rapidocr, onnxruntime, and cv2 imports completely and clear cached sessions.
    _ENGINE_CACHE.clear()
    blocked = {"rapidocr", "onnxruntime", "cv2"}
    real_import = builtins.__import__

    def _blocked_import(name, *args, **kwargs):
        if name.split(".")[0] in blocked:
            raise ImportError(f"blocked in test: {name}")
        return real_import(name, *args, **kwargs)

    for mod in list(sys.modules):
        if mod.split(".")[0] in blocked:
            monkeypatch.delitem(sys.modules, mod, raising=False)
    monkeypatch.setattr(builtins, "__import__", _blocked_import)

    # Replay must work with live=False AND live=True, and with missing model_dir.
    for live in (False, True):
        rw = RapidWitness(tmp_path, live=live, model_dir=tmp_path / "no-models")
        assert rw.words(im) == expected_words
        assert rw.look(im) == expected_look

    # Uncached image must return None cleanly when the engine is absent.
    other = Image.new("RGB", (120, 80), "white")
    rw_live = RapidWitness(tmp_path, live=True, model_dir=tmp_path / "no-models")
    assert rw_live.words(other) is None
    assert rw_live.look(other) is None


def test_never_downloads_at_runtime(tmp_path, monkeypatch):
    def _forbid_network(*args, **kwargs):
        raise AssertionError("RapidWitness must never download models at run time")

    monkeypatch.setattr(urllib.request, "urlopen", _forbid_network)
    _ENGINE_CACHE.clear()
    rw = RapidWitness(tmp_path / "cache", live=True, model_dir=tmp_path / "empty-models")
    assert rw.words(_sample_page(200, 100)) is None
    assert rw.look(_sample_page(120, 40)) is None


# ------------------------------------------------------------------------------------- download script checks
def test_download_script_verifies_sha256(tmp_path, monkeypatch):
    payload = b"fake-onnx-model-bytes-for-test"
    good_sha = hashlib.sha256(payload).hexdigest()
    bad_sha = "0" * 64
    calls = []

    class _Resp(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *a):
            self.close()

    def _fake_urlopen(url, timeout=180):
        calls.append(url)
        return _Resp(payload)

    monkeypatch.setattr(urllib.request, "urlopen", _fake_urlopen)

    good_spec = ModelSpec("m.onnx", "https://example.invalid/m.onnx", good_sha, "Apache-2.0", len(payload))
    target = tmp_path / "m.onnx"
    assert fetch_model(good_spec, target) == target
    assert target.read_bytes() == payload
    assert len(calls) == 1

    # Second call with valid file already on disk must skip the network.
    assert fetch_model(good_spec, target) == target
    assert len(calls) == 1

    # Checksum mismatch must raise and leave no corrupt file or .part behind.
    bad_spec = ModelSpec("bad.onnx", "https://example.invalid/bad.onnx", bad_sha, "Apache-2.0", len(payload))
    bad_target = tmp_path / "bad.onnx"
    with pytest.raises(ChecksumError):
        fetch_model(bad_spec, bad_target)
    assert not bad_target.exists()
    assert not list(tmp_path.glob("*.part"))

    # All pinned models declare Apache-2.0 and 64-hex SHA-256 hashes.
    assert set(MODELS) == {"det", "rec", "deva", "cls"}
    for spec in MODELS.values():
        assert spec.licence == "Apache-2.0"
        assert len(spec.sha256) == 64
        int(spec.sha256, 16)


# ------------------------------------------------------------------------------------- word splitting & geometry
def test_word_splitting_uses_character_positions_not_equal_widths():
    # Line box spans x=10..210, containing narrow "I" (x=10..16) and wide "MMMM" (x=30..205).
    line_box = [[10, 20], [210, 20], [210, 50], [10, 50]]
    char_boxes = [
        ("I", 0.99, [[10, 22], [16, 22], [16, 48], [10, 48]]),
        ("M", 0.95, [[30, 22], [75, 22], [75, 48], [30, 48]]),
        ("M", 0.96, [[75, 22], [120, 22], [120, 48], [75, 48]]),
        ("M", 0.97, [[120, 22], [162, 22], [162, 48], [120, 48]]),
        ("M", 0.98, [[162, 22], [205, 22], [205, 48], [162, 48]]),
    ]
    words = _split_line_words("I MMMM", 0.97, line_box, char_boxes, w=300, h=100, line_idx=3)
    assert [wd.text for wd in words] == ["I", "MMMM"]
    assert words[0].box == (10, 22, 17, 49)
    assert words[1].box == (30, 22, 206, 49)
    # Width of "MMMM" (~176px) is vastly larger than "I" (7px), unlike equal-width splitting (~100px each).
    w0 = words[0].box[2] - words[0].box[0]
    w1 = words[1].box[2] - words[1].box[0]
    assert w0 < 15 and w1 > 150
    assert all(wd.line == 3 for wd in words)


def test_coordinates_clamped_strictly_inside_page():
    w, h = 100, 60
    line_box = [[-20, -10], [140, -10], [140, 80], [-20, 80]]
    char_boxes = [
        ("A", 0.9, [[-15, -5], [-2, -5], [-2, 10], [-15, 10]]),
        ("B", 0.9, [[99, 58], [130, 58], [130, 75], [99, 75]]),
    ]
    words = _split_line_words("A B", 0.9, line_box, char_boxes, w=w, h=h, line_idx=0)
    assert len(words) == 2
    for wd in words:
        x0, y0, x1, y1 = wd.box
        assert all(isinstance(v, int) for v in wd.box)
        assert 0 <= x0 < x1 <= w
        assert 0 <= y0 < y1 <= h

    # Unrotation preserves strict page bounds for all 4 angles.
    for angle in (0, 90, 180, 270):
        rw, rh = (h, w) if angle in (90, 270) else (w, h)
        bx = _unrotate_box(_clamp_box(5, 8, 25, 20, rw, rh), angle, w, h)
        assert 0 <= bx[0] < bx[2] <= w and 0 <= bx[1] < bx[3] <= h


# ------------------------------------------------------------------------------------- live engine tests
@pytest.mark.skipif(not _engine_available(), reason="rapidocr/onnxruntime or pinned models not installed")
def test_live_coordinates_determinism_and_cache_roundtrip(tmp_path):
    im = _sample_page()
    w, h = im.size

    # Two uncached live runs must produce identical output (determinism).
    rw_nocache = RapidWitness(cache_dir=None, live=True)
    run1 = rw_nocache.words(im)
    run2 = rw_nocache.words(im)
    assert run1 is not None and len(run1) >= 6
    assert run1 == run2

    # Key invoice tokens must be recognised accurately.
    joined = " ".join(wd.text for wd in run1)
    assert "27AAAXA1234A1Z5" in joined
    assert "33,570.00" in joined
    assert "03/03/2026" in joined

    # Every word box must be integer page pixels strictly inside (0..w, 0..h).
    for wd in run1:
        x0, y0, x1, y1 = wd.box
        assert all(isinstance(v, int) for v in wd.box)
        assert 0 <= x0 < x1 <= w
        assert 0 <= y0 < y1 <= h
        assert 0.0 <= wd.conf <= 100.0
        assert wd.line >= 0

    # Disk cache write then offline replay must match live output exactly.
    rw_cache = RapidWitness(tmp_path, live=True)
    assert rw_cache.words(im) == run1
    rw_offline = RapidWitness(tmp_path, live=False)
    assert rw_offline.words(im) == run1

    # `look` on a tight field crop must also be deterministic and stay inside crop bounds.
    crop = im.crop((35, 285, 380, 330))
    cw, ch = crop.size
    look1 = rw_nocache.look(crop)
    look2 = rw_nocache.look(crop)
    assert look1 is not None and look1 == look2
    assert "33,570.00" in " ".join(wd.text for wd in look1)
    for wd in look1:
        assert 0 <= wd.box[0] < wd.box[2] <= cw
        assert 0 <= wd.box[1] < wd.box[3] <= ch


@pytest.mark.skipif(not _engine_available(), reason="rapidocr/onnxruntime or pinned models not installed")
@pytest.mark.parametrize("angle_cw", [90, 180, 270])
def test_live_rotated_pages_stay_in_bounds_and_read_text(angle_cw):
    im = _sample_page()
    rot = im.rotate(-angle_cw, expand=True)
    rw_w, rw_h = rot.size
    words = RapidWitness(cache_dir=None, live=True).words(rot)
    assert words is not None and len(words) >= 5
    joined = " ".join(wd.text for wd in words)
    assert "27AAAXA1234A1Z5" in joined or "33,570.00" in joined
    for wd in words:
        assert 0 <= wd.box[0] < wd.box[2] <= rw_w
        assert 0 <= wd.box[1] < wd.box[3] <= rw_h
