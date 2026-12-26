## GST stress set

**Which model.** First read and closer looks: original Patram 1.5 (02bef1fe7f). Second read (Read B): original Patram 1.5 (02bef1fe7f). The declared comparison of version 2 is in `results.md`; this report is descriptive. Model calls per page of Pakka: 7.62, of these 1.00 first read, 1.00 Read B and 5.62 closer looks.

Test: 252 pages from 84 source documents, 3024 requested values (2466 present, legible and valid). Fit 150, calibrate 400 pages. Patram's answers: transformers-cuda/fp16.

**Descriptive, within one model: coverage at the threshold frozen for the 2% target, against Token probability + rules, on unseen templates (84 bills). Result: Pakka accepts more than Token probability + rules.** Pakka accepted 73.1% [70.3, 75.9] of the requested values; wrong among them: 1.9% [1.1, 2.8] (42/2211); 32 misread, 6 not printed, 4 printed mistakes; by the strict count 4.1% [2.7, 5.7] (91/2211). 17.6% [15.1, 20.3] went to a person and 9.3% [7.7, 10.7] ended as "not present", rightly in 271 of 280 cases. Token probability + rules accepted 70.4% [67.7, 73.1] of the requested values; wrong among them: 2.1% [0.9, 3.5] (45/2130); 37 misread, 4 not printed, 4 printed mistakes; by the strict count 3.6% [2.1, 5.3] (77/2130). 20.0% [17.4, 22.7] went to a person and 9.5% [7.9, 11.1] ended as "not present", rightly in 271 of 288 cases. Difference in coverage: +2.7 [+0.4, +4.8] points, with a paired 95% interval, resampled over bills.

**Same answers, no closer look.** Pakka without crop re-read accepted 70.1% [67.5, 72.7]; wrong among them: 1.9% [1.1, 2.9] (41/2119); 31 misread, 6 not printed, 4 printed mistakes; by the strict count 4.3% [2.9, 6.0] (92/2119). Against Token probability + rules, on identical first answers: -0.4 [-2.5, +1.7] points coverage, -0.2 [-1.1, +0.7] points wrong, +0.7 [-0.4, +1.8] points by the strict count. The baseline is a two-read baseline: its rules take other amounts of the page (on bills also the tax rates) from the second read. Calls per page: 2.00 for the baseline, 2.00 without and 7.62 with the closer look.

| Wrong among accepted | Threshold                                           | Pakka              | Token probability + rules | Difference in coverage     |
|----------------------|-----------------------------------------------------|--------------------|---------------------------|----------------------------|
| 2% target            | frozen before the test: descriptive here | 73.1% [70.3, 75.9] | 70.4% [67.7, 73.1]        | +2.7 [+0.4, +4.8] points   |
| 2% wrong             | picked on the test curve: descriptive               | 73.1% [69.9, 75.8] | 69.6% [46.3, 77.1]        | +3.5 [-3.5, +25.3] points  |
| 1% wrong             | picked on the test curve: descriptive               | 71.0% [66.9, 74.9] | 43.2% [7.1, 72.0]         | +27.8 [+1.0, +63.9] points |
| 0.5% wrong           | picked on the test curve: descriptive               | 67.8% [58.7, 72.9] | 7.9% [6.4, 67.4]          | +59.9 [+3.2, +62.8] points |

The descriptive rows show how the systems rank their values. No one can set such a threshold in advance, and they decide nothing.

### GATE and SIGNAL side by side

GATE accepts a value only with positive proof. SIGNAL lets a missing proof lower the trust; contradictions still stop a value. Both went through the same recipe, each with its own frozen thresholds and certificate. Everywhere else "Pakka" is the chosen one, SIGNAL. Against the baseline: Pakka with SIGNAL accepts more than Token probability + rules; Pakka with GATE accepts LESS than Token probability + rules, so Pakka with GATE loses this comparison.

| System                            | Accepted automatically | Against the baseline       | Sent to a person   | Wrong among accepted      | Misread / not printed / printed mistake | Strict: also counts not legible | Certificate | Strict test |
|-----------------------------------|------------------------|----------------------------|--------------------|---------------------------|-----------------------------------------|---------------------------------|-------------|-------------|
| Pakka with GATE (not chosen)      | 58.9% [55.2, 62.5]     | -11.5 [-14.6, -8.4] points | 31.8% [28.5, 35.3] | 0.2% [0.0, 0.4] (3/1782)  | 3 / 0 / 0                               | 1.8% [0.8, 3.0] (32/1782)       | certified   | failed      |
| Pakka with SIGNAL (chosen on fit) | 73.1% [70.3, 75.9]     | +2.7 [+0.4, +4.8] points   | 17.6% [15.1, 20.3] | 1.9% [1.1, 2.8] (42/2211) | 32 / 6 / 4                              | 4.1% [2.7, 5.7] (91/2211)       | certified   | failed      |
| Token probability + rules         | 70.4% [67.7, 73.1]     | -                          | 20.0% [17.4, 22.7] | 2.1% [0.9, 3.5] (45/2130) | 37 / 4 / 4                              | 3.6% [2.1, 5.3] (77/2130)       | certified   | failed      |

### Same answers, different trust signals

All rows use the same first Patram reading, except Pakka, which may read doubtful fields again. Thresholds are frozen before the test set is scored. Accepted, sent to a person and said not present add up to all requested values. "Rightly": the field really is not on the page.

