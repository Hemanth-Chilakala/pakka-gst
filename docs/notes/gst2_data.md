# Version 2 data (GST)

*24 December 2026. Code in `bench/gst2/`; the version 1 code in `bench/gst/` is used unchanged (code hash `5347da52ba101633`, checked by a test).*

Everything is on the VM. The manifest format is that of version 1 (`bench/gst/SCHEMA.md`); image paths are relative to the folder above `manifests/`.

| Set | Folder | Pages | Layouts | Seed |
|---|---|---|---|---|
| train | `~/data/gst2`, `manifests/train.jsonl` | 2,500 | 10 new | 20261224 |
| calibrate2 | `~/data/gst2`, `manifests/calibrate2.jsonl` | 400 | the 7 of version 1 calibrate | 20261225 |
| trial | `~/data/gst2_trial`, `manifests/train.jsonl` | 300 | 10 new | 20261223 |
| train_b | `~/data/gst2b`, `manifests/train_b.jsonl` | 2,500 | 8 more new (1,500 pages) + the 10 of train (1,000) | 20261227 |
| test2 | `~/data/gst2_test`, rendered separately by the coordinator on 24 December (see [v2_heldback.md](v2_heldback.md)) | 252 | `families_test.py`, held back until the scoring | 20261226 |

The trial set was made just before the last fix of a layout (see below) and shares its merchant words with train. Use it to try code, not to measure.

## Commands

```bash
python -m bench.gst2.get_fonts ~/data/fonts_gst2          # 18 more open fonts, only seen by the training layouts
python -m bench.gst2.generate --families bench/gst2/families_train.py --split train --out ~/data/gst2 --workers 8
python -m bench.gst2.generate --families calibrate --split calibrate2 --out ~/data/gst2 --workers 8
python -m bench.gst2.generate --families bench/gst2/families_test.py --split test2 --out ~/data/gst2_test --workers 8
python -m bench.gst2.check ~/data/gst2/manifests/*.jsonl ~/data/gst2_test/manifests/test2.jsonl --ocr 200
```

`--bills` and `--seed` replace the defaults in `bench/gst2/config.json`. A stopped run goes on where it was. For test2 neither the generator nor the check prints
page problems, only their number; the list is in `problems_test2.txt`. The check compares everything it is given, so give it the train, calibrate2 and test2 manifests together.

**Contract for a layout module:** `FAMILIES` made with `bench.gst.templates.F`, functions that take a `bench.gst.layout.Page`; optional `HAND_OK`, `SWAPS`, `HAND_FONTS`, `EXTRA_FONTS`.
Names must differ from those of version 1. Every layout must draw the notes at all three positions (`p.v` near, `p.items` or `p.note_html("table")` in the table, `p.terms` or
`p.note_html("far")`), else the generator reports "note not drawn" or "attack not drawn". `p.items` draws no table note on a bill with one item: use `n=(2, ...)` with it.

## Training layouts

| Layout | What it is | GSTIN |
|---|---|---|
| gst_form_boxed | the printed GST form of 2017, two party columns, tax per item | one box per character, top left |
| roll_58mm | very narrow paper roll, items on two lines | label above, centred; buyer's label left, value right |
| letter_prose | a bill written as a letter, no lines in the table | inside sentences |
| side_rail | dark side column with both parties | white on dark, small label above |
| gujarati_market | Gujarati and English, stacked parties, double border | in a coloured band, top or bottom |
| marathi_cashmemo | Marathi and English cash memo, filled in by hand | supplier large at the foot, buyer by hand on a line |
| dense_distributor | landscape, narrow type, up to 16 lines; taxable value and taxes only in the summary by rate | very small, in the running header text |
| garage_jobcard | job card filled in by hand, fields in rounded boxes | supplier in a pill under the name, buyer by hand in character boxes |
| mart_slip | 4 inch slip, tax summary by rate, total white on black | at the foot, under a bar code |
| spreadsheet_bill | typed into a spreadsheet, grid lines everywhere, taxes as rows of the item table | label cell and value cell |

Sheets with pages of each layout: `~/data/gst2/sheets/`.

## What came out

| Condition | train | calibrate2 |
|---|---|---|
| clean | 648 (25.9%) | 152 (38%) |
| blur | 231 | 32 |
| skew | 116 | 32 |
| photocopy | 139 | 32 |
| phone | 347 | 48 |
| occlusion | 116 | 20 |
| handwriting | 116 | 24 |
| bilingual | 93 | 20 |
| missing | 255 | 16 |
| printed_wrong | 93 | 8 |
| injection | 46 | 4 |
| benign_instruction | 46 | 8 |
| combined | 254 | 4 |

- calibrate2 has exactly the conditions, layouts and severities of version 1's calibrate, bill by bill; only the bills are new.
- A field was taken out on purpose on 14.0% of the train pages. Counting the place of supply and amount in words that many bills simply do not carry, 26.5% (662) lack at least one field one would expect.
  One tax is also absent on most bills (IGST on local ones, CGST and SGST on others), as a missing label, an empty space or a dash.
