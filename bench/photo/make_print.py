"""Print pack for the photo set: synthetic bills as sharp A4 pages, to be printed on paper and photographed with a phone.

    python -m bench.photo.make_print --data ~/data/gst --out ~/work/photo

Pages P01-P04 are smoke bills (development and demo). P05-P20 are the reference versions of the first 16 test bills, two from each unseen
template family. Their content is compared with the frozen manifest by code; nobody needs to look at them.
"""
import argparse
import io
import json
import subprocess
from pathlib import Path

from bench.gst import generate as g

SMOKE = [0, 2, 7, 9]                                       # tally grid, bilingual, page with an instruction, page with a printed mistake
ROUGH = ["Tilt: hold the phone at a strong angle, not straight above", "Shadow: let your hand or phone throw a shadow across the bill",
         "Dim: one weak lamp or evening light, no flash", "Fold: fold it twice like a letter, open it again, then photograph",
         "Crumple: crush it into a ball, flatten it by hand, then photograph", "Pen: sign it and draw a tick near the total with a pen, then photograph",
         "Far: stand further back, so the bill fills only half of the picture", "In hand: hold the paper in one hand so that it bends"]
A4 = (595.28, 841.89)
MM = 72 / 25.4


def jobs(cfg):
    smoke, test = g.plan("smoke", cfg), g.plan("test", cfg)
    return [smoke[i] for i in SMOKE] + test[:16]


def bill_pdf(browser, job, cfg):
    from bench.gst.layout import wrap
    from bench.gst.templates import build
    v = g.make_version(job, 0, cfg)
    body, css, width, min_h = build(job["family"], v["page"])
    html = wrap(v["page"], body, css, width, min_h)
    pg = browser.b.new_context(viewport={"width": width, "height": 800}).new_page()
    pg.emulate_media(media="screen")
    pg.set_content(html, wait_until="load")
    pg.evaluate("document.fonts.ready.then(() => 1)")
    info = pg.evaluate(g.JS)
    w, h = info["size"]
    pdf = pg.pdf(width=f"{w}px", height=f"{h + 1}px", print_background=True, margin=dict(top="0", right="0", bottom="0", left="0"), page_ranges="1")
    pg.context.close()
    printed = {}
    for f in info["fields"]:
        printed.setdefault(f["f"], " ".join(f["text"].split()))
    return pdf, printed, (w, h)


def rough_for(n):
    """Photo B of page n (1-based). Over P05-P20 every way comes up twice, and the two bills of one family get different ways."""
    k = n - 5 if n >= 5 else n - 1
    return ROUGH[(k + (3 if k >= 8 else 0)) % 8]


def cover(browser, codes):
    rows = "".join(f"<tr><td class=c>{c}</td><td class=b></td><td class=b></td><td>{rough_for(i + 1)}</td></tr>" for i, c in enumerate(codes))
    html = f"""<meta charset=utf-8><style>body{{font:11.5pt/1.38 Arimo,Arial;margin:0}}h1{{font-size:19pt;margin:0 0 6px}}ol{{margin:4px 0 10px;padding-left:20px}}li{{margin:2px 0}}
table{{border-collapse:collapse;width:100%;font-size:10.5pt}}td,th{{border:1px solid #000;padding:3px 7px;text-align:left}}.c{{font-weight:700;width:44px}}.b{{width:58px}}</style>
<h1>Pakka photo pack</h1>All bills are made up. Each page has a code at the bottom, P01 to P20. Take <b>two photos of each page</b>, 40 in total.
<ol><li><b>First, photo A of all 20 pages.</b> Lay the page flat on a table in normal room light and take one ordinary photo from above.</li>
<li><b>Then photo B of all 20 pages,</b> in the way the table says. Some ways damage the paper, so finish every photo A first.</li>
<li>Use the normal camera app. No scanner app, no filter, no cropping, no flash.</li>
<li>Keep the whole page and its code in the picture. Values may become hard to read; that is the point. Do not retake a photo because it is bad.</li>
<li>Keep faces, documents and other private things out of the picture.</li>
<li>Copy the original files to the PC by cable or cloud drive. WhatsApp shrinks photos.</li></ol>
<table><tr><th>Page</th><th>A done</th><th>B done</th><th>How to take photo B</th></tr>{rows}</table>"""
    pg = browser.b.new_page()
    pg.set_content(html)
    pdf = pg.pdf(format="A4", margin=dict(top="13mm", right="14mm", bottom="10mm", left="14mm"))
    pg.close()
    return pdf


