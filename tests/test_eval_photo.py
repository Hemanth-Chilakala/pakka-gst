"""The phone photos of the printed pages: found, cleaned of everything but pixels, labelled only as far as that is certain, locked until the plan is frozen.

The one test with pictures uses pages P01-P04 of the print pack, distorted here. It is skipped where the pack is not at hand."""
import io
import json
import shutil
import subprocess
from pathlib import Path

import pytest
from PIL import Image

from bench.photo import ingest as I
from bench.photo.make_print import rough_for
from evals import collect, config, protocol, truth
from evals.truth import IntegrityError

PACK = Path("~/work/photo").expanduser()


def photo(name, code=None, text=None, taken="", sha=None, **more):
    return dict(path=Path(name), sha=sha or name, taken=taken, code=code, text=text, share=.2 if text else 0, turn=0, words=[]) | more


def placed(*seen):
    out, problems, how = I.sort_out(list(seen))
    return {c + s: x["path"].name for (c, s), x in out.items()}, problems, how


def test_the_page_code_is_the_lowest_word_that_looks_like_one():
    assert I.code_of([("P11", .2), ("Total", .5), ("P07", .97), ("(E&OE)", .98)]) == "P07"
    assert I.code_of([("PO3.", .95)]) == "P03" and I.code_of([("Pl2", .95)]) == "P12"
    assert I.code_of([("P07", .3)]) is None and I.code_of([("P27", .9), ("P00", .9), ("PVC", .9), ("P071", .9)]) is None


def test_the_words_decide_only_if_one_page_stands_out():
    pages = {"P01": {"7356", "30-sep-25", "maruti", "date"}, "P02": {"99/b", "vishram", "kochi", "date"}}
    assert I.nearest({"7356", "maruti", "date"}, pages)[0] == "P01"
    assert I.nearest({"date"}, pages)[0] is None and I.nearest(set(), pages)[0] is None
    assert I.nearest({"7356", "maruti", "vishram", "kochi"}, pages)[0] is None
    # many words against a misread code: the words. Few words against it: a person
    assert placed(photo("P03A.jpg", "P08", "P03", share=.4))[0] == {"P03A": "P03A.jpg"}
    assert not placed(photo("P03A.jpg", "P08", "P03", share=.2))[0] and not placed(photo("P08A.jpg", "P08", "P03", share=.9))[0]


def test_the_earlier_photo_is_a_and_nothing_is_guessed():
    a, b = photo("IMG_9.jpg", "P01", "P01", "2026:12:23 10:00:00.0"), photo("IMG_10.jpg", "P01", None, "2026:12:23 11:00:00.0")
    assert placed(b, a)[0] == {"P01A": "IMG_9.jpg", "P01B": "IMG_10.jpg"}
    late = a | {"taken": "2026:12:23 12:00:00.0"}
    assert placed(late, b)[0] == {"P01A": "IMG_10.jpg", "P01B": "IMG_9.jpg"}
    got, problems, how = placed(a | {"taken": ""}, b)                              # no time: the order of the names, 9 before 10, and that is said
    assert got == {"P01A": "IMG_9.jpg", "P01B": "IMG_10.jpg"} and how["A and B told apart by the file name only"] == 1 and not problems
    got, problems, _ = placed(a)
    assert not got and "P01 has 1 photo (IMG_9.jpg)" in problems[0]
    got, problems, _ = placed(a, b, photo("IMG_11.jpg", None, "P01"))
    assert not got and "P01 has 3 photos" in problems[0]
    got, problems, how = placed(a, b, photo("copy.jpg", "P01", sha="IMG_9.jpg"))   # the same bytes twice
    assert len(got) == 2 and not problems and how["the same file again, left out"] == 1


def test_a_name_given_by_hand_settles_it_but_never_against_the_page():
    assert placed(photo("P07B.jpg"))[0] == {"P07B": "P07B.jpg"}
    assert placed(photo("p07 a.jpg", "P07"), photo("IMG_1.jpg", None, "P07"))[0] == {"P07A": "p07 a.jpg", "P07B": "IMG_1.jpg"}
    for bad in (photo("P07B.jpg", "P09"), photo("IMG_1.jpg", "P07", "P09")):
        got, problems, _ = placed(bad)
        assert not got and "two different pages" in problems[0]
    assert "no page code" in placed(photo("IMG_20261223_P1.jpg"))[1][0]
    assert not placed(photo("P07B.jpg"), photo("P07_B.jpg"))[0]                     # two photos for one place