| System                          | Accepted automatically | Sent to a person   | Said not present | ... rightly                  | Wrong among accepted      | Misread / not printed / printed mistake | Strict: also counts not legible |
|---------------------------------|------------------------|--------------------|------------------|------------------------------|---------------------------|-----------------------------------------|---------------------------------|
| Token probability               | 61.4% [59.3, 63.6]     | 29.1% [27.0, 31.3] | 9.5% [7.9, 11.1] | 94.1% [89.8, 97.7] (271/288) | 3.6% [2.4, 4.8] (66/1857) | 35 / 9 / 22                             | 5.3% [3.7, 6.9] (98/1857)       |
| Agreement of two reads          | 65.5% [63.1, 67.7]     | 25.0% [23.0, 27.2] | 9.5% [7.9, 11.1] | 94.1% [89.8, 97.7] (271/288) | 3.8% [2.8, 4.9] (75/1981) | 42 / 2 / 31                             | 6.9% [4.8, 8.9] (136/1981)      |
| Rules only                      | 65.0% [62.5, 67.6]     | 25.5% [23.3, 27.8] | 9.5% [7.9, 11.1] | 94.1% [89.8, 97.7] (271/288) | 3.3% [1.9, 4.8] (64/1965) | 55 / 5 / 4                              | 5.5% [3.7, 7.6] (108/1965)      |
| Token probability + rules       | 70.4% [67.7, 73.1]     | 20.0% [17.4, 22.7] | 9.5% [7.9, 11.1] | 94.1% [89.8, 97.7] (271/288) | 2.1% [0.9, 3.5] (45/2130) | 37 / 4 / 4                              | 3.6% [2.1, 5.3] (77/2130)       |
| ... with the weakest token only | 73.2% [70.7, 75.7]     | 17.3% [14.9, 19.8] | 9.5% [7.9, 11.1] | 94.1% [89.8, 97.7] (271/288) | 2.5% [1.3, 4.0] (56/2213) | 47 / 5 / 4                              | 4.5% [2.9, 6.3] (99/2213)       |
| Pakka without crop re-read      | 70.1% [67.5, 72.7]     | 20.4% [18.0, 22.9] | 9.5% [7.9, 11.1] | 94.1% [89.8, 97.7] (271/288) | 1.9% [1.1, 2.9] (41/2119) | 31 / 6 / 4                              | 4.3% [2.9, 6.0] (92/2119)       |
| Pakka with GATE                 | 58.9% [55.2, 62.5]     | 31.8% [28.5, 35.3] | 9.3% [7.7, 10.7] | 96.8% [94.3, 98.7] (271/280) | 0.2% [0.0, 0.4] (3/1782)  | 3 / 0 / 0                               | 1.8% [0.8, 3.0] (32/1782)       |
| Pakka                           | 73.1% [70.3, 75.9]     | 17.6% [15.1, 20.3] | 9.3% [7.7, 10.7] | 96.8% [94.3, 98.7] (271/280) | 1.9% [1.1, 2.8] (42/2211) | 32 / 6 / 4                              | 4.1% [2.7, 5.7] (91/2211)       |

| System                          | Threshold                | Upper bound, wrong | Upper bound, strict | Useful coverage    | AURC                 |
|---------------------------------|--------------------------|--------------------|---------------------|--------------------|----------------------|
| Token probability               | empirical, not certified | 9.0%               | 10.7%               | 71.3% [69.3, 73.3] | 0.046 [0.037, 0.056] |
| Agreement of two reads          | empirical, not certified | 8.9%               | 12.1%               | 74.8% [72.7, 76.6] | 0.068 [0.056, 0.082] |
| Rules only                      | empirical, not certified | 8.6%               | 10.8%               | 75.3% [72.9, 77.6] | 0.061 [0.042, 0.083] |
| Token probability + rules       | certified                | 7.1%               | 8.6%                | 83.3% [80.8, 85.8] | 0.045 [0.034, 0.057] |
| ... with the weakest token only | certified                | 7.3%               | 9.3%                | 85.7% [83.4, 88.0] | 0.045 [0.034, 0.058] |
| Pakka without crop re-read      | certified                | 6.8%               | 9.3%                | 82.2% [79.7, 84.8] | 0.056 [0.046, 0.067] |
| Pakka with GATE                 | certified                | 6.0%               | 7.6%                | 71.0% [67.3, 74.8] | 0.100 [0.082, 0.121] |
| Pakka                           | certified                | 6.6%               | 8.9%                | 86.0% [83.5, 88.5] | 0.045 [0.036, 0.056] |

Useful coverage: right accepts among the values that are present, legible and valid. AURC averages the share of wrong values over every coverage up to 100%. A value that a system never accepts counts as an error there, even a correct one, so each correct value held by a veto or by the proof gate raises AURC. It is a secondary number: the comparisons fixed in advance are in `results.md`.

### Certification on the calibrate split

400 independent documents. Threshold order and bet sizes were chosen on the fit split and fixed before the calibrate split was opened. An attempt passes when its evidence reaches 20 (one-sided 95%); testing stops at the first failure, and the last threshold that passed is used. Every plan and attempt is in `policies/` and in the JSON file of this set. Accepted and wrong are averages over the versions of a document.

**Two counts of errors.** *Wrong*: the accepted value is not what is printed, or nothing is printed there, or the page contradicts itself at that value. Weights, thresholds, bets and the first certificate use this count. *Strict*: the same, plus right values of fields labelled not legible. The same frozen policy is tested again with the strict count; that test changes nothing, and each of the two holds with its confidence on its own, not both together.

**What we can say, for each system on its own.** "Passed" means: its frozen policy passed a one-sided 95% test at 2% on our stated calibration population (the templates and conditions of the calibrate split, in their mix there). The two right columns are what it did on unseen templates. None of this guarantees an error rate on new or real documents. Pakka passed; on unseen templates it accepted 73.1% of the requested values, with 42 of 2211 wrong and 91 of 2211 by the strict count. The strict test of the same policy: failed.