def label(browser, code):
    pg = browser.b.new_page()
    pg.set_content(f"<style>body{{margin:0}}div{{position:absolute;left:0;right:0;bottom:7mm;text-align:center;font:700 12pt Arimo,Arial}}</style><div>{code}</div>")
    pdf = pg.pdf(format="A4")
    pg.close()
    return pdf


def main():
    from pypdf import PdfReader, PdfWriter, Transformation
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", type=Path, default=Path("~/data/gst"))
    ap.add_argument("--out", type=Path, default=Path("~/work/photo"))
    a = ap.parse_args()
    data, out = a.data.expanduser(), a.out.expanduser()
    out.mkdir(parents=True, exist_ok=True)
    cfg = g.config()
    frozen = {}
    for m in (Path("bench/gst/smoke/manifest.jsonl"), data / "manifests/test.jsonl"):
        for line in m.read_text(encoding="utf-8").splitlines():
            r = json.loads(line)
            frozen[r["variant_id"]] = r
    br, writer, table = g.Browser(), PdfWriter(), []
    todo = jobs(cfg)
    codes = [f"P{i + 1:02d}" for i in range(len(todo))]
    first = PdfReader(io.BytesIO(cover(br, codes)))
    assert len(first.pages) == 1, "the instructions need one page"
    writer.add_page(first.pages[0])
    for n, (code, job) in enumerate(zip(codes, todo), 1):
        pdf, printed, (w, h) = bill_pdf(br, job, cfg)
        row = frozen[f"{job['split']}-{job['i']:04d}-v0"]
        want = {k: f["printed"] for k, f in row["fields"].items() if f["present"]}
        assert printed == want, f"{code} does not print what the frozen manifest says"
        src = PdfReader(io.BytesIO(pdf))
        assert len(src.pages) == 1, code
        s = src.pages[0]
        sw, sh = float(s.mediabox.width), float(s.mediabox.height)
        box_w, box_h, foot = A4[0] - 16 * MM, A4[1] - 24 * MM, 15 * MM       # room for printers that cannot print to the edge
        turn = sw > sh * 1.1 and sw > box_w                                    # wide bills lie on their side
        iw, ih = (sh, sw) if turn else (sw, sh)
        k = min(box_w / iw, box_h / ih, 1.0)
        x, y = (A4[0] - iw * k) / 2, foot + (box_h - ih * k)
        t = Transformation().rotate(90).translate(sh, 0) if turn else Transformation()
        page = writer.add_page(PdfReader(io.BytesIO(label(br, code))).pages[0])
        page.merge_transformed_page(s, t.scale(k).translate(x, y))
        table.append(dict(code=code, variant_id=row["variant_id"], id=row["id"], split=job["split"], locked=job["split"] == "test", photo_b=rough_for(n).split(":")[0].lower(), scale=round(k, 3), turned=turn))
    colour = out / "colour.pdf"
    with open(colour, "wb") as f:
        writer.write(f)
    grey = out / "pakka-photo-pack.pdf"
    subprocess.run(["gs", "-q", "-dNOPAUSE", "-dBATCH", "-sDEVICE=pdfwrite", "-sColorConversionStrategy=Gray", "-dProcessColorModel=/DeviceGray", "-dEmbedAllFonts=true", "-dAutoRotatePages=/None", f"-sOutputFile={grey}", str(colour)], check=True)
    (out / "pages.json").write_text(json.dumps(table, indent=1), encoding="utf-8")
    print(f"{len(writer.pages)} pages, {grey.stat().st_size // 1024} KB; scales {sorted(t['scale'] for t in table)}; turned {[t['code'] for t in table if t['turned']]}")


if __name__ == "__main__":
    main()
