"""The phone photos of the printed pages: found, cleaned of everything but pixels, labelled only as far as that is certain, locked until the plan is frozen.

The one test with pictures uses pages P01-P04 of the print pack, distorted here. It is skipped where the pack is not at hand."""
import hashlib
import io
import json
import shutil
import subprocess
from pathlib import Path

import pytest
from PIL import Image

from bench.photo import ingest as I
from bench.photo.make_print import rough_for
from evals import collect, config, photos, protocol, truth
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
    # many words against a misread code: the words. Few words against it: a person, who answers with the name of the file
    assert placed(photo("P03A.jpg", "P08", "P03", share=.4))[0] == {"P03A": "P03A.jpg"}
    assert not placed(photo("IMG_3.jpg", "P08", "P03", share=.2))[0] and placed(photo("P03A.jpg", "P08", "P03", share=.2))[0] and not placed(photo("P08A.jpg", "P08", "P03", share=.9))[0]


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
def test_photos_of_the_first_four_pages_from_files_to_manifest(tmp_path, capsys, monkeypatch):
    (tmp_path / "root").mkdir(), (tmp_path / "root/bench").symlink_to(I.ROOT / "bench")
    monkeypatch.setattr(I, "ROOT", tmp_path / "root")          # without the freeze mark: the real set is frozen by now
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
    assert (out / "manifest.jsonl").read_text() == "" and (out / "missing.csv").read_text().splitlines() == ["photo,reason", *(f"P{n:02d}{s}," for n in range(5, 21) for s in "AB")]
    (out / "missing.csv").write_text("photo,reason\nP05A,the paper was lost\n")
    assert I.write_missing(out, ["P05A", "P05B"]) == 1 and "P05A,the paper was lost" in (out / "missing.csv").read_text()          # a reason stays when the program runs again
    assert "1 photos lie on their side" in said
    truth = I.truth_rows(data)
    for r, page in zip(rows, [p for p in pages[:4] for _ in "AB"]):
        real = truth[page["variant_id"]]
        assert r["base_id"] == real["base_id"] and {n: f["printed"] for n, f in r["fields"].items()} == {n: f["printed"] for n, f in real["fields"].items()}
        im = Image.open(out / r["image"])
        assert (r["width"], r["height"]) == im.size and not len(im.getexif()) and r["pixels"] == collect.image_sha(im)
        found = [f["legible"] for f in r["fields"].values() if f["present"]]
        assert set(found) <= {True, None} and (r["id"][-1] == "B" or found.count(True) >= len(found) * .4)
        assert r["photo_b"] == (rough_for(int(page["code"][1:])).split(":")[0].lower() if r["id"][-1] == "B" else None)
    assert [Image.open(out / "images" / f"P0{n}.jpg").size for n in ("2A", "2B", "4B")] == [(4000, 3000), (3000, 4000), (4000, 3000)]    # ours is undone, the phone's is not
    listed = (out / "to_label_dev.csv").read_text().splitlines()
    assert len(listed) == 1 + len(I.needing(rows)) and listed[0] == "id,field,legible"


# ------------------------------------------------------------------------------------------------ in the evaluation
def rows_to(path, rows):
    path.write_text("".join(json.dumps(r) + "\n" for r in rows))


