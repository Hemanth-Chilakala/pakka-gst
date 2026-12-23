"""The page on which a person says what can be read (bench/photo/label.py)."""
import csv
import json
import threading
import urllib.error
import urllib.request

import pytest

from bench.photo import label


@pytest.fixture
def folder(tmp_path):
    (tmp_path / "images").mkdir()
    (tmp_path / "images/P05A.jpg").write_bytes(b"picture")
    (tmp_path / "to_label.csv").write_text("id,field,legible\nphoto-P05A,total,\nphoto-P05A,cgst,\n", encoding="utf-8")
    return tmp_path


def rows(folder):
    return [(r["id"], r["field"], r["legible"]) for r in csv.DictReader((folder / "labels.csv").open(encoding="utf-8"))]


def test_answers_are_saved_at_once_and_kept(folder):
    a = label.Answers(folder)
    assert a.say("photo-P05A", "cgst", "n") and rows(folder) == [("photo-P05A", "total", ""), ("photo-P05A", "cgst", "n")]
    b = label.Answers(folder)                                          # opened again later
    assert b.say("photo-P05A", "total", "y") and rows(folder) == [("photo-P05A", "total", "y"), ("photo-P05A", "cgst", "n")]
    assert not b.say("photo-P05A", "igst", "y") and not b.say("photo-P05A", "total", "maybe")


def test_the_page_shows_only_what_was_asked_and_no_value(folder):
    s = label.server(label.Answers(folder), 0)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    at = f"http://127.0.0.1:{s.server_address[1]}"
    try:
        d = json.load(urllib.request.urlopen(at + "/data"))
        assert set(d) == {"rows", "names", "said"} and d["rows"] == [["photo-P05A", "total"], ["photo-P05A", "cgst"]]
        assert urllib.request.urlopen(at + "/img/P05A.jpg").read() == b"picture"
        for bad in ("/img/../to_label.csv", "/to_label.csv", "/img/P06A.jpg"):
            with pytest.raises(urllib.error.HTTPError):
                urllib.request.urlopen(at + bad)
        with pytest.raises(urllib.error.HTTPError):                    # another web page may not answer for the person
            urllib.request.urlopen(urllib.request.Request(at + "/say", b'["photo-P05A","total","y"]', {"Origin": "http://elsewhere.example"}))
        assert not (folder / "labels.csv").exists()
    finally:
        s.shutdown()