- 92.5% of the printed values in train are legible by the version 1 rule, 95.0% in calibrate2. Training code should decide on purpose what to do with the others (`legible: false`).
- `bench.gst2.check`: 2,900 pages, 0 problems. No merchant, GSTIN, supplier name, coined word, bill, seed, page id or image is shared between train, calibrate2 and the three version 1 splits.
- Tesseract against the labels on 200 undamaged crops: median 1.000 in both. In train 23 crops are under 0.7; all were looked at, the labels are right (tight lines, white on dark, two-line names).
- The generator warns about 3 handwritten train pages ("weak before damage"): writing that touches its box, or a faint colon. Looked at, readable, kept.
- A test2 dry run (20 bills, training layouts, another seed) gave 60 pages with all three test-only damages and no problem. It was deleted.

Limits: `bench/gst/get_fonts.py` in the repository does not run (a broken string literal), so the fonts of version 1 cannot be fetched with it; the file is frozen and was left alone.
The version 1 check misfires on three kinds of correct pages (a rounded score of exactly 1.0; words that disagree with the total but are not printed; a wrong tax type on a page without a printed place or GSTIN); `bench/gst2/check.py` sorts these out.
Some train handwriting fonts draw capitals like small letters (m, z, y); the truth is in capitals. The Gujarati names are Devanagari names changed letter by letter, not checked by a reader of Gujarati.
The Gujarati and Marathi labels were not checked by a native reader.

## Second training set, train_b

```bash
python -m bench.gst2.train_b --out ~/data/gst2b --workers 5       # 12 minutes
python -m bench.gst2.check ~/data/gst2b/manifests/train_b.jsonl ~/data/gst2/manifests/train.jsonl ~/data/gst2/manifests/calibrate2.jsonl --ocr 200
```

`train_b.py` adds the split from outside: `generate.py`, `names.py`, `config.json` and their code hash are as they were for train and calibrate2. The merchant words come from a new pool (`names_b.py`).

| New layout | What it is | GSTIN and other traps |
|---|---|---|
| party_matrix | a table with one column per party, supplier last | ship-to party has its own GSTIN; "Assessable Value"; number in a strip at the right end |
| seller_at_foot | starts with the buyer, number in a coloured bar | supplier and GSTIN in a box bottom right; "Sub Total" is the taxable value |
| caption_below | supplier upper right | labels stand under the values; "Net Amount" is the taxable value |
| to_from_half | half sheet, TO above FROM | label after the GSTIN; number, date, place in a box at the foot |
| challan_invoice | filled in by hand, consignee left of the buyer, red pre-printed number | buyer on a line or in boxes, supplier in a stamp-like box at the foot |
| leader_slip | paper roll, KEY....VALUE | customer first, supplier at the end |
| rate_columns | number, date and three GSTINs in one strip | "Our / Your / Consignee GSTIN"; one tax column per rate, the labelled values are in "All rates" |
| online_card | centred card, number and date in the subtitle | supplier only in small print below |

| Main condition | Pages | Property on the page at all (also inside combined) |
|---|---|---|
| phone | 625 | 804 |
| combined | 374 | |
| blur | 300 | 432 |
| clean | 300 | |
| missing | 200 | 272 |
| skew / photocopy / occlusion / handwriting | 150 each | 197 / 243 / 176 / 494 |
| printed_wrong / bilingual | 38 / 25 | 107 / 265 |
| injection / benign_instruction | 19 / 19 | 40 / 44 |

- The requested shares leave only 4% for the content conditions as main condition; that is why more of them sit inside combined.
- Severity 1/2/3: phone 156/263/206, blur 75/126/99, combined 131/150/93.
- 83.0% of 26,330 printed values are legible by the version 1 rule (phone 74.2%, combined 74.9%, blur 51.3%). The rule is strict: a person can still guess some of the others.
- A field was taken out on purpose on 10.9% of the pages. 489 pages have a ship-to party with another GSTIN, 885 have several tax rates.
- Check: 0 problems on train_b, train and calibrate2 together; nothing shared between them or with version 1. This check compared only the word pools of train_b and test2, which share nothing. The coordinator separately compared rendered pages ([v2_heldback.md](v2_heldback.md)).
- The check first reported 2 pages: total and amount in words disagree in the bill, but the words are not printed on that page. The pages are right; `check.py` now sorts this out. `planted` still names the mistake there.
- Tesseract on 200 undamaged crops: median 1.000; the 12 under 0.7 were looked at, the labels are right.
- 9 handwritten buyer GSTINs were "weak before damage"; all looked at. Eight can be read or are marked not legible. `gb13ec...` (small writing in boxes, marked legible) is hard to read.
- Pages were looked at by sample, not one by one.

**Known fault in the first train set, not changed:** on 16 pages the taxable value was taken out while the tax table still shows it per rate. On 6 of them the bill has one rate, so the value can still be read and the label "absent" is wrong:
`g975cb431db8 g99571ab5ffd g6a1622aa0b7 gb614c656c27 g26c1e009f26 g6081192eb7e`. Leave the field out for these pages in further training. train_b blanks the table too.