@pytest.fixture
def photo_set(tmp_path, monkeypatch):
    """Two declared bills, two photos of each; P06B is missing. A plan is frozen, the photos are not."""
    home = tmp_path / "photo"
    (home / "images").mkdir(parents=True), (tmp_path / "gst").mkdir()
    for k, v in dict(PHOTO=home, PHOTO_FROZEN=tmp_path / "frozen_photo.json", FROZEN=tmp_path / "frozen.json", PLAN=tmp_path / "plan.json", CACHE=tmp_path / "cache", EVIDENCE=tmp_path / "cache" / "evidence").items():
        monkeypatch.setattr(config, k, v)
    monkeypatch.setattr(truth, "gst_folder", lambda: tmp_path / "gst")
    monkeypatch.setattr(protocol, "check", lambda plan, tier: [])
    monkeypatch.setenv("PAKKA_PHOTO", str(home))
    fields = {"total": ("1,180.00", True), "invoice_no": ("A/1", None), "igst": (None, None)}
    bills, rows = [], []
    for code, b in (("P05", "x"), ("P06", "y")):
        bills.append({"id": b, "base_id": f"base-{b}", "sha256": b * 3, "split": "test", "fields": {
            n: {"present": v is not None, "printed": v, "norm": v, "also": [], "legible": bool(v), "printed_valid": True if v else None} for n, (v, _) in fields.items()}})
        for s in "AB":
            if code + s == "P06B":
                continue
            im = Image.new("RGB", (60 + len(rows), 80), "white")
            im.save(home / "images" / f"{code}{s}.png")
            rows.append({"id": f"photo-{code}{s}", "split": "photo", "order": len(rows), "image": f"images/{code}{s}.png", "sha256": hashlib.sha256((home / "images" / f"{code}{s}.png").read_bytes()).hexdigest(),
                         "pixels": collect.image_sha(im), "base_id": f"base-{b}", "pair_of": None, "family": "f", "merchants": {}, "condition": photos.SLOTS[s], "planted": [], "attack": None,
                         "benign_instructions": [], "fields": {n: f | {"legible": fields[n][1]} for n, f in bills[-1]["fields"].items()}})
    rows_to(tmp_path / "gst" / "test.jsonl", bills), rows_to(home / "manifest.jsonl", rows)
    (home / "declared.json").write_text(json.dumps({"photos": photos.SLOTS, "pages": [{"code": c, "id": b, "sha256": b * 3} for c, b in (("P05", "x"), ("P06", "y"))]}))
    (home / "missing.csv").write_text("photo,reason\nP06B,the paper tore\n")
    (home / "labels.csv").write_text("id,field,legible\n" + "".join(f"{r['id']},invoice_no,{'n' if i else 'y'}\n" for i, r in enumerate(rows)))
    config.PLAN.write_text(json.dumps({"tier": "S", "splits": protocol.splits(["photo"])}))
    return home


def test_the_plan_holds_the_declaration_and_not_the_photos(photo_set):
    assert protocol.splits(["photo"]) == {"photo/declared": truth._file_hash(photo_set / "declared.json")}
    (photo_set / "declared.json").unlink()
    with pytest.raises(IntegrityError, match="has to be declared before the plan is frozen"):
        protocol.write(photo_set / "new_plan.json", "S", "c", {"gst": None}, {})


def test_the_committed_declaration_names_the_printed_bills_and_shows_no_value():
    d, bills = photos.declared(), {r["id"]: r for r in truth._rows(truth.gst_manifest("gst", "test"))}
    assert [p["code"] for p in d["pages"]] == [f"P{n:02d}" for n in range(5, 21)] and set(d["photos"]) == {"A", "B"} and len(photos.wanted(d)) == 32
    assert all(bills[p["id"]]["sha256"] == p["sha256"] and p["photo_b"] == rough_for(int(p["code"][1:])).split(":")[0].lower() for p in d["pages"])
    assert {k for p in d["pages"] for k in p} == {"code", "id", "sha256", "photo_b"}


