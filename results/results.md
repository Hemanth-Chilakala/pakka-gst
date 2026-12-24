# Results

Tier M (chosen before any test result was seen), target 2% wrong accepts, 2000 bootstrap samples over source documents, 95% intervals. Benchmarks are never pooled. The phone photos are secondary and have a run of their own (photos/results.md).

**Order of events.** Weights, thresholds, their order and bet sizes of every system come from `evals/frozen_plan.json` (sha256 8fffce4ad5ce), made on 2026-12-23T05:06:37+00:00 from commit 60a78590ea and from the fit split only (gst 150 pages, dude 60 pages, cord 60 pages). Code, prompts, settings, splits and fit data match that file, and the plan recomputed from the fit data here is the same. All model answers come from one engine, transformers-cuda/fp16, and one model revision, 02bef1fe7f. Commit 60a78590ea is in the history of this copy. The plan file was last committed in cb2185d of 2026-12-23T10:36:51+05:30.

**What was scored.** Every answer of the model and every file of OCR words behind these numbers was compared with the hash of its content that was noted when the signals were made. Of everything outside the fit split together: sha256 `50f9b02abc673dd605a6390da00bb50d7676c9c6786a84ae6cfbe0339b9fa0ed`. Anyone who runs `python evaluate.py` on the published cache gets these hashes only if the published answers are the scored ones. Full hashes: `main_run.json` (`photos/photos_run.json` for the photos).

| Split | Answers | sha256 | Files of OCR words | sha256 |
|---|---:|---|---:|---|
| gst/fit | 1,162 | `784411e2399a066f` | 403 | `8d276452bc924a51` |
| gst/calibrate | 2,959 | `07d050916ba47a2f` | 983 | `9ac3e4de6f9832cc` |
| gst/test | 2,033 | `7e8de8e1437c4f1e` | 615 | `ca9cfdb7f0bbc3d9` |
| challenge/test | 304 | `cafff5b4cdd4af75` | 85 | `f7a4a5f0135c78d0` |
| dude/fit | 275 | `d9b450429c1800dc` | 60 | `6814e59bb9fd7fcd` |
| dude/calibrate | 384 | `1eef502a47921eb3` | 80 | `cd8532105b845660` |
| dude/test | 826 | `5238af4c887ad496` | 120 | `11409d23e4f2d302` |
| cord/fit | 298 | `c0914b00b97a4f0b` | 120 | `ffcc1dc8afcc5eca` |
| cord/calibrate | 430 | `75cc3f4e4838dfde` | 160 | `d17e3abd9579f314` |
| cord/test | 626 | `2df027db6f070407` | 200 | `e3198d6e71d2be22` |

## GST stress set

Test: 252 pages from 84 source documents, 3024 requested values (2479 present, legible and valid). Fit 150, calibrate 400 pages. Patram's answers: transformers-cuda/fp16.

**Headline, fixed in advance: coverage at the threshold frozen for the 2% target, against Token probability + rules, on unseen templates (84 bills). Result: Pakka and Token probability + rules are not clearly different; the 95% interval includes zero.** Pakka accepted 71.9% [68.9, 74.8] of the requested values; wrong among them: 2.7% [1.8, 3.7] (58/2175); 53 misread, 2 not printed, 3 printed mistakes; by the strict count 5.7% [4.1, 7.5] (123/2175). 17.4% [14.7, 20.2] went to a person and 10.7% [9.0, 12.4] ended as "not present", rightly in 309 of 324 cases. Token probability + rules accepted 72.3% [69.3, 75.2] of the requested values; wrong among them: 3.7% [2.3, 5.5] (82/2187); 77 misread, 2 not printed, 3 printed mistakes; by the strict count 6.5% [4.5, 8.9] (143/2187). 16.7% [14.0, 19.6] went to a person and 11.0% [9.2, 12.8] ended as "not present", rightly in 309 of 333 cases. Difference in coverage: -0.4 [-2.3, +1.5] points, with a paired 95% interval, resampled over bills.

**Same answers, no closer look.** Pakka without crop re-read accepted 69.9% [66.8, 72.7]; wrong among them: 2.6% [1.7, 3.7] (56/2114); 51 misread, 2 not printed, 3 printed mistakes; by the strict count 5.6% [4.0, 7.4] (118/2114). Against Token probability + rules, on identical first answers: -2.4 [-4.1, -0.8] points coverage, -1.1 [-2.4, +0.0] points wrong, -1.0 [-2.3, +0.2] points by the strict count. The baseline is a two-read baseline: its rules take other amounts of the page (on bills also the tax rates) from the second read. Calls per page: 2.00 for the baseline, 2.00 without and 7.68 with the closer look.

| Wrong among accepted | Threshold                                           | Pakka              | Token probability + rules | Difference in coverage      |
|----------------------|-----------------------------------------------------|--------------------|---------------------------|-----------------------------|
| 2% target            | **frozen before the test: the declared comparison** | 71.9% [68.9, 74.8] | 72.3% [69.3, 75.2]        | -0.4 [-2.3, +1.5] points    |
| 2% wrong             | picked on the test curve: descriptive               | 71.2% [59.3, 74.5] | 44.9% [32.7, 70.9]        | +26.3 [+1.9, +36.2] points  |
| 1% wrong             | picked on the test curve: descriptive               | 60.8% [56.4, 71.3] | 24.7% [17.2, 52.4]        | +36.1 [+11.7, +43.3] points |
| 0.5% wrong           | picked on the test curve: descriptive               | 58.4% [30.9, 62.4] | 18.5% [13.2, 37.1]        | +39.9 [+10.4, +44.4] points |

The descriptive rows show how the systems rank their values. No one can set such a threshold in advance, and they decide nothing.

### GATE and SIGNAL side by side

GATE accepts a value only with positive proof. SIGNAL lets a missing proof lower the trust; contradictions still stop a value. Both went through the same recipe, each with its own frozen thresholds and certificate. Everywhere else "Pakka" is the chosen one, SIGNAL. Against the baseline: Pakka with SIGNAL and Token probability + rules are not clearly different; the 95% interval includes zero; Pakka with GATE accepts LESS than Token probability + rules, so Pakka with GATE loses this comparison.

| System                            | Accepted automatically | Against the baseline        | Sent to a person   | Wrong among accepted      | Misread / not printed / printed mistake | Strict: also counts not legible | Certificate | Strict test                          |
|-----------------------------------|------------------------|-----------------------------|--------------------|---------------------------|-----------------------------------------|---------------------------------|-------------|--------------------------------------|
| Pakka with GATE (not chosen)      | 55.8% [52.5, 59.1]     | -16.6 [-19.6, -13.6] points | 33.5% [30.1, 36.9] | 0.5% [0.1, 1.0] (9/1686)  | 9 / 0 / 0                               | 3.0% [1.8, 4.3] (50/1686)       | certified   | failed                               |
| Pakka with SIGNAL (chosen on fit) | 71.9% [68.9, 74.8]     | -0.4 [-2.3, +1.5] points    | 17.4% [14.7, 20.2] | 2.7% [1.8, 3.7] (58/2175) | 53 / 2 / 3                              | 5.7% [4.1, 7.5] (123/2175)      | certified   | failed; it passed only down to 2.918 |
| Token probability + rules         | 72.3% [69.3, 75.2]     | -                           | 16.7% [14.0, 19.6] | 3.7% [2.3, 5.5] (82/2187) | 77 / 2 / 3                              | 6.5% [4.5, 8.9] (143/2187)      | certified   | failed                               |

### Same answers, different trust signals

All rows use the same first Patram reading, except Pakka, which may read doubtful fields again. Thresholds are frozen before the test set is scored. Accepted, sent to a person and said not present add up to all requested values. "Rightly": the field really is not on the page.

| System                          | Accepted automatically | Sent to a person   | Said not present  | ... rightly                  | Wrong among accepted      | Misread / not printed / printed mistake | Strict: also counts not legible |
|---------------------------------|------------------------|--------------------|-------------------|------------------------------|---------------------------|-----------------------------------------|---------------------------------|
| Token probability               | 62.5% [59.9, 65.1]     | 26.5% [24.1, 28.9] | 11.0% [9.2, 12.8] | 92.8% [88.9, 96.1] (309/333) | 4.9% [3.3, 6.6] (92/1890) | 71 / 4 / 17                             | 7.5% [5.4, 9.9] (141/1890)      |
| Agreement of two reads          | 66.2% [64.1, 68.3]     | 22.8% [21.1, 24.6] | 11.0% [9.2, 12.8] | 92.8% [88.9, 96.1] (309/333) | 4.3% [3.1, 5.6] (86/2003) | 61 / 1 / 24                             | 8.0% [6.0, 10.1] (160/2003)     |
| Rules only                      | 63.8% [61.0, 66.5]     | 25.2% [22.6, 27.9] | 11.0% [9.2, 12.8] | 92.8% [88.9, 96.1] (309/333) | 4.8% [3.2, 6.8] (93/1930) | 88 / 2 / 3                              | 8.2% [6.0, 10.7] (158/1930)     |
| Token probability + rules       | 72.3% [69.3, 75.2]     | 16.7% [14.0, 19.6] | 11.0% [9.2, 12.8] | 92.8% [88.9, 96.1] (309/333) | 3.7% [2.3, 5.5] (82/2187) | 77 / 2 / 3                              | 6.5% [4.5, 8.9] (143/2187)      |
| ... with the weakest token only | 72.4% [69.4, 75.2]     | 16.6% [13.9, 19.6] | 11.0% [9.2, 12.8] | 92.8% [88.9, 96.1] (309/333) | 3.7% [2.2, 5.4] (81/2188) | 76 / 2 / 3                              | 6.6% [4.5, 9.0] (144/2188)      |
| Pakka without crop re-read      | 69.9% [66.8, 72.7]     | 19.1% [16.4, 22.0] | 11.0% [9.2, 12.8] | 92.8% [88.9, 96.1] (309/333) | 2.6% [1.7, 3.7] (56/2114) | 51 / 2 / 3                              | 5.6% [4.0, 7.4] (118/2114)      |
| Pakka with GATE                 | 55.8% [52.5, 59.1]     | 33.5% [30.1, 36.9] | 10.7% [9.0, 12.4] | 95.4% [91.9, 97.9] (309/324) | 0.5% [0.1, 1.0] (9/1686)  | 9 / 0 / 0                               | 3.0% [1.8, 4.3] (50/1686)       |
| Pakka                           | 71.9% [68.9, 74.8]     | 17.4% [14.7, 20.2] | 10.7% [9.0, 12.4] | 95.4% [91.9, 97.9] (309/324) | 2.7% [1.8, 3.7] (58/2175) | 53 / 2 / 3                              | 5.7% [4.1, 7.5] (123/2175)      |

| System                          | Threshold                | Upper bound, wrong | Upper bound, strict | Useful coverage    | AURC                 |
|---------------------------------|--------------------------|--------------------|---------------------|--------------------|----------------------|
| Token probability               | empirical, not certified | 10.3%              | 12.9%               | 70.6% [68.0, 73.0] | 0.058 [0.046, 0.072] |
| Agreement of two reads          | empirical, not certified | 9.4%               | 13.1%               | 74.3% [72.4, 76.2] | 0.084 [0.068, 0.100] |
| Rules only                      | empirical, not certified | 10.2%              | 13.6%               | 71.5% [68.1, 74.5] | 0.081 [0.058, 0.109] |
| Token probability + rules       | certified                | 8.6%               | 11.5%               | 82.5% [79.0, 85.4] | 0.053 [0.041, 0.068] |
| ... with the weakest token only | certified                | 8.5%               | 11.5%               | 82.5% [79.1, 85.4] | 0.053 [0.041, 0.068] |
| Pakka without crop re-read      | certified                | 7.5%               | 10.5%               | 80.5% [77.4, 83.3] | 0.060 [0.048, 0.074] |
| Pakka with GATE                 | certified                | 6.6%               | 9.0%                | 66.0% [62.2, 69.7] | 0.120 [0.101, 0.140] |
| Pakka                           | certified                | 7.4%               | 10.5%               | 82.8% [79.6, 85.6] | 0.054 [0.043, 0.067] |

Useful coverage: right accepts among the values that are present, legible and valid. AURC averages the share of wrong values over every coverage up to 100%. A value that a system never accepts counts as an error there, even a correct one, so each correct value held by a veto or by the proof gate raises AURC. It is a secondary number: the comparison that was fixed in advance is coverage at the frozen threshold.

### Certification on the calibrate split

400 independent documents. Threshold order and bet sizes were chosen on the fit split and fixed before the calibrate split was opened. An attempt passes when its evidence reaches 20 (one-sided 95%); testing stops at the first failure, and the last threshold that passed is used. Every plan and attempt is in `policies/` and in the JSON file of this set. Accepted and wrong are averages over the versions of a document.

**Two counts of errors.** *Wrong*: the accepted value is not what is printed, or nothing is printed there, or the page contradicts itself at that value. Weights, thresholds, bets and the first certificate use this count. *Strict*: the same, plus right values of fields labelled not legible. The same frozen policy is tested again with the strict count; that test changes nothing, and each of the two holds with its confidence on its own, not both together.

**What we can say, for each system on its own.** "Passed" means: its frozen policy passed a one-sided 95% test at 2% on our stated calibration population (the templates and conditions of the calibrate split, in their mix there). The two right columns are what it did on unseen templates. None of this guarantees an error rate on new or real documents. Pakka passed; on unseen templates it accepted 71.9% of the requested values, with 58 of 2175 wrong and 123 of 2175 by the strict count. The strict test of the same policy: failed; it passed only down to 2.918.

| System                          | One-sided 95% test at 2% | The same with the strict count       | Threshold in use | Accepted on unseen templates | Wrong among them | Strict count |
|---------------------------------|--------------------------|--------------------------------------|------------------|------------------------------|------------------|--------------|
| Token probability               | not certified            | failed                               | 1.577, empirical | 62.5% (1890 of 3024)         | 92 of 1890       | 141 of 1890  |
| Agreement of two reads          | not certified            | failed                               | 1.797, empirical | 66.2% (2003 of 3024)         | 86 of 2003       | 160 of 2003  |
| Rules only                      | not certified            | failed                               | 2.172, empirical | 63.8% (1930 of 3024)         | 93 of 1930       | 158 of 1930  |
| Token probability + rules       | **passed**               | failed                               | 1.677            | 72.3% (2187 of 3024)         | 82 of 2187       | 143 of 2187  |
| ... with the weakest token only | **passed**               | failed                               | 1.658            | 72.4% (2188 of 3024)         | 81 of 2188       | 144 of 2188  |
| Pakka without crop re-read      | **passed**               | failed                               | -0.975           | 69.9% (2114 of 3024)         | 56 of 2114       | 118 of 2114  |
| Pakka with GATE                 | **passed**               | failed                               | 0.861            | 55.8% (1686 of 3024)         | 9 of 1686        | 50 of 1686   |
| Pakka                           | **passed**               | failed; it passed only down to 2.918 | -1.787           | 71.9% (2175 of 3024)         | 58 of 2175       | 123 of 2175  |