def test_legible_is_true_only_if_every_printed_copy_was_read():
    row = {"fields": {n: {"present": v is not None, "printed": v, "norm": v, "also": [], "printed_valid": True if v else None, "legible": True, "box": [1, 2, 3, 4]}
                      for n, v in dict(total="4,69,885.00", igst="500.00", invoice_no="7356", supplier_name="Suryakunj Sons", cgst=None).items()}}
    page = "Suryakunj Sons\nInvoice 7356\nline 500.00\nIGST 500.00\nTotal 4,69,885.00"
    legible = lambda seen: {n for n, f in I.fields_of(row, page, ["", seen]).items() if f["legible"]}
    assert legible(page.replace("\n", " ")) == {"total", "igst", "invoice_no", "supplier_name"}
    assert legible("500.00 Rs.4,69,885.00 7356.10 17356 A7356 Suryakunj") == {"total"}  # one of two copies, parts of other words, half a name
    assert legible("14,69,885.00 4,69,885.001") == set()
    got = I.fields_of(row, page, [""])
    assert all(f["legible"] is None and "box" not in f for f in got.values())
    assert I.needing([{"id": "x", "fields": got}]) == [("x", n) for n in ("total", "igst", "invoice_no", "supplier_name")]       # not the absent one


def shot(im, orientation=1, at="2026:12:23 10:00:00", form="JPEG"):
    """A file as a phone writes it: turned pixels with a mark, time, place, maker and a comment."""
    exif = Image.Exif()
    exif[0x0112], exif[0x010F], exif[0x0132] = orientation, "SecretPhone", at
    exif.get_ifd(0x8769)[0x9003] = at
    exif.get_ifd(0x8825).update({1: "N", 2: (17.0, 26.0, 1.0), 3: "E", 4: (78.0, 20.0, 1.0)})
    back = {1: None, 6: Image.Transpose.ROTATE_90, 8: Image.Transpose.ROTATE_270, 3: Image.Transpose.ROTATE_180}[orientation]
    out = io.BytesIO()
    more = {"comment": b"SecretPhone"} if form == "JPEG" else {}
    (im.transpose(back) if back else im).save(out, form, exif=exif, quality=88, **more)
    return out.getvalue()


@pytest.mark.parametrize("form", ["JPEG", "PNG", "HEIF"])
def test_only_pixels_are_kept_the_right_way_up(tmp_path, form):
    if form == "HEIF":
        pytest.importorskip("pillow_heif")
        I.heic()
    im = Image.new("RGB", (640, 480), "white")
    im.paste("red", (0, 0, 320, 240))
    data = shot(im, 6 if form != "HEIF" else 1, form=form)
    assert b"SecretPhone" in data
    opened = Image.open(io.BytesIO(data))
    assert I.taken(opened).startswith("2026:12:23 10:00:00")
    saved = I.save(I.plain(opened), tmp_path / "images" / "x.jpg")
    back = Image.open(io.BytesIO(saved))
    assert not len(back.getexif()) and b"SecretPhone" not in saved and b"2026" not in saved and b"Exif" not in saved
    assert back.size == (640, 480) and back.getpixel((40, 40))[1] < 60 and min(back.getpixel((600, 440))) > 240