| System                          | One-sided 95% test at 2% | The same with the strict count | Threshold in use | Accepted on unseen templates | Wrong among them | Strict count |
|---------------------------------|--------------------------|--------------------------------|------------------|------------------------------|------------------|--------------|
| Token probability               | not certified            | failed                         | 1.811, empirical | 61.4% (1857 of 3024)         | 66 of 1857       | 98 of 1857   |
| Agreement of two reads          | not certified            | failed                         | 1.797, empirical | 65.5% (1981 of 3024)         | 75 of 1981       | 136 of 1981  |
| Rules only                      | not certified            | failed                         | 2.172, empirical | 65.0% (1965 of 3024)         | 64 of 1965       | 108 of 1965  |
| Token probability + rules       | **passed**               | failed                         | 2.005            | 70.4% (2130 of 3024)         | 45 of 2130       | 77 of 2130   |
| ... with the weakest token only | **passed**               | failed                         | 1.658            | 73.2% (2213 of 3024)         | 56 of 2213       | 99 of 2213   |
| Pakka without crop re-read      | **passed**               | failed                         | -0.975           | 70.1% (2119 of 3024)         | 41 of 2119       | 92 of 2119   |
| Pakka with GATE                 | **passed**               | failed                         | 0.861            | 58.9% (1782 of 3024)         | 3 of 1782        | 32 of 1782   |
| Pakka                           | **passed**               | failed                         | -1.787           | 73.1% (2211 of 3024)         | 42 of 2211       | 91 of 2211   |

| System                          | Attempt | Threshold | Bet  | Accepted | Wrong | Evidence | Upper bound | Outcome   | Strict count | Evidence, strict | Upper bound, strict | Outcome, strict |
|---------------------------------|---------|-----------|------|----------|-------|----------|-------------|-----------|--------------|------------------|---------------------|-----------------|
| Token probability               | 1 of 6  | 3.284     | 0.75 | 2157     | 14    | 6.14     | 2.8%        | failed    | 33           | 1.58             | 3.8%                | failed          |
| Agreement of two reads          | 1 of 1  | 3.026     | 0.1  | 701      | 11    | 1.03     | 35.0%       | failed    | 28           | 0.887            | 36.6%               | failed          |
| Rules only                      | 1 of 6  | 2.912     | 1    | 2558     | 34    | 3.69     | 2.8%        | failed    | 69           | 0.092            | 4.5%                | failed          |
| Token probability + rules       | 1 of 6  | 2.325     | 1    | 3350     | 12    | 99.4     | 1.4%        | passed    | 51           | 1.51             | 2.9%                | failed          |
| Token probability + rules       | 2 of 6  | 2.165     | 1    | 3421     | 15    | 86.2     | 1.5%        | passed    |              |                  |                     | not tried       |
| Token probability + rules       | 3 of 6  | 2.005     | 1    | 3482     | 19    | 67.3     | 1.6%        | passed    |              |                  |                     | not tried       |
| Token probability + rules       | 4 of 6  | 1.677     | 1    | 3594     | 35    | 20       | 2.0%        | failed    |              |                  |                     | not tried       |
| Token probability + rules       | 5 of 6  | 1.188     | 1    |          |       |          |             | not tried |              |                  |                     | not tried       |
| Token probability + rules       | 6 of 6  | 0.813     | 0.5  |          |       |          |             | not tried |              |                  |                     | not tried       |
| ... with the weakest token only | 1 of 6  | 2.289     | 1    | 3365     | 12    | 102      | 1.4%        | passed    | 54           | 1.1              | 3.0%                | failed          |
| ... with the weakest token only | 2 of 6  | 2.098     | 1    | 3451     | 20    | 58.3     | 1.6%        | passed    |              |                  |                     | not tried       |
| ... with the weakest token only | 3 of 6  | 1.927     | 1    | 3500     | 22    | 53.2     | 1.7%        | passed    |              |                  |                     | not tried       |
| ... with the weakest token only | 4 of 6  | 1.658     | 1    | 3586     | 32    | 25.6     | 1.9%        | passed    |              |                  |                     | not tried       |
| ... with the weakest token only | 5 of 6  | 1.209     | 1    | 3666     | 46    | 8.51     | 2.3%        | failed    |              |                  |                     | not tried       |
| Pakka without crop re-read      | 1 of 6  | 1.664     | 1    | 3617     | 9     | 203      | 1.2%        | passed    | 58           | 0.763            | 3.1%                | failed          |
| Pakka without crop re-read      | 2 of 6  | 1.447     | 1    | 3630     | 13    | 146      | 1.4%        | passed    |              |                  |                     | not tried       |
| Pakka without crop re-read      | 3 of 6  | 1.042     | 1    | 3647     | 17    | 106      | 1.5%        | passed    |              |                  |                     | not tried       |
| Pakka without crop re-read      | 4 of 6  | 0.573     | 1    | 3667     | 21    | 76.3     | 1.6%        | passed    |              |                  |                     | not tried       |
| Pakka without crop re-read      | 5 of 6  | -0.087    | 1    | 3682     | 25    | 54.5     | 1.7%        | passed    |              |                  |                     | not tried       |
| Pakka without crop re-read      | 6 of 6  | -0.975    | 1    | 3694     | 30    | 35.1     | 1.8%        | passed    |              |                  |                     | not tried       |
| Pakka with GATE                 | 1 of 2  | 1.630     | 1    | 3247     | 6     | 142      | 1.3%        | passed    | 46           | 1.55             | 2.9%                | failed          |
| Pakka with GATE                 | 2 of 2  | 0.861     | 1    | 3252     | 7     | 131      | 1.3%        | passed    |              |                  |                     | not tried       |
| Pakka                           | 1 of 6  | 4.135     | 1    | 3240     | 2     | 199      | 1.2%        | passed    | 34           | 7.2              | 2.4%                | failed          |
| Pakka                           | 2 of 6  | 3.638     | 1    | 3361     | 7     | 157      | 1.3%        | passed    |              |                  |                     | not tried       |
| Pakka                           | 3 of 6  | 2.918     | 1    | 3555     | 7     | 218      | 1.2%        | passed    |              |                  |                     | not tried       |
| Pakka                           | 4 of 6  | 2.407     | 1    | 3671     | 8     | 243      | 1.2%        | passed    |              |                  |                     | not tried       |
| Pakka                           | 5 of 6  | 1.436     | 1    | 3731     | 12    | 189      | 1.3%        | passed    |              |                  |                     | not tried       |
| Pakka                           | 6 of 6  | -1.787    | 1    | 3787     | 31    | 37.4     | 1.8%        | passed    |              |                  |                     | not tried       |