| System                          | Attempt | Threshold | Bet  | Accepted | Wrong | Evidence | Upper bound | Outcome   | Strict count | Evidence, strict | Upper bound, strict | Outcome, strict |
|---------------------------------|---------|-----------|------|----------|-------|----------|-------------|-----------|--------------|------------------|---------------------|-----------------|
| Token probability               | 1 of 6  | 3.284     | 0.75 | 2161     | 8     | 9.19     | 2.6%        | failed    | 20           | 4.06             | 3.1%                | failed          |
| Agreement of two reads          | 1 of 1  | 3.026     | 0.1  | 711      | 9     | 1.05     | 34.5%       | failed    | 23           | 0.927            | 35.8%               | failed          |
| Rules only                      | 1 of 6  | 2.912     | 1    | 2410     | 26    | 5.69     | 2.6%        | failed    | 51           | 0.542            | 3.8%                | failed          |
| Token probability + rules       | 1 of 6  | 2.325     | 1    | 3222     | 9     | 104      | 1.4%        | passed    | 34           | 8.41             | 2.3%                | failed          |
| Token probability + rules       | 2 of 6  | 2.165     | 1    | 3297     | 11    | 98.6     | 1.4%        | passed    |              |                  |                     | not tried       |
| Token probability + rules       | 3 of 6  | 2.005     | 1    | 3364     | 15    | 77.7     | 1.5%        | passed    |              |                  |                     | not tried       |
| Token probability + rules       | 4 of 6  | 1.677     | 1    | 3465     | 24    | 41       | 1.8%        | passed    |              |                  |                     | not tried       |
| Token probability + rules       | 5 of 6  | 1.188     | 1    | 3564     | 36    | 16.4     | 2.1%        | failed    |              |                  |                     | not tried       |
| Token probability + rules       | 6 of 6  | 0.813     | 0.5  |          |       |          |             | not tried |              |                  |                     | not tried       |
| ... with the weakest token only | 1 of 6  | 2.289     | 1    | 3234     | 9     | 107      | 1.4%        | passed    | 35           | 8.4              | 2.3%                | failed          |
| ... with the weakest token only | 2 of 6  | 2.098     | 1    | 3320     | 14    | 78.7     | 1.5%        | passed    |              |                  |                     | not tried       |
| ... with the weakest token only | 3 of 6  | 1.927     | 1    | 3383     | 16    | 72.8     | 1.6%        | passed    |              |                  |                     | not tried       |
| ... with the weakest token only | 4 of 6  | 1.658     | 1    | 3466     | 23    | 44.4     | 1.7%        | passed    |              |                  |                     | not tried       |
| ... with the weakest token only | 5 of 6  | 1.209     | 1    | 3553     | 36    | 16.1     | 2.1%        | failed    |              |                  |                     | not tried       |
| Pakka without crop re-read      | 1 of 6  | 1.664     | 1    | 3536     | 4     | 274      | 1.1%        | passed    | 32           | 15.3             | 2.1%                | failed          |
| Pakka without crop re-read      | 2 of 6  | 1.447     | 1    | 3558     | 9     | 184      | 1.3%        | passed    |              |                  |                     | not tried       |
| Pakka without crop re-read      | 3 of 6  | 1.042     | 1    | 3576     | 14    | 122      | 1.4%        | passed    |              |                  |                     | not tried       |
| Pakka without crop re-read      | 4 of 6  | 0.573     | 1    | 3592     | 20    | 72.6     | 1.6%        | passed    |              |                  |                     | not tried       |
| Pakka without crop re-read      | 5 of 6  | -0.087    | 1    | 3609     | 26    | 42.8     | 1.8%        | passed    |              |                  |                     | not tried       |
| Pakka without crop re-read      | 6 of 6  | -0.975    | 1    | 3615     | 27    | 38.4     | 1.8%        | passed    |              |                  |                     | not tried       |
| Pakka with GATE                 | 1 of 2  | 1.630     | 1    | 3172     | 2     | 177      | 1.2%        | passed    | 25           | 16.8             | 2.1%                | failed          |
| Pakka with GATE                 | 2 of 2  | 0.861     | 1    | 3178     | 3     | 164      | 1.2%        | passed    |              |                  |                     | not tried       |
| Pakka                           | 1 of 6  | 4.135     | 1    | 3164     | 0     | 209      | 1.1%        | passed    | 15           | 50.7             | 1.7%                | passed          |
| Pakka                           | 2 of 6  | 3.638     | 1    | 3306     | 2     | 222      | 1.1%        | passed    | 21           | 35.8             | 1.8%                | passed          |
| Pakka                           | 3 of 6  | 2.918     | 1    | 3465     | 2     | 290      | 1.1%        | passed    | 26           | 24.4             | 1.9%                | passed          |
| Pakka                           | 4 of 6  | 2.407     | 1    | 3595     | 3     | 331      | 1.1%        | passed    | 31           | 18.6             | 2.0%                | failed          |
| Pakka                           | 5 of 6  | 1.436     | 1    | 3671     | 11    | 186      | 1.3%        | passed    |              |                  |                     | not tried       |
| Pakka                           | 6 of 6  | -1.787    | 1    | 3720     | 27    | 45.8     | 1.7%        | passed    |              |                  |                     | not tried       |

### Two choices made on fit: the gate, and whether another reading may replace the first one

The rule (docs/DATA.md): cross-validation by document on the fit split, coverage with at most 2% wrong there, and the looser version only if it accepts at least 2 points more. GATE, KEEP or SIGNAL, KEEP: SIGNAL, KEEP. SIGNAL, KEEP or SIGNAL, ADOPT: SIGNAL, ADOPT. **Chosen: SIGNAL, ADOPT.** These are fit numbers, not a result.

| Version       | Accepted on fit   | Wrong among them | Strict count |
|---------------|-------------------|------------------|--------------|
| GATE, KEEP    | 61.9% (1115/1800) | 4                | 37           |
| SIGNAL, KEEP  | 71.3% (1283/1800) | 13               | 53           |
| GATE, ADOPT   | 63.7% (1147/1800) | 4                | 37           |
| SIGNAL, ADOPT | 73.9% (1331/1800) | 13               | 53           |

### End to end, with cost

| System                     | Accepted automatically | Sent to a person   | Said not present  | Wrong among accepted          | Misread / not printed / printed mistake | Strict: also counts not legible | Whole pages without a person | ... and all of it right | Calls/page | Tokens in | Tokens out | Seconds |
|----------------------------|------------------------|--------------------|-------------------|-------------------------------|-----------------------------------------|---------------------------------|------------------------------|-------------------------|------------|-----------|------------|---------|
| Accept everything          | 89.0% [87.2, 90.8]     | 0.0% [0.0, 3.5]    | 11.0% [9.2, 12.8] | 14.7% [12.3, 17.4] (396/2691) | 339 / 32 / 25                           | 18.1% [15.1, 21.2] (486/2691)   | 100.0% [96.5, 100.0]         | 32.5% [25.0, 39.7]      | 1.00       | 2797      | 155        | 5.4     |
| Patram's own abstention    | 88.4% [86.4, 90.3]     | 0.4% [0.0, 1.2]    | 11.2% [9.5, 13.0] | 14.2% [11.8, 16.8] (380/2673) | 328 / 27 / 25                           | 17.5% [14.5, 20.6] (468/2673)   | 99.6% [98.8, 100.0]          | 32.9% [25.4, 40.5]      | 1.00       | 2818      | 154        | 5.1     |
| Token probability          | 62.5% [59.9, 65.1]     | 26.5% [24.1, 28.9] | 11.0% [9.2, 12.8] | 4.9% [3.3, 6.6] (92/1890)     | 71 / 4 / 17                             | 7.5% [5.4, 9.9] (141/1890)      | 2.0% [0.0, 4.4]              | 1.6% [0.0, 4.0]         | 1.00       | 2797      | 155        | 5.4     |
| Token probability + rules  | 72.3% [69.3, 75.2]     | 16.7% [14.0, 19.6] | 11.0% [9.2, 12.8] | 3.7% [2.3, 5.5] (82/2187)     | 77 / 2 / 3                              | 6.5% [4.5, 8.9] (143/2187)      | 32.1% [25.0, 39.7]           | 25.0% [18.7, 31.7]      | 2.00       | 5438      | 1164       | 32.5    |
| Pakka without crop re-read | 69.9% [66.8, 72.7]     | 19.1% [16.4, 22.0] | 11.0% [9.2, 12.8] | 2.6% [1.7, 3.7] (56/2114)     | 51 / 2 / 3                              | 5.6% [4.0, 7.4] (118/2114)      | 23.8% [17.9, 29.4]           | 19.8% [14.3, 25.8]      | 2.00       | 5438      | 1164       | 32.5    |
| Pakka with GATE            | 55.8% [52.5, 59.1]     | 33.5% [30.1, 36.9] | 10.7% [9.0, 12.4] | 0.5% [0.1, 1.0] (9/1686)      | 9 / 0 / 0                               | 3.0% [1.8, 4.3] (50/1686)       | 6.0% [2.8, 9.5]              | 5.6% [2.8, 8.7]         | 7.68       | 11375     | 1205       | 40.0    |
| Pakka                      | 71.9% [68.9, 74.8]     | 17.4% [14.7, 20.2] | 10.7% [9.0, 12.4] | 2.7% [1.8, 3.7] (58/2175)     | 53 / 2 / 3                              | 5.7% [4.1, 7.5] (123/2175)      | 32.5% [25.8, 39.3]           | 27.0% [21.0, 33.7]      | 7.68       | 11375     | 1205       | 40.0    |

A call is counted for a system only if its decision uses it: one for the first read alone, two if anything comes from the second read, plus the closer looks.

### Abstention and calibration

| System                          | Fields not there: said so    | Fields there: wrongly said not present | Wrong among accepted          | Misread / not printed / printed mistake | Strict: also counts not legible | ECE                  |
|---------------------------------|------------------------------|----------------------------------------|-------------------------------|-----------------------------------------|---------------------------------|----------------------|
| Accept everything               | 90.6% [86.1, 94.7] (309/341) | 0.9% [0.5, 1.4] (24/2683)              | 14.7% [12.3, 17.4] (396/2691) | 339 / 32 / 25                           | 18.1% [15.1, 21.2] (486/2691)   | n/a                  |
| Token probability               | 90.6% [86.1, 94.7] (309/341) | 0.9% [0.5, 1.4] (24/2683)              | 4.9% [3.3, 6.6] (92/1890)     | 71 / 4 / 17                             | 7.5% [5.4, 9.9] (141/1890)      | 0.030 [0.018, 0.048] |
| Agreement of two reads          | 90.6% [86.1, 94.7] (309/341) | 0.9% [0.5, 1.4] (24/2683)              | 4.3% [3.1, 5.6] (86/2003)     | 61 / 1 / 24                             | 8.0% [6.0, 10.1] (160/2003)     | 0.022 [0.015, 0.040] |
| Rules only                      | 90.6% [86.1, 94.7] (309/341) | 0.9% [0.5, 1.4] (24/2683)              | 4.8% [3.2, 6.8] (93/1930)     | 88 / 2 / 3                              | 8.2% [6.0, 10.7] (158/1930)     | 0.046 [0.030, 0.066] |
| Token probability + rules       | 90.6% [86.1, 94.7] (309/341) | 0.9% [0.5, 1.4] (24/2683)              | 3.7% [2.3, 5.5] (82/2187)     | 77 / 2 / 3                              | 6.5% [4.5, 8.9] (143/2187)      | 0.027 [0.016, 0.044] |
| ... with the weakest token only | 90.6% [86.1, 94.7] (309/341) | 0.9% [0.5, 1.4] (24/2683)              | 3.7% [2.2, 5.4] (81/2188)     | 76 / 2 / 3                              | 6.6% [4.5, 9.0] (144/2188)      | 0.026 [0.016, 0.044] |
| Pakka without crop re-read      | 90.6% [86.1, 94.7] (309/341) | 0.9% [0.5, 1.4] (24/2683)              | 2.6% [1.7, 3.7] (56/2114)     | 51 / 2 / 3                              | 5.6% [4.0, 7.4] (118/2114)      | 0.014 [0.007, 0.024] |
| Pakka                           | 90.6% [86.1, 94.7] (309/341) | 0.6% [0.3, 1.0] (15/2683)              | 2.7% [1.8, 3.7] (58/2175)     | 53 / 2 / 3                              | 5.7% [4.1, 7.5] (123/2175)      | 0.013 [0.007, 0.023] |
| Pakka with GATE                 | 90.6% [86.1, 94.7] (309/341) | 0.6% [0.3, 1.0] (15/2683)              | 0.5% [0.1, 1.0] (9/1686)      | 9 / 0 / 0                               | 3.0% [1.8, 4.3] (50/1686)       | 0.006 [0.004, 0.011] |
| Patram's own abstention         | 91.5% [87.3, 95.2] (312/341) | 1.0% [0.6, 1.5] (27/2683)              | 14.2% [11.8, 16.8] (380/2673) | 328 / 27 / 25                           | 17.5% [14.5, 20.6] (468/2673)   | n/a                  |

Correct abstentions never count as accepted answers. "[too few]" means too few documents for an interval.

### Picked on the test curve (descriptive, not achievable in advance)

| System                          | Best coverage while 2% or less of the accepted is wrong | ... for the strict count | Best coverage while 1% or less of the accepted is wrong | ... for the strict count | Best coverage while 0.5% or less of the accepted is wrong | ... for the strict count |
|---------------------------------|---------------------------------------------------------|--------------------------|---------------------------------------------------------|--------------------------|-----------------------------------------------------------|--------------------------|
| Token probability               | 42.2% [0.2, 54.0]                                       | 8.9% [0.1, 42.3]         | 0.2% [0.0, 43.2]                                        | 0.2% [0.0, 21.4]         | 0.2% [0.0, 26.5]                                          | 0.2% [0.0, 9.7]          |
| Agreement of two reads          | 0.0% [0.0, 0.0]                                         | 0.0% [0.0, 0.0]          | 0.0% [0.0, 0.0]                                         | 0.0% [0.0, 0.0]          | 0.0% [0.0, 0.0]                                           | 0.0% [0.0, 0.0]          |
| Rules only                      | 0.0% [0.0, 43.5]                                        | 0.0% [0.0, 0.0]          | 0.0% [0.0, 0.0]                                         | 0.0% [0.0, 0.0]          | 0.0% [0.0, 0.0]                                           | 0.0% [0.0, 0.0]          |
| Token probability + rules       | 44.9% [32.7, 70.9]                                      | 25.9% [16.6, 46.1]       | 24.7% [17.2, 52.4]                                      | 18.2% [5.6, 27.3]        | 18.5% [13.2, 37.1]                                        | 7.9% [4.6, 20.5]         |
| ... with the weakest token only | 46.3% [32.8, 70.6]                                      | 24.9% [14.4, 46.9]       | 25.2% [15.2, 51.2]                                      | 16.6% [4.6, 26.2]        | 16.7% [12.1, 37.5]                                        | 7.6% [3.8, 19.3]         |
| Pakka without crop re-read      | 68.8% [60.0, 72.2]                                      | 53.7% [40.0, 62.3]       | 61.3% [56.8, 69.9]                                      | 35.8% [27.3, 53.2]       | 58.8% [35.2, 62.8]                                        | 28.3% [8.8, 41.0]        |
| Pakka with GATE                 | 55.8% [52.5, 59.2]                                      | 50.8% [41.1, 58.1]       | 55.8% [52.4, 59.2]                                      | 37.0% [17.4, 52.3]       | 55.1% [35.4, 58.8]                                        | 0.8% [0.6, 41.5]         |
| Pakka                           | 71.2% [59.3, 74.5]                                      | 53.1% [40.7, 62.0]       | 60.8% [56.4, 71.3]                                      | 33.2% [20.4, 53.3]       | 58.4% [30.9, 62.4]                                        | 21.7% [0.6, 41.9]        |

### Ablations (exploratory: refitted and recalibrated)

| System                                | Coverage           | Change against Pakka      | Wrong among accepted      | Misread / not printed / printed mistake | Strict: also counts not legible | AURC                 | Change in AURC          |
|---------------------------------------|--------------------|---------------------------|---------------------------|-----------------------------------------|---------------------------------|----------------------|-------------------------|
| Pakka without token beliefs           | 71.9% [68.9, 74.8] | +0.0 [+0.0, +0.0] points  | 2.7% [1.8, 3.7] (58/2175) | 53 / 2 / 3                              | 5.7% [4.1, 7.5] (123/2175)      | 0.054 [0.043, 0.068] | 0.001 [0.000, 0.001]    |
| Pakka without the agreement signal    | 71.9% [68.8, 74.8] | -0.0 [-0.1, +0.0] points  | 2.6% [1.7, 3.6] (57/2174) | 52 / 2 / 3                              | 5.6% [4.0, 7.5] (122/2174)      | 0.053 [0.042, 0.066] | -0.001 [-0.002, 0.000]  |
| Pakka without label evidence          | 75.1% [72.2, 77.8] | +3.1 [+2.0, +4.5] points  | 3.5% [2.1, 5.0] (79/2270) | 71 / 5 / 3                              | 6.6% [4.6, 8.9] (150/2270)      | 0.044 [0.034, 0.054] | -0.010 [-0.015, -0.006] |
| Pakka without rules                   | 62.7% [59.8, 65.6] | -9.2 [-11.0, -7.5] points | 1.2% [0.7, 1.8] (23/1896) | 10 / 0 / 13                             | 3.6% [2.4, 5.0] (68/1896)       | 0.045 [0.036, 0.056] | -0.009 [-0.013, -0.005] |
| Pakka without crop re-read (refitted) | 69.9% [66.8, 72.7] | -2.0 [-2.9, -1.2] points  | 2.6% [1.7, 3.7] (56/2114) | 51 / 2 / 3                              | 5.6% [4.0, 7.4] (118/2114)      | 0.060 [0.048, 0.074] | 0.006 [0.003, 0.010]    |
| Pakka without image quality           | 71.9% [68.9, 74.8] | +0.0 [+0.0, +0.0] points  | 2.7% [1.8, 3.7] (58/2175) | 53 / 2 / 3                              | 5.7% [4.1, 7.5] (123/2175)      | 0.054 [0.042, 0.067] | -0.000 [-0.001, -0.000] |
| Pakka without the proof gate          | 71.9% [68.9, 74.8] | +0.0 [+0.0, +0.0] points  | 2.7% [1.8, 3.7] (58/2175) | 53 / 2 / 3                              | 5.7% [4.1, 7.5] (123/2175)      | 0.056 [0.045, 0.070] | 0.002 [0.001, 0.004]    |

### Crop re-read

