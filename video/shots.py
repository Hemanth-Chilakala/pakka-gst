"""What happens on the screen in each shot. Elements are found by bill number, field name or id, never by position or label text."""
from __future__ import annotations

import re

import bills

CHOICE = bills.chosen()
TAX = {"cgst": "central tax", "sgst": "state tax"}


def row(app, bill):
    return app.locator("#bill-list-body tr", has_text=bill).first


def box(app, field):
    return app.locator(f'[data-box-field="{field}"]').first


def card(app, field):
    return app.locator(f'[data-field-card="{field}"]').first


def open_bill(s, app, bill, dur=.9):
    """From the inbox, already on screen, into the bill."""
    s.move(row(app, bill), dur, at=(.3, .4))
    s.click()


def inbox(app, bill):
    """Start in the inbox, scrolled so that the bill is in sight."""
    app.locator("#nav-inbox").click()
    row(app, bill).evaluate("e => e.scrollIntoView({block: 'center', behavior: 'instant'})")
    app.mouse.move(880, 580)


def left_of(locator, px):
    b = locator.bounding_box()
    return b["x"] - px, b["y"], 10, b["height"]


def shown(app, yes):
    app.evaluate("yes => document.querySelectorAll('[data-box-field]').forEach(e => { e.style.opacity = yes ? '' : '0'; })", yes)


def shot1(s, slide, app):
    p, c = app(), CHOICE["stopped"]
    mistake = bills.kind(CHOICE) == "mistake"
    row(p, c["bill"]).click()
    p.wait_for_timeout(500)
    card(p, "taxable_value" if mistake else c["field"]).locator(".value-block").click()       # the bill scrolls there by itself
    p.wait_for_timeout(700)
    shown(p, False)                                                # first the bill as it is, then with the app's frames
    s.use(p, True, 0)
    fields = ("cgst", "sgst") if mistake else (c["field"],)
    s.cue(0, .7)
    if mistake:
        s.zoom(*[box(p, f) for f in ("taxable_value", "cgst", "sgst", "total")], left_of(box(p, "total"), 330), pad=26, dur=1.3)
    else:
        s.zoom(box(p, c["field"]), pad=150, dur=1.3, most=3)
    if mistake:
        s.cue(1, -.1)
        s.mark(box(p, "cgst"), TAX["cgst"], 2)
        s.cue(1, 2.3)
        s.mark(box(p, "sgst"), TAX["sgst"], 2)
    else:
        s.cue(1, .2)
        s.mark(box(p, c["field"]))
    s.cue(3, -.7)
    s.unmark()
    shown(p, True)
    s.move(box(p, fields[-1]), .6, at=(.5, .8))
    s.click()                                                      # its card comes into sight, with the reasons
    held = card(p, c["field"])
    s.zoom(held, dur=1.2, pad=14)
    s.wait(1.0)
    which = bills.reason(bills.result(2 if bills.ready() else 1, c["bill"])["by"][c["field"]])
    s.mark(held.locator(".reason-list li").nth(which), pad=4)


def shot2(s, slide, app):
    s.use(slide("title"), False)
    s.cue(0, 2.2)
    p = app()
    s.use(p, True, .6)
    s.move(p.locator("#bill-list-body tr").nth(1), 1.2, at=(.3, .5))
    s.cue(2, .2)
    pills = p.locator("#bill-list-body tr .status-pill")
    s.zoom(*[p.locator("#bill-list-body tr").nth(i) for i in range(3)], pad=30)
    s.move(pills.nth(0), 1.2)
    s.move(pills.nth(2), 1.0)
    s.cue(3, -1.6)
    s.zoom(dur=1.3)
    s.cue(3, .2)
    if p.locator("#real-demo-banner").is_visible():
        s.move(p.locator("#real-demo-banner-title"), .9, at=(.5, 1.0))
        s.zoom(p.locator("#real-demo-banner-title"), pad=60, most=2.2, dur=1.2)


def shot3(s, slide, app):
    p = app()
    inbox(p, CHOICE["passes"])
    s.use(p, True, 0)
    s.cue(0, .1)
    open_bill(s, p, CHOICE["passes"], .8)
    s.move(p.locator("#toggle-accept"), .8, at=(.2, .5))
    s.click()
    s.zoom(p.locator("#fields-pane"), pad=10, dur=1.4)


def shot4(s, slide, app):
    s.use(slide("training"), False)
    for i in range(5):
        s.cue(i)
        s.step(i + 1)


def shot5(s, slide, app):
    s.use(slide("how"), False)
    for i in range(5):
        s.cue(i, 1.7 if i == 0 else 0)
        s.step(i + 1)


def shot6(s, slide, app):
    s.use(slide("second_test"), False)
    for i in range(2):
        s.cue(i, .1)
        s.step(i + 1)


def shot7(s, slide, app):
    s.use(slide("results"), False)
    s.cue(1, -.1)
    s.step(1)
    for i in (2, 3, 4):
        s.cue(i, .1)
        s.step(i if i < 4 else 5)                                  # with the target also the line about the certificate, which is not said
    s.cue(5, -.1)
    s.use(slide("figure"), False)
    s.cue(5, 3.2)
    s.zoom((236, 390, 1190, 254), dur=1.6)                         # the points of version 2 and of the adapter with rules


def shot8(s, slide, app):
    c = CHOICE["fails"]
    if c.get("image"):                                             # not one of the bills in the app: the slide shows it
        s.use(slide("failure_test"), False)
        s.cue(1, .2)
        s.step(1)
        s.cue(1, 1.9)
        s.step(2)
        s.cue(2)
        s.step(3)
        return
    else:
        p = app()
        row(p, c["bill"]).click()
        p.wait_for_timeout(700)
        s.use(p, True, 0)
        s.cue(0, .3)
        s.zoom(box(p, c["field"]), dur=1.3, pad=120, most=3.2)
        s.move(box(p, c["field"]), .9, at=(.55, .85))
        s.cue(2, -.6)
        s.click()                                                  # the app opens the list of accepted fields and goes to this one
        card(p, c["field"]).evaluate("e => e.scrollIntoView({block: 'center', behavior: 'instant'})")
        s.snap()
        s.zoom(card(p, c["field"]), dur=1.0, pad=50)
        s.cue(3, -.1)
        s.use(slide("failure"), False)
    s.cue(3, .5)
    s.step(1)


def shot9(s, slide, app):
    s.use(slide("command"), False, 0)
    for n in range(1, 5):
        s.step(n, 0)
        s.wait(.16)
    s.cue(1, -.1)
    s.use(slide("end"), False)


SHOTS = {int(re.sub(r"\D", "", k)): v for k, v in list(globals().items()) if re.fullmatch(r"shot\d+", k)}
