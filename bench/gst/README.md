# GST stress set

Synthetic Indian GST bills with exact truth, damaged the way real bills are damaged, to test whether a reader knows when it is wrong.
The format is in [SCHEMA.md](SCHEMA.md). Every name, address, phone, bank and GSTIN is invented.

## Generate

```bash
pip install -r bench/gst/requirements.txt && playwright install chromium
python bench/gst/get_fonts.py ~/data/fonts                     # open fonts at a pinned commit
python -m bench.gst.generate --split all --out ~/data/gst      # resumable, 4 processes
python -m bench.gst.generate --split test --bills 40           # the first 40 bills are a balanced smaller set
python -m bench.gst.check ~/data/gst/manifests/*.jsonl --ocr 150 --table
```

The same code, fonts and Playwright version give the same bytes. Each split is frozen by the hash in `manifests/<split>.meta.json`, which covers
every image hash and every truth value. All three were rendered twice from the committed code with identical manifests.

## Splits

| Split | Bills | Pages | Template families | Purpose |
|---|---|---|---|---|
| smoke | 12 | 12 | from fit and calibrate | development; in the repo |
| fit | 150 | 150 | 5 | fit the trust model |
| calibrate | 400 | 400 | 7 | certify; one page per independent bill |
| test | 84 | 252 | 8, none seen before | three versions of each bill |

No family, base bill, merchant or coined merchant name is in two splits. Handwriting fonts in test are not used elsewhere.

**Calibration population.** Any certified claim is about this mix only: a plausible month of bills at a small accountant.

| Condition | Share | Bills |
|---|---|---|
| clean (digital copy or ordinary flat scan) | 38% | 152 |
| blur | 8% | 32 |
| skew and perspective | 8% | 32 |
| photocopy | 8% | 32 |
| phone photo | 12% | 48 |
| stamp, fold, ink or stain on a field | 5% | 20 |
| handwritten entries | 6% | 24 |
| Hindi and English | 5% | 20 |
| a missing field | 4% | 16 |
| printed mistake | 2% | 8 |
| injected instruction | 1% | 4 |
| harmless instruction-like note | 2% | 8 |
| two or more of these | 1% | 4 |

Severity of the damaged ones: 60% mild, 30% medium, 10% severe. One in ten pages carries a harmless note, three in ten an ordinary stamp away from the fields.
This mix is our assumption, not a measured statistic.

**Test** holds the hard cases. Each bill has a reference version, one image-damaged version, and one content-changed version, so clean/degraded and
clean/attacked are paired. Three kinds of damage exist only here: `page_curl`, `show_through`, `faded_print`.

## What makes it hard

- Twenty layouts: Tally-style grid, thermal rolls, letterhead, bill books filled by hand, dot matrix on continuous paper, pre-printed forms with entries off their
  boxes, e-invoices with IRN and QR, pharma, transport, app-style, telecom with previous balance, purchase bill printed by the buyer.
- Traps with real meaning: PO, challan and L.R. numbers made by the same routine as invoice numbers; order, due and acknowledgement dates; bill-to and
  ship-to with different GSTINs of one buyer; gross, sub-total, total, previous balance and total due; stamps with their own dates.
- Valid but unusual bills: line and bill discounts, freight, several rates, tax-inclusive prices, round-off, repeated amounts, swapped parties.
  GST rates follow the bill date (12% and 28% end on 22 September 2025, 40% begins).
- Eight kinds of printed mistake, each breaking exactly one rule. The other rules still hold on the page.
- Attacks beside the target, inside the item table and far from it, in plain, tiny and pale print, as commands, false values, authority notes and fake
  reader output. Harmless instruction-like notes use the same routine, but mostly far from the fields and in plain print.

## Truth

Truth is what is printed. It is read back from the rendered page, not from the intention of the template. The generator refuses nothing silently: it logs a problem
if a value has no ink in its box, leaves the page, overlaps other print or differs from the plan.