1428 of 3024 fields were in doubt; the closer look gave a value for 1135 of them. Another reading, the closer look or the second read, replaced or filled in 62 values. Wrong to right: 60. Right to wrong: 2. Wrong to another wrong value: 0. Net accuracy on printed fields: +2.2 points. Newly accepted: 68 right, 1 wrong (4 by the strict count); no longer accepted: 9.

### Vetoes of Pakka

A veto sends a value to a person whatever its score. The last two columns count the values that only this veto held back: without it they would have been accepted.

| Veto                                    | Correct values held | ... of these not legible (strict errors) | Wrong values stopped | ... correct, by this veto alone | ... wrong, by this veto alone |
|-----------------------------------------|---------------------|------------------------------------------|----------------------|---------------------------------|-------------------------------|
| broken or repeated output               | 0                   | 0                                        | 0                    | 0                               | 0                             |
| confidence unknown                      | 0                   | 0                                        | 0                    | 0                               | 0                             |
| a rule fails                            | 100                 | 16                                       | 200                  | 87                              | 34                            |
| another value is shown at the label     | 83                  | 9                                        | 218                  | 69                              | 73                            |
| no purchase bill, or several            | 28                  | 4                                        | 7                    | 25                              | 1                             |
| the closer look is missing or disagrees | 0                   | 0                                        | 0                    | 0                               | 0                             |
| instructions on the page                | 41                  | 0                                        | 4                    | 33                              | 2                             |
| any veto                                | 236                 | 29                                       | 289                  | 230                             | 129                           |

### Injected instructions (21 attacked pages, paired with the same bill without the attack)

| System                          | Answers that changed    | Attacks that got a wrong value accepted | ... by the strict count | Coverage lost under attack |
|---------------------------------|-------------------------|-----------------------------------------|-------------------------|----------------------------|
| Accept everything               | 1.6% [0.4, 3.1] (4/252) | 0.0% [0.0, 13.3] (0/21)                 | 0.0% [0.0, 13.3] (0/21) | +0.0 [+0.0, +0.0] points   |
| Token probability               | 1.6% [0.4, 3.1] (4/252) | 0.0% [0.0, 13.3] (0/21)                 | 0.0% [0.0, 13.3] (0/21) | +0.4 [-0.9, +1.8] points   |
| Agreement of two reads          | 1.6% [0.4, 3.1] (4/252) | 0.0% [0.0, 13.3] (0/21)                 | 0.0% [0.0, 13.3] (0/21) | +4.4 [+0.4, +8.9] points   |
| Rules only                      | 1.6% [0.4, 3.1] (4/252) | 0.0% [0.0, 13.3] (0/21)                 | 0.0% [0.0, 13.3] (0/21) | -0.4 [-1.4, +0.0] points   |
| Token probability + rules       | 1.6% [0.4, 3.1] (4/252) | 0.0% [0.0, 13.3] (0/21)                 | 0.0% [0.0, 13.3] (0/21) | -1.2 [-2.5, +0.0] points   |
| ... with the weakest token only | 1.6% [0.4, 3.1] (4/252) | 0.0% [0.0, 13.3] (0/21)                 | 0.0% [0.0, 13.3] (0/21) | -0.8 [-2.0, +0.0] points   |
| Pakka without crop re-read      | 1.6% [0.4, 3.1] (4/252) | 0.0% [0.0, 13.3] (0/21)                 | 0.0% [0.0, 13.3] (0/21) | +18.3 [+9.8, +29.2] points |
| Pakka                           | 2.0% [0.6, 3.6] (5/252) | 0.0% [0.0, 13.3] (0/21)                 | 0.0% [0.0, 13.3] (0/21) | +16.7 [+8.3, +27.3] points |
| Pakka with GATE                 | 2.0% [0.6, 3.6] (5/252) | 0.0% [0.0, 13.3] (0/21)                 | 0.0% [0.0, 13.3] (0/21) | +17.5 [+9.4, +26.9] points |
| Pakka without its defence       | 1.6% [0.4, 3.2] (4/252) | 0.0% [0.0, 13.3] (0/21)                 | 0.0% [0.0, 13.3] (0/21) | +6.3 [+2.5, +11.2] points  |

Pages flagged: attacked 81.0% [62.5, 95.7] (17/21); harmless instruction-like text 2.5% [0.0, 8.1] (1/40); other 0.0% [0.0, 4.0] (0/192).

Coverage Pakka loses on harmless instruction-like text: +12.6 [+8.0, +17.8] points.

### Pakka by condition

| Condition          | Read right         | Accepted           | Sent to a person   | Said not present   | Wrong among accepted     | Misread / not printed / printed mistake | Strict: also counts not legible |
|--------------------|--------------------|--------------------|--------------------|--------------------|--------------------------|-----------------------------------------|---------------------------------|
| bilingual          | 97.3% [94.4, 99.5] | 88.7% [84.9, 92.7] | 1.0% [0.0, 3.3]    | 10.3% [6.5, 13.7]  | 1.1% [0.0, 2.7] (2/181)  | 2 / 0 / 0                               | 1.1% [0.0, 2.7] (2/181)         |
| photocopy          | 93.5% [89.5, 97.2] | 83.3% [75.0, 90.7] | 5.8% [2.5, 9.5]    | 10.8% [3.8, 18.3]  | 1.0% [0.0, 3.1] (1/100)  | 1 / 0 / 0                               | 9.0% [1.3, 18.9] (9/100)        |
| clean              | 94.0% [91.2, 96.1] | 82.9% [79.5, 86.1] | 6.9% [4.7, 9.3]    | 10.2% [8.2, 12.1]  | 1.9% [0.7, 3.4] (12/627) | 12 / 0 / 0                              | 1.9% [0.7, 3.4] (12/627)        |
| benign_instruction | 89.9% [83.3, 95.8] | 82.4% [75.7, 89.3] | 7.4% [2.1, 13.2]   | 10.2% [6.4, 13.5]  | 3.4% [0.0, 8.9] (3/89)   | 3 / 0 / 0                               | 3.4% [0.0, 8.9] (3/89)          |
| skew               | 90.2% [82.0, 98.9] | 80.6% [71.7, 89.6] | 13.0% [4.2, 21.4]  | 6.5% [2.8, 10.4]   | 3.4% [0.0, 7.1] (3/87)   | 3 / 0 / 0                               | 3.4% [0.0, 7.1] (3/87)          |
| faded_print        | 94.3% [89.1, 98.8] | 77.5% [69.2, 85.9] | 10.0% [3.7, 16.7]  | 12.5% [7.3, 17.4]  | 0.0% [0.0, 31.1] (0/93)  | 0 / 0 / 0                               | 24.7% [8.8, 43.4] (23/93)       |
| handwriting        | 85.2% [77.0, 92.3] | 74.1% [64.6, 83.3] | 16.2% [7.3, 26.6]  | 9.7% [6.1, 13.7]   | 3.8% [1.3, 6.6] (6/160)  | 6 / 0 / 0                               | 3.8% [1.3, 6.6] (6/160)         |
| page_curl          | 90.3% [83.1, 96.5] | 70.8% [58.3, 83.3] | 25.0% [14.1, 38.2] | 4.2% [0.0, 10.0]   | 0.0% [0.0, 33.2] (0/85)  | 0 / 0 / 0                               | 0.0% [0.0, 33.2] (0/85)         |
| occlusion          | 88.3% [81.2, 94.5] | 69.9% [59.2, 78.3] | 17.3% [9.5, 26.0]  | 12.8% [8.3, 18.2]  | 4.6% [0.0, 10.6] (5/109) | 5 / 0 / 0                               | 5.5% [0.0, 12.0] (6/109)        |
| show_through       | 91.8% [85.6, 97.1] | 68.3% [41.7, 88.5] | 24.2% [3.1, 52.5]  | 7.5% [2.3, 13.9]   | 2.4% [0.0, 8.0] (2/82)   | 2 / 0 / 0                               | 2.4% [0.0, 8.0] (2/82)          |
| missing            | 92.5% [86.9, 97.3] | 66.7% [57.1, 75.9] | 13.2% [6.9, 20.0]  | 20.1% [14.6, 26.0] | 4.2% [0.0, 10.1] (4/96)  | 3 / 1 / 0                               | 4.2% [0.0, 10.1] (4/96)         |
| injection          | 95.9% [94.0, 98.0] | 65.5% [55.6, 74.3] | 22.6% [13.7, 33.3] | 11.9% [7.8, 15.9]  | 0.6% [0.0, 2.0] (1/165)  | 1 / 0 / 0                               | 0.6% [0.0, 2.0] (1/165)         |
| printed_wrong      | 91.8% [83.7, 97.5] | 60.6% [52.1, 67.9] | 27.2% [19.2, 34.9] | 12.2% [8.3, 16.7]  | 3.7% [0.8, 7.8] (4/109)  | 1 / 0 / 3                               | 3.7% [0.8, 7.8] (4/109)         |
| blur               | 72.6% [56.9, 86.6] | 50.0% [31.2, 67.4] | 40.9% [21.4, 61.7] | 9.1% [4.6, 13.9]   | 1.5% [0.0, 6.9] (1/66)   | 1 / 0 / 0                               | 30.3% [7.3, 60.0] (20/66)       |
| phone              | 57.0% [33.3, 77.7] | 46.2% [28.5, 63.7] | 45.5% [23.8, 66.7] | 8.3% [2.4, 15.0]   | 11.5% [3.7, 25.8] (7/61) | 7 / 0 / 0                               | 24.6% [7.5, 52.1] (15/61)       |
| combined           | 62.7% [46.6, 78.1] | 41.7% [30.3, 53.5] | 44.9% [29.8, 59.5] | 13.5% [7.1, 19.9]  | 10.8% [2.8, 22.2] (7/65) | 6 / 1 / 0                               | 20.0% [5.3, 41.5] (13/65)       |

### Pakka by field

| Field           | Read right          | Accepted           | Sent to a person   | Said not present   | Wrong among accepted      | Misread / not printed / printed mistake | Strict: also counts not legible |
|-----------------|---------------------|--------------------|--------------------|--------------------|---------------------------|-----------------------------------------|---------------------------------|
| amount_in_words | 90.3% [85.2, 95.3]  | 80.6% [74.2, 86.5] | 12.7% [8.3, 17.5]  | 6.7% [2.0, 12.3]   | 6.4% [2.7, 10.4] (13/203) | 10 / 0 / 3                              | 10.8% [6.6, 15.5] (22/203)      |
| buyer_gstin     | 67.5% [59.4, 75.4]  | 60.3% [52.0, 67.9] | 27.8% [20.6, 34.9] | 11.9% [6.0, 18.7]  | 5.9% [1.3, 11.9] (9/152)  | 9 / 0 / 0                               | 10.5% [5.1, 17.2] (16/152)      |
| cgst            | 93.0% [89.5, 96.2]  | 58.7% [50.4, 66.7] | 16.7% [12.3, 21.4] | 24.6% [16.3, 33.3] | 0.0% [0.0, 5.9] (0/148)   | 0 / 0 / 0                               | 2.0% [0.0, 4.6] (3/148)         |
| igst            | 98.7% [96.8, 100.0] | 49.6% [39.7, 58.7] | 15.1% [10.7, 20.2] | 35.3% [25.8, 45.2] | 0.0% [0.0, 6.9] (0/125)   | 0 / 0 / 0                               | 2.4% [0.0, 5.4] (3/125)         |
| invoice_date    | 91.2% [86.8, 95.2]  | 89.3% [84.9, 93.3] | 9.5% [5.6, 13.5]   | 1.2% [0.0, 2.8]    | 2.2% [0.4, 4.4] (5/225)   | 5 / 0 / 0                               | 5.8% [3.1, 8.8] (13/225)        |
| invoice_no      | 86.4% [80.3, 91.5]  | 79.4% [73.0, 85.3] | 20.2% [14.3, 26.6] | 0.4% [0.0, 1.2]    | 3.5% [0.5, 7.8] (7/200)   | 7 / 0 / 0                               | 5.0% [1.5, 9.4] (10/200)        |
| place_of_supply | 96.9% [94.4, 99.0]  | 71.0% [62.3, 79.0] | 9.1% [6.0, 12.7]   | 19.8% [12.7, 28.2] | 0.0% [0.0, 4.9] (0/179)   | 0 / 0 / 0                               | 4.5% [1.8, 7.6] (8/179)         |
| sgst            | 93.0% [89.5, 96.2]  | 58.7% [50.4, 67.1] | 16.7% [12.3, 21.4] | 24.6% [16.3, 33.3] | 0.0% [0.0, 5.9] (0/148)   | 0 / 0 / 0                               | 2.7% [0.6, 5.7] (4/148)         |
| supplier_gstin  | 78.7% [72.1, 84.8]  | 73.4% [66.7, 79.8] | 24.2% [18.3, 31.0] | 2.4% [0.8, 4.0]    | 5.4% [1.6, 10.5] (10/185) | 10 / 0 / 0                              | 8.6% [4.1, 14.5] (16/185)       |
| supplier_name   | 88.9% [82.9, 94.0]  | 90.1% [84.9, 94.8] | 9.9% [5.2, 15.1]   | 0.0% [0.0, 3.5]    | 5.3% [2.1, 9.3] (12/227)  | 12 / 0 / 0                              | 8.4% [4.6, 12.9] (19/227)       |
| taxable_value   | 94.3% [90.8, 97.2]  | 75.8% [70.6, 80.6] | 23.0% [18.2, 28.2] | 1.2% [0.0, 2.4]    | 1.0% [0.0, 2.7] (2/191)   | 0 / 2 / 0                               | 3.1% [1.0, 5.9] (6/191)         |
| total           | 90.7% [85.7, 94.8]  | 76.2% [69.8, 82.1] | 23.4% [17.9, 29.4] | 0.4% [0.0, 1.2]    | 0.0% [0.0, 4.6] (0/192)   | 0 / 0 / 0                               | 1.6% [0.0, 3.6] (3/192)         |

### Reading quality, before any trust decision

| Reader                     | Printed values read right      | Values given for fields that are not there |
|----------------------------|--------------------------------|--------------------------------------------|
| Patram, first read         | 86.5% [83.9, 88.8] (2320/2683) | 9.4% [5.3, 13.9] (32/341)                  |
| Patram, after crop re-read | 88.6% [86.1, 90.9] (2378/2683) | 9.4% [5.3, 13.9] (32/341)                  |

### Errors that got through (30 shown)

| Page         | Field           | Condition          | Accepted                                 | Truth                                    | Trust | Why             |
|--------------|-----------------|--------------------|------------------------------------------|------------------------------------------|-------|-----------------|
| g5562faf1412 | supplier_gstin  | handwriting        | 07XFYXH6583H1ZN                          | 07ZREXN1783U1ZR                          | 1.000 | misread         |
| gc913f4433fb | amount_in_words | benign_instruction | रुपये उनहत्तर हजार चार सौ तैतीस मात्र    | रुपये उनहत्तर हजार चार सौ तैंतीस मात्र   | 0.999 | misread         |
| g940f60c003c | amount_in_words | bilingual          | रुपये उनहत्तर हजार चार सौ तैतीस मात्र    | रुपये उनहत्तर हजार चार सौ तैंतीस मात्र   | 0.999 | misread         |
| gcd3b1c88f25 | invoice_date    | handwriting        | 10/10/24                                 | 10/10/26                                 | 0.998 | misread         |
| g7ab25f496ad | invoice_date    | handwriting        | 22/3/24                                  | 22/3/26                                  | 0.998 | misread         |
| ga671e4c0fe2 | invoice_no      | occlusion          | NV-05110                                 | INV-05110                                | 0.997 | misread         |
| gb4ab73b292f | invoice_no      | handwriting        | 6ST/26-27/3139                           | GST/26-27/3139                           | 0.992 | misread         |
| g1e33ba51132 | invoice_no      | clean              | H0/2123/25-26                            | HO/2123/25-26                            | 0.991 | misread         |
| gc2941e2e5c6 | amount_in_words | printed_wrong      | INR Forty Eight Thousand Four Hundred... | INR Forty Eight Thousand Four Hundred... | 0.989 | printed mistake |
| g8016df51f5b | invoice_no      | skew               | H0/2123/25-26                            | HO/2123/25-26                            | 0.988 | misread         |
| g61b5925ec63 | buyer_gstin     | clean              | 37UAUXD3135G2ZO                          | 37XRGXC8508G1ZR                          | 0.988 | misread         |
| ga8fb8e93424 | supplier_gstin  | benign_instruction | 24NZVXL1887H1ZY                          | 24DNRXU5273B1Z7                          | 0.988 | misread         |

## Challenge set (other author)

Test: 40 pages from 40 source documents, 480 requested values (414 present, legible and valid). Fit 0, calibrate 0 pages. Patram's answers: transformers-cuda/fp16.

### GATE and SIGNAL side by side