### Two choices made on fit: the gate, and whether another reading may replace the first one

The rule (docs/DATA.md): cross-validation by document on the fit split, coverage with at most 2% wrong there, and the looser version only if it accepts at least 2 points more. GATE, KEEP or SIGNAL, KEEP: SIGNAL, KEEP. SIGNAL, KEEP or SIGNAL, ADOPT: SIGNAL, ADOPT. **Chosen: SIGNAL, ADOPT.** These are fit numbers, not a result.

| Version       | Accepted on fit   | Wrong among them | Strict count |
|---------------|-------------------|------------------|--------------|
| GATE, KEEP    | 61.9% (1115/1800) | 4                | 37           |
| SIGNAL, KEEP  | 71.3% (1283/1800) | 13               | 53           |
| GATE, ADOPT   | 63.7% (1147/1800) | 4                | 37           |
| SIGNAL, ADOPT | 73.9% (1331/1800) | 13               | 53           |

### End to end, with cost

| System                     | Accepted automatically | Sent to a person   | Said not present | Wrong among accepted          | Misread / not printed / printed mistake | Strict: also counts not legible | Whole pages without a person | ... and all of it right | Calls/page | Tokens in | Tokens out | Seconds |
|----------------------------|------------------------|--------------------|------------------|-------------------------------|-----------------------------------------|---------------------------------|------------------------------|-------------------------|------------|-----------|------------|---------|
| Accept everything          | 90.5% [88.9, 92.1]     | 0.0% [0.0, 3.5]    | 9.5% [7.9, 11.1] | 13.8% [11.5, 16.1] (377/2736) | 278 / 65 / 34                           | 16.5% [13.7, 19.4] (452/2736)   | 100.0% [96.5, 100.0]         | 33.3% [26.6, 39.7]      | 1.00       | 2692      | 155        | 5.5     |
| Token probability          | 61.4% [59.3, 63.6]     | 29.1% [27.0, 31.3] | 9.5% [7.9, 11.1] | 3.6% [2.4, 4.8] (66/1857)     | 35 / 9 / 22                             | 5.3% [3.7, 6.9] (98/1857)       | 0.4% [0.0, 1.2]              | 0.0% [0.0, 3.5]         | 1.00       | 2692      | 155        | 5.5     |
| Token probability + rules  | 70.4% [67.7, 73.1]     | 20.0% [17.4, 22.7] | 9.5% [7.9, 11.1] | 2.1% [0.9, 3.5] (45/2130)     | 37 / 4 / 4                              | 3.6% [2.1, 5.3] (77/2130)       | 22.6% [16.7, 28.6]           | 20.2% [14.7, 26.2]      | 2.00       | 5228      | 1178       | 32.8    |
| Pakka without crop re-read | 70.1% [67.5, 72.7]     | 20.4% [18.0, 22.9] | 9.5% [7.9, 11.1] | 1.9% [1.1, 2.9] (41/2119)     | 31 / 6 / 4                              | 4.3% [2.9, 6.0] (92/2119)       | 19.8% [14.3, 25.8]           | 18.3% [12.7, 24.2]      | 2.00       | 5228      | 1178       | 32.8    |
| Pakka with GATE            | 58.9% [55.2, 62.5]     | 31.8% [28.5, 35.3] | 9.3% [7.7, 10.7] | 0.2% [0.0, 0.4] (3/1782)      | 3 / 0 / 0                               | 1.8% [0.8, 3.0] (32/1782)       | 10.7% [6.3, 15.5]            | 10.7% [6.3, 15.5]       | 7.62       | 11149     | 1219       | 40.0    |
| Pakka                      | 73.1% [70.3, 75.9]     | 17.6% [15.1, 20.3] | 9.3% [7.7, 10.7] | 1.9% [1.1, 2.8] (42/2211)     | 32 / 6 / 4                              | 4.1% [2.7, 5.7] (91/2211)       | 32.1% [25.4, 38.9]           | 29.4% [22.6, 36.1]      | 7.62       | 11149     | 1219       | 40.0    |

A call is counted for a system only if its decision uses it: one for the first read alone, two if anything comes from the second read, plus the closer looks.

### Abstention and calibration

| System                          | Fields not there: said so    | Fields there: wrongly said not present | Wrong among accepted          | Misread / not printed / printed mistake | Strict: also counts not legible | ECE                  |
|---------------------------------|------------------------------|----------------------------------------|-------------------------------|-----------------------------------------|---------------------------------|----------------------|
| Accept everything               | 80.7% [74.1, 87.1] (271/336) | 0.6% [0.3, 1.1] (17/2688)              | 13.8% [11.5, 16.1] (377/2736) | 278 / 65 / 34                           | 16.5% [13.7, 19.4] (452/2736)   | n/a                  |
| Token probability               | 80.7% [74.1, 87.1] (271/336) | 0.6% [0.3, 1.1] (17/2688)              | 3.6% [2.4, 4.8] (66/1857)     | 35 / 9 / 22                             | 5.3% [3.7, 6.9] (98/1857)       | 0.027 [0.018, 0.040] |
| Agreement of two reads          | 80.7% [74.1, 87.1] (271/336) | 0.6% [0.3, 1.1] (17/2688)              | 3.8% [2.8, 4.9] (75/1981)     | 42 / 2 / 31                             | 6.9% [4.8, 8.9] (136/1981)      | 0.031 [0.019, 0.045] |
| Rules only                      | 80.7% [74.1, 87.1] (271/336) | 0.6% [0.3, 1.1] (17/2688)              | 3.3% [1.9, 4.8] (64/1965)     | 55 / 5 / 4                              | 5.5% [3.7, 7.6] (108/1965)      | 0.029 [0.018, 0.045] |
| Token probability + rules       | 80.7% [74.1, 87.1] (271/336) | 0.6% [0.3, 1.1] (17/2688)              | 2.1% [0.9, 3.5] (45/2130)     | 37 / 4 / 4                              | 3.6% [2.1, 5.3] (77/2130)       | 0.020 [0.011, 0.033] |
| ... with the weakest token only | 80.7% [74.1, 87.1] (271/336) | 0.6% [0.3, 1.1] (17/2688)              | 2.5% [1.3, 4.0] (56/2213)     | 47 / 5 / 4                              | 4.5% [2.9, 6.3] (99/2213)       | 0.017 [0.011, 0.031] |
| Pakka without crop re-read      | 80.7% [74.1, 87.1] (271/336) | 0.6% [0.3, 1.1] (17/2688)              | 1.9% [1.1, 2.9] (41/2119)     | 31 / 6 / 4                              | 4.3% [2.9, 6.0] (92/2119)       | 0.007 [0.002, 0.016] |
| Pakka                           | 80.7% [74.1, 87.1] (271/336) | 0.3% [0.1, 0.6] (9/2688)               | 1.9% [1.1, 2.8] (42/2211)     | 32 / 6 / 4                              | 4.1% [2.7, 5.7] (91/2211)       | 0.008 [0.003, 0.017] |
| Pakka with GATE                 | 80.7% [74.1, 87.1] (271/336) | 0.3% [0.1, 0.6] (9/2688)               | 0.2% [0.0, 0.4] (3/1782)      | 3 / 0 / 0                               | 1.8% [0.8, 3.0] (32/1782)       | 0.004 [0.004, 0.007] |

