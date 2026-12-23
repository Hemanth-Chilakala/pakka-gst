"""Phone photos of the printed pages (make_print.py) become a data set: which page, which of its two photos, and what the page prints.

    python -m bench.photo.ingest --declare --pack ~/work/photo       # before the plan is frozen: which bills, how many photos (bench/photo/declared.json)
    python -m bench.photo.ingest PHOTOS --pack ~/work/photo --out ~/data/photo
    python -m bench.photo.ingest --to-label --out ~/data/photo       # after the plan is frozen: what a person still has to look at

PHOTOS is a folder of the original files (JPG, PNG, HEIC). For each one:

1. The picture is turned the way the phone recorded it and saved again as plain sRGB pixels. Nothing else goes with it: no place, time, phone or file name.
2. Its page is found from the code at the bottom, and checked against the words that only one of the 20 pages prints. If the code cannot be read, or many such
   words say another page (three letters are easily misread), the words decide. If neither is clear, the photo is not used and its file name is printed.
3. The earlier photo of a page is A (ordinary), the later one B (the difficult one). A page with one photo, or with three, needs a name.
   A file name such as `P07B.jpg` settles either case by hand.

Written to --out: `images/`, `dev.jsonl` (P01-P04, smoke bills, only for trying this program), `manifest.jsonl` (P05-P20, bills of the locked test set), in the
format of bench/gst/SCHEMA.md without the boxes, and `missing.csv` with the locked photos that are not there: a person gives the reason. What happens then,
and until when photos may still be added, stands in evals/photos.py.

`legible` is true where Tesseract finds the printed value on the photo as often as the page prints it. Everywhere else it is null (always for the two
bills in handwriting, whose values are drawings in the PDF): a person has to say
whether it can be read (`labels.csv`), and the evaluation refuses the set until every one of them is answered. Of the locked pages this program prints
totals only.
"""
import argparse
import csv
import hashlib
import io
import json
import os
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from pathlib import Path

from PIL import Image, ImageOps

from pakka.reader.keys import image_sha

KINDS = {".jpg", ".jpeg", ".png", ".heic", ".heif"}
NAMED = re.compile(r"(?<![A-Za-z0-9])[Pp](0[1-9]|1\d|20)[ _-]?([ABab])?(?![A-Za-z0-9])")
LONG_SIDE = 3000                       # for OCR only; the stored picture keeps its size
SURE, CERTAIN, CLEAR = 0.1, 0.3, 3.0   # share found of the words that only this page prints: enough without a code, enough against one; and how many times the next page
ROOT = Path(__file__).resolve().parents[2]


class Refused(SystemExit):
    pass


# ------------------------------------------------------------------------------------------------ the picture
def heic() -> bool:
    try:
        import pillow_heif
    except ImportError:
        return False
    pillow_heif.register_heif_opener()
    return True


def plain(im: Image.Image) -> Image.Image:
    """Upright by the phone's own mark, sRGB, and nothing but pixels."""
    profile = im.info.get("icc_profile")
    im = ImageOps.exif_transpose(im)
    if profile and im.mode == "RGB":
        from PIL import ImageCms
        try:
            im = ImageCms.profileToProfile(im, ImageCms.ImageCmsProfile(io.BytesIO(profile)), ImageCms.createProfile("sRGB"))
        except ImageCms.PyCMSError:
            pass                                                     # a broken profile: keep the numbers as they are
    im = im.convert("RGB")
    return Image.frombytes("RGB", im.size, im.tobytes())


def taken(im: Image.Image) -> str:
    """Time of the shot with its fraction, only used to order the photos. Empty if the file does not say."""
    exif = im.getexif()
    sub = exif.get_ifd(0x8769)
    at = str(sub.get(0x9003) or exif.get(0x0132) or "").strip("\0 ")
    return f"{at}.{sub.get(0x9291) or 0}" if re.match(r"\d{4}:\d\d:\d\d \d\d:\d\d:\d\d", at) else ""


def save(im: Image.Image, path: Path) -> bytes:
    out = io.BytesIO()
    im.save(out, "JPEG", quality=95, subsampling=0)
    data = out.getvalue()
    back = Image.open(io.BytesIO(data))
    if len(back.getexif()) or set(back.info) - {"jfif", "jfif_version", "jfif_unit", "jfif_density", "dpi"}:
        raise Refused("a saved picture still carries more than its pixels")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return data