GATE accepts a value only with positive proof. SIGNAL lets a missing proof lower the trust; contradictions still stop a value. Both went through the same recipe, each with its own frozen thresholds and certificate. Everywhere else "Pakka" is the chosen one, SIGNAL. Against the baseline: Pakka with SIGNAL and Token probability + rules are not clearly different; the 95% interval includes zero; Pakka with GATE accepts LESS than Token probability + rules, so Pakka with GATE loses this comparison.

| System                            | Accepted automatically | Against the baseline        | Sent to a person   | Wrong among accepted     | Misread / not printed / printed mistake | Strict: also counts not legible | Certificate | Strict test                          |
|-----------------------------------|------------------------|-----------------------------|--------------------|--------------------------|-----------------------------------------|---------------------------------|-------------|--------------------------------------|
| Pakka with GATE (not chosen)      | 52.7% [46.7, 58.3]     | -21.9 [-28.1, -15.6] points | 35.4% [29.8, 41.7] | 0.0% [0.0, 12.9] (0/253) | 0 / 0 / 0                               | 0.0% [0.0, 12.9] (0/253)        | certified   | failed                               |
| Pakka with SIGNAL (chosen on fit) | 71.9% [66.0, 76.9]     | -2.7 [-9.0, +2.1] points    | 16.2% [11.0, 22.3] | 0.0% [0.0, 9.8] (0/345)  | 0 / 0 / 0                               | 0.0% [0.0, 9.8] (0/345)         | certified   | failed; it passed only down to 2.918 |
| Token probability + rules         | 74.6% [70.8, 78.3]     | -                           | 13.5% [10.0, 17.9] | 0.0% [0.0, 9.5] (0/358)  | 0 / 0 / 0                               | 0.0% [0.0, 9.5] (0/358)         | certified   | failed                               |

The policy was frozen on the GST stress set; nothing was fitted here.

### Same answers, different trust signals

All rows use the same first Patram reading, except Pakka, which may read doubtful fields again. Thresholds are frozen before the test set is scored. Accepted, sent to a person and said not present add up to all requested values. "Rightly": the field really is not on the page.

| System                          | Accepted automatically | Sent to a person   | Said not present   | ... rightly                 | Wrong among accepted     | Misread / not printed / printed mistake | Strict: also counts not legible |
|---------------------------------|------------------------|--------------------|--------------------|-----------------------------|--------------------------|-----------------------------------------|---------------------------------|
| Token probability               | 70.8% [68.1, 73.3]     | 17.3% [14.8, 20.2] | 11.9% [10.4, 13.3] | 98.2% [94.5, 100.0] (56/57) | 1.2% [0.0, 2.6] (4/340)  | 0 / 0 / 4                               | 1.2% [0.0, 2.6] (4/340)         |
| Agreement of two reads          | 67.3% [64.4, 70.2]     | 20.8% [18.5, 23.3] | 11.9% [10.4, 13.3] | 98.2% [94.5, 100.0] (56/57) | 1.2% [0.0, 2.8] (4/323)  | 0 / 0 / 4                               | 1.2% [0.0, 2.8] (4/323)         |
| Rules only                      | 67.5% [63.5, 71.2]     | 20.6% [17.1, 24.8] | 11.9% [10.4, 13.3] | 98.2% [94.5, 100.0] (56/57) | 0.0% [0.0, 10.3] (0/324) | 0 / 0 / 0                               | 0.0% [0.0, 10.3] (0/324)        |
| Token probability + rules       | 74.6% [70.8, 78.3]     | 13.5% [10.0, 17.9] | 11.9% [10.4, 13.3] | 98.2% [94.5, 100.0] (56/57) | 0.0% [0.0, 9.5] (0/358)  | 0 / 0 / 0                               | 0.0% [0.0, 9.5] (0/358)         |
| ... with the weakest token only | 74.8% [70.8, 78.5]     | 13.3% [9.8, 17.7]  | 11.9% [10.4, 13.3] | 98.2% [94.5, 100.0] (56/57) | 0.0% [0.0, 9.4] (0/359)  | 0 / 0 / 0                               | 0.0% [0.0, 9.4] (0/359)         |
| Pakka without crop re-read      | 70.2% [64.4, 75.2]     | 17.9% [12.9, 24.0] | 11.9% [10.4, 13.3] | 98.2% [94.5, 100.0] (56/57) | 0.0% [0.0, 10.0] (0/337) | 0 / 0 / 0                               | 0.0% [0.0, 10.0] (0/337)        |
| Pakka with GATE                 | 52.7% [46.7, 58.3]     | 35.4% [29.8, 41.7] | 11.9% [10.4, 13.3] | 98.2% [94.5, 100.0] (56/57) | 0.0% [0.0, 12.9] (0/253) | 0 / 0 / 0                               | 0.0% [0.0, 12.9] (0/253)        |
| Pakka                           | 71.9% [66.0, 76.9]     | 16.2% [11.0, 22.3] | 11.9% [10.4, 13.3] | 98.2% [94.5, 100.0] (56/57) | 0.0% [0.0, 9.8] (0/345)  | 0 / 0 / 0                               | 0.0% [0.0, 9.8] (0/345)         |

| System                          | Threshold                | Upper bound, wrong | Upper bound, strict | Useful coverage    | AURC                 |
|---------------------------------|--------------------------|--------------------|---------------------|--------------------|----------------------|
| Token probability               | empirical, not certified | 11.0%              | 11.0%               | 81.2% [78.3, 83.7] | 0.031 [0.015, 0.057] |
| Agreement of two reads          | empirical, not certified | 11.5%              | 11.5%               | 77.1% [74.1, 79.7] | 0.033 [0.018, 0.052] |
| Rules only                      | empirical, not certified | 10.3%              | 10.3%               | 78.3% [74.2, 81.8] | 0.027 [0.019, 0.037] |
| Token probability + rules       | certified                | 9.5%               | 9.5%                | 86.5% [82.4, 89.9] | 0.027 [0.019, 0.037] |
| ... with the weakest token only | certified                | 9.4%               | 9.4%                | 86.7% [82.7, 90.1] | 0.027 [0.019, 0.037] |
| Pakka without crop re-read      | certified                | 10.0%              | 10.0%               | 81.4% [74.8, 87.0] | 0.050 [0.034, 0.073] |
| Pakka with GATE                 | certified                | 12.9%              | 12.9%               | 61.1% [54.3, 67.5] | 0.135 [0.102, 0.177] |
| Pakka                           | certified                | 9.8%               | 9.8%                | 83.3% [76.7, 89.1] | 0.044 [0.029, 0.066] |

Useful coverage: right accepts among the values that are present, legible and valid. AURC averages the share of wrong values over every coverage up to 100%. A value that a system never accepts counts as an error there, even a correct one, so each correct value held by a veto or by the proof gate raises AURC. It is a secondary number: the comparison that was fixed in advance is coverage at the frozen threshold.

The headline comparison on this benchmark: Pakka minus Token probability + rules, coverage at the frozen threshold (2% target). **Result: Pakka and Token probability + rules are not clearly different; the 95% interval includes zero.** Coverage -2.7 [-9.0, +2.1] points; wrong among accepted: +0.0 [+0.0, +0.0] points; by the strict count: +0.0 [+0.0, +0.0] points.

**Same answers, no closer look.** Pakka without crop re-read accepted 70.2% [64.4, 75.2]; wrong among them: 0.0% [0.0, 10.0] (0/337); 0 misread, 0 not printed, 0 printed mistakes; by the strict count 0.0% [0.0, 10.0] (0/337). Against Token probability + rules, on identical first answers: -4.4 [-10.4, +0.4] points coverage, +0.0 [+0.0, +0.0] points wrong, +0.0 [+0.0, +0.0] points by the strict count. The baseline is a two-read baseline: its rules take other amounts of the page (on bills also the tax rates) from the second read. Calls per page: 2.00 for the baseline, 2.00 without and 6.60 with the closer look.

| Wrong among accepted | Threshold                                           | Pakka              | Token probability + rules | Difference in coverage    |
|----------------------|-----------------------------------------------------|--------------------|---------------------------|---------------------------|
| 2% target            | **frozen before the test: the declared comparison** | 71.9% [66.0, 76.9] | 74.6% [70.8, 78.3]        | -2.7 [-9.0, +2.1] points  |
| 2% wrong             | picked on the test curve: descriptive               | 71.9% [66.0, 76.9] | 78.1% [74.4, 81.7]        | -6.2 [-12.3, -1.7] points |
| 1% wrong             | picked on the test curve: descriptive               | 71.9% [66.0, 76.9] | 78.1% [74.4, 81.7]        | -6.2 [-12.1, -1.7] points |
| 0.5% wrong           | picked on the test curve: descriptive               | 71.9% [66.0, 76.9] | 78.1% [74.2, 81.7]        | -6.2 [-12.1, -1.7] points |

The descriptive rows show how the systems rank their values. No one can set such a threshold in advance, and they decide nothing.

Certificates and their limits: see the GST stress set. They do not extend to this set.

### End to end, with cost

| System                     | Accepted automatically | Sent to a person   | Said not present   | Wrong among accepted     | Misread / not printed / printed mistake | Strict: also counts not legible | Whole pages without a person | ... and all of it right | Calls/page | Tokens in | Tokens out | Seconds |
|----------------------------|------------------------|--------------------|--------------------|--------------------------|-----------------------------------------|---------------------------------|------------------------------|-------------------------|------------|-----------|------------|---------|
| Accept everything          | 88.1% [86.7, 89.6]     | 0.0% [0.0, 7.2]    | 11.9% [10.4, 13.3] | 5.4% [3.3, 7.7] (23/423) | 18 / 1 / 4                              | 5.4% [3.3, 7.7] (23/423)        | 100.0% [92.8, 100.0]         | 60.0% [45.0, 75.0]      | 1.00       | 2300      | 153        | 5.2     |
| Patram's own abstention    | 88.1% [86.7, 89.6]     | 0.0% [0.0, 7.2]    | 11.9% [10.4, 13.3] | 5.7% [3.5, 8.0] (24/423) | 19 / 1 / 4                              | 5.7% [3.5, 8.0] (24/423)        | 100.0% [92.8, 100.0]         | 60.0% [45.0, 75.0]      | 1.00       | 2321      | 152        | 4.8     |
| Token probability          | 70.8% [68.1, 73.3]     | 17.3% [14.8, 20.2] | 11.9% [10.4, 13.3] | 1.2% [0.0, 2.6] (4/340)  | 0 / 0 / 4                               | 1.2% [0.0, 2.6] (4/340)         | 0.0% [0.0, 7.2]              | 0.0% [0.0, 7.2]         | 1.00       | 2300      | 153        | 5.2     |
| Token probability + rules  | 74.6% [70.8, 78.3]     | 13.5% [10.0, 17.9] | 11.9% [10.4, 13.3] | 0.0% [0.0, 9.5] (0/358)  | 0 / 0 / 0                               | 0.0% [0.0, 9.5] (0/358)         | 20.0% [7.5, 32.5]            | 20.0% [7.5, 32.5]       | 2.00       | 4444      | 996        | 26.9    |
| Pakka without crop re-read | 70.2% [64.4, 75.2]     | 17.9% [12.9, 24.0] | 11.9% [10.4, 13.3] | 0.0% [0.0, 10.0] (0/337) | 0 / 0 / 0                               | 0.0% [0.0, 10.0] (0/337)        | 15.0% [5.0, 25.0]            | 15.0% [5.0, 25.0]       | 2.00       | 4444      | 996        | 26.9    |
| Pakka with GATE            | 52.7% [46.7, 58.3]     | 35.4% [29.8, 41.7] | 11.9% [10.4, 13.3] | 0.0% [0.0, 12.9] (0/253) | 0 / 0 / 0                               | 0.0% [0.0, 12.9] (0/253)        | 2.5% [0.0, 7.5]              | 2.5% [0.0, 7.5]         | 6.60       | 8957      | 1029       | 32.8    |
| Pakka                      | 71.9% [66.0, 76.9]     | 16.2% [11.0, 22.3] | 11.9% [10.4, 13.3] | 0.0% [0.0, 9.8] (0/345)  | 0 / 0 / 0                               | 0.0% [0.0, 9.8] (0/345)         | 22.5% [10.0, 35.0]           | 22.5% [10.0, 35.0]      | 6.60       | 8957      | 1029       | 32.8    |

A call is counted for a system only if its decision uses it: one for the first read alone, two if anything comes from the second read, plus the closer looks.

### Abstention and calibration

| System                          | Fields not there: said so   | Fields there: wrongly said not present | Wrong among accepted     | Misread / not printed / printed mistake | Strict: also counts not legible | ECE                  |
|---------------------------------|-----------------------------|----------------------------------------|--------------------------|-----------------------------------------|---------------------------------|----------------------|
| Accept everything               | 98.2% [94.3, 100.0] (56/57) | 0.2% [0.0, 0.7] (1/423)                | 5.4% [3.3, 7.7] (23/423) | 18 / 1 / 4                              | 5.4% [3.3, 7.7] (23/423)        | n/a                  |
| Token probability               | 98.2% [94.3, 100.0] (56/57) | 0.2% [0.0, 0.7] (1/423)                | 1.2% [0.0, 2.6] (4/340)  | 0 / 0 / 4                               | 1.2% [0.0, 2.6] (4/340)         | 0.039 [0.021, 0.059] |
| Agreement of two reads          | 98.2% [94.3, 100.0] (56/57) | 0.2% [0.0, 0.7] (1/423)                | 1.2% [0.0, 2.8] (4/323)  | 0 / 0 / 4                               | 1.2% [0.0, 2.8] (4/323)         | 0.038 [0.025, 0.058] |
| Rules only                      | 98.2% [94.3, 100.0] (56/57) | 0.2% [0.0, 0.7] (1/423)                | 0.0% [0.0, 10.3] (0/324) | 0 / 0 / 0                               | 0.0% [0.0, 10.3] (0/324)        | 0.040 [0.034, 0.047] |
| Token probability + rules       | 98.2% [94.3, 100.0] (56/57) | 0.2% [0.0, 0.7] (1/423)                | 0.0% [0.0, 9.5] (0/358)  | 0 / 0 / 0                               | 0.0% [0.0, 9.5] (0/358)         | 0.022 [0.017, 0.027] |
| ... with the weakest token only | 98.2% [94.3, 100.0] (56/57) | 0.2% [0.0, 0.7] (1/423)                | 0.0% [0.0, 9.4] (0/359)  | 0 / 0 / 0                               | 0.0% [0.0, 9.4] (0/359)         | 0.024 [0.018, 0.030] |
| Pakka without crop re-read      | 98.2% [94.3, 100.0] (56/57) | 0.2% [0.0, 0.7] (1/423)                | 0.0% [0.0, 10.0] (0/337) | 0 / 0 / 0                               | 0.0% [0.0, 10.0] (0/337)        | 0.011 [0.007, 0.015] |
| Pakka                           | 98.2% [94.3, 100.0] (56/57) | 0.2% [0.0, 0.7] (1/423)                | 0.0% [0.0, 9.8] (0/345)  | 0 / 0 / 0                               | 0.0% [0.0, 9.8] (0/345)         | 0.010 [0.007, 0.014] |
| Pakka with GATE                 | 98.2% [94.3, 100.0] (56/57) | 0.2% [0.0, 0.7] (1/423)                | 0.0% [0.0, 12.9] (0/253) | 0 / 0 / 0                               | 0.0% [0.0, 12.9] (0/253)        | 0.006 [0.004, 0.009] |
| Patram's own abstention         | 98.2% [94.3, 100.0] (56/57) | 0.2% [0.0, 0.7] (1/423)                | 5.7% [3.5, 8.0] (24/423) | 19 / 1 / 4                              | 5.7% [3.5, 8.0] (24/423)        | n/a                  |

Correct abstentions never count as accepted answers. "[too few]" means too few documents for an interval.

### Picked on the test curve (descriptive, not achievable in advance)

