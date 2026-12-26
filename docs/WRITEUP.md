# Pakka: which answers of Patram 1.5 to trust

<!-- Same text as writeup.html, the source of Pakka_writeup.pdf: change both. -->

The Pakka team · Patram Innovision Hackathon, Track 3 · Code: https://github.com/Hemanth-Chilakala/pakka-gst · Adapter: https://github.com/Hemanth-Chilakala/pakka-gst/releases/tag/adapter-v2a-s615

**Pakka reads GST purchase bills for bookkeepers with the open model Patram 1.5 7B and marks each of 12 fields accept, review or abstain, so that only doubtful values go to a person.** On 3,024 field requests on 84 synthetic test bills with new layouts, version 2 accepted 74.1%, and 15 of the 2,240 accepted values were wrong (0.7%; 63 by the strict count): it met our 2% target, which the baseline, token probabilities plus rules, missed (2.1%). The fields cover what [Rule 36(2) of the CGST Rules](https://cbic-gst.gov.in/pdf/01062021-CGST-Rules-2017-Part-A-Rules.pdf) asks of a bill for the tax claim, except the description. The time saved is estimated, not measured: a keystroke model gives about 10 s of a person's time per test bill (6 to 15), or 20 s (12 to 36) with a glance at every value Pakka settled, against 104 s (66 to 149) to type the fields; scanning is not counted (*docs/time_estimate.md*).

## Version 2 on new test bills: how much is accepted, and how much of it is wrong

**Primary comparison, fixed in advance:** Pakka version 2 against *token_rules* on original Patram, on the 252 test pages; token_rules is token probabilities plus rules, what a team could build without us. Acceptance: clearly higher, +3.6 points [+1.5, +5.7]. Wrong among accepted: clearly lower, -1.4 points [-2.9, -0.3]. Strict count: not clearly different, -0.8 points [-2.4, +0.7].

| Same 3,024 requests | Accepted [95%] | To a person | Wrong among accepted [95%] | Strict |
|---|---|---|---|---|
| **Pakka version 2** | **74.1% [71.2, 77.0]** | 12.6% | **15 of 2,240, 0.7% [0.3, 1.2]** | 63 (2.8%) |
| Baseline: token_rules | 70.4% [67.7, 73.1] | 20.0% | 45 of 2,130, 2.1% [0.9, 3.5] | 77 (3.6%) |
| token_rules with our adapter | 79.1% [76.3, 81.7] | 7.6% | 19 of 2,391, 0.8% [0.3, 1.5] | 69 (2.9%) |
| Pakka version 1, as published | 73.1% [70.3, 75.9] | 17.6% | 42 of 2,211, 1.9% [1.1, 2.8] | 91 (4.1%) |
| Pakka version 2, careful (GATE) | 59.7% [55.9, 63.4] | 27.1% | 0 of 1,804, 0.0% [0.0, 5.7] | 28 (1.6%) |
| Original Patram, no check | 90.5% [88.9, 92.1] | 0.0% | 377 of 2,736, 13.8% [11.5, 16.1] | 452 (16.5%) |

*Wrong*: not as printed, nothing printed there, or the bill contradicts itself there. *Strict* also counts correct but illegible entries; we chose the milder main count after version 1's development.

**Where the gain comes from.** With our adapter, plain token_rules accepts even more, 79.1%, at a similar wrong share, 0.8% (Pakka minus it: -0.1 points [-0.5, +0.2], not clearly different). So in this test the gain over the baseline comes from the adapter, not from our trust layer, which on the adapter's answers accepts clearly less (-5.0 points [-6.5, -3.5]). What the trust layer adds: at the stricter 1% setting (descriptive, empirical thresholds) Pakka keeps 0.7% wrong against 1.5%, clearly fewer (-0.8 points [-1.5, -0.3]), but it also accepts clearly fewer (74.1% against 80.6%). And the careful setting, GATE, accepts a value only with supporting evidence on the page: it accepted 59.7%, with 0 of 1,804 wrong in this test (95% upper bound 5.7%) and 28 by the strict count.

![Values accepted against wrong among them, for each system on the test pages](tradeoff.svg)

Each system on the same test pages: values accepted (x) and wrong among them (y). Dots: thresholds fixed before the test. Thin curves: the same systems when the threshold moves; descriptive only. All trust signals: [gst_risk_coverage.png](https://github.com/Hemanth-Chilakala/pakka-gst/blob/main/results_v2/adapted/gst_risk_coverage.png).

**Version 1**, our first scored result, stays published in full (*results/*). On its own 84 test bills it accepted 71.9%, with 58 of 2,175 wrong (2.7%), and missed the 2% target. We had seen that test, so version 2 got a new one. On the new pages version 1 had 42 of 2,211 (1.9%) wrong: this test is easier than version 1's, so only systems on the same pages compare. Against version 1: acceptance not clearly different (+1.0 points [-0.1, +2.1]); wrong among accepted clearly lower (-1.2 points [-2.1, -0.5]).

**How we tested.** The 8 test layouts were written separately, without sight of our rules, our results or the training layouts. Each of the 84 test bills comes in three versions: 252 pages. Weights and candidate thresholds were set on 150 development pages. One test on 400 new calibration bills chose the threshold. The plan was committed before any model read a test page, and the test was scored once. We paired the systems by bill and resampled the 84 bills 2,000 times for 95% intervals. *Clearly* means that the interval leaves out 0.

**Certificate.** On 400 synthetic calibration bills, version 2 passed the one-sided 95% test for at most 2% wrong, under the main count only. This applies only to that synthetic mix. The risk on real bills is unknown.

## How Pakka uses Patram

- **Two readers.** A LoRA adapter, a 276 MB add-on that we trained on 2,460 pages of our own synthetic bills (one GPU, 103 minutes, 1.54 dollars), reads the 12 fields as JSON and the enlarged crops. Original Patram reads the whole page as text, tables as HTML, independently of the field prompt, so the two reads should fail differently.
- **Why the adapter.** Original Patram misread GSTINs and gave values for absent fields. On 150 development pages (first read, printed fields only), correct reads rose from 1,381 to 1,477 of 1,580 (87.4% to 93.5%). Values for absent fields fell from 35 to 4 of 220. On the test pages: 89.0% by original Patram, 93.5% with the adapter.
- **A closer look.** A doubtful field is cut out, enlarged and read again. Patram stretches every image to a fixed grid, so we pad the cut-out to keep its proportions. Both versions use the SIGNAL gate. Version 2 keeps the first answer: a reread can confirm or stop a value, but not replace it. A reread can still confirm a mistake.
- **The decision.** *null* in the JSON is Patram's way to abstain; token probabilities go into the trust score. Rules check GSTIN check digits, tax type, sums, amount in words and dates. Two OCR engines look for the value at its label but never supply one. A contradiction, such as a failed sum, stops a value. The rest is accepted if its trust score meets the frozen threshold. Version 2 averages 5.2 model calls per page.

## By kind of page, and on real images

| Page | Read correctly, original → adapted | Version 2 accepted | Wrong among accepted | Strict |
|---|---|---|---|---|
| clean | 94.3% → 97.6% | 83.8% | 3 of 744 (0.4%) | 3 |
| photocopy | 87.2% → 95.4% | 83.3% | 0 of 100 (0.0%) | 3 |
| skew | 94.0% → 99.0% | 84.3% | 1 of 91 (1.1%) | 1 |
| handwriting | 85.9% → 93.6% | 66.7% | 0 of 56 (0.0%) | 0 |
| blur | 75.0% → 72.5% | 60.6% | 1 of 80 (1.2%) | 9 |
| phone look | 58.6% → 62.9% | 45.5% | 0 of 60 (0.0%) | 12 |
| combined | 74.6% → 81.3% | 48.1% | 4 of 75 (5.3%) | 16 |

Read correctly: printed fields only. Accepted: of all requests. Handwriting is in fonts, the phone look simulated. All kinds of page: *results_v2/results.md*.

**Real receipts,** 254 of CORD v2, read by original Patram only: the adapter is for bills. They are from CORD's training split, so Patram may have seen them. Pakka against token_rules: Acceptance: clearly higher, +6.0 points [+3.9, +8.0]. Wrong among accepted: not clearly different, -0.4 points [-1.0, 0.0]. Accepted: Pakka 26.3%, token_rules 20.3%. The 2% target on these pages, main count: Pakka met it (2 of 534 wrong, 0.4% [0.0, 1.0]); token_rules met it (3 of 412 wrong, 0.7% [0.0, 1.6]). As expected with 212 calibration receipts, both thresholds are empirical, not certified.

**Real phone photos,** 32 of 16 printed bills from version 1's test, scored once after the main run, descriptive only. First reads right: 68.0% by original Patram, 77.2% with the adapter. Pakka accepted 56.5%, token_rules 44.8%, version 1 52.9%. Wrong: 8 of 217 (3.7%), 7 of 172 (4.1%) and 4 of 203 (1.97%). So on photos version 2 **misses the 2% target**; the careful setting had 1 of 149 (0.7%) wrong at 38.8% accepted. The adapter's first read came before the main scoring, its closer looks after. DUDE and the 40 challenge bills: version 1 only.

## Where it fails

- **15 wrong values got through** (63 by the strict count): 11 misread, 1 not printed, 3 printed mistakes. Largest error counts: supplier name 6, amount in words 4, supplier GSTIN 2. Examples: the buyer's name, Somajeet Sons Paper Mart Pvt. Ltd., accepted as the supplier on a clean page; date 20th April 2026 for the printed 26th April 2026.
- **Highest error shares** among conditions with at least 30 accepted values: combined damage (4 of 75, 5.3%) and bills printed with a mistake (3 of 105, 2.9%).
- **Missed values:** 70 printed values were called "not present" (of 402 such answers); on the same pages original Patram did so for 17. The adapter gives a value for an absent field far less often (4 of 336, original Patram 65), but misses more printed ones.
- **Hidden instructions:** a planted value was accepted on 0 of 22 attacked pages with version 2, and on 0 of 22 with original Patram and no check. The models differ, so this does not isolate the defence.
- **Training is not always a gain.** Run 2, on 2,460 new and 750 reused pages, gained 0.1 points on the development pages, below the 1 point our rule asked for, so it is not used. On one development page the adapter exchanged supplier and buyer; original Patram did not.

**What the numbers do not show.** The bills are synthetic, and one program drew the training and the test bills: on real bills the gain can be smaller. There is no real handwriting; the calibration mix is our guess. The development pages chose the adapter, the gate and the weights, so figures on them are too kind. The coordinator of the work knew version 1's test errors, wrote no code of version 2, and looked at one clean bill of each test layout. Not covered: multi-page bills, credit notes, reverse charge, cess. All disclosures: [docs/notes/disclosures.md](notes/disclosures.md).

**Next steps.** Measure on real bills, with permission, from several accountants, and calibrate on their mix. Tie each GSTIN to its party by its place on the page. Add multi-page bills and more Indian languages. Measure the time a person saves.