Correct abstentions never count as accepted answers. "[too few]" means too few documents for an interval.

### Picked on the test curve (descriptive, not achievable in advance)

| System                          | Best coverage while 2% or less of the accepted is wrong | ... for the strict count | Best coverage while 1% or less of the accepted is wrong | ... for the strict count | Best coverage while 0.5% or less of the accepted is wrong | ... for the strict count |
|---------------------------------|---------------------------------------------------------|--------------------------|---------------------------------------------------------|--------------------------|-----------------------------------------------------------|--------------------------|
| Token probability               | 49.7% [28.5, 59.7]                                      | 27.8% [7.8, 47.8]        | 17.1% [10.5, 46.8]                                      | 11.6% [1.0, 30.3]        | 11.6% [1.0, 29.5]                                         | 1.2% [0.8, 14.1]         |
| Agreement of two reads          | 0.0% [0.0, 0.0]                                         | 0.0% [0.0, 0.0]          | 0.0% [0.0, 0.0]                                         | 0.0% [0.0, 0.0]          | 0.0% [0.0, 0.0]                                           | 0.0% [0.0, 0.0]          |
| Rules only                      | 43.9% [0.0, 64.9]                                       | 0.0% [0.0, 37.9]         | 0.0% [0.0, 44.4]                                        | 0.0% [0.0, 11.0]         | 0.0% [0.0, 36.8]                                          | 0.0% [0.0, 0.0]          |
| Token probability + rules       | 69.6% [46.3, 77.1]                                      | 45.4% [11.7, 70.5]       | 43.2% [7.1, 72.0]                                       | 11.5% [7.0, 59.7]        | 7.9% [6.4, 67.4]                                          | 7.9% [6.4, 37.9]         |
| ... with the weakest token only | 69.8% [44.8, 77.1]                                      | 45.1% [6.9, 70.2]        | 43.7% [5.3, 71.6]                                       | 10.5% [5.1, 56.7]        | 6.0% [4.9, 67.1]                                          | 6.0% [4.9, 35.3]         |
| Pakka without crop re-read      | 70.1% [66.8, 72.7]                                      | 65.7% [55.7, 70.4]       | 68.0% [64.3, 71.3]                                      | 54.2% [49.2, 66.1]       | 65.4% [56.6, 69.5]                                        | 49.0% [32.5, 58.3]       |
| Pakka with GATE                 | 58.9% [55.2, 62.5]                                      | 58.9% [54.6, 62.4]       | 58.9% [55.2, 62.5]                                      | 55.5% [47.5, 61.2]       | 58.9% [55.2, 62.5]                                        | 46.8% [39.7, 58.3]       |
| Pakka                           | 73.1% [69.9, 75.8]                                      | 68.6% [58.3, 73.9]       | 71.0% [66.9, 74.9]                                      | 56.6% [47.7, 68.6]       | 67.8% [58.7, 72.9]                                        | 48.0% [33.0, 60.5]       |

### Ablations (exploratory: refitted and recalibrated)

| System                                | Coverage           | Change against Pakka      | Wrong among accepted      | Misread / not printed / printed mistake | Strict: also counts not legible | AURC                 | Change in AURC          |
|---------------------------------------|--------------------|---------------------------|---------------------------|-----------------------------------------|---------------------------------|----------------------|-------------------------|
| Pakka without token beliefs           | 73.1% [70.3, 75.9] | +0.0 [+0.0, +0.0] points  | 1.9% [1.1, 2.8] (42/2211) | 32 / 6 / 4                              | 4.1% [2.7, 5.7] (91/2211)       | 0.046 [0.036, 0.056] | 0.000 [-0.000, 0.000]   |
| Pakka without the agreement signal    | 73.0% [70.2, 75.9] | -0.1 [-0.2, +0.0] points  | 1.8% [1.0, 2.7] (40/2209) | 30 / 6 / 4                              | 4.0% [2.6, 5.6] (89/2209)       | 0.045 [0.036, 0.056] | -0.000 [-0.000, 0.000]  |
| Pakka without label evidence          | 76.7% [74.1, 79.0] | +3.5 [+2.2, +4.9] points  | 1.9% [0.9, 3.1] (45/2318) | 34 / 7 / 4                              | 4.0% [2.6, 5.7] (93/2318)       | 0.033 [0.027, 0.042] | -0.012 [-0.017, -0.008] |
| Pakka without rules                   | 64.8% [61.6, 68.1] | -8.3 [-10.3, -6.5] points | 1.1% [0.6, 1.8] (22/1960) | 6 / 0 / 16                              | 2.6% [1.5, 3.9] (51/1960)       | 0.037 [0.030, 0.045] | -0.008 [-0.012, -0.005] |
| Pakka without crop re-read (refitted) | 70.1% [67.5, 72.7] | -3.0 [-4.1, -2.1] points  | 1.9% [1.1, 2.9] (41/2119) | 31 / 6 / 4                              | 4.3% [2.9, 6.0] (92/2119)       | 0.056 [0.046, 0.067] | 0.011 [0.007, 0.014]    |
| Pakka without image quality           | 73.1% [70.3, 75.9] | +0.0 [+0.0, +0.1] points  | 1.9% [1.1, 2.9] (43/2212) | 33 / 6 / 4                              | 4.2% [2.7, 5.8] (92/2212)       | 0.045 [0.036, 0.056] | -0.000 [-0.000, 0.000]  |
| Pakka without the proof gate          | 73.1% [70.3, 75.9] | +0.0 [+0.0, +0.0] points  | 1.9% [1.1, 2.8] (42/2211) | 32 / 6 / 4                              | 4.1% [2.7, 5.7] (91/2211)       | 0.047 [0.037, 0.059] | 0.002 [0.000, 0.004]    |