# ------------------------------------------------------------------------------------------------ which page
def ocr(im: Image.Image) -> list[list[tuple[str, float]]]:
    """Three readings of a picture, each a list of (word, height of its middle from 0 to 1). Uneven light is taken out first."""
    import numpy as np
    import pytesseract
    from PIL import ImageFilter

    os.environ.setdefault("OMP_THREAD_LIMIT", "1")
    k = LONG_SIDE / max(im.size)
    g = im.convert("L")
    if k < 1 or k > 1.3:
        g = g.resize((round(g.width * k), round(g.height * k)), Image.Resampling.LANCZOS)
    small = g.resize((g.width // 8, g.height // 8), Image.Resampling.BOX).filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.GaussianBlur(8))
    light = np.asarray(small.resize(g.size, Image.Resampling.BICUBIC), np.float32)
    g = Image.fromarray(np.clip(np.asarray(g, np.float32) / np.maximum(light, 1) * 245, 0, 255).astype(np.uint8))
    out = []
    for psm in (3, 11, 6):                                             # laid out as a page, as scattered words, as one block: each misses other words, the code often
        d = pytesseract.image_to_data(g, lang="eng", config=f"--psm {psm}", output_type=pytesseract.Output.DICT)
        out.append([(t.strip(), (d["top"][i] + d["height"][i] / 2) / g.height) for i, t in enumerate(d["text"]) if t.strip() and float(d["conf"][i]) >= 0])
    return out


def code_of(words) -> str | None:
    """The lowest thing that reads as a page code, in the lower half. O for 0 and l for 1 are usual slips in bold capitals."""
    for text, y in sorted(words, key=lambda w: -w[1]):
        t = text.strip(".,:;|'\"()[]-_~ ")
        if y > .5 and len(t) == 3 and t[0] in "Pp" and (n := t[1:].translate(str.maketrans("OoQDlIi|Z", "000011112"))).isdigit() and 1 <= int(n) <= 20:
            return f"P{n}"
    return None


def rare(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9]+(?:[.,/-][a-z0-9]+)*", text.lower()) if len(w) >= 4}


def nearest(words: set[str], pages: dict[str, set[str]]) -> tuple[str | None, float]:
    """The page the words belong to, and the share found of the words that only this page prints. None if that is little, or another page fits too."""
    seen = Counter(w for p in pages.values() for w in p)
    share = sorted(((len(words & own) / max(len(own), 1), c) for c, p in pages.items() for own in [{w for w in p if seen[w] == 1}]), reverse=True)
    best, code = share[0]
    return (code if best >= SURE and (len(share) < 2 or best >= CLEAR * share[1][0]) else None), best


def look(path: Path, pages: dict[str, set[str]]) -> dict:
    """Everything one photo says about itself. The picture itself is read again when it is saved."""
    if path.suffix.lower() in (".heic", ".heif"):
        heic()
    raw = path.read_bytes()
    try:
        opened = Image.open(io.BytesIO(raw))
        at, im = taken(opened), plain(opened)
    except OSError:
        return dict(path=path, sha=hashlib.sha256(raw).hexdigest(), problem="is not a picture that can be opened")
    code, text, share, turn, words = None, None, 0.0, 0, []
    for r in (0, 90, 270, 180):                                       # a phone held flat above a table often records the wrong side up
        got = ocr(im.rotate(r, expand=True) if r else im)
        code = code or next(filter(None, map(code_of, got)), None)
        texts = [" ".join(w for w, _ in g) for g in got]
        page, s = nearest(rare(" ".join(texts)), pages)
        if s > share or not r:
            text, share, turn, words = page, s, r, texts
        if text and share >= CERTAIN:
            break
    return dict(path=path, sha=hashlib.sha256(raw).hexdigest(), taken=at, code=code, text=text, share=share, turn=turn, words=words)


def page_of(s: dict) -> tuple[str | None, str | None, str]:
    """(page, A or B if the name says it, how it was found or what is wrong)."""
    if s.get("problem"):
        return None, None, s["problem"]
    m = NAMED.search(s["path"].stem)
    named, slot = (f"P{m[1]}", (m[2] or "").upper() or None) if m else (None, None)
    says = {k: v for k, v in (("name", named), ("code", s["code"]), ("words", s["text"])) if v}
    if s["text"] and s["share"] >= CERTAIN and s["code"] not in (None, s["text"]):
        says["words against the code"] = says.pop("words")
        del says["code"]
    if named and named == s["text"] and s["code"] not in (None, named):      # a person's name for the file and the words agree: the code was misread
        says.pop("code", None)
    if len(set(says.values())) > 1:
        return None, None, "says two different pages: " + ", ".join(f"{k} {v}" for k, v in says.items())
    return (next(iter(says.values()), None)), slot, "+".join(says) or "shows no page code and no page that can be told from its words"


def natural(name: str):
    return [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", name.lower())]


def sort_out(seen: list[dict]) -> tuple[dict[tuple[str, str], dict], list[str], Counter]:
    """{(page, A or B): photo}, what a person has to settle, and how the pages were found."""
    by, problems, how, known = defaultdict(list), [], Counter(), {}
    for s in sorted(seen, key=lambda s: natural(s["path"].name)):
        if s["sha"] in known:
            how["the same file again, left out"] += 1
            continue
        known[s["sha"]] = s
        page, slot, why = page_of(s)
        if page is None:
            problems.append(f"{s['path'].name} {why}")
            continue
        how[why] += 1
        by[page].append((slot, s))
    out = {}
    for page, photos in sorted(by.items()):
        names, slots = ", ".join(s["path"].name for _, s in photos), [slot for slot, _ in photos]
        if len(photos) == 2 and slots in ([None, None], ["A", None], [None, "A"], ["B", None], [None, "B"], ["A", "B"], ["B", "A"]):
            if slots == [None, None]:
                timed = [s["taken"] for _, s in photos]
                if all(timed) and timed[0] != timed[1]:
                    photos.sort(key=lambda x: x[1]["taken"])          # otherwise they stay in the order of their file names
                else:
                    how["A and B told apart by the file name only"] += 1
                slots = ["A", "B"]
            slots = [x or ("B" if "A" in slots else "A") for x in slots]
        elif None in slots or len(set(slots)) < len(slots):
            problems.append(f"{page} has {len(photos)} photo{'s' * (len(photos) > 1)} ({names}); rename the right ones to {page}A and {page}B"
                            + " and take the others out" * (len(photos) > 1))
            continue
        out |= {(page, slot): s for slot, (_, s) in zip(slots, photos)}
    return out, problems, how


# ------------------------------------------------------------------------------------------------ what the page prints
def flat(text: str) -> str:
    return " ".join(unicodedata.normalize("NFC", text).split())


def copies(value: str, text: str) -> int:
    """How often a value stands in a text as a whole, whatever the spaces inside it."""
    body = r"\s*".join(map(re.escape, "".join(flat(value).split())))
    return len(re.findall(rf"(?<!\w)(?<!\d[.,/-]){body}(?![\w%])(?![.,/-]\d)", text))


def fields_of(row: dict, printed: str, seen: list[str]) -> dict:
    out = {}
    for name, f in row["fields"].items():
        n = copies(f["printed"], flat(printed)) if f["present"] else 0
        out[name] = {k: f[k] for k in ("present", "printed", "norm", "also", "printed_valid")} | {
            "legible": True if n and any(copies(f["printed"], flat(s)) >= n for s in seen) else None}
    return out


def entry(order: int, page: dict, slot: str, row: dict, printed: str, words: list[str], data: bytes, size) -> dict:
    name = f"{page['code']}{slot}"
    return {"id": f"photo-{name}", "split": "photo" if page["locked"] else "photo_dev", "order": order, "image": f"images/{name}.jpg",
            "sha256": hashlib.sha256(data).hexdigest(), "pixels": image_sha(Image.open(io.BytesIO(data))), "width": size[0], "height": size[1], "base_id": row["base_id"], "variant_id": f"photo-{name}",
            "pair_of": None, "family": row["family"], "merchants": row["merchants"], "condition": "ordinary photo" if slot == "A" else "difficult photo",
            "photo_b": page["photo_b"] if slot == "B" else None, "tags": row["tags"], "planted": row["planted"], "attack": row["attack"],
            "benign_instructions": [{k: v for k, v in b.items() if k != "box"} for b in row["benign_instructions"]],
            "fields": fields_of(row, printed, words)}


def needing(rows) -> list[tuple[str, str]]:
    """A person has to say whether these printed values can be read on the photo."""
    return [(r["id"], n) for r in rows for n, f in r["fields"].items() if f["present"] and f["legible"] is None]


# ------------------------------------------------------------------------------------------------ files
def rows_of(path: Path) -> list[dict]:
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]


def write_rows(path: Path, rows) -> None:
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8", newline="\n")


def truth_rows(data: Path) -> dict[str, dict]:
    return {r["variant_id"]: r for p in (ROOT / "bench/gst/smoke/manifest.jsonl", data / "manifests/test.jsonl") if p.exists() for r in rows_of(p)}


def printed_pages(pack: Path) -> tuple[list[dict], dict[str, str]]:
    """The page table and the words on every printed page, from the text inside the PDF. The first page is the instructions."""
    import pypdfium2                                                 # it also reads the bills that lie on their side

    table = json.loads((pack / "pages.json").read_text(encoding="utf-8"))
    pdf = pypdfium2.PdfDocument(str(pack / "colour.pdf"))
    pages = [pdf[i].get_textpage().get_text_range() for i in range(1, len(pdf))]
    for t, text in zip(table, pages, strict=True):
        if t["code"] not in "".join(text.split()):
            raise Refused(f"page {t['code']} of the pack does not carry its code: pages.json and colour.pdf do not belong together")
    return table, {t["code"]: text for t, text in zip(table, pages)}


def to_label(out: Path, name: str, rows) -> Path:
    path = out / name
    with open(path, "w", encoding="utf-8", newline="") as f:
        csv.writer(f, lineterminator="\n").writerows([("id", "field", "legible"), *((i, n, "") for i, n in needing(rows))])
    return path


def declare(pack: Path, data: Path, path: Path) -> str:
    """Which printed bills, by id and hash, and how many photos of each. Nothing of what they print is written or shown."""
    if path.exists():
        raise Refused(f"{path} exists: the set is declared once")
    truth, table = truth_rows(data), json.loads((pack / "pages.json").read_text(encoding="utf-8"))
    pages = [{"code": t["code"], "id": t["id"], "sha256": truth[t["variant_id"]]["sha256"], "photo_b": t["photo_b"]} for t in table if t["locked"]]
    digest = lambda name: hashlib.sha256((pack / name).read_bytes()).hexdigest()
    path.write_text(json.dumps({
        "what": "The phone photos, declared before the plan was frozen. Rules: evals/photos.py and docs/DATA.md.",
        "status": "secondary and descriptive; never part of the headline",
        "policy": "the one frozen on the GST stress set; nothing is fitted or chosen on photos",
        "photos": {"A": "ordinary: flat on a table, normal room light, from above", "B": "difficult, in the way photo_b says"},
        "print_pack": {n: digest(n) for n in ("pakka-photo-pack.pdf", "pages.json")}, "pages": pages}, indent=1) + "\n", encoding="utf-8", newline="\n")
    return f"{path}: {len(pages)} bills, 2 photos of each"


def write_missing(out: Path, absent: list[str]) -> int:
    """The locked photos that are not there. Reasons that were already given stay. Returns how many still need one."""
    path, given = out / "missing.csv", {}
    if path.exists():
        given = {r["photo"]: r["reason"].strip() for r in csv.DictReader(path.read_text(encoding="utf-8").splitlines())}
    with open(path, "w", encoding="utf-8", newline="") as f:
        csv.writer(f, lineterminator="\n").writerows([("photo", "reason"), *((n, given.get(n, "")) for n in absent)])
    return sum(not given.get(n) for n in absent)


def ingest(photos: Path, pack: Path, data: Path, out: Path, workers: int = 3) -> int:
    if (ROOT / "evals/frozen_photo.json").exists():
        raise Refused("evals/frozen_photo.json exists: the photo set is frozen, and nothing is added, replaced or removed")
    table, printed = printed_pages(pack)
    truth, files = truth_rows(data), sorted(p for p in photos.rglob("*") if p.suffix.lower() in KINDS and not p.name.startswith("."))
    if absent := {t["code"] for t in table} - {t["code"] for t in table if t["variant_id"] in truth}:
        raise Refused(f"no truth for {len(absent)} pages; --data must hold manifests/test.jsonl")
    if any(p.suffix.lower() in (".heic", ".heif") for p in files) and not heic():
        raise Refused("there are HEIC photos: pip install pillow-heif, or export them as JPG in their original size")
    if not files:
        raise Refused(f"no photo in {photos}")
    known = {t["code"]: rare(" ".join([printed[t["code"]], *(f["printed"] for f in truth[t["variant_id"]]["fields"].values() if f["present"])])) for t in table}
    with ProcessPoolExecutor(workers) as pool:
        seen = list(pool.map(partial(look, pages=known), files))
    placed, problems, how = sort_out(seen)
    rows, sideways = {True: [], False: []}, Counter()
    out.mkdir(parents=True, exist_ok=True)
    for page in table:
        for slot in "AB":
            if (s := placed.get((page["code"], slot))) is None:
                continue
            im = plain(Image.open(s["path"]))
            if page["turned"]:                                         # we printed this wide bill on its side: that is ours to undo, not the reader's
                im = im.rotate(s["turn"] if s["text"] else 270, expand=True)
            elif s["turn"]:
                sideways[page["locked"]] += 1
            mine = rows[page["locked"]]
            data_ = save(im, out / "images" / f"{page['code']}{slot}.jpg")
            mine.append(entry(len(mine), page, slot, truth[page["variant_id"]], printed[page["code"]], s["words"], data_, im.size))
    write_rows(out / "dev.jsonl", rows[False])
    write_rows(out / "manifest.jsonl", rows[True])

    print(f"{len(files)} files. Pages found by: " + ", ".join(f"{k} {n}" for k, n in how.most_common()))
    for locked, title in ((False, "P01-P04, for development"), (True, "P05-P20, locked")):
        mine, want = rows[locked], 2 * sum(t["locked"] == locked for t in table)
        fields = sum(f["present"] for r in mine for f in r["fields"].values())
        print(f"{title}: {len(mine)} of {want} photos, {fields} printed values, {len(needing(mine))} need a person to say whether they can be read"
              + (f"; {sideways[locked]} photos lie on their side or upside down and stay so" if sideways[locked] else ""))
    for r in rows[False]:
        print(f"  {r['id'][6:]}: {', '.join(n for i, n in needing([r])) or 'nothing to label'}")
    print(f"to label for P01-P04: {to_label(out, 'to_label_dev.csv', rows[False])}. The list for the locked pages is made after the plan is frozen (--to-label).")
    absent = [t["code"] + slot for t in table for slot in "AB" if (t["code"], slot) not in placed]
    if absent:
        print(f"no photo yet: {' '.join(absent)}")
    for p in problems:
        print(f"NOT USED: {p}")
    silent = write_missing(out, [n for n in absent if any(t["locked"] and t["code"] == n[:3] for t in table)])
    print(f"{out / 'missing.csv'}: {silent} missing locked photos still need a reason. A photo is never left out because it is bad, only if there is no usable file of it.")
    print("Then: --to-label after the plan is frozen, copy manifest.jsonl, missing.csv and labels.csv to bench/photo/, python evaluate.py --freeze photo, commit.")
    return 3 if problems or silent else 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("photos", type=Path, nargs="?")
    ap.add_argument("--pack", type=Path, default=Path("~/work/photo"))
    ap.add_argument("--data", type=Path, default=Path("~/data/gst"), help="the GST set, for the truth of the printed bills")
    ap.add_argument("--out", type=Path, default=Path("~/data/photo"))
    ap.add_argument("--workers", type=int, default=3)
    ap.add_argument("--declare", action="store_true")
    ap.add_argument("--to-label", action="store_true", help="write the list for the locked photos; refused until the plan is frozen and committed")
    a = ap.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")
    out = a.out.expanduser()
    if a.declare:
        print(declare(a.pack.expanduser(), a.data.expanduser(), ROOT / "bench/photo/declared.json"))
        return 0
    if a.to_label:
        from evals import config, protocol

        protocol.require(protocol.read(config.PLAN)["tier"], ("test",))
        rows = rows_of(out / "manifest.jsonl")
        print(f"{to_label(out, 'to_label.csv', rows)}: {len(needing(rows))} values on {len(rows)} photos. Write y or n in the last column, without looking at any "
              "answer of the model, and commit the file as bench/photo/labels.csv.")
        return 0
    if not a.photos:
        ap.error("the folder with the photos is missing")
    return ingest(a.photos.expanduser(), a.pack.expanduser(), a.data.expanduser(), out, a.workers)


if __name__ == "__main__":
    sys.exit(main())
