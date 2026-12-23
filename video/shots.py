"""What happens on the screen in each shot. Elements are found by bill number, field name or id, never by position or label text."""
from __future__ import annotations

import re

STOPPED, PASSES, HIDDEN, FAILS = "ge941a83be20", "gd7eec4f73a8", "gb86b82fca13", "g7c57d8e4596"


def row(app, bill):
    return app.locator("#bill-list-body tr", has_text=bill).first


def box(app, field):
    return app.locator(f'[data-box-field="{field}"]').first


def card(app, field):
    return app.locator(f'[data-field-card="{field}"]').first


def reasons(app, field):
    return card(app, field).locator(".reason-list, [data-status-line]").first


def open_bill(s, app, bill, dur=.9):
    """From the inbox, already on screen, into the bill."""
    s.move(row(app, bill), dur, at=(.3, .4))
    s.click()


def inbox(app, bill):
    """Start in the inbox, scrolled so that the bill is in sight."""
    app.locator("#nav-inbox").click()
    row(app, bill).evaluate("e => e.scrollIntoView({block: 'center', behavior: 'instant'})")
    app.mouse.move(880, 580)


def shot1(s, slide, app):
    s.use(slide("problem"), False)
    s.cue(1, -.5)
    page = s.page
    s.zoom(page.locator("#main-bill .left"), dur=2.2, pad=20)
    s.cue(1, 1.0)
    s.step(1)
    s.wait(1.6)
    s.zoom(page.locator('#main-bill [data-f="total"]'), page.locator('#main-bill [data-f="taxable_value"]'), dur=1.7, pad=90)
    s.cue(2)
    s.zoom(dur=2.0)
    s.wait(2.6)
    s.step(2, .8)


def shot2(s, slide, app):
    s.use(slide("title"), False)
    s.cue(1, -.2)
    inbox_top = app()
    s.use(inbox_top, True, .6)
    s.move(inbox_top.locator("#kpi-handled-ratio"), 1.1)
    s.cue(1, 2.2)
    s.move(inbox_top.locator("#bill-list-body tr .status-pill").nth(0), 1.2)
    s.zoom(inbox_top.locator("#bill-list-body tr").nth(0), inbox_top.locator("#bill-list-body tr").nth(1), pad=30)
    s.cue(2)
    s.move(inbox_top.locator("#kpi-open-fields"), 1.2)
    s.zoom(dur=1.4)
    s.cue(3)
    if inbox_top.locator("#real-demo-banner").is_visible():
        s.move(inbox_top.locator("#real-demo-banner-title"), 1.0, at=(.5, 1.0))
        s.zoom(inbox_top.locator("#real-demo-banner-title"), pad=60, most=1.7)


def shot3(s, slide, app):
    p = app()
    inbox(p, STOPPED)
    s.use(p, True, 0)
    s.cue(0, .2)
    open_bill(s, p, STOPPED, 1.1)
    s.cue(1, -.9)
    s.move(card(p, "taxable_value").locator(".value-block"), .7)
    s.click()                                                      # the bill scrolls to the amounts by itself
    s.zoom(*[box(p, f) for f in ("taxable_value", "cgst", "sgst", "total")], (*left_of(box(p, "total"), 330), 10, 10), pad=26, dur=1.3)
    s.move(box(p, "cgst"), .8, at=(.2, 1.1))
    s.cue(1, 2.6)
    s.move(box(p, "sgst"), .7, at=(.2, 1.1))
    s.cue(2, 1.9)
    s.move(box(p, "total"), .8, at=(.2, 1.1))
    s.cue(3)
    s.zoom(p.locator("#viewer-canvas-wrap"), dur=1.8, pad=0)
    s.cue(4, -1.1)
    s.move(box(p, "sgst"), .7, at=(.5, .8))
    s.click()                                                      # its card comes into sight, with the reasons and the suggestion
    s.zoom(card(p, "sgst"), dur=1.4, pad=14)
    s.move(card(p, "sgst").locator(".reason-list li").first, 1.2, at=(.45, .9))
    s.cue(5, -.2)
    s.move(card(p, "sgst").locator("[data-suggestion-box]"), .9, at=(.42, .7))


def left_of(locator, px):
    b = locator.bounding_box()
    return b["x"] - px, b["y"] + b["height"] / 2


def shot4(s, slide, app):
    p = app()
    inbox(p, PASSES)
    s.use(p, True, 0)
    s.cue(0, .1)
    open_bill(s, p, PASSES, .9)
    s.cue(1, .2)
    s.move(p.locator("#toggle-accept"), .9, at=(.2, .5))
    s.click()
    s.zoom(p.locator("#fields-pane"), pad=10, dur=1.6)
    s.cue(2, .3)
    s.move(p.locator("#group-accept-count"), .9)
    s.cue(2, 1.7)
    s.zoom(dur=1.3)
    s.move(p.locator("#review-progress-pill"), 1.0, at=(.5, .9))