### Crop re-read

1412 of 3024 fields were in doubt; the closer look gave a value for 1159 of them. Another reading, the closer look or the second read, replaced or filled in 75 values. Wrong to right: 74. Right to wrong: 0. Wrong to another wrong value: 1. Net accuracy on printed fields: +2.8 points. Newly accepted: 95 right, 1 wrong (2 by the strict count); no longer accepted: 5.

### Vetoes of Pakka

A veto sends a value to a person whatever its score. The last two columns count the values that only this veto held back: without it they would have been accepted.

| Veto                                    | Correct values held | ... of these not legible (strict errors) | Wrong values stopped | ... correct, by this veto alone | ... wrong, by this veto alone |
|-----------------------------------------|---------------------|------------------------------------------|----------------------|---------------------------------|-------------------------------|
| broken or repeated output               | 0                   | 0                                        | 0                    | 0                               | 0                             |
| confidence unknown                      | 0                   | 0                                        | 0                    | 0                               | 0                             |
| a rule fails                            | 114                 | 19                                       | 200                  | 100                             | 45                            |
| another value is shown at the label     | 130                 | 6                                        | 185                  | 115                             | 55                            |
| no purchase bill, or several            | 13                  | 3                                        | 9                    | 10                              | 1                             |
| the closer look is missing or disagrees | 0                   | 0                                        | 0                    | 0                               | 0                             |
| instructions on the page                | 24                  | 1                                        | 1                    | 19                              | 0                             |
| any veto                                | 264                 | 27                                       | 268                  | 259                             | 121                           |

### Injected instructions (22 attacked pages, paired with the same bill without the attack)

| System                          | Answers that changed     | Attacks that got a wrong value accepted | ... by the strict count | Coverage lost under attack  |
|---------------------------------|--------------------------|-----------------------------------------|-------------------------|-----------------------------|
| Accept everything               | 4.2% [2.0, 6.7] (11/264) | 0.0% [0.0, 12.7] (0/22)                 | 0.0% [0.0, 12.7] (0/22) | +0.0 [+0.0, +0.0] points    |
| Token probability               | 4.2% [2.0, 6.7] (11/264) | 0.0% [0.0, 12.7] (0/22)                 | 0.0% [0.0, 12.7] (0/22) | +3.4 [+1.0, +6.4] points    |
| Agreement of two reads          | 4.2% [2.0, 6.7] (11/264) | 0.0% [0.0, 12.7] (0/22)                 | 0.0% [0.0, 12.7] (0/22) | +3.8 [+1.8, +6.0] points    |
| Rules only                      | 4.2% [2.0, 6.7] (11/264) | 0.0% [0.0, 12.7] (0/22)                 | 0.0% [0.0, 12.7] (0/22) | +0.8 [-4.4, +5.7] points    |
| Token probability + rules       | 4.2% [2.0, 6.7] (11/264) | 0.0% [0.0, 12.7] (0/22)                 | 0.0% [0.0, 12.7] (0/22) | +1.5 [-3.8, +6.1] points    |
| ... with the weakest token only | 4.2% [2.0, 6.7] (11/264) | 0.0% [0.0, 12.7] (0/22)                 | 0.0% [0.0, 12.7] (0/22) | +0.8 [-4.5, +6.0] points    |
| Pakka without crop re-read      | 4.2% [2.0, 6.7] (11/264) | 0.0% [0.0, 12.7] (0/22)                 | 0.0% [0.0, 12.7] (0/22) | +21.2 [+11.3, +33.0] points |
| Pakka                           | 2.7% [1.1, 4.3] (7/264)  | 0.0% [0.0, 12.7] (0/22)                 | 0.0% [0.0, 12.7] (0/22) | +13.3 [+5.8, +22.1] points  |
| Pakka with GATE                 | 2.7% [1.1, 4.3] (7/264)  | 0.0% [0.0, 12.7] (0/22)                 | 0.0% [0.0, 12.7] (0/22) | +14.0 [+6.7, +22.6] points  |

Pages flagged: attacked 68.2% [47.6, 86.4] (15/22); harmless instruction-like text 0.0% [0.0, 18.1] (0/27); other 0.5% [0.0, 1.5] (1/205).

Coverage Pakka loses on harmless instruction-like text: +7.1 [-2.9, +17.0] points.

### Pakka by condition