def distort(im, how, seed=0):
    """Stand-in for a phone: a table around the page, perspective, shadow, less light, blur."""
    import cv2
    import numpy as np

    a = np.asarray(im.convert("RGB"))
    h, w = a.shape[:2]
    big, small = (3000, 4000), {"far": .52}.get(how, .9)
    pw = small * min(big[0], big[1] * w / h)
    ph, x, y = pw * h / w, (big[0] - pw) / 2, 0
    y = (big[1] - ph) / 2
    lean = .13 if how == "tilt" else .015
    to = np.float32([[x + lean * pw, y], [x + pw - lean * pw, y + .02 * ph], [x + pw, y + ph], [x, y + ph * .985]])
    m = cv2.getPerspectiveTransform(np.float32([[0, 0], [w, 0], [w, h], [0, h]]), to)
    out = cv2.warpPerspective(a, m, big, flags=cv2.INTER_AREA, borderMode=cv2.BORDER_CONSTANT, borderValue=(96, 74, 58)).astype(np.float32)
    if how == "shadow":
        out *= np.where(np.add.outer(np.arange(big[1]) * .6, np.arange(big[0])) < 2600, .45, 1.0)[..., None]
    if how == "dim":
        out = out * .4 + np.random.default_rng(seed).normal(0, 6, out.shape)
    out = cv2.GaussianBlur(np.clip(out, 0, 255).astype(np.uint8), (0, 0), 1.2)
    return Image.fromarray(out)


@pytest.mark.skipif(not (PACK / "colour.pdf").exists() or not shutil.which("pdftoppm") or not shutil.which("tesseract"), reason="needs the print pack and Tesseract")
def test_photos_of_the_first_four_pages_from_files_to_manifest(tmp_path, capsys):
    data = Path("~/data/gst").expanduser()
    if not (data / "manifests/test.jsonl").exists():
        pytest.skip("needs the GST set")
    subprocess.run(["pdftoppm", "-f", "2", "-l", "5", "-r", "250", "-gray", str(PACK / "pakka-photo-pack.pdf"), str(tmp_path / "p")], check=True)      # P01 to P04 only
    sheets = [Image.open(p) for p in sorted(tmp_path.glob("p-*.pgm"))]
    photos, out, pack = tmp_path / "phone", tmp_path / "out", tmp_path / "pack"
    pack.mkdir()
    pages = json.loads((PACK / "pages.json").read_text())
    pages[1]["turned"] = True                                  # as if P02 were one of the wide bills we printed on their side
    (pack / "pages.json").write_text(json.dumps(pages))
    (pack / "colour.pdf").symlink_to(PACK / "colour.pdf")
    photos.mkdir()
    ways = ["tilt", "shadow", "dim", "far"]
    for i, sheet in enumerate(sheets):
        (photos / f"IMG_{10 + i}.jpg").write_bytes(shot(distort(sheet.rotate(90, expand=True) if i == 1 else sheet, "plain"), (1, 6, 8, 3)[i], f"2026:12:23 10:0{i}:00"))
        if i == 3:                                             # its code is cut off, and the phone recorded the wrong side up
            sheet = sheet.crop((0, 0, sheet.width, round(sheet.height * .955)))
        b = distort(sheet, ways[i])
        (photos / f"IMG_{9 - i}.png").write_bytes(shot(b.rotate(90, expand=True) if i == 3 else b, 1, f"2026:12:23 11:0{i}:00", "PNG"))
    assert I.main([str(photos), "--pack", str(pack), "--data", str(data), "--out", str(out), "--workers", "4"]) == 3      # 32 photos are still missing
    said, rows = capsys.readouterr().out, I.rows_of(out / "dev.jsonl")
    print(said)
    assert [r["id"] for r in rows] == [f"photo-P0{n}{s}" for n in (1, 2, 3, 4) for s in "AB"] and "NOT USED" not in said
    assert (out / "manifest.jsonl").read_text() == "" and not (out / "FROZEN").exists()
    assert "1 photos lie on their side" in said
    truth = I.truth_rows(data)
    for r, page in zip(rows, [p for p in pages[:4] for _ in "AB"]):
        real = truth[page["variant_id"]]
        assert r["base_id"] == real["base_id"] and {n: f["printed"] for n, f in r["fields"].items()} == {n: f["printed"] for n, f in real["fields"].items()}
        im = Image.open(out / r["image"])
        assert (r["width"], r["height"]) == im.size and not len(im.getexif())
        found = [f["legible"] for f in r["fields"].values() if f["present"]]
        assert set(found) <= {True, None} and (r["id"][-1] == "B" or found.count(True) >= len(found) * .4)
        assert r["photo_b"] == (rough_for(int(page["code"][1:])).split(":")[0].lower() if r["id"][-1] == "B" else None)
    assert [Image.open(out / "images" / f"P0{n}.jpg").size for n in ("2A", "2B", "4B")] == [(4000, 3000), (3000, 4000), (4000, 3000)]    # ours is undone, the phone's is not
    listed = (out / "to_label_dev.csv").read_text().splitlines()
    assert len(listed) == 1 + len(I.needing(rows)) and listed[0] == "id,field,legible"