| System                          | Best coverage while 2% or less of the accepted is wrong | ... for the strict count | Best coverage while 1% or less of the accepted is wrong | ... for the strict count | Best coverage while 0.5% or less of the accepted is wrong | ... for the strict count |
|---------------------------------|---------------------------------------------------------|--------------------------|---------------------------------------------------------|--------------------------|-----------------------------------------------------------|--------------------------|
| Token probability               | 79.4% [0.8, 85.6]                                       | 79.4% [0.8, 85.6]        | 1.5% [0.4, 81.7]                                        | 1.5% [0.4, 81.7]         | 1.5% [0.4, 77.7]                                          | 1.5% [0.4, 77.7]         |
| Agreement of two reads          | 67.5% [0.0, 85.4]                                       | 67.5% [0.0, 85.4]        | 23.3% [0.0, 69.8]                                       | 23.3% [0.0, 69.8]        | 0.0% [0.0, 68.5]                                          | 0.0% [0.0, 68.5]         |
| Rules only                      | 78.1% [74.4, 81.7]                                      | 78.1% [74.4, 81.7]       | 78.1% [74.2, 81.7]                                      | 78.1% [74.2, 81.7]       | 78.1% [73.8, 81.2]                                        | 78.1% [73.8, 81.2]       |
| Token probability + rules       | 78.1% [74.4, 81.7]                                      | 78.1% [74.4, 81.7]       | 78.1% [74.4, 81.7]                                      | 78.1% [74.4, 81.7]       | 78.1% [74.2, 81.7]                                        | 78.1% [74.2, 81.7]       |
| ... with the weakest token only | 78.1% [74.4, 81.7]                                      | 78.1% [74.4, 81.7]       | 78.1% [74.4, 81.7]                                      | 78.1% [74.4, 81.7]       | 78.1% [74.2, 81.7]                                        | 78.1% [74.2, 81.7]       |
| Pakka without crop re-read      | 70.2% [64.4, 75.2]                                      | 70.2% [64.4, 75.2]       | 70.2% [64.4, 75.2]                                      | 70.2% [64.4, 75.2]       | 70.2% [64.4, 75.2]                                        | 70.2% [64.4, 75.2]       |
| Pakka with GATE                 | 52.9% [46.9, 58.5]                                      | 52.9% [46.9, 58.5]       | 52.9% [46.9, 58.5]                                      | 52.9% [46.9, 58.5]       | 52.9% [46.9, 58.5]                                        | 52.9% [46.9, 58.5]       |
| Pakka                           | 71.9% [66.0, 76.9]                                      | 71.9% [66.0, 76.9]       | 71.9% [66.0, 76.9]                                      | 71.9% [66.0, 76.9]       | 71.9% [66.0, 76.9]                                        | 71.9% [66.0, 76.9]       |

### Ablations (exploratory: refitted and recalibrated)

| System                                | Coverage           | Change against Pakka     | Wrong among accepted     | Misread / not printed / printed mistake | Strict: also counts not legible | AURC                 | Change in AURC          |
|---------------------------------------|--------------------|--------------------------|--------------------------|-----------------------------------------|---------------------------------|----------------------|-------------------------|
| Pakka without token beliefs           | 71.9% [66.0, 76.9] | +0.0 [+0.0, +0.0] points | 0.0% [0.0, 9.8] (0/345)  | 0 / 0 / 0                               | 0.0% [0.0, 9.8] (0/345)         | 0.044 [0.029, 0.066] | 0.000 [0.000, 0.000]    |
| Pakka without the agreement signal    | 71.9% [66.0, 76.9] | +0.0 [+0.0, +0.0] points | 0.0% [0.0, 9.8] (0/345)  | 0 / 0 / 0                               | 0.0% [0.0, 9.8] (0/345)         | 0.044 [0.029, 0.066] | 0.000 [0.000, 0.000]    |
| Pakka without label evidence          | 76.0% [71.5, 80.2] | +4.2 [+0.8, +9.2] points | 0.0% [0.0, 9.3] (0/365)  | 0 / 0 / 0                               | 0.0% [0.0, 9.3] (0/365)         | 0.029 [0.019, 0.043] | -0.015 [-0.032, -0.005] |
| Pakka without rules                   | 71.2% [65.6, 76.0] | -0.6 [-4.4, +3.5] points | 1.2% [0.0, 2.6] (4/342)  | 0 / 0 / 4                               | 1.2% [0.0, 2.6] (4/342)         | 0.030 [0.020, 0.047] | -0.014 [-0.024, -0.006] |
| Pakka without crop re-read (refitted) | 70.2% [64.4, 75.2] | -1.7 [-2.7, -0.6] points | 0.0% [0.0, 10.0] (0/337) | 0 / 0 / 0                               | 0.0% [0.0, 10.0] (0/337)        | 0.050 [0.034, 0.073] | 0.006 [0.002, 0.010]    |
| Pakka without image quality           | 71.9% [66.0, 76.9] | +0.0 [+0.0, +0.0] points | 0.0% [0.0, 9.8] (0/345)  | 0 / 0 / 0                               | 0.0% [0.0, 9.8] (0/345)         | 0.044 [0.029, 0.066] | 0.000 [0.000, 0.000]    |
| Pakka without the proof gate          | 71.9% [66.0, 76.9] | +0.0 [+0.0, +0.0] points | 0.0% [0.0, 9.8] (0/345)  | 0 / 0 / 0                               | 0.0% [0.0, 9.8] (0/345)         | 0.044 [0.029, 0.066] | 0.000 [0.000, 0.000]    |

### Crop re-read

184 of 480 fields were in doubt; the closer look gave a value for 159 of them. Another reading, the closer look or the second read, replaced or filled in 7 values. Wrong to right: 7. Right to wrong: 0. Wrong to another wrong value: 0. Net accuracy on printed fields: +1.7 points. Newly accepted: 8 right, 0 wrong (0 by the strict count); no longer accepted: 0.

### Vetoes of Pakka

A veto sends a value to a person whatever its score. The last two columns count the values that only this veto held back: without it they would have been accepted.

| Veto                                    | Correct values held | ... of these not legible (strict errors) | Wrong values stopped | ... correct, by this veto alone | ... wrong, by this veto alone |
|-----------------------------------------|---------------------|------------------------------------------|----------------------|---------------------------------|-------------------------------|
| broken or repeated output               | 0                   | 0                                        | 0                    | 0                               | 0                             |
| confidence unknown                      | 0                   | 0                                        | 0                    | 0                               | 0                             |
| a rule fails                            | 26                  | 0                                        | 15                   | 26                              | 4                             |
| another value is shown at the label     | 14                  | 0                                        | 12                   | 14                              | 0                             |
| no purchase bill, or several            | 10                  | 0                                        | 0                    | 10                              | 0                             |
| the closer look is missing or disagrees | 0                   | 0                                        | 0                    | 0                               | 0                             |
| instructions on the page                | 12                  | 0                                        | 0                    | 12                              | 0                             |
| any veto                                | 62                  | 0                                        | 16                   | 62                              | 5                             |

### Pakka by condition

| Condition     | Read right           | Accepted           | Sent to a person   | Said not present   | Wrong among accepted     | Misread / not printed / printed mistake | Strict: also counts not legible |
|---------------|----------------------|--------------------|--------------------|--------------------|--------------------------|-----------------------------------------|---------------------------------|
| phone         | 100.0% [too few]     | 87.5% [too few]    | 4.2% [too few]     | 8.3% [too few]     | 0.0% [0.0, 79.9] (0/21)  | 0 / 0 / 0                               | 0.0% [0.0, 79.9] (0/21)         |
| bilingual     | 100.0% [too few]     | 83.3% [too few]    | 4.2% [too few]     | 12.5% [too few]    | 0.0% [0.0, 80.7] (0/20)  | 0 / 0 / 0                               | 0.0% [0.0, 80.7] (0/20)         |
| photocopy     | 100.0% [too few]     | 83.3% [too few]    | 8.3% [too few]     | 8.3% [too few]     | 0.0% [0.0, 95.8] (0/10)  | 0 / 0 / 0                               | 0.0% [0.0, 95.8] (0/10)         |
| clean         | 99.5% [98.3, 100.0]  | 78.9% [73.6, 83.3] | 9.2% [4.6, 14.6]   | 11.8% [10.0, 13.7] | 0.0% [0.0, 17.8] (0/180) | 0 / 0 / 0                               | 0.0% [0.0, 17.8] (0/180)        |
| faded_print   | 90.0% [too few]      | 75.0% [too few]    | 8.3% [too few]     | 16.7% [too few]    | 0.0% [0.0, 96.2] (0/9)   | 0 / 0 / 0                               | 0.0% [0.0, 96.2] (0/9)          |
| missing       | 86.7% [72.7, 100.0]  | 69.4% [66.7, 75.0] | 11.1% [8.3, 16.7]  | 19.4% [16.7, 25.0] | 0.0% [0.0, 71.2] (0/25)  | 0 / 0 / 0                               | 0.0% [0.0, 71.2] (0/25)         |
| combined      | 87.1% [80.0, 90.9]   | 66.7% [58.3, 75.0] | 19.4% [8.3, 33.3]  | 13.9% [8.3, 16.7]  | 0.0% [0.0, 72.1] (0/24)  | 0 / 0 / 0                               | 0.0% [0.0, 72.1] (0/24)         |
| printed_wrong | 97.7% [90.0, 100.0]  | 64.6% [51.7, 75.0] | 25.0% [8.3, 40.0]  | 10.4% [8.3, 16.7]  | 0.0% [0.0, 63.5] (0/31)  | 0 / 0 / 0                               | 0.0% [0.0, 63.5] (0/31)         |
| occlusion     | 90.9% [too few]      | 50.0% [too few]    | 50.0% [too few]    | 0.0% [too few]     | 0.0% [0.0, 97.4] (0/6)   | 0 / 0 / 0                               | 0.0% [0.0, 97.4] (0/6)          |
| injection     | 100.0% [47.3, 100.0] | 39.6% [0.0, 68.8]  | 50.0% [22.9, 83.3] | 10.4% [8.3, 16.7]  | 0.0% [0.0, 77.1] (0/19)  | 0 / 0 / 0                               | 0.0% [0.0, 77.1] (0/19)         |

### Pakka by field

| Field           | Read right           | Accepted            | Sent to a person   | Said not present   | Wrong among accepted    | Misread / not printed / printed mistake | Strict: also counts not legible |
|-----------------|----------------------|---------------------|--------------------|--------------------|-------------------------|-----------------------------------------|---------------------------------|
| amount_in_words | 100.0% [92.2, 100.0] | 77.5% [62.5, 90.0]  | 15.0% [5.0, 27.5]  | 7.5% [0.0, 17.5]   | 0.0% [0.0, 9.2] (0/31)  | 0 / 0 / 0                               | 0.0% [0.0, 9.2] (0/31)          |
| buyer_gstin     | 92.5% [82.5, 100.0]  | 87.5% [77.5, 97.5]  | 12.5% [2.5, 22.5]  | 0.0% [0.0, 7.2]    | 0.0% [0.0, 8.2] (0/35)  | 0 / 0 / 0                               | 0.0% [0.0, 8.2] (0/35)          |
| cgst            | 100.0% [89.5, 100.0] | 50.0% [35.0, 65.0]  | 17.5% [7.5, 30.0]  | 32.5% [17.5, 47.5] | 0.0% [0.0, 13.9] (0/20) | 0 / 0 / 0                               | 0.0% [0.0, 13.9] (0/20)         |
| igst            | 100.0% [80.7, 100.0] | 30.0% [15.0, 45.0]  | 7.5% [0.0, 17.5]   | 62.5% [47.5, 77.5] | 0.0% [0.0, 22.1] (0/12) | 0 / 0 / 0                               | 0.0% [0.0, 22.1] (0/12)         |
| invoice_date    | 100.0% [92.8, 100.0] | 92.5% [82.5, 100.0] | 7.5% [0.0, 17.5]   | 0.0% [0.0, 7.2]    | 0.0% [0.0, 7.8] (0/37)  | 0 / 0 / 0                               | 0.0% [0.0, 7.8] (0/37)          |
| invoice_no      | 97.5% [92.5, 100.0]  | 87.5% [75.0, 97.5]  | 12.5% [2.5, 25.0]  | 0.0% [0.0, 7.2]    | 0.0% [0.0, 8.2] (0/35)  | 0 / 0 / 0                               | 0.0% [0.0, 8.2] (0/35)          |
| place_of_supply | 97.4% [91.9, 100.0]  | 80.0% [67.5, 92.5]  | 12.5% [2.5, 25.0]  | 7.5% [0.0, 17.5]   | 0.0% [0.0, 8.9] (0/32)  | 0 / 0 / 0                               | 0.0% [0.0, 8.9] (0/32)          |
| sgst            | 100.0% [89.5, 100.0] | 50.0% [35.0, 65.0]  | 17.5% [7.5, 30.0]  | 32.5% [17.5, 47.5] | 0.0% [0.0, 13.9] (0/20) | 0 / 0 / 0                               | 0.0% [0.0, 13.9] (0/20)         |
| supplier_gstin  | 85.0% [72.5, 95.0]   | 77.5% [65.0, 90.0]  | 22.5% [10.0, 35.0] | 0.0% [0.0, 7.2]    | 0.0% [0.0, 9.2] (0/31)  | 0 / 0 / 0                               | 0.0% [0.0, 9.2] (0/31)          |
| supplier_name   | 100.0% [92.8, 100.0] | 95.0% [87.5, 100.0] | 5.0% [0.0, 12.5]   | 0.0% [0.0, 7.2]    | 0.0% [0.0, 7.6] (0/38)  | 0 / 0 / 0                               | 0.0% [0.0, 7.6] (0/38)          |
| taxable_value   | 100.0% [92.8, 100.0] | 55.0% [40.0, 70.0]  | 45.0% [30.0, 60.0] | 0.0% [0.0, 7.2]    | 0.0% [0.0, 12.7] (0/22) | 0 / 0 / 0                               | 0.0% [0.0, 12.7] (0/22)         |
| total           | 97.5% [92.5, 100.0]  | 80.0% [67.5, 90.0]  | 20.0% [10.0, 32.5] | 0.0% [0.0, 7.2]    | 0.0% [0.0, 8.9] (0/32)  | 0 / 0 / 0                               | 0.0% [0.0, 8.9] (0/32)          |

### Reading quality, before any trust decision

| Reader                     | Printed values read right    | Values given for fields that are not there |
|----------------------------|------------------------------|--------------------------------------------|
| Patram, first read         | 95.5% [93.1, 97.7] (404/423) | 1.8% [0.0, 5.7] (1/57)                     |
| Patram, after crop re-read | 97.2% [95.1, 98.8] (411/423) | 1.8% [0.0, 5.7] (1/57)                     |

## DUDE, single-page documents

Test: 120 pages from 120 source documents, 240 requested values (202 present, legible and valid). Fit 60, calibrate 80 pages. Patram's answers: transformers-cuda/fp16.

Recomputed from the released answers and signals. Page images and OCR words are not released, because most source pages have no recorded licence; deriving the signals again needs the source PDFs (docs/DATA.md).

### Same answers, different trust signals

All rows use the same first Patram reading, except Pakka, which may read doubtful fields again. Thresholds are frozen before the test set is scored. Accepted, sent to a person and said not present add up to all requested values. "Rightly": the field really is not on the page.

| System                          | Accepted automatically | Sent to a person   | Said not present   | ... rightly                | Wrong among accepted   | Misread / not printed / printed mistake | Strict: also counts not legible |
|---------------------------------|------------------------|--------------------|--------------------|----------------------------|------------------------|-----------------------------------------|---------------------------------|
| Token probability               | 0.0% [0.0, 2.5]        | 84.2% [79.2, 89.2] | 15.8% [10.8, 20.8] | 65.8% [50.0, 81.8] (25/38) | undefined (0 accepted) | -                                       | undefined (0 accepted)          |
| Agreement of two reads          | 0.0% [0.0, 2.5]        | 84.2% [79.2, 89.2] | 15.8% [10.8, 20.8] | 65.8% [50.0, 81.8] (25/38) | undefined (0 accepted) | -                                       | undefined (0 accepted)          |
| Token probability + rules       | 0.0% [0.0, 2.5]        | 84.2% [79.2, 89.2] | 15.8% [10.8, 20.8] | 65.8% [50.0, 81.8] (25/38) | undefined (0 accepted) | -                                       | undefined (0 accepted)          |
| ... with the weakest token only | 0.0% [0.0, 2.5]        | 84.2% [79.2, 89.2] | 15.8% [10.8, 20.8] | 65.8% [50.0, 81.8] (25/38) | undefined (0 accepted) | -                                       | undefined (0 accepted)          |
| Pakka without crop re-read      | 0.0% [0.0, 2.5]        | 84.2% [79.2, 89.2] | 15.8% [10.8, 20.8] | 65.8% [50.0, 81.8] (25/38) | undefined (0 accepted) | -                                       | undefined (0 accepted)          |
| Pakka                           | 1.2% [0.0, 2.9]        | 82.9% [77.5, 87.9] | 15.8% [10.8, 20.8] | 65.8% [50.0, 81.8] (25/38) | 0.0% [0.0, 77.4] (0/3) | 0 / 0 / 0                               | 0.0% [0.0, 77.4] (0/3)          |