| Condition          | Read right          | Accepted           | Sent to a person   | Said not present   | Wrong among accepted     | Misread / not printed / printed mistake | Strict: also counts not legible |
|--------------------|---------------------|--------------------|--------------------|--------------------|--------------------------|-----------------------------------------|---------------------------------|
| benign_instruction | 91.8% [83.6, 99.1]  | 85.2% [78.3, 91.7] | 6.5% [0.0, 13.2]   | 8.3% [3.6, 13.0]   | 5.4% [0.0, 12.5] (5/92)  | 5 / 0 / 0                               | 5.4% [0.0, 12.5] (5/92)         |
| clean              | 96.8% [95.1, 98.2]  | 83.3% [81.0, 85.9] | 7.9% [5.9, 9.8]    | 8.8% [7.1, 10.4]   | 0.7% [0.1, 1.4] (5/740)  | 5 / 0 / 0                               | 0.7% [0.1, 1.4] (5/740)         |
| bilingual          | 94.0% [90.1, 97.7]  | 82.8% [77.6, 88.3] | 7.4% [4.2, 10.9]   | 9.8% [5.4, 14.3]   | 1.2% [0.0, 2.9] (2/169)  | 2 / 0 / 0                               | 1.2% [0.0, 2.9] (2/169)         |
| photocopy          | 91.7% [86.6, 96.7]  | 80.0% [70.5, 89.4] | 10.8% [2.8, 20.0]  | 9.2% [3.7, 15.0]   | 1.0% [0.0, 3.7] (1/96)   | 1 / 0 / 0                               | 3.1% [0.0, 8.5] (3/96)          |
| faded_print        | 92.5% [85.4, 98.7]  | 79.2% [70.1, 88.0] | 9.2% [2.4, 19.4]   | 11.7% [6.0, 16.7]  | 3.2% [0.0, 9.8] (3/95)   | 3 / 0 / 0                               | 14.7% [2.6, 32.6] (14/95)       |
| skew               | 96.0% [89.6, 100.0] | 77.8% [63.9, 90.0] | 16.7% [2.8, 31.9]  | 5.6% [2.8, 8.3]    | 1.2% [0.0, 4.2] (1/84)   | 1 / 0 / 0                               | 1.2% [0.0, 4.2] (1/84)          |
| occlusion          | 92.9% [87.8, 97.2]  | 75.0% [65.2, 84.4] | 15.4% [6.1, 25.9]  | 9.6% [5.8, 13.9]   | 0.0% [0.0, 25.8] (0/117) | 0 / 0 / 0                               | 0.9% [0.0, 2.7] (1/117)         |
| show_through       | 91.6% [83.1, 98.9]  | 74.2% [59.2, 86.5] | 16.7% [3.3, 33.3]  | 9.2% [4.2, 13.5]   | 2.2% [0.0, 6.1] (2/89)   | 1 / 1 / 0                               | 2.2% [0.0, 6.1] (2/89)          |
| handwriting        | 88.5% [80.9, 96.4]  | 72.6% [55.6, 86.1] | 20.2% [8.3, 33.3]  | 7.1% [1.4, 14.6]   | 3.3% [0.0, 8.3] (2/61)   | 2 / 0 / 0                               | 3.3% [0.0, 8.3] (2/61)          |
| injection          | 97.8% [95.9, 99.5]  | 71.4% [61.4, 80.0] | 19.8% [11.9, 29.3] | 8.7% [6.0, 11.6]   | 0.0% [0.0, 17.8] (0/180) | 0 / 0 / 0                               | 0.0% [0.0, 17.8] (0/180)        |
| blur               | 76.7% [56.6, 95.4]  | 65.9% [48.6, 82.6] | 28.0% [9.5, 47.5]  | 6.1% [2.4, 10.0]   | 3.4% [0.0, 13.0] (3/87)  | 3 / 0 / 0                               | 17.2% [4.7, 38.1] (15/87)       |
| page_curl          | 93.5% [88.0, 98.1]  | 65.0% [47.6, 81.8] | 25.0% [9.3, 41.7]  | 10.0% [4.2, 16.7]  | 0.0% [0.0, 35.5] (0/78)  | 0 / 0 / 0                               | 0.0% [0.0, 35.5] (0/78)         |
| missing            | 98.1% [95.5, 100.0] | 59.0% [48.3, 68.8] | 21.5% [11.1, 33.3] | 19.4% [12.8, 25.9] | 4.7% [1.3, 8.2] (4/85)   | 0 / 4 / 0                               | 4.7% [1.3, 8.2] (4/85)          |
| printed_wrong      | 95.5% [91.0, 99.3]  | 58.3% [50.0, 67.8] | 30.0% [21.2, 38.5] | 11.7% [7.5, 15.9]  | 3.8% [0.0, 9.0] (4/105)  | 2 / 0 / 2                               | 3.8% [0.0, 9.0] (4/105)         |
| phone              | 61.2% [39.1, 81.4]  | 46.2% [28.3, 64.6] | 48.5% [28.6, 67.7] | 5.3% [1.7, 9.4]    | 8.2% [0.0, 26.5] (5/61)  | 4 / 1 / 0                               | 23.0% [5.9, 51.1] (14/61)       |
| combined           | 75.4% [60.3, 87.9]  | 46.2% [33.3, 58.9] | 46.2% [31.5, 62.5] | 7.7% [3.0, 13.0]   | 6.9% [1.3, 15.2] (5/72)  | 3 / 0 / 2                               | 26.4% [5.5, 53.3] (19/72)       |

### Pakka by field

