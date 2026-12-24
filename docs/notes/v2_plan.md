# Version 2: plan, written before any training or new test

*24 December 2026, after the one scored run of version 1 (commit 764bd47, tag `v1-scored`).*

**Why a second version.** The development pages (`docs/notes/fit_errors.md`) show that the trust layer is limited by the reading: Patram reads
buyer GSTINs right in 65% of cases, supplier GSTINs in 73%, and 66% of the values on phone photos. We also know the overall results of version 1 on
its test set. That is why version 2 may not be judged on that test set.

**Rules**

1. The result of version 1 stays published, unchanged, whatever version 2 gives. If version 2 is worse, that is reported too.
2. The opened test pages, their error lists and the opened calibration pages are not used to build version 2: not for training, not for choosing, not for looking.
3. Version 2 is scored once, on new data: new bills with 8 new layouts, written by an agent that sees neither our errors nor the training layouts, and
   286 real CORD receipts (from the official training split) that no version has read. Version 1 and the baselines are run on the same new pages.
4. Before that run a new plan is committed: weights, thresholds, comparison.
5. The version 1 code is not changed. Its frozen plan must still reproduce.

**What changes**

| Part | Version 1 | Version 2 |
|---|---|---|
| Read A (fields as JSON) and closer look | Patram 1.5 | Patram 1.5 with a LoRA adapter trained on our synthetic bills |
| Read B (page text) | Patram 1.5 | Patram 1.5, unchanged, so that the two reads fail in different ways |
| Trust layer | gate 8 | gate 8, weights and threshold learned again |

**Data, all apart from each other by layout, bill, merchant**

| Split | Layouts | Pages | Use |
|---|---|---|---|
| train | 10 new | about 2,500 | the adapter only |
| fit | the 5 of version 1 | 150 | go or no-go, weights of the trust score |
| calibrate | the 7 of version 1, new bills | 400 | test the threshold once |
| test | 8 new, held back until the plan is committed | 252 | one scored run |

**Go or no-go, on fit pages only.** The adapter is used only if it reads at least 4 points more of the printed values right than Patram alone (87.4%),
does not invent more values where none is printed (15.9%), and does not get worse on clean pages by more than 1 point. Otherwise version 1 is what we submit,
with this attempt described.

**Comparison for version 2:** coverage at the threshold for 2% wrong against `token_rules` on original Patram (what a team would build without us), and,
in the same table, against `token_rules` on the adapted Patram (how much is due to the trust layer alone).

**Limits:** RunPod at most 9 dollars in all, through `infra/runpod/guard.py`; free Kaggle hours; stop and submit version 1 if the plan is not frozen by
27 December, 12:00 IST.

**Corrections, 24 December 2026, before any calibrate or test page of version 2 was read**

- CORD test has 254 receipts, not 286: 46 of the 300 unused ones look almost the same as a receipt already used, or as each other, and are left out by version 1's own rule.
- CORD uses fit 200 and calibrate 220 receipts, only ones that version 1 did not open for calibration. That is too few for a certificate at 2%, so its thresholds are called empirical.
- The plan is frozen in two parts: first everything that needs only original Patram and all rules of decision, then, when the adapter exists, its hash, weights and thresholds.

**Second training run, written 24 December 2026 before it starts**

Run 1 meets all three go conditions on the fit pages (final checkpoint: 93.5% read right, 4 of 220 invented, 98.8% on clean pages). The GPU hours for the last steps come only on
26 December, so there is time for one more run: it goes on from the run 1 adapter, on about 2,500 new pages with more layouts and more phone photos and GSTINs.
It replaces run 1 only if, on the same fit pages, its **final** checkpoint reads at least 1 point more of the printed values right, invents a value on no more fields than 8 of 220,
and loses at most 1 point on clean pages. Otherwise run 1 is used. There is no third run. It must be decided by 25 December, 14:00 IST.
Choosing between two adapters on the fit pages makes the fit numbers a little too kind; calibrate and test are not touched by this choice.

**Correction, 24 December 2026, after a review, before any number was computed from calibrate or test:** CORD calibrate has 212 receipts, not 220. Eight look almost the same as receipts
of its fit part and are left out. All changes after part 1: `evals2/amendments_stock.json`.