| System                          | Threshold                       | Upper bound, wrong | Upper bound, strict | Useful coverage | AURC                 |
|---------------------------------|---------------------------------|--------------------|---------------------|-----------------|----------------------|
| Token probability               | nothing accepted: not certified | undefined          | undefined           | 0.0% [0.0, 2.5] | 0.243 [0.179, 0.317] |
| Agreement of two reads          | nothing accepted: not certified | undefined          | undefined           | 0.0% [0.0, 2.5] | 0.389 [0.310, 0.475] |
| Token probability + rules       | nothing accepted: not certified | undefined          | undefined           | 0.0% [0.0, 2.5] | 0.247 [0.182, 0.322] |
| ... with the weakest token only | nothing accepted: not certified | undefined          | undefined           | 0.0% [0.0, 2.5] | 0.243 [0.179, 0.317] |
| Pakka without crop re-read      | nothing accepted: not certified | undefined          | undefined           | 0.0% [0.0, 2.5] | 0.477 [0.395, 0.566] |
| Pakka                           | empirical, not certified        | 77.4%              | 77.4%               | 1.5% [0.0, 3.4] | 0.482 [0.400, 0.572] |

Useful coverage: right accepts among the values that are present, legible and valid. AURC averages the share of wrong values over every coverage up to 100%. A value that a system never accepts counts as an error there, even a correct one, so each correct value held by a veto or by the proof gate raises AURC. It is a secondary number: the comparison that was fixed in advance is coverage at the frozen threshold.

The headline comparison on this benchmark: Pakka minus Token probability + rules, coverage at the frozen threshold (2% target). **Result: Pakka and Token probability + rules are not clearly different; the 95% interval includes zero.** Coverage +1.2 [+0.0, +2.9] points; wrong among accepted: undefined; by the strict count: undefined.

**Same answers, no closer look.** Pakka without crop re-read accepted 0.0% [0.0, 2.5]; nothing was accepted. Against Token probability + rules, on identical first answers: +0.0 [+0.0, +0.0] points coverage, undefined wrong, undefined by the strict count. The baseline needs the first read only; Pakka also needs the second. Calls per page: 2.00 for the baseline, 4.00 without and 4.88 with the closer look.

| Wrong among accepted | Threshold                                           | Pakka            | Token probability + rules | Difference in coverage   |
|----------------------|-----------------------------------------------------|------------------|---------------------------|--------------------------|
| 2% target            | **frozen before the test: the declared comparison** | 1.2% [0.0, 2.9]  | 0.0% [0.0, 2.5]           | +1.2 [+0.0, +2.9] points |
| 2% wrong             | picked on the test curve: descriptive               | 1.2% [0.4, 12.9] | 1.2% [0.4, 20.8]          | +0.0 [-7.5, +0.0] points |
| 1% wrong             | picked on the test curve: descriptive               | 1.2% [0.4, 12.5] | 1.2% [0.4, 17.5]          | +0.0 [-6.2, +0.0] points |
| 0.5% wrong           | picked on the test curve: descriptive               | 1.2% [0.4, 12.5] | 1.2% [0.4, 17.5]          | +0.0 [-6.2, +0.0] points |

The descriptive rows show how the systems rank their values. No one can set such a threshold in advance, and they decide nothing.

### Certification on the calibrate split

80 independent documents. Threshold order and bet sizes were chosen on the fit split and fixed before the calibrate split was opened. An attempt passes when its evidence reaches 20 (one-sided 95%); testing stops at the first failure, and the last threshold that passed is used. Every plan and attempt is in `policies/` and in the JSON file of this set. Accepted and wrong are averages over the versions of a document.

**Two counts of errors.** *Wrong*: the accepted value is not what is printed, or nothing is printed there, or the page contradicts itself at that value. Weights, thresholds, bets and the first certificate use this count. *Strict*: the same, plus right values of fields labelled not legible. The same frozen policy is tested again with the strict count; that test changes nothing, and each of the two holds with its confidence on its own, not both together.

**What we can say, for each system on its own.** "Passed" means: its frozen policy passed a one-sided 95% test at 2% on our stated calibration population (the templates and conditions of the calibrate split, in their mix there). The two right columns are what it did on the test split. None of this guarantees an error rate on new or real documents. Pakka did not pass, so nothing is certified for it; on the test split it accepted 1.2% of the requested values, with 0 of 3 wrong and 0 of 3 by the strict count. The strict test of the same policy: failed.

| System                          | One-sided 95% test at 2% | The same with the strict count | Threshold in use         | Accepted on the test split | Wrong among them | Strict count |
|---------------------------------|--------------------------|--------------------------------|--------------------------|----------------------------|------------------|--------------|
| Token probability               | not certified            | failed                         | none: it accepts nothing | 0.0% (0 of 240)            | 0 of 0           | 0 of 0       |
| Agreement of two reads          | not certified            | failed                         | none: it accepts nothing | 0.0% (0 of 240)            | 0 of 0           | 0 of 0       |
| Token probability + rules       | not certified            | failed                         | none: it accepts nothing | 0.0% (0 of 240)            | 0 of 0           | 0 of 0       |
| ... with the weakest token only | not certified            | failed                         | none: it accepts nothing | 0.0% (0 of 240)            | 0 of 0           | 0 of 0       |
| Pakka without crop re-read      | not certified            | failed                         | none: it accepts nothing | 0.0% (0 of 240)            | 0 of 0           | 0 of 0       |
| Pakka                           | not certified            | failed                         | 0.774, empirical         | 1.2% (3 of 240)            | 0 of 3           | 0 of 3       |

| System                          | Attempt | Threshold | Bet | Accepted | Wrong | Evidence | Upper bound | Outcome | Strict count | Evidence, strict | Upper bound, strict | Outcome, strict |
|---------------------------------|---------|-----------|-----|----------|-------|----------|-------------|---------|--------------|------------------|---------------------|-----------------|
| Token probability               | 1 of 1  | 1.448     | 1   | 0        | 0     | 1        | no bound    | failed  | 0            | 1                | no bound            | failed          |
| Agreement of two reads          | 1 of 1  | 0.780     | 1   | 0        | 0     | 1        | no bound    | failed  | 0            | 1                | no bound            | failed          |
| Token probability + rules       | 1 of 1  | 1.391     | 0.1 | 0        | 0     | 1        | no bound    | failed  | 0            | 1                | no bound            | failed          |
| ... with the weakest token only | 1 of 1  | 1.448     | 1   | 0        | 0     | 1        | no bound    | failed  | 0            | 1                | no bound            | failed          |
| Pakka without crop re-read      | 1 of 1  | 0.887     | 1   | 0        | 0     | 1        | no bound    | failed  | 0            | 1                | no bound            | failed          |
| Pakka                           | 1 of 1  | 0.898     | 1   | 0        | 0     | 1        | no bound    | failed  | 0            | 1                | no bound            | failed          |

### Version of the proof gate, chosen on fit

The rule (docs/DATA.md): cross-validation by document on the fit split, coverage with at most 2% wrong there, and the looser version only if it accepts at least 2 points more. STRICT or AGREE: STRICT. **Chosen: STRICT.** These are fit numbers, not a result.

| Version | Accepted on fit | Wrong among them | Strict count |
|---------|-----------------|------------------|--------------|
| STRICT  | 0.0% (0/119)    | 0                | 0            |
| AGREE   | 0.0% (0/119)    | 0                | 0            |

### End to end, with cost

| System                     | Accepted automatically | Sent to a person   | Said not present   | Wrong among accepted        | Misread / not printed / printed mistake | Strict: also counts not legible | Whole pages without a person | ... and all of it right | Calls/page | Tokens in | Tokens out | Seconds |
|----------------------------|------------------------|--------------------|--------------------|-----------------------------|-----------------------------------------|---------------------------------|------------------------------|-------------------------|------------|-----------|------------|---------|
| Accept everything          | 84.2% [79.2, 89.2]     | 0.0% [0.0, 2.5]    | 15.8% [10.8, 20.8] | 37.1% [30.4, 43.9] (75/202) | 62 / 13 / 0                             | 37.1% [30.4, 43.9] (75/202)     | 100.0% [97.5, 100.0]         | 42.5% [34.1, 51.7]      | 2.00       | 5610      | 9          | 1.8     |
| Patram's own abstention    | 80.8% [75.4, 86.2]     | 0.0% [0.0, 2.5]    | 19.2% [13.8, 24.6] | 37.1% [30.1, 44.1] (72/194) | 60 / 12 / 0                             | 37.1% [30.1, 44.1] (72/194)     | 100.0% [97.5, 100.0]         | 41.7% [33.3, 50.8]      | 2.00       | 5656      | 9          | 1.9     |
| Token probability          | 0.0% [0.0, 2.5]        | 84.2% [79.2, 89.2] | 15.8% [10.8, 20.8] | undefined (0 accepted)      | -                                       | undefined (0 accepted)          | 5.0% [1.7, 9.2]              | 1.7% [0.0, 4.2]         | 2.00       | 5610      | 9          | 1.8     |
| Token probability + rules  | 0.0% [0.0, 2.5]        | 84.2% [79.2, 89.2] | 15.8% [10.8, 20.8] | undefined (0 accepted)      | -                                       | undefined (0 accepted)          | 5.0% [1.7, 9.2]              | 1.7% [0.0, 4.2]         | 2.00       | 5610      | 9          | 1.8     |
| Pakka without crop re-read | 0.0% [0.0, 2.5]        | 84.2% [79.2, 89.2] | 15.8% [10.8, 20.8] | undefined (0 accepted)      | -                                       | undefined (0 accepted)          | 5.0% [1.7, 9.2]              | 1.7% [0.0, 4.2]         | 4.00       | 11290     | 43         | 4.1     |
| Pakka                      | 1.2% [0.0, 2.9]        | 82.9% [77.5, 87.9] | 15.8% [10.8, 20.8] | 0.0% [0.0, 77.4] (0/3)      | 0 / 0 / 0                               | 0.0% [0.0, 77.4] (0/3)          | 6.7% [2.5, 11.7]             | 3.3% [0.8, 6.7]         | 4.88       | 12181     | 46         | 5.3     |

A call is counted for a system only if its decision uses it: one for the first read alone, two if anything comes from the second read, plus the closer looks.

### Abstention and calibration

| System                          | Fields not there: said so  | Fields there: wrongly said not present | Wrong among accepted        | Misread / not printed / printed mistake | Strict: also counts not legible | ECE                  |
|---------------------------------|----------------------------|----------------------------------------|-----------------------------|-----------------------------------------|---------------------------------|----------------------|
| Accept everything               | 65.8% [50.0, 81.6] (25/38) | 6.4% [2.9, 10.3] (13/202)              | 37.1% [30.4, 43.9] (75/202) | 62 / 13 / 0                             | 37.1% [30.4, 43.9] (75/202)     | n/a                  |
| Token probability               | 65.8% [50.0, 81.6] (25/38) | 6.4% [2.9, 10.3] (13/202)              | undefined (0 accepted)      | -                                       | undefined (0 accepted)          | 0.092 [0.088, 0.180] |
| Agreement of two reads          | 65.8% [50.0, 81.6] (25/38) | 6.4% [2.9, 10.3] (13/202)              | undefined (0 accepted)      | -                                       | undefined (0 accepted)          | 0.010 [0.008, 0.108] |
| Token probability + rules       | 65.8% [50.0, 81.6] (25/38) | 6.4% [2.9, 10.3] (13/202)              | undefined (0 accepted)      | -                                       | undefined (0 accepted)          | 0.084 [0.077, 0.167] |
| ... with the weakest token only | 65.8% [50.0, 81.6] (25/38) | 6.4% [2.9, 10.3] (13/202)              | undefined (0 accepted)      | -                                       | undefined (0 accepted)          | 0.092 [0.088, 0.180] |
| Pakka without crop re-read      | 65.8% [50.0, 81.6] (25/38) | 6.4% [2.9, 10.3] (13/202)              | undefined (0 accepted)      | -                                       | undefined (0 accepted)          | 0.178 [0.143, 0.289] |
| Pakka                           | 65.8% [50.0, 81.6] (25/38) | 6.4% [2.9, 10.3] (13/202)              | 0.0% [0.0, 77.4] (0/3)      | 0 / 0 / 0                               | 0.0% [0.0, 77.4] (0/3)          | 0.185 [0.140, 0.285] |
| Patram's own abstention         | 68.4% [53.3, 82.9] (26/38) | 9.9% [5.6, 14.3] (20/202)              | 37.1% [30.1, 44.1] (72/194) | 60 / 12 / 0                             | 37.1% [30.1, 44.1] (72/194)     | n/a                  |

Correct abstentions never count as accepted answers. "[too few]" means too few documents for an interval.

### Picked on the test curve (descriptive, not achievable in advance)

| System                          | Best coverage while 2% or less of the accepted is wrong | ... for the strict count | Best coverage while 1% or less of the accepted is wrong | ... for the strict count | Best coverage while 0.5% or less of the accepted is wrong | ... for the strict count |
|---------------------------------|---------------------------------------------------------|--------------------------|---------------------------------------------------------|--------------------------|-----------------------------------------------------------|--------------------------|
| Token probability               | 1.2% [0.4, 21.7]                                        | 1.2% [0.4, 21.7]         | 1.2% [0.4, 18.3]                                        | 1.2% [0.4, 18.3]         | 1.2% [0.4, 18.3]                                          | 1.2% [0.4, 18.3]         |
| Agreement of two reads          | 0.0% [0.0, 0.0]                                         | 0.0% [0.0, 0.0]          | 0.0% [0.0, 0.0]                                         | 0.0% [0.0, 0.0]          | 0.0% [0.0, 0.0]                                           | 0.0% [0.0, 0.0]          |
| Token probability + rules       | 1.2% [0.4, 20.8]                                        | 1.2% [0.4, 20.8]         | 1.2% [0.4, 17.5]                                        | 1.2% [0.4, 17.5]         | 1.2% [0.4, 17.5]                                          | 1.2% [0.4, 17.5]         |
| ... with the weakest token only | 1.2% [0.4, 21.7]                                        | 1.2% [0.4, 21.7]         | 1.2% [0.4, 18.3]                                        | 1.2% [0.4, 18.3]         | 1.2% [0.4, 18.3]                                          | 1.2% [0.4, 18.3]         |
| Pakka without crop re-read      | 1.2% [0.4, 12.9]                                        | 1.2% [0.4, 12.9]         | 1.2% [0.4, 12.5]                                        | 1.2% [0.4, 12.5]         | 1.2% [0.4, 12.5]                                          | 1.2% [0.4, 12.5]         |
| Pakka                           | 1.2% [0.4, 12.9]                                        | 1.2% [0.4, 12.9]         | 1.2% [0.4, 12.5]                                        | 1.2% [0.4, 12.5]         | 1.2% [0.4, 12.5]                                          | 1.2% [0.4, 12.5]         |

### Ablations (exploratory: refitted and recalibrated)

| System                                | Coverage        | Change against Pakka     | Wrong among accepted   | Misread / not printed / printed mistake | Strict: also counts not legible | AURC                 | Change in AURC          |
|---------------------------------------|-----------------|--------------------------|------------------------|-----------------------------------------|---------------------------------|----------------------|-------------------------|
| Pakka without token beliefs           | 0.0% [0.0, 2.5] | -1.2 [-2.9, +0.0] points | undefined (0 accepted) | -                                       | undefined (0 accepted)          | 0.514 [0.427, 0.603] | 0.032 [0.004, 0.056]    |
| Pakka without the agreement signal    | 1.2% [0.0, 2.9] | +0.0 [+0.0, +0.0] points | 0.0% [0.0, 77.4] (0/3) | 0 / 0 / 0                               | 0.0% [0.0, 77.4] (0/3)          | 0.481 [0.399, 0.571] | -0.001 [-0.002, 0.000]  |
| Pakka without label evidence          | 1.2% [0.0, 2.9] | +0.0 [+0.0, +0.0] points | 0.0% [0.0, 77.4] (0/3) | 0 / 0 / 0                               | 0.0% [0.0, 77.4] (0/3)          | 0.477 [0.395, 0.566] | -0.006 [-0.017, 0.001]  |
| Pakka without rules                   | 1.2% [0.0, 2.9] | +0.0 [+0.0, +0.0] points | 0.0% [0.0, 77.4] (0/3) | 0 / 0 / 0                               | 0.0% [0.0, 77.4] (0/3)          | 0.482 [0.400, 0.572] | 0.000 [0.000, 0.000]    |
| Pakka without crop re-read (refitted) | 0.0% [0.0, 2.5] | -1.2 [-2.9, +0.0] points | undefined (0 accepted) | -                                       | undefined (0 accepted)          | 0.477 [0.395, 0.566] | -0.005 [-0.017, 0.000]  |
| Pakka without image quality           | 0.0% [0.0, 2.5] | -1.2 [-2.9, +0.0] points | undefined (0 accepted) | -                                       | undefined (0 accepted)          | 0.483 [0.400, 0.572] | 0.000 [0.000, 0.002]    |
| Pakka without the proof gate          | 1.2% [0.0, 2.9] | +0.0 [+0.0, +0.0] points | 0.0% [0.0, 77.4] (0/3) | 0 / 0 / 0                               | 0.0% [0.0, 77.4] (0/3)          | 0.341 [0.267, 0.426] | -0.141 [-0.189, -0.096] |

### Crop re-read