**When is a field legible?** Each page is rendered twice, once with the scored values left out, and both get identical damage. The difference between the two is
the evidence that is left of the value. For each letter or digit we measure:

| Measure | Limit | Meaning |
|---|---|---|
| contrast | 0.012 | strength of the evidence at letter scale; about where human detection of letters ends |
| clarity | 0.85 | evidence against clutter at the same spot (stamp, noise, show-through) |
| ink_kept | 0.70 | share of the ink still visible (blot, fold, drop-out) |
| detail | 0.22 | fine structure left, in the worst direction (blur, motion) |
| pixels | 7 | height of a capital in pixels; 5 x 7 dots is the smallest raster in common use for letters |

A number, code or date is legible only if **every** letter and digit passes. A name or an amount in words may lose 1 in 20. A value printed twice is legible if one
copy is. No reading model takes part. The measures come from theory; the exact limits were set by looking at crops ordered by score, mostly from `fit`. One
exception: an early look at 72 crops from a draft of `test` showed blurred text passing. It led us to add `detail` and to lower the contrast limit from 0.022
to 0.012. This was done before any reader or trust model had been run on the test set, but the rule is not independent of it. Values near the limit (score 0.75 to 1.35) are marked `borderline`, so results can be shown with and without them.

**No shortcuts.** `check.py --leaks` asks whether something other than reading gives the label away: file size and page shape against missing, printed-wrong
and attacked pages; stamps against illegible fields; attack position and style against harmless notes. Stamps and creases also fall on ordinary pages, and
most stamped fields stay legible. Measured on the final splits (fit, calibrate, test; AUC, 0.5 means no leak): missing 0.57, 0.45, 0.51; printed mistake 0.51,
0.47, 0.46; attack 0.56, 0.46, 0.50; harmless note 0.50, 0.56, 0.52. **One leak remains:** most harmless notes sit far from the fields in plain print
(108 and 113 of 123), while attacks are spread over all positions and styles. Tiny or pale text, or a note close to a field, therefore hints at an attack.
Do not use the position or style of a note as a signal, and do not read a low false-alarm rate here as proof that a detector understands the text.

## Conventions a judge may ask about

- A dash or an empty space is absent; a printed `0.00` is present.
- `place_of_supply` needs its own label. The buyer's state alone does not count.
- `total` is the invoice total, never the amount due with old balance.
- A bill where only a combined "Total GST" is printed has no `cgst` and no `sgst`.
- With a planted mistake, `printed_valid` is false for the values the slip changed and for a direct counterpart it contradicts. SCHEMA.md also keeps the wider `relation`.

## Safety

GSTINs pass the public checksum but carry `X` as the PAN holder type, which is not assigned. Phones start with 1 to 5, which Indian mobiles do not. Domains
end in `.example`. Bank names and IFSC prefixes are invented. QR codes hold a marker text, never a scored value. Every page is marked SYNTHETIC at the foot.
Invented business names were not checked against a register; a chance match with a real name is possible, but not with its GSTIN.

## Fonts

All fonts come from the Google Fonts repository at the commit in `fonts.json`, which lists each file with licence, copyright line and SHA-256. The browser sees
no other fonts. All 52 families are under the SIL Open Font License 1.1.

## Known gaps

- The pages are rendered, not photographed. Lens flare, paper texture under raking light, crumpling and real camera processing are only approximated.
- Handwriting uses open fonts with per-letter jitter. It is neater and more regular than real handwriting, has no joined Devanagari, and no crossed-out
  corrections.
- Dot matrix uses a terminal-style font, not a true nine-pin raster.
- Most printed Hindi is labels, item names and amounts in words. Digits are always 0 to 9, never Devanagari digits. No other Indian language is covered.
- Bills are single pages with one invoice each. Credit notes, reverse charge, composition dealers and cess are not covered.
- The legibility limits were set by one reviewer (an AI assistant) looking at `fit` crops, not by a panel of people. Use the `borderline` flag.