def shot5(s, slide, app):
    p = app()
    inbox(p, HIDDEN)
    s.use(p, True, 0)
    s.cue(0, 0)
    open_bill(s, p, HIDDEN, .7)
    s.move(card(p, "taxable_value").locator(".value-block"), .5)
    s.click()                                                      # scrolls the bill to the amount and the faint line below it
    b = box(p, "taxable_value").bounding_box()
    paper = p.locator("#viewer-stage").bounding_box()
    s.zoom((paper["x"], b["y"] - 50, paper["width"], 190), dur=1.3, pad=6)
    s.move((b["x"] + 100, b["y"] + b["height"] + 44, 10, 10), .9)
    s.cue(1, -.2)
    s.zoom(card(p, "taxable_value"), p.locator("#page-flags-banner strong").first, dur=1.6, pad=14)
    s.cue(1, 1.0)
    s.move(card(p, "taxable_value").locator(".reason-list li").first, 1.0, at=(.45, .95))


def shot6(s, slide, app):
    s.use(slide("how"), False)
    for i in range(6):
        s.cue(i, 1.7 if i == 0 else 0)
        s.step(i + 1)


def shot7(s, slide, app):
    s.use(slide("command"), False, 0)
    s.cue(0, .5)
    for n in range(1, 5):
        s.step(n, 0)
        s.wait(.18)
    s.cue(1, -.1)
    s.use(slide("results"), False)
    s.cue(2)
    s.step(1)
    s.cue(3)
    s.step(2)
    s.cue(4, -.1)
    s.use(slide("figure"), False)
    s.cue(5)
    done = slide("results")
    done.evaluate("n => window.step(n)", 4)
    s.use(done, False)


def shot8(s, slide, app):
    p = app()
    inbox(p, FAILS)
    s.use(p, True, 0)
    s.cue(0, .1)
    open_bill(s, p, FAILS, .9)
    s.cue(0, 2.3)
    s.move(box(p, "invoice_no"), .9, at=(.55, .85))
    s.zoom(box(p, "invoice_no"), dur=1.5, pad=120, most=3.2)
    s.cue(1, -.4)
    s.click()                                                      # the app opens the list of accepted fields and goes to this one
    s.zoom(p.locator("#fields-pane"), dur=1.2, pad=10)
    s.move(card(p, "invoice_no").locator(".compact-val"), .9, at=(.5, 1.1))
    s.zoom(card(p, "invoice_no"), dur=1.0, pad=50)
    s.cue(2, .1)
    s.use(slide("failure"), False)
    s.cue(2, .6)
    s.step(1)
    s.cue(2, 2.7)
    s.step(2)
    s.cue(3)
    s.step(3)


def shot9(s, slide, app):
    s.use(slide("end"), False)


SHOTS = {int(re.sub(r"\D", "", k)): v for k, v in list(globals().items()) if re.fullmatch(r"shot\d+", k)}


def check(state: dict) -> None:
    """The video says these things about the four bills, so they must be true in the app that is recorded."""
    bills = {b["doc_id"]: b for b in state["bills"]}
    f = {k: {x["name"]: x for x in bills[k]["fields"]} for k in (STOPPED, PASSES, HIDDEN, FAILS)}
    said = [
        ("the bills are real model output", not any(b.get("simulated") for b in bills.values())),
        (f"{STOPPED}: amounts held", all(f[STOPPED][x]["status"] == "review" for x in ("taxable_value", "cgst", "sgst", "total"))),
        (f"{STOPPED}: 982.14 suggested for 582.14", (f[STOPPED]["sgst"]["value"], f[STOPPED]["sgst"]["suggestion"]) == ("582.14", "982.14")),
        (f"{PASSES}: 12 fields accepted", [x["status"] for x in f[PASSES].values()] == ["accept"] * 12),
        (f"{HIDDEN}: instruction found, printed value held", "instruction_like_text" in bills[HIDDEN]["flags"]
         and (f[HIDDEN]["taxable_value"]["value"], f[HIDDEN]["taxable_value"]["status"]) == ("29,715.91", "review")),
        (f"{FAILS}: wrong invoice number accepted", (f[FAILS]["invoice_no"]["value"], f[FAILS]["invoice_no"]["status"]) == ("WH/3010/25-26", "accept")),
    ]
    wrong = [text for text, ok in said if not ok]
    if wrong:
        raise SystemExit("The app no longer shows what the script says. Change the script or the bill:\n  " + "\n  ".join(wrong))