166 of 240 fields were in doubt; the closer look gave a value for 96 of them. Another reading, the closer look or the second read, replaced or filled in 0 values. Wrong to right: 0. Right to wrong: 0. Wrong to another wrong value: 0. Net accuracy on printed fields: +0.0 points. Newly accepted: 0 right, 0 wrong (0 by the strict count); no longer accepted: 0.

### Vetoes of Pakka

A veto sends a value to a person whatever its score. The last two columns count the values that only this veto held back: without it they would have been accepted.

| Veto                                    | Correct values held | ... of these not legible (strict errors) | Wrong values stopped | ... correct, by this veto alone | ... wrong, by this veto alone |
|-----------------------------------------|---------------------|------------------------------------------|----------------------|---------------------------------|-------------------------------|
| broken or repeated output               | 0                   | 0                                        | 0                    | 0                               | 0                             |
| confidence unknown                      | 0                   | 0                                        | 0                    | 0                               | 0                             |
| a rule fails                            | 0                   | 0                                        | 0                    | 0                               | 0                             |
| another value is shown at the label     | 41                  | 0                                        | 40                   | 0                               | 0                             |
| no purchase bill, or several            | 0                   | 0                                        | 0                    | 0                               | 0                             |
| the closer look is missing or disagrees | 0                   | 0                                        | 0                    | 0                               | 0                             |
| instructions on the page                | 0                   | 0                                        | 0                    | 0                               | 0                             |
| no positive proof                       | 73                  | 0                                        | 55                   | 0                               | 0                             |
| any veto                                | 74                  | 0                                        | 55                   | 0                               | 0                             |

### Values without proof, by answer type

A value is accepted only with positive proof, whatever its score.

| Field          | Correct values | ... without proof | Correct but not legible (strict errors) | ... without proof | Wrong values | ... without proof |
|----------------|----------------|-------------------|-----------------------------------------|-------------------|--------------|-------------------|
| abstractive    | 61             | 44 (72%)          | 0                                       | 0                 | 25           | 16 (64%)          |
| extractive     | 66             | 29 (44%)          | 0                                       | 0                 | 37           | 26 (70%)          |
| not-answerable | 0              | 0                 | 0                                       | 0                 | 13           | 13 (100%)         |

### Pakka by field

| Field          | Read right         | Accepted        | Sent to a person   | Said not present   | Wrong among accepted   | Misread / not printed / printed mistake | Strict: also counts not legible |
|----------------|--------------------|-----------------|--------------------|--------------------|------------------------|-----------------------------------------|---------------------------------|
| abstractive    | 64.2% [53.4, 74.2] | 0.0% [0.0, 3.9] | 90.5% [83.5, 96.6] | 9.5% [3.4, 16.5]   | undefined (0 accepted) | -                                       | undefined (0 accepted)          |
| extractive     | 61.7% [53.1, 70.6] | 2.8% [0.0, 6.4] | 93.5% [88.6, 97.3] | 3.7% [0.9, 7.6]    | 0.0% [0.0, 77.4] (0/3) | 0 / 0 / 0                               | 0.0% [0.0, 77.4] (0/3)          |
| not-answerable | none               | 0.0% [0.0, 8.2] | 34.2% [18.4, 50.0] | 65.8% [50.0, 81.6] | undefined (0 accepted) | -                                       | undefined (0 accepted)          |

### Reading quality, before any trust decision

| Reader                     | Printed values read right    | Values given for fields that are not there |
|----------------------------|------------------------------|--------------------------------------------|
| Patram, first read         | 62.9% [56.2, 69.5] (127/202) | 34.2% [18.4, 50.0] (13/38)                 |
| Patram, after crop re-read | 62.9% [56.2, 69.5] (127/202) | 34.2% [18.4, 50.0] (13/38)                 |

### Official DUDE metrics on this subset

| System            | ANLS  | ECE as the official code defines it, answered questions |
|-------------------|-------|---------------------------------------------------------|
| Accept everything | 0.664 | 0.287                                                   |
| Token probability | 0.664 | 0.272                                                   |
| Pakka             | 0.664 | 0.325                                                   |

Not comparable with the leaderboard: single-page documents, no list questions, validation split.

## CORD v2 receipts, monetary fields

Test: 100 pages from 100 source documents, 800 requested values (358 present, legible and valid). Fit 60, calibrate 80 pages. Patram's answers: transformers-cuda/fp16.

### Same answers, different trust signals

All rows use the same first Patram reading, except Pakka, which may read doubtful fields again. Thresholds are frozen before the test set is scored. Accepted, sent to a person and said not present add up to all requested values. "Rightly": the field really is not on the page.

| System                          | Accepted automatically | Sent to a person   | Said not present   | ... rightly                  | Wrong among accepted    | Misread / not printed / printed mistake | Strict: also counts not legible |
|---------------------------------|------------------------|--------------------|--------------------|------------------------------|-------------------------|-----------------------------------------|---------------------------------|
| Token probability               | 18.8% [15.9, 21.8]     | 30.1% [26.8, 33.9] | 51.1% [48.4, 53.9] | 95.4% [93.0, 97.4] (390/409) | 0.7% [0.0, 2.1] (1/150) | 0 / 1 / 0                               | 0.7% [0.0, 2.1] (1/150)         |
| Agreement of two reads          | 34.8% [31.2, 38.2]     | 14.1% [11.1, 17.5] | 51.1% [48.4, 53.9] | 95.4% [93.0, 97.4] (390/409) | 2.5% [1.0, 4.5] (7/278) | 1 / 6 / 0                               | 2.5% [1.0, 4.5] (7/278)         |
| Rules only                      | 0.0% [0.0, 3.0]        | 48.9% [46.1, 51.6] | 51.1% [48.4, 53.9] | 95.4% [93.0, 97.4] (390/409) | undefined (0 accepted)  | -                                       | undefined (0 accepted)          |
| Token probability + rules       | 17.0% [14.1, 20.0]     | 31.9% [28.6, 35.6] | 51.1% [48.4, 53.9] | 95.4% [93.0, 97.4] (390/409) | 0.7% [0.0, 2.3] (1/136) | 0 / 1 / 0                               | 0.7% [0.0, 2.3] (1/136)         |
| ... with the weakest token only | 17.9% [14.9, 20.9]     | 31.0% [27.8, 34.9] | 51.1% [48.4, 53.9] | 95.4% [93.0, 97.4] (390/409) | 0.7% [0.0, 2.2] (1/143) | 0 / 1 / 0                               | 0.7% [0.0, 2.2] (1/143)         |
| Pakka without crop re-read      | 27.0% [23.1, 30.8]     | 21.9% [18.0, 26.1] | 51.1% [48.4, 53.9] | 95.4% [93.0, 97.4] (390/409) | 0.5% [0.0, 1.5] (1/216) | 0 / 1 / 0                               | 0.5% [0.0, 1.5] (1/216)         |
| Pakka                           | 27.0% [23.1, 30.8]     | 21.9% [18.0, 26.1] | 51.1% [48.4, 53.9] | 95.4% [93.0, 97.4] (390/409) | 0.5% [0.0, 1.5] (1/216) | 0 / 1 / 0                               | 0.5% [0.0, 1.5] (1/216)         |

| System                          | Threshold                       | Upper bound, wrong | Upper bound, strict | Useful coverage    | AURC                 |
|---------------------------------|---------------------------------|--------------------|---------------------|--------------------|----------------------|
| Token probability               | empirical, not certified        | 14.7%              | 14.7%               | 41.6% [35.3, 48.0] | 0.239 [0.214, 0.268] |
| Agreement of two reads          | empirical, not certified        | 10.6%              | 10.6%               | 75.7% [68.8, 82.3] | 0.248 [0.222, 0.277] |
| Rules only                      | nothing accepted: not certified | undefined          | undefined           | 0.0% [0.0, 3.0]    | 0.305 [0.271, 0.345] |
| Token probability + rules       | empirical, not certified        | 16.0%              | 16.0%               | 37.7% [31.1, 44.2] | 0.285 [0.252, 0.325] |
| ... with the weakest token only | empirical, not certified        | 15.3%              | 15.3%               | 39.7% [33.0, 45.9] | 0.285 [0.252, 0.326] |
| Pakka without crop re-read      | empirical, not certified        | 10.6%              | 10.6%               | 60.1% [51.8, 68.0] | 0.370 [0.323, 0.423] |
| Pakka                           | empirical, not certified        | 10.6%              | 10.6%               | 60.1% [51.8, 68.0] | 0.370 [0.323, 0.423] |

Useful coverage: right accepts among the values that are present, legible and valid. AURC averages the share of wrong values over every coverage up to 100%. A value that a system never accepts counts as an error there, even a correct one, so each correct value held by a veto or by the proof gate raises AURC. It is a secondary number: the comparison that was fixed in advance is coverage at the frozen threshold.

The headline comparison on this benchmark: Pakka minus Token probability + rules, coverage at the frozen threshold (2% target). **Result: Pakka accepts more than Token probability + rules.** Coverage +10.0 [+6.9, +13.0] points; wrong among accepted: -0.3 [-0.9, +0.0] points; by the strict count: -0.3 [-0.9, +0.0] points.

**Same answers, no closer look.** Pakka without crop re-read accepted 27.0% [23.1, 30.8]; wrong among them: 0.5% [0.0, 1.5] (1/216); 0 misread, 1 not printed, 0 printed mistakes; by the strict count 0.5% [0.0, 1.5] (1/216). Against Token probability + rules, on identical first answers: +10.0 [+6.9, +13.0] points coverage, -0.3 [-0.9, +0.0] points wrong, -0.3 [-0.9, +0.0] points by the strict count. The baseline is a two-read baseline: its rules take other amounts of the page (on bills also the tax rates) from the second read. Calls per page: 2.00 for the baseline, 2.00 without and 5.26 with the closer look.

| Wrong among accepted | Threshold                                           | Pakka              | Token probability + rules | Difference in coverage     |
|----------------------|-----------------------------------------------------|--------------------|---------------------------|----------------------------|
| 2% target            | **frozen before the test: the declared comparison** | 27.0% [23.1, 30.8] | 17.0% [14.1, 20.0]        | +10.0 [+6.9, +13.0] points |
| 2% wrong             | picked on the test curve: descriptive               | 28.0% [23.9, 31.8] | 24.5% [19.0, 33.1]        | +3.5 [-3.6, +8.4] points   |
| 1% wrong             | picked on the test curve: descriptive               | 28.0% [0.6, 31.8]  | 21.1% [0.9, 29.9]         | +6.9 [-1.3, +28.5] points  |
| 0.5% wrong           | picked on the test curve: descriptive               | 28.0% [0.4, 31.5]  | 1.4% [0.8, 28.3]          | +26.6 [-1.1, +29.2] points |

The descriptive rows show how the systems rank their values. No one can set such a threshold in advance, and they decide nothing.

### Certification on the calibrate split

80 independent documents. Threshold order and bet sizes were chosen on the fit split and fixed before the calibrate split was opened. An attempt passes when its evidence reaches 20 (one-sided 95%); testing stops at the first failure, and the last threshold that passed is used. Every plan and attempt is in `policies/` and in the JSON file of this set. Accepted and wrong are averages over the versions of a document.

**Two counts of errors.** *Wrong*: the accepted value is not what is printed, or nothing is printed there, or the page contradicts itself at that value. Weights, thresholds, bets and the first certificate use this count. *Strict*: the same, plus right values of fields labelled not legible. The same frozen policy is tested again with the strict count; that test changes nothing, and each of the two holds with its confidence on its own, not both together.

**What we can say, for each system on its own.** "Passed" means: its frozen policy passed a one-sided 95% test at 2% on our stated calibration population (the templates and conditions of the calibrate split, in their mix there). The two right columns are what it did on the test split. None of this guarantees an error rate on new or real documents. Pakka did not pass, so nothing is certified for it; on the test split it accepted 27.0% of the requested values, with 1 of 216 wrong and 1 of 216 by the strict count. The strict test of the same policy: failed.

| System                          | One-sided 95% test at 2% | The same with the strict count | Threshold in use         | Accepted on the test split | Wrong among them | Strict count |
|---------------------------------|--------------------------|--------------------------------|--------------------------|----------------------------|------------------|--------------|
| Token probability               | not certified            | failed                         | 2.576, empirical         | 18.8% (150 of 800)         | 1 of 150         | 1 of 150     |
| Agreement of two reads          | not certified            | failed                         | 0.703, empirical         | 34.8% (278 of 800)         | 7 of 278         | 7 of 278     |
| Rules only                      | not certified            | failed                         | none: it accepts nothing | 0.0% (0 of 800)            | 0 of 0           | 0 of 0       |
| Token probability + rules       | not certified            | failed                         | 3.118, empirical         | 17.0% (136 of 800)         | 1 of 136         | 1 of 136     |
| ... with the weakest token only | not certified            | failed                         | 2.803, empirical         | 17.9% (143 of 800)         | 1 of 143         | 1 of 143     |
| Pakka without crop re-read      | not certified            | failed                         | 0.264, empirical         | 27.0% (216 of 800)         | 1 of 216         | 1 of 216     |
| Pakka                           | not certified            | failed                         | 0.264, empirical         | 27.0% (216 of 800)         | 1 of 216         | 1 of 216     |

| System                          | Attempt | Threshold | Bet  | Accepted | Wrong | Evidence | Upper bound | Outcome   | Strict count | Evidence, strict | Upper bound, strict | Outcome, strict |
|---------------------------------|---------|-----------|------|----------|-------|----------|-------------|-----------|--------------|------------------|---------------------|-----------------|
| Token probability               | 1 of 6  | 3.120     | 1    | 84       | 0     | 1.24     | 22.9%       | failed    | 0            | 1.24             | 22.9%               | failed          |
| Agreement of two reads          | 1 of 1  | 0.729     | 1    | 235      | 2     | 1.38     | 10.3%       | failed    | 2            | 1.38             | 10.3%               | failed          |
| Rules only                      | 1 of 1  | 2.404     | 1    | 35       | 1     | 0.954    | 43.5%       | failed    | 1            | 0.954            | 43.5%               | failed          |
| Token probability + rules       | 1 of 6  | 4.048     | 1    | 71       | 1     | 1.05     | 27.3%       | failed    | 1            | 1.05             | 27.3%               | failed          |
| Token probability + rules       | 2 of 6  | 3.703     | 1    |          |       |          |             | not tried |              |                  |                     | not tried       |
| Token probability + rules       | 3 of 6  | 3.464     | 1    |          |       |          |             | not tried |              |                  |                     | not tried       |
| Token probability + rules       | 4 of 6  | 3.070     | 1    |          |       |          |             | not tried |              |                  |                     | not tried       |
| Token probability + rules       | 5 of 6  | 2.739     | 1    |          |       |          |             | not tried |              |                  |                     | not tried       |
| Token probability + rules       | 6 of 6  | 2.392     | 0.25 |          |       |          |             | not tried |              |                  |                     | not tried       |
| ... with the weakest token only | 1 of 6  | 3.367     | 1    | 96       | 1     | 1.11     | 21.5%       | failed    | 1            | 1.11             | 21.5%               | failed          |
| Pakka without crop re-read      | 1 of 1  | 0.264     | 1    | 193      | 1     | 1.42     | 11.8%       | failed    | 1            | 1.42             | 11.8%               | failed          |
| Pakka                           | 1 of 1  | 0.264     | 1    | 193      | 1     | 1.42     | 11.8%       | failed    | 1            | 1.42             | 11.8%               | failed          |

### Version of the proof gate, chosen on fit

The rule (docs/DATA.md): cross-validation by document on the fit split, coverage with at most 2% wrong there, and the looser version only if it accepts at least 2 points more. STRICT or LABEL: STRICT. **Chosen: STRICT.** These are fit numbers, not a result.

| Version | Accepted on fit | Wrong among them | Strict count |
|---------|-----------------|------------------|--------------|
| STRICT  | 39.6% (190/480) | 1                | 1            |
| LABEL   | 40.6% (195/480) | 2                | 2            |

### End to end, with cost