def test_no_photo_is_opened_before_the_plan_and_before_its_own_freeze(photo_set, monkeypatch, capsys):
    def never(*_, **__):
        raise AssertionError("the photo set was opened")

    monkeypatch.setattr(collect, "image_of", never), monkeypatch.setattr(truth, "gst", never)
    ask = lambda roles: collect.collect(["photo"], "S", roles, config.CACHE, photo_set / "jobs")
    before = sorted(photo_set.rglob("*"))
    assert not truth.available("photo") and ask(("fit",)) == {}
    for start in (lambda: ask(("test",)), lambda: truth.load("photo", "S"), lambda: collect.check(["photo"], "S", ("test",))):
        with pytest.raises(IntegrityError, match="the photo set is not frozen yet"):
            start()
    plan = config.PLAN.read_text()
    config.PLAN.unlink()
    for start in (lambda: ask(("test",)), lambda: ask(config.ROLES), photos.freeze, lambda: I.main(["--to-label", "--out", str(photo_set)])):
        with pytest.raises(IntegrityError, match="does not exist"):                   # nor does anyone learn which values are hard to read there
            start()
    config.PLAN.write_text(plan)
    assert sorted(photo_set.rglob("*")) == before and not config.PHOTO_FROZEN.exists() and "photo-P05A" not in capsys.readouterr().out


def change(photo_set, how):
    rows = I.rows_of(photo_set / "manifest.jsonl")
    write = lambda name, text: (photo_set / name).write_text(text)
    if how == "no reason":
        write("missing.csv", "photo,reason\nP06B, \n")
    elif how == "not listed":
        write("missing.csv", "photo,reason\n")
    elif how == "not declared":
        write("missing.csv", "photo,reason\nP06B,torn\nP07A,lost\n")
    elif how == "both":
        write("missing.csv", "photo,reason\nP06B,torn\nP05A,bad\n")
    elif how == "twice":
        rows[1]["pixels"] = rows[0]["pixels"]
    elif how == "other bill":
        rows[2]["base_id"] = "base-x"
    elif how == "other truth":
        rows[0]["fields"]["total"]["printed"] = "1.00"
    elif how == "open":
        write("labels.csv", "id,field,legible\nphoto-P05A,invoice_no,maybe\n")
    elif how == "extra label":
        write("labels.csv", (photo_set / "labels.csv").read_text() + "photo-P05A,total,n\n")
    rows_to(photo_set / "manifest.jsonl", rows)


@pytest.mark.parametrize("how,said", [("no reason", "gives no reason: P06B"), ("not listed", "gives no reason: P06B"), ("not declared", "P07A: not among the declared"), ("both", "P05A: listed twice"),
                                      ("twice", "same picture"), ("other bill", "P06A does not carry the truth"), ("other truth", "P05A does not carry the truth"),
                                      ("open", "3 of 3 values still need a person"), ("extra label", "1 values that were not open")])
def test_only_the_declared_set_can_be_frozen(photo_set, how, said):
    change(photo_set, how)
    with pytest.raises(IntegrityError, match=said):
        truth.freeze("photo")
    assert not config.PHOTO_FROZEN.exists()


def test_the_photos_are_frozen_once_and_nothing_changes_after_that(photo_set, capsys):
    import evaluate

    assert evaluate.main(["--freeze", "photo"]) == 0 and "3 photos, 1 missing" in capsys.readouterr().out
    record = photos.check()
    assert record["missing"] == {"P06B": "the paper tore"} and "3 of 4 declared photos are here. Missing: P06B (the paper tore)" in photos.describe(record)
    pages = truth.load("photo", "S")
    assert [p.group for p in pages] == ["base-x", "base-x", "base-y"] and [p.fields["invoice_no"]["legible"] for p in pages] == [True, False, False] and all(p.image_sha for p in pages)
    assert evaluate.main(["--freeze", "photo"]) == 1 and "is frozen once" in capsys.readouterr().err
    for name in ("manifest.jsonl", "missing.csv", "labels.csv", "declared.json"):
        was = (photo_set / name).read_bytes()
        for new in (was + b" ", None):
            (photo_set / name).write_bytes(new) if new else (photo_set / name).unlink()
            for start in (lambda: truth.load("photo", "S"), lambda: collect.collect(["photo"], "S", ("test",), config.CACHE, photo_set / "jobs")):
                with pytest.raises(IntegrityError, match=f"changed since the set was frozen: {name}"):
                    start()
            assert evaluate.main(["--freeze", "photo"]) == 1                         # nor can it be frozen again
        (photo_set / name).write_bytes(was)
    collect._FILES.clear()
    Image.new("RGB", (60, 80), "red").save(photo_set / "images" / "P05A.png")        # another picture under the same name
    with pytest.raises(IntegrityError, match="is not the file in the manifest"):
        collect.image_of("photo", pages[0])
    collect._FILES.clear()
    config.PLAN.write_text(config.PLAN.read_text() + " ")
    with pytest.raises(IntegrityError, match="frozen for another plan"):
        photos.check()