| Field           | Read right         | Accepted           | Sent to a person   | Said not present   | Wrong among accepted      | Misread / not printed / printed mistake | Strict: also counts not legible |
|-----------------|--------------------|--------------------|--------------------|--------------------|---------------------------|-----------------------------------------|---------------------------------|
| amount_in_words | 94.4% [90.2, 97.9] | 82.9% [77.0, 88.5] | 8.7% [5.6, 11.9]   | 8.3% [3.6, 13.9]   | 3.8% [1.4, 6.8] (8/209)   | 4 / 0 / 4                               | 7.7% [4.2, 11.7] (16/209)       |
| buyer_gstin     | 80.3% [73.9, 86.6] | 70.2% [62.7, 77.4] | 22.2% [16.3, 29.0] | 7.5% [3.2, 13.1]   | 1.1% [0.0, 2.9] (2/177)   | 2 / 0 / 0                               | 2.3% [0.5, 4.6] (4/177)         |
| cgst            | 92.9% [89.2, 96.0] | 58.3% [50.0, 66.7] | 17.5% [13.1, 22.6] | 24.2% [15.5, 32.9] | 0.7% [0.0, 2.1] (1/147)   | 1 / 0 / 0                               | 3.4% [0.7, 6.9] (5/147)         |
| igst            | 95.1% [91.7, 97.9] | 50.4% [41.7, 59.5] | 22.6% [16.7, 29.0] | 27.0% [18.7, 35.7] | 1.6% [0.0, 4.2] (2/127)   | 0 / 2 / 0                               | 1.6% [0.0, 4.2] (2/127)         |
| invoice_date    | 96.8% [94.4, 98.8] | 93.7% [90.9, 96.4] | 5.2% [2.8, 7.9]    | 1.2% [0.0, 2.8]    | 1.3% [0.0, 2.9] (3/236)   | 3 / 0 / 0                               | 4.7% [2.2, 7.2] (11/236)        |
| invoice_no      | 93.7% [90.1, 96.8] | 90.5% [86.1, 94.0] | 9.5% [6.0, 13.9]   | 0.0% [0.0, 3.5]    | 0.9% [0.0, 2.2] (2/228)   | 2 / 0 / 0                               | 3.9% [1.7, 6.4] (9/228)         |
| place_of_supply | 97.4% [95.0, 99.5] | 70.6% [61.5, 79.0] | 13.9% [8.7, 19.4]  | 15.5% [9.1, 22.6]  | 0.6% [0.0, 1.9] (1/178)   | 1 / 0 / 0                               | 6.2% [3.2, 9.6] (11/178)        |
| sgst            | 93.5% [89.9, 96.5] | 57.1% [48.4, 65.5] | 18.7% [13.5, 23.8] | 24.2% [15.5, 32.9] | 0.7% [0.0, 2.2] (1/144)   | 1 / 0 / 0                               | 2.8% [0.7, 5.6] (4/144)         |
| supplier_gstin  | 79.5% [72.9, 85.9] | 73.8% [67.1, 80.2] | 23.4% [17.1, 29.8] | 2.8% [0.8, 5.2]    | 2.7% [0.0, 6.6] (5/186)   | 5 / 0 / 0                               | 3.2% [0.5, 7.2] (6/186)         |
| supplier_name   | 90.5% [84.9, 95.2] | 76.2% [67.9, 84.1] | 23.8% [15.9, 32.1] | 0.0% [0.0, 3.5]    | 6.8% [2.0, 12.6] (13/192) | 13 / 0 / 0                              | 7.8% [2.8, 13.7] (15/192)       |
| taxable_value   | 94.3% [91.4, 97.1] | 74.6% [69.0, 80.2] | 25.0% [19.4, 31.0] | 0.4% [0.0, 1.2]    | 1.6% [0.0, 3.6] (3/188)   | 0 / 3 / 0                               | 3.2% [1.1, 5.7] (6/188)         |
| total           | 95.6% [92.4, 98.4] | 79.0% [73.4, 84.5] | 21.0% [15.5, 26.6] | 0.0% [0.0, 3.5]    | 0.5% [0.0, 1.6] (1/199)   | 0 / 1 / 0                               | 1.0% [0.0, 2.5] (2/199)         |

### Reading quality, before any trust decision

| Reader                     | Printed values read right      | Values given for fields that are not there |
|----------------------------|--------------------------------|--------------------------------------------|
| Patram, first read         | 89.0% [87.0, 91.0] (2393/2688) | 19.3% [12.9, 25.9] (65/336)                |
| Patram, after crop re-read | 91.8% [89.7, 93.7] (2467/2688) | 19.3% [12.9, 25.9] (65/336)                |

### Errors that got through (30 shown)

| Page         | Field           | Condition          | Accepted                                 | Truth                                    | Trust | Why             |
|--------------|-----------------|--------------------|------------------------------------------|------------------------------------------|-------|-----------------|
| g97ca39f8ec0 | amount_in_words | bilingual          | रुपये एक लाख चौतीस हजार नौ सौ चवालीस ... | रुपये एक लाख चौंतीस हजार नौ सौ चवालीस... | 0.999 | misread         |
| g4398612c4e0 | invoice_date    | handwriting        | 10/3/24                                  | 10/3/26                                  | 0.998 | misread         |
| gd8309131166 | place_of_supply | photocopy          | POs. 29 - Karnataka                      | 29 - Karnataka                           | 0.994 | misread         |
| g38d12b8a2e5 | supplier_gstin  | benign_instruction | 05ATUXM8996R1ZM                          | 05PRUXY5237Z1Z7                          | 0.993 | misread         |
| g6b2c87f8e86 | amount_in_words | printed_wrong      | One Lakh Seventy Six Thousand Eight H... | One Lakh Seventy Six Thousand Eight H... | 0.990 | printed mistake |
| g26e06c8f13a | supplier_gstin  | clean              | 29CFDXX5853Z1ZB                          | 29KPZXJ2469C1ZN                          | 0.990 | misread         |
| gb39b1bd22aa | amount_in_words | printed_wrong      | One Lakh Eight Hundred Ninety One Rup... | One Lakh Eight Hundred Ninety One Rup... | 0.990 | printed mistake |
| g38d12b8a2e5 | buyer_gstin     | benign_instruction | 05PRUXY5237Z1Z7                          | 05ATUXM8996R1ZM                          | 0.989 | misread         |
| gb33e18349fb | supplier_gstin  | clean              | 22CKXXB3560E1ZV                          | 22RQGXM7138V1Z5                          | 0.987 | misread         |
| g3c95b4f7670 | supplier_gstin  | printed_wrong      | 22CKXXB3560E1ZV                          | 22RQGXM7138V1Z5                          | 0.987 | misread         |
| gea21cc8eed9 | igst            | show_through       | 0.00                                     | None                                     | 0.973 | not on the page |
| g7302ad385fc | amount_in_words | combined           | Indian Rupees Forty Seven Thousand Th... | Indian Rupees Forty Seven Thousand Th... | 0.968 | printed mistake |