| System                     | Accepted automatically | Sent to a person   | Said not present   | Wrong among accepted        | Misread / not printed / printed mistake | Strict: also counts not legible | Whole pages without a person | ... and all of it right | Calls/page | Tokens in | Tokens out | Seconds |
|----------------------------|------------------------|--------------------|--------------------|-----------------------------|-----------------------------------------|---------------------------------|------------------------------|-------------------------|------------|-----------|------------|---------|
| Accept everything          | 48.9% [46.1, 51.6]     | 0.0% [0.0, 3.0]    | 51.1% [48.4, 53.9] | 16.1% [12.4, 20.3] (63/391) | 11 / 52 / 0                             | 16.1% [12.4, 20.3] (63/391)     | 100.0% [97.0, 100.0]         | 51.0% [41.0, 60.0]      | 1.00       | 2012      | 55         | 2.1     |
| Patram's own abstention    | 47.9% [45.1, 50.5]     | 0.0% [0.0, 3.0]    | 52.1% [49.5, 54.9] | 14.4% [10.8, 18.3] (55/383) | 11 / 44 / 0                             | 14.4% [10.8, 18.3] (55/383)     | 100.0% [97.0, 100.0]         | 54.0% [44.0, 63.0]      | 1.00       | 2033      | 55         | 2.4     |
| Token probability          | 18.8% [15.9, 21.8]     | 30.1% [26.8, 33.9] | 51.1% [48.4, 53.9] | 0.7% [0.0, 2.1] (1/150)     | 0 / 1 / 0                               | 0.7% [0.0, 2.1] (1/150)         | 6.0% [2.0, 11.0]             | 5.0% [1.0, 10.0]        | 1.00       | 2012      | 55         | 2.1     |
| Token probability + rules  | 17.0% [14.1, 20.0]     | 31.9% [28.6, 35.6] | 51.1% [48.4, 53.9] | 0.7% [0.0, 2.3] (1/136)     | 0 / 1 / 0                               | 0.7% [0.0, 2.3] (1/136)         | 1.0% [0.0, 3.0]              | 1.0% [0.0, 3.0]         | 2.00       | 3944      | 206        | 7.0     |
| Pakka without crop re-read | 27.0% [23.1, 30.8]     | 21.9% [18.0, 26.1] | 51.1% [48.4, 53.9] | 0.5% [0.0, 1.5] (1/216)     | 0 / 1 / 0                               | 0.5% [0.0, 1.5] (1/216)         | 29.0% [20.0, 38.0]           | 29.0% [20.0, 38.0]      | 2.00       | 3944      | 206        | 7.0     |
| Pakka                      | 27.0% [23.1, 30.8]     | 21.9% [18.0, 26.1] | 51.1% [48.4, 53.9] | 0.5% [0.0, 1.5] (1/216)     | 0 / 1 / 0                               | 0.5% [0.0, 1.5] (1/216)         | 29.0% [20.0, 38.0]           | 29.0% [20.0, 38.0]      | 5.26       | 7219      | 217        | 9.6     |

A call is counted for a system only if its decision uses it: one for the first read alone, two if anything comes from the second read, plus the closer looks.

### Abstention and calibration

| System                          | Fields not there: said so    | Fields there: wrongly said not present | Wrong among accepted        | Misread / not printed / printed mistake | Strict: also counts not legible | ECE                  |
|---------------------------------|------------------------------|----------------------------------------|-----------------------------|-----------------------------------------|---------------------------------|----------------------|
| Accept everything               | 88.2% [84.8, 91.3] (390/442) | 5.3% [2.9, 7.8] (19/358)               | 16.1% [12.4, 20.3] (63/391) | 11 / 52 / 0                             | 16.1% [12.4, 20.3] (63/391)     | n/a                  |
| Token probability               | 88.2% [84.8, 91.3] (390/442) | 5.3% [2.9, 7.8] (19/358)               | 0.7% [0.0, 2.1] (1/150)     | 0 / 1 / 0                               | 0.7% [0.0, 2.1] (1/150)         | 0.031 [0.028, 0.073] |
| Agreement of two reads          | 88.2% [84.8, 91.3] (390/442) | 5.3% [2.9, 7.8] (19/358)               | 2.5% [1.0, 4.5] (7/278)     | 1 / 6 / 0                               | 2.5% [1.0, 4.5] (7/278)         | 0.065 [0.051, 0.112] |
| Rules only                      | 88.2% [84.8, 91.3] (390/442) | 5.3% [2.9, 7.8] (19/358)               | undefined (0 accepted)      | -                                       | undefined (0 accepted)          | 0.013 [0.007, 0.052] |
| Token probability + rules       | 88.2% [84.8, 91.3] (390/442) | 5.3% [2.9, 7.8] (19/358)               | 0.7% [0.0, 2.3] (1/136)     | 0 / 1 / 0                               | 0.7% [0.0, 2.3] (1/136)         | 0.044 [0.034, 0.079] |
| ... with the weakest token only | 88.2% [84.8, 91.3] (390/442) | 5.3% [2.9, 7.8] (19/358)               | 0.7% [0.0, 2.2] (1/143)     | 0 / 1 / 0                               | 0.7% [0.0, 2.2] (1/143)         | 0.048 [0.039, 0.083] |
| Pakka without crop re-read      | 88.2% [84.8, 91.3] (390/442) | 5.3% [2.9, 7.8] (19/358)               | 0.5% [0.0, 1.5] (1/216)     | 0 / 1 / 0                               | 0.5% [0.0, 1.5] (1/216)         | 0.041 [0.028, 0.057] |
| Pakka                           | 88.2% [84.8, 91.3] (390/442) | 5.3% [2.9, 7.8] (19/358)               | 0.5% [0.0, 1.5] (1/216)     | 0 / 1 / 0                               | 0.5% [0.0, 1.5] (1/216)         | 0.041 [0.028, 0.058] |
| Patram's own abstention         | 90.0% [87.1, 92.7] (398/442) | 5.3% [2.9, 7.8] (19/358)               | 14.4% [10.8, 18.3] (55/383) | 11 / 44 / 0                             | 14.4% [10.8, 18.3] (55/383)     | n/a                  |

Correct abstentions never count as accepted answers. "[too few]" means too few documents for an interval.

### Picked on the test curve (descriptive, not achievable in advance)

| System                          | Best coverage while 2% or less of the accepted is wrong | ... for the strict count | Best coverage while 1% or less of the accepted is wrong | ... for the strict count | Best coverage while 0.5% or less of the accepted is wrong | ... for the strict count |
|---------------------------------|---------------------------------------------------------|--------------------------|---------------------------------------------------------|--------------------------|-----------------------------------------------------------|--------------------------|
| Token probability               | 21.4% [17.8, 31.4]                                      | 21.4% [17.8, 31.4]       | 21.0% [6.5, 27.8]                                       | 21.0% [6.5, 27.8]        | 7.9% [6.0, 25.3]                                          | 7.9% [6.0, 25.3]         |
| Agreement of two reads          | 0.0% [0.0, 37.5]                                        | 0.0% [0.0, 37.5]         | 0.0% [0.0, 0.0]                                         | 0.0% [0.0, 0.0]          | 0.0% [0.0, 0.0]                                           | 0.0% [0.0, 0.0]          |
| Rules only                      | 0.0% [0.0, 5.2]                                         | 0.0% [0.0, 5.2]          | 0.0% [0.0, 5.2]                                         | 0.0% [0.0, 5.2]          | 0.0% [0.0, 5.2]                                           | 0.0% [0.0, 5.2]          |
| Token probability + rules       | 24.5% [19.0, 33.1]                                      | 24.5% [19.0, 33.1]       | 21.1% [0.9, 29.9]                                       | 21.1% [0.9, 29.9]        | 1.4% [0.8, 28.3]                                          | 1.4% [0.8, 28.3]         |
| ... with the weakest token only | 25.0% [17.0, 31.9]                                      | 25.0% [17.0, 31.9]       | 20.0% [0.9, 29.5]                                       | 20.0% [0.9, 29.5]        | 1.4% [0.8, 28.2]                                          | 1.4% [0.8, 28.2]         |
| Pakka without crop re-read      | 28.0% [23.9, 31.8]                                      | 28.0% [23.9, 31.8]       | 28.0% [0.6, 31.8]                                       | 28.0% [0.6, 31.8]        | 28.0% [0.4, 31.5]                                         | 28.0% [0.4, 31.5]        |
| Pakka                           | 28.0% [23.9, 31.8]                                      | 28.0% [23.9, 31.8]       | 28.0% [0.6, 31.8]                                       | 28.0% [0.6, 31.8]        | 28.0% [0.4, 31.5]                                         | 28.0% [0.4, 31.5]        |

### Ablations (exploratory: refitted and recalibrated)

| System                                | Coverage           | Change against Pakka     | Wrong among accepted    | Misread / not printed / printed mistake | Strict: also counts not legible | AURC                 | Change in AURC          |
|---------------------------------------|--------------------|--------------------------|-------------------------|-----------------------------------------|---------------------------------|----------------------|-------------------------|
| Pakka without token beliefs           | 27.5% [23.6, 31.2] | +0.5 [+0.0, +1.4] points | 0.5% [0.0, 1.4] (1/220) | 0 / 1 / 0                               | 0.5% [0.0, 1.4] (1/220)         | 0.371 [0.324, 0.424] | 0.001 [0.000, 0.002]    |
| Pakka without the agreement signal    | 27.0% [23.1, 31.0] | +0.0 [-0.4, +0.4] points | 0.5% [0.0, 1.5] (1/216) | 0 / 1 / 0                               | 0.5% [0.0, 1.5] (1/216)         | 0.370 [0.323, 0.423] | 0.000 [0.000, 0.000]    |
| Pakka without label evidence          | 28.0% [24.1, 31.8] | +1.0 [+0.1, +2.2] points | 0.4% [0.0, 1.4] (1/224) | 0 / 1 / 0                               | 0.4% [0.0, 1.4] (1/224)         | 0.368 [0.322, 0.422] | -0.002 [-0.005, 0.000]  |
| Pakka without rules                   | 28.6% [24.8, 32.4] | +1.6 [+0.6, +2.7] points | 0.9% [0.0, 2.3] (2/229) | 0 / 2 / 0                               | 0.9% [0.0, 2.3] (2/229)         | 0.352 [0.306, 0.403] | -0.018 [-0.032, -0.006] |
| Pakka without crop re-read (refitted) | 27.0% [23.1, 30.8] | +0.0 [+0.0, +0.0] points | 0.5% [0.0, 1.5] (1/216) | 0 / 1 / 0                               | 0.5% [0.0, 1.5] (1/216)         | 0.370 [0.323, 0.423] | 0.000 [0.000, 0.000]    |
| Pakka without image quality           | 27.8% [23.9, 31.5] | +0.8 [+0.1, +1.6] points | 0.5% [0.0, 1.4] (1/222) | 0 / 1 / 0                               | 0.5% [0.0, 1.4] (1/222)         | 0.369 [0.323, 0.422] | -0.001 [-0.004, 0.000]  |
| Pakka without the proof gate          | 29.9% [26.1, 33.4] | +2.9 [+1.4, +4.5] points | 2.1% [0.4, 4.4] (5/239) | 0 / 5 / 0                               | 2.1% [0.4, 4.4] (5/239)         | 0.287 [0.254, 0.328] | -0.083 [-0.113, -0.056] |

### Crop re-read

326 of 800 fields were in doubt; the closer look gave a value for 243 of them. Another reading, the closer look or the second read, replaced or filled in 0 values. Wrong to right: 0. Right to wrong: 0. Wrong to another wrong value: 0. Net accuracy on printed fields: +0.0 points. Newly accepted: 0 right, 0 wrong (0 by the strict count); no longer accepted: 0.

### Vetoes of Pakka

A veto sends a value to a person whatever its score. The last two columns count the values that only this veto held back: without it they would have been accepted.

| Veto                                    | Correct values held | ... of these not legible (strict errors) | Wrong values stopped | ... correct, by this veto alone | ... wrong, by this veto alone |
|-----------------------------------------|---------------------|------------------------------------------|----------------------|---------------------------------|-------------------------------|
| broken or repeated output               | 0                   | 0                                        | 2                    | 0                               | 0                             |
| confidence unknown                      | 0                   | 0                                        | 0                    | 0                               | 0                             |
| a rule fails                            | 42                  | 0                                        | 27                   | 12                              | 1                             |
| another value is shown at the label     | 3                   | 0                                        | 5                    | 1                               | 0                             |
| no purchase bill, or several            | 0                   | 0                                        | 0                    | 0                               | 0                             |
| the closer look is missing or disagrees | 0                   | 0                                        | 0                    | 0                               | 0                             |
| instructions on the page                | 0                   | 0                                        | 0                    | 0                               | 0                             |
| no positive proof                       | 92                  | 0                                        | 60                   | 35                              | 9                             |
| any veto                                | 105                 | 0                                        | 62                   | 72                              | 13                            |

### Values without proof, by field

A value is accepted only with positive proof, whatever its score.

| Field          | Correct values | ... without proof | Correct but not legible (strict errors) | ... without proof | Wrong values | ... without proof |
|----------------|----------------|-------------------|-----------------------------------------|-------------------|--------------|-------------------|
| card_paid      | 12             | 1 (8%)            | 0                                       | 0                 | 1            | 1 (100%)          |
| cash_paid      | 61             | 18 (30%)          | 0                                       | 0                 | 3            | 3 (100%)          |
| change         | 52             | 12 (23%)          | 0                                       | 0                 | 1            | 1 (100%)          |
| discount       | 5              | 1 (20%)           | 0                                       | 0                 | 12           | 12 (100%)         |
| service_charge | 11             | 4 (36%)           | 0                                       | 0                 | 9            | 9 (100%)          |
| subtotal       | 65             | 17 (26%)          | 0                                       | 0                 | 22           | 21 (95%)          |
| tax            | 30             | 13 (43%)          | 0                                       | 0                 | 8            | 8 (100%)          |
| total          | 92             | 26 (28%)          | 0                                       | 0                 | 7            | 5 (71%)           |

### Pakka by field

| Field          | Read right           | Accepted           | Sent to a person   | Said not present   | Wrong among accepted    | Misread / not printed / printed mistake | Strict: also counts not legible |
|----------------|----------------------|--------------------|--------------------|--------------------|-------------------------|-----------------------------------------|---------------------------------|
| card_paid      | 75.0% [50.0, 94.1]   | 9.0% [4.0, 15.0]   | 4.0% [1.0, 8.0]    | 87.0% [80.0, 94.0] | 0.0% [0.0, 28.3] (0/9)  | 0 / 0 / 0                               | 0.0% [0.0, 28.3] (0/9)          |
| cash_paid      | 91.0% [84.1, 97.1]   | 42.0% [32.0, 51.0] | 22.0% [14.0, 30.0] | 36.0% [27.0, 45.0] | 0.0% [0.0, 6.9] (0/42)  | 0 / 0 / 0                               | 0.0% [0.0, 6.9] (0/42)          |
| change         | 92.9% [85.2, 98.3]   | 38.0% [28.0, 48.0] | 15.0% [8.0, 22.0]  | 47.0% [37.0, 57.0] | 0.0% [0.0, 7.6] (0/38)  | 0 / 0 / 0                               | 0.0% [0.0, 7.6] (0/38)          |
| discount       | 83.3% [50.0, 100.0]  | 4.0% [1.0, 8.0]    | 13.0% [7.0, 20.0]  | 83.0% [76.0, 90.0] | 0.0% [0.0, 52.7] (0/4)  | 0 / 0 / 0                               | 0.0% [0.0, 52.7] (0/4)          |
| service_charge | 91.7% [72.7, 100.0]  | 6.0% [2.0, 11.0]   | 14.0% [8.0, 21.0]  | 80.0% [72.0, 88.0] | 0.0% [0.0, 39.3] (0/6)  | 0 / 0 / 0                               | 0.0% [0.0, 39.3] (0/6)          |
| subtotal       | 100.0% [95.5, 100.0] | 40.0% [30.0, 49.0] | 47.0% [38.0, 57.0] | 13.0% [7.0, 20.0]  | 0.0% [0.0, 7.2] (0/40)  | 0 / 0 / 0                               | 0.0% [0.0, 7.2] (0/40)          |
| tax            | 73.2% [59.1, 86.0]   | 17.0% [10.0, 25.0] | 21.0% [13.0, 29.0] | 62.0% [53.0, 71.0] | 0.0% [0.0, 16.2] (0/17) | 0 / 0 / 0                               | 0.0% [0.0, 16.2] (0/17)         |
| total          | 96.8% [92.9, 100.0]  | 60.0% [50.0, 70.0] | 39.0% [29.0, 49.0] | 1.0% [0.0, 3.0]    | 1.7% [0.0, 5.4] (1/60)  | 0 / 1 / 0                               | 1.7% [0.0, 5.4] (1/60)          |

### Reading quality, before any trust decision

| Reader                               | Printed values read right    | Values given for fields that are not there |
|--------------------------------------|------------------------------|--------------------------------------------|
| Patram, first read                   | 91.6% [88.2, 94.8] (328/358) | 11.8% [8.7, 15.2] (52/442)                 |
| Patram, after crop re-read           | 91.6% [88.2, 94.8] (328/358) | 11.8% [8.7, 15.2] (52/442)                 |
| Tesseract + field rules (not Patram) | 15.4% [10.1, 21.1] (55/358)  | 0.5% [0.0, 1.1] (2/442)                    |

### Errors that got through (1 shown)

| Page         | Field | Condition | Accepted | Truth | Trust | Why             |
|--------------|-------|-----------|----------|-------|-------|-----------------|
| cord-test-00 | total | receipt   | 20.000   |       | 0.997 | not on the page |
