# Pakka: which answers of Patram 1.5 to trust

<!-- Same text as writeup.html, the source of Pakka_writeup.pdf: change both. -->

The Pakka team · Patram Innovision Hackathon, Track 3 · Code: [[PENDING: repository URL]]

## Problem

Our user is a small business, or its bookkeeper, that types purchase bills into the books to claim back the GST. For the claim, [Rule 36(2) of the CGST Rules](https://cbic-gst.gov.in/pdf/01062021-CGST-Rules-2017-Part-A-Rules.pdf) (text of June 2021) asks at least for the tax charged, the description, the total value, both GSTINs and, between states, the place of supply. A model that reads these well but not always leaves two choices: check every value, or let wrong ones pass unseen. Pakka marks each of 12 fields **accept**, **review** or **abstain**, so that a person checks only the doubtful ones.

## Approach

**How we use Patram.** Patram does all the reading; the rest only decides whether to trust it.

- **Fields as JSON,** with *null* as its own way to abstain. Then **the whole page as text, tables as HTML,** without our field names, so that it cannot repeat a mistake of our wording. We keep the **probability of every token.**
- **A closer look:** a doubtful field is cut out, enlarged and read again. Patram stretches every image to a fixed grid, so we pad the cut-out to keep its proportions. If a page text is cut off, we read the lower part of the page again.
- **Free questions** are asked twice: for the answer, and for the answer with the printed label beside it.

What we learned: similar prompts repeat each other's misreadings, so the second read asks for something else. Even with *null* on offer, the first read gave a value for 32 of 341 fields that are not on the page.

**How we decide.** Rules check GSTIN digits, tax type, sums, words and dates. Two OCR engines look for the value beside the right label; they never supply one. A contradiction, such as a failed sum or an instruction hidden in the page, stops a value. The rest gets a trust score and is accepted only above a frozen threshold.

**Evaluation.** We set the score on 150 synthetic bills, froze everything in a committed plan, tested the threshold once on 400 other bills, and scored once on 84 bills (252 pages) with 8 new templates. Another AI model, which saw neither our generator nor our rules, wrote 40 challenge bills. CORD v2 and DUDE are public. The comparison was fixed in advance: values accepted at the threshold for 2% wrong, against *token_rules* (token probabilities plus rules, same recipe). *Wrong*: not as printed, nothing printed there, or the bill contradicts itself there. *Strict*: also right values that we call not legible. We added the milder count after seeing development pages, before the calibration and test pages.

## Results

**On the GST test, Pakka and token_rules are not clearly different: -0.4 [-2.3, +1.5] points of accepted values** (95% interval). Fewer of Pakka's accepted values were wrong in this test, but not clearly: -1.1 [-2.4, +0.06] points. Both are above the 2% target there.

| Accepted [95% interval], and wrong (strict count) | Pakka | token_rules | Pakka minus baseline, accepted, points |
|---|---|---|---|
| GST, new templates | 71.9% [68.9, 74.8], 58 of 2,175 (123) | 72.3% [69.3, 75.2], 82 of 2,187 (143) | -0.4 [-2.3, +1.5], not clearly different |
| GST, careful setting | 55.8% [52.5, 59.1], 9 of 1,686 (50) | the same | -16.6 [-19.6, -13.6], clearly fewer |
| Challenge bills | 71.9% [66.0, 76.9], 0 of 345 (0) | 74.6% [70.8, 78.3], 0 of 358 (0) | -2.7 [-9.0, +2.1], not clearly different |
| CORD v2, real receipts | 27.0% [23.1, 30.8], 1 of 216 (1) | 17.0% [14.1, 20.0], 1 of 136 (1) | **+10.0 [+6.9, +13.0], clearly better** |
| DUDE, questions | 3 of 240 accepted; 0 (0) | 0 of 240 accepted | practically nothing accepted |

**CORD v2 is our one clear win;** its threshold is empirical, not certified. **Without any check,** 396 of 2,691 (14.7%) of Patram's GST values are wrong, 486 by the strict count. **The careful setting** (GATE) accepts only proven values: 9 of 1,686 (0.5%) were wrong, 50 by the strict count. It is for users to whom a wrong value costs more than a look.

**Certificate.** The frozen policy passed a one-sided 95% test at 2% on our stated calibration population; on unseen templates it accepted 71.9% with 58 of 2,175 wrong. By the strict count it failed that test, as did every system. It covers our own synthetic mix, not new or real bills.

**The closer look** made 60 wrong values right and 2 right ones wrong. Read right: 86.5% before, 88.6% after. It costs 7.7 calls to Patram per page instead of 2. 17.4% of the values went to a person, 16.7% with the baseline.

![Share of values accepted against the share of wrong ones among them](../results/gst_risk_coverage.png)

The dots are the frozen thresholds. The curves only describe how values are ranked: points picked on them, such as 61% against 25% accepted at 1% wrong, decide nothing.

| Page | Read right, % | Acc. | Wrong (strict) |
|---|---|---|---|
| clean | 92.2 → 94.0 | 83 | 12/627 (12) |
| photocopy | 92.5 → 93.5 | 83 | 1/100 (9) |
| skew | 87.3 → 90.2 | 81 | 3/87 (3) |
| handwriting | 82.7 → 85.2 | 74 | 6/160 (6) |
| blur | 71.8 → 72.6 | 50 | 1/66 (20) |
| phone | 54.4 → 57.0 | 46 | 7/61 (15) |
| combined | 61.9 → 62.7 | 42 | 7/65 (13) |

**Loss and recovery on bad pages.** Read right: first read → after the closer look. Acc.: % accepted. Handwriting is in fonts, phone is simulated.

## Failures

- **58 wrong GST values got through.** 19 are the GSTIN of the wrong party on the same bill, supplier for buyer or the reverse, on 11 pages of 6 bills; one had trust 0.9996. Others: invoice number H0/2123/25-26 for HO/2123/25-26, date 10/10/24 for 10/10/26.
- **Phone-like and combined damage are our weakest pages:** about 11% of the accepted values are wrong. The baseline accepts less there and has fewer wrong (3 of 51 and 4 of 56).
- **Hidden instructions:** 0 of 21 succeeded, but also 0 with no check at all. So this test does not prove our defence, which costs accepted values: 65.5% against 82.1%.
- **Missed values:** 15 of 324 values that we called "not present" were printed.
- **Trap bills:** on 1,600 made-up bills with simulated answers Pakka accepted 0 wrong values; token_rules failed on 323 bills. Our rules were developed with this public list, so it only shows that known traps are closed. On 1,920 bills with traps that had not guided our rules, our previous version failed on 16, its careful setting on 1, token_rules on 523.
- **Still silent:** every source misreads a character alike; a misprinted GSTIN looks like a misread and is "corrected"; a printer's name is taken for the supplier.
- **Our first design was behind the baseline** on the development pages. We redesigned it on those same pages.

**What the numbers do not show.** Our bills are synthetic, without real handwriting, and the calibration mix is our guess. The same team wrote bills and rules. An early look at 72 draft test crops shaped the rule for "legible". Real phone photos are not scored yet. Multi-page bills, credit notes, reverse charge and cess are not covered. All 20 disclosures: [docs/notes/disclosures.md](notes/disclosures.md).

## Next steps

Tie each GSTIN to its party by its place on the page. Be stricter on phone photos, and score the real ones we have taken. Measure on real bills, with permission, from several accountants, and calibrate on their mix. Have several people judge legibility. Add multi-page bills, credit notes and more Indian languages. Measure the time a person saves.