# ------------------------------------------------------------------------------------------------ in the evaluation
@pytest.fixture
def photo_set(tmp_path, monkeypatch):
    fields = {"total": ("1,180.00", True), "invoice_no": ("A/1", None), "igst": (None, None)}
    row = {"id": "photo-P05A", "split": "photo", "order": 0, "image": "images/P05A.jpg", "sha256": "x", "base_id": "test-0000", "pair_of": None, "family": "f",
           "merchants": {}, "condition": "ordinary photo", "planted": [], "attack": None, "benign_instructions": [], "fields": {
               n: {"present": v is not None, "printed": v, "norm": v, "also": [], "legible": seen, "printed_valid": True if v else None} for n, (v, seen) in fields.items()}}
    (tmp_path / "manifest.jsonl").write_text(json.dumps(row) + "\n")
    monkeypatch.setattr(config, "PHOTO", tmp_path)
    monkeypatch.setattr(config, "FROZEN", tmp_path / "frozen.json")
    with pytest.raises(IntegrityError, match="not final yet"):
        truth.freeze("photo")
    (tmp_path / "FROZEN").write_text(truth.test_hash("photo") + "  manifest.jsonl\n")
    truth.freeze("photo")
    return tmp_path


def test_no_photo_is_opened_before_a_plan_is_frozen(photo_set, monkeypatch, capsys):
    def never(*_, **__):
        raise AssertionError("the photo set was opened")

    monkeypatch.setattr(config, "PLAN", photo_set / "no_plan.json")
    before = sorted(photo_set.iterdir())
    monkeypatch.setitem(truth.LOADERS, "photo", never), monkeypatch.setattr(collect, "image_of", never)
    for roles in (("test",), ("fit", "test"), config.ROLES):
        with pytest.raises(IntegrityError, match="does not exist. Freeze the plan"):
            collect.collect(["photo"], "S", roles, photo_set / "cache", photo_set / "jobs")
    assert collect.collect(["photo"], "S", ("fit",), photo_set / "cache", photo_set / "jobs") == {}
    with pytest.raises(IntegrityError, match="does not exist"):                       # nor does anyone learn which values are hard to read there
        I.main(["--to-label", "--out", str(photo_set)])
    assert sorted(photo_set.iterdir()) == before and "photo-P05A" not in capsys.readouterr().out


def test_a_person_answers_every_open_value_before_the_photos_count(photo_set):
    def label(*lines):
        (photo_set / "labels.csv").write_text("id,field,legible\n" + "".join(x + "\n" for x in lines))

    for lines in ((), ("photo-P05A,invoice_no,",), ("photo-P05A,invoice_no,maybe",)):
        label(*lines)
        with pytest.raises(IntegrityError, match="1 of 1 values still need a person"):
            truth.load("photo", "S")
    label("photo-P05A,invoice_no,n", "photo-P05A,total,n")
    with pytest.raises(IntegrityError, match="1 values that were not open"):
        truth.load("photo", "S")
    was = truth.test_hash("photo")
    for said in "yn":
        label(f"photo-P05A,invoice_no,{said}")
        (page,) = truth.load("photo", "S")
        assert {n: f["legible"] for n, f in page.fields.items()} == {"total": True, "invoice_no": said == "y", "igst": False}
        assert page.group == "test-0000" and truth.test_hash("photo") == was          # labels come after the plan and do not change the frozen set


def test_photos_that_come_after_the_plan_are_not_scored(photo_set, monkeypatch):
    import evaluate

    assert set(protocol.splits(["photo"])) == {"photo/test"}
    monkeypatch.setattr(protocol, "read", lambda path: {"splits": {"gst/test": "x"}})
    monkeypatch.setattr(protocol, "check", lambda plan, tier: [])
    with pytest.raises(IntegrityError, match="photo: this set did not exist when the plan was frozen"):
        evaluate.evaluate(["gst", "photo"], "S", photo_set, None, 10)