def test_it_is_too_late_to_choose_once_patram_has_read_a_photo(photo_set):
    from eval_fake import FakeModel
    from pakka.reader.cache import dumps
    from pakka.reader.keys import Request

    im = Image.open(photo_set / "images" / "P05B.png")
    config.EVIDENCE.mkdir(parents=True)
    (config.CACHE / "a.jsonl").write_text(dumps(FakeModel(lambda *a: "x")(Request.of([im], "anything"))) + "\n")
    with pytest.raises(IntegrityError, match="already answered questions about these photos"):
        photos.freeze()
    (config.CACHE / "a.jsonl").unlink()
    (config.EVIDENCE / "photo.jsonl.gz").write_bytes(b"")
    with pytest.raises(IntegrityError, match="signals of photos are already stored"):
        photos.freeze()
    (config.EVIDENCE / "photo.jsonl.gz").unlink()
    config.PLAN.write_text(json.dumps({"tier": "S", "splits": {}}))
    with pytest.raises(IntegrityError, match="another declaration of this set, or none"):
        photos.freeze()


def test_the_photo_freeze_counts_only_when_it_is_committed(photo_set, monkeypatch):
    photos.freeze()
    asked = []
    monkeypatch.setattr(protocol, "committed", lambda path, why: asked.append(path.name))
    photos.check()
    assert set(asked) >= {"frozen_photo.json", "manifest.jsonl", "missing.csv", "labels.csv", "declared.json"}


def test_the_photo_run_comes_after_the_main_results_and_never_with_them(photo_set, monkeypatch, tmp_path, capsys):
    """That it leaves them as they are when it does run is shown by tests/eval_simulation.py."""
    import evaluate

    photos.freeze()
    out = tmp_path / "results"
    ask = lambda: evaluate.main(["--photos", "--tier", "S", "--out", str(out), "--workers", "1"])
    assert ask() == 1 and "the main results come first" in capsys.readouterr().err
    out.mkdir()
    (out / "gst.md").write_text("main")
    (out / "main_run.json").write_text(json.dumps({"plan": protocol.read(config.PLAN)["sha256"], "files": evaluate.main_files(out)}))
    monkeypatch.setattr(evaluate.run, "load", lambda *a: (_ for _ in ()).throw(IntegrityError("reached the photos")))
    assert ask() == 1 and "reached the photos" in capsys.readouterr().err
    (out / "gst.md").write_text("edited")
    assert ask() == 1 and "not as their run left them" in capsys.readouterr().err
    assert "photo" not in evaluate.ORDER
    with pytest.raises(SystemExit):
        evaluate.main(["--only", "photo"])


@pytest.mark.parametrize("name, code, words, share, page", [
    ("P07B.jpg", "P01", "P07", .18, "P07"),      # name and words agree: the code was misread
    ("P07B.jpg", "P01", None, 0, None),          # a name alone does not outweigh a code
    ("P07B.jpg", "P07", "P01", .18, None),       # words that say another page still stop it
    ("IMG1.jpg", "P01", "P07", .18, None),       # without a name, weak words and a code that differ settle nothing
    ("IMG1.jpg", "P01", "P07", .4, "P07")])      # many words of one page outweigh the code, as before
def test_name_and_words_together_outweigh_a_misread_code(name, code, words, share, page):
    assert I.page_of({"path": Path(name), "code": code, "text": words, "share": share})[0] == page
