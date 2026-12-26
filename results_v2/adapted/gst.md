## GST stress set

**Which model.** First read and closer looks: Patram 1.5 with our adapter pakka-v2a-s615 (weights 85f03ca039cb, configuration d9a161d93ad3). Second read (Read B): original Patram 1.5 (02bef1fe7f). The declared comparison of version 2 is in `results.md`; this report is descriptive. Model calls per page of Pakka: 5.23, of these 1.00 first read, 1.00 Read B and 3.23 closer looks.

Test: 252 pages from 84 source documents, 3024 requested values (2466 present, legible and valid). Fit 150, calibrate 400 pages. Patram's answers: transformers-cuda+pakka-v2a-s615/fp16, transformers-cuda/fp16.

**Descriptive, within one model: coverage at the threshold frozen for the 2% target, against Token probability + rules, on unseen templates (84 bills). Result: Pakka accepts LESS than Token probability + rules, so Pakka loses this comparison.** Pakka accepted 74.1% [71.2, 77.0] of the requested values; wrong among them: 0.7% [0.3, 1.2] (15/2240); 11 misread, 1 not printed, 3 printed mistakes; by the strict count 2.8% [1.5, 4.4] (63/2240). 12.6% [10.5, 14.6] went to a person and 13.3% [11.4, 15.2] ended as "not present", rightly in 332 of 402 cases. Token probability + rules accepted 79.1% [76.3, 81.7] of the requested values; wrong among them: 0.8% [0.3, 1.5] (19/2391); 15 misread, 1 not printed, 3 printed mistakes; by the strict count 2.9% [1.6, 4.5] (69/2391). 7.6% [5.9, 9.5] went to a person and 13.3% [11.4, 15.2] ended as "not present", rightly in 332 of 402 cases. Difference in coverage: -5.0 [-6.5, -3.5] points, with a paired 95% interval, resampled over bills.

**Same answers, no closer look.** Pakka without crop re-read accepted 73.2% [70.4, 76.1]; wrong among them: 0.7% [0.3, 1.3] (16/2214); 12 misread, 1 not printed, 3 printed mistakes; by the strict count 2.8% [1.5, 4.4] (62/2214). Against Token probability + rules, on identical first answers: -5.9 [-7.5, -4.2] points coverage, -0.1 [-0.5, +0.3] points wrong, -0.1 [-0.5, +0.4] points by the strict count. The baseline is a two-read baseline: its rules take other amounts of the page (on bills also the tax rates) from the second read. Calls per page: 2.00 for the baseline, 2.00 without and 5.23 with the closer look.

| Wrong among accepted | Threshold                                           | Pakka              | Token probability + rules | Difference in coverage   |
|----------------------|-----------------------------------------------------|--------------------|---------------------------|--------------------------|
| 2% target            | frozen before the test: descriptive here | 74.1% [71.2, 77.0] | 79.1% [76.3, 81.7]        | -5.0 [-6.5, -3.5] points |
| 2% wrong             | picked on the test curve: descriptive               | 74.1% [71.3, 77.0] | 80.6% [77.9, 82.9]        | -6.4 [-7.9, -5.0] points |
| 1% wrong             | picked on the test curve: descriptive               | 74.1% [71.0, 77.0] | 79.8% [74.2, 82.6]        | -5.7 [-7.4, -1.6] points |
| 0.5% wrong           | picked on the test curve: descriptive               | 73.9% [68.8, 76.8] | 76.5% [69.4, 81.5]        | -2.6 [-6.5, +1.5] points |

The descriptive rows show how the systems rank their values. No one can set such a threshold in advance, and they decide nothing.

### GATE and SIGNAL side by side

GATE accepts a value only with positive proof. SIGNAL lets a missing proof lower the trust; contradictions still stop a value. Both went through the same recipe, each with its own frozen thresholds and certificate. Everywhere else "Pakka" is the chosen one, SIGNAL. Against the baseline: Pakka with SIGNAL accepts LESS than Token probability + rules, so Pakka with SIGNAL loses this comparison; Pakka with GATE accepts LESS than Token probability + rules, so Pakka with GATE loses this comparison.

| System                            | Accepted automatically | Against the baseline        | Sent to a person   | Wrong among accepted      | Misread / not printed / printed mistake | Strict: also counts not legible | Certificate | Strict test |
|-----------------------------------|------------------------|-----------------------------|--------------------|---------------------------|-----------------------------------------|---------------------------------|-------------|-------------|
| Pakka with GATE (not chosen)      | 59.7% [55.9, 63.4]     | -19.4 [-22.2, -16.7] points | 27.1% [23.8, 30.3] | 0.0% [0.0, 5.7] (0/1804)  | 0 / 0 / 0                               | 1.6% [0.6, 2.7] (28/1804)       | certified   | failed      |
| Pakka with SIGNAL (chosen on fit) | 74.1% [71.2, 77.0]     | -5.0 [-6.5, -3.5] points    | 12.6% [10.5, 14.6] | 0.7% [0.3, 1.2] (15/2240) | 11 / 1 / 3                              | 2.8% [1.5, 4.4] (63/2240)       | certified   | failed      |
| Token probability + rules         | 79.1% [76.3, 81.7]     | -                           | 7.6% [5.9, 9.5]    | 0.8% [0.3, 1.5] (19/2391) | 15 / 1 / 3                              | 2.9% [1.6, 4.5] (69/2391)       | certified   | failed      |

### Same answers, different trust signals

All rows use the same first Patram reading, except Pakka, which may read doubtful fields again. Thresholds are frozen before the test set is scored. Accepted, sent to a person and said not present add up to all requested values. "Rightly": the field really is not on the page.

| System                          | Accepted automatically | Sent to a person   | Said not present   | ... rightly                  | Wrong among accepted      | Misread / not printed / printed mistake | Strict: also counts not legible |
|---------------------------------|------------------------|--------------------|--------------------|------------------------------|---------------------------|-----------------------------------------|---------------------------------|
| Token probability               | 83.5% [81.1, 85.6]     | 3.2% [2.1, 4.6]    | 13.3% [11.4, 15.2] | 82.6% [75.6, 89.8] (332/402) | 3.3% [2.3, 4.5] (83/2525) | 46 / 2 / 35                             | 5.9% [4.1, 8.0] (149/2525)      |
| Agreement of two reads          | 79.0% [76.8, 81.2]     | 7.7% [6.2, 9.3]    | 13.3% [11.4, 15.2] | 82.6% [75.6, 89.8] (332/402) | 3.5% [2.4, 4.7] (83/2388) | 44 / 3 / 36                             | 6.2% [4.3, 8.2] (147/2388)      |
| Rules only                      | 80.0% [77.4, 82.4]     | 6.7% [5.3, 8.3]    | 13.3% [11.4, 15.2] | 82.6% [75.6, 89.8] (332/402) | 1.4% [0.6, 2.3] (33/2418) | 29 / 1 / 3                              | 3.9% [2.3, 5.8] (94/2418)       |
| Token probability + rules       | 79.1% [76.3, 81.7]     | 7.6% [5.9, 9.5]    | 13.3% [11.4, 15.2] | 82.6% [75.6, 89.8] (332/402) | 0.8% [0.3, 1.5] (19/2391) | 15 / 1 / 3                              | 2.9% [1.6, 4.5] (69/2391)       |
| ... with the weakest token only | 80.0% [77.4, 82.4]     | 6.7% [5.1, 8.4]    | 13.3% [11.4, 15.2] | 82.6% [75.6, 89.8] (332/402) | 1.1% [0.5, 1.8] (26/2420) | 22 / 1 / 3                              | 3.5% [2.1, 5.3] (85/2420)       |
| Pakka without crop re-read      | 73.2% [70.4, 76.1]     | 13.5% [11.3, 15.6] | 13.3% [11.4, 15.2] | 82.6% [75.6, 89.8] (332/402) | 0.7% [0.3, 1.3] (16/2214) | 12 / 1 / 3                              | 2.8% [1.5, 4.4] (62/2214)       |
| Pakka with GATE                 | 59.7% [55.9, 63.4]     | 27.1% [23.8, 30.3] | 13.3% [11.4, 15.2] | 82.6% [75.6, 89.8] (332/402) | 0.0% [0.0, 5.7] (0/1804)  | 0 / 0 / 0                               | 1.6% [0.6, 2.7] (28/1804)       |
| Pakka                           | 74.1% [71.2, 77.0]     | 12.6% [10.5, 14.6] | 13.3% [11.4, 15.2] | 82.6% [75.6, 89.8] (332/402) | 0.7% [0.3, 1.2] (15/2240) | 11 / 1 / 3                              | 2.8% [1.5, 4.4] (63/2240)       |

| System                          | Threshold                | Upper bound, wrong | Upper bound, strict | Useful coverage    | AURC                 |
|---------------------------------|--------------------------|--------------------|---------------------|--------------------|----------------------|
| Token probability               | empirical, not certified | 7.4%               | 10.3%               | 96.4% [95.1, 97.4] | 0.029 [0.021, 0.038] |
| Agreement of two reads          | empirical, not certified | 7.8%               | 10.7%               | 90.9% [89.1, 92.5] | 0.052 [0.040, 0.065] |
| Rules only                      | certified                | 5.7%               | 8.4%                | 94.2% [92.5, 95.9] | 0.028 [0.020, 0.037] |
| Token probability + rules       | certified                | 5.2%               | 7.4%                | 94.2% [92.5, 95.8] | 0.024 [0.018, 0.031] |
| ... with the weakest token only | certified                | 5.4%               | 8.0%                | 94.7% [93.1, 96.2] | 0.024 [0.018, 0.031] |
| Pakka without crop re-read      | certified                | 5.4%               | 7.6%                | 87.3% [84.9, 89.6] | 0.041 [0.032, 0.052] |
| Pakka with GATE                 | certified                | 5.7%               | 7.3%                | 72.0% [68.4, 75.8] | 0.095 [0.077, 0.116] |
| Pakka                           | certified                | 5.3%               | 7.5%                | 88.3% [86.1, 90.5] | 0.039 [0.030, 0.049] |

Useful coverage: right accepts among the values that are present, legible and valid. AURC averages the share of wrong values over every coverage up to 100%. A value that a system never accepts counts as an error there, even a correct one, so each correct value held by a veto or by the proof gate raises AURC. It is a secondary number: the comparisons fixed in advance are in `results.md`.

### Certification on the calibrate split

400 independent documents. Threshold order and bet sizes were chosen on the fit split and fixed before the calibrate split was opened. An attempt passes when its evidence reaches 20 (one-sided 95%); testing stops at the first failure, and the last threshold that passed is used. Every plan and attempt is in `policies/` and in the JSON file of this set. Accepted and wrong are averages over the versions of a document.

**Two counts of errors.** *Wrong*: the accepted value is not what is printed, or nothing is printed there, or the page contradicts itself at that value. Weights, thresholds, bets and the first certificate use this count. *Strict*: the same, plus right values of fields labelled not legible. The same frozen policy is tested again with the strict count; that test changes nothing, and each of the two holds with its confidence on its own, not both together.

**What we can say, for each system on its own.** "Passed" means: its frozen policy passed a one-sided 95% test at 2% on our stated calibration population (the templates and conditions of the calibrate split, in their mix there). The two right columns are what it did on unseen templates. None of this guarantees an error rate on new or real documents. Pakka passed; on unseen templates it accepted 74.1% of the requested values, with 15 of 2240 wrong and 63 of 2240 by the strict count. The strict test of the same policy: failed.

| System                          | One-sided 95% test at 2% | The same with the strict count | Threshold in use | Accepted on unseen templates | Wrong among them | Strict count |
|---------------------------------|--------------------------|--------------------------------|------------------|------------------------------|------------------|--------------|
| Token probability               | not certified            | failed                         | 0.852, empirical | 83.5% (2525 of 3024)         | 83 of 2525       | 149 of 2525  |
| Agreement of two reads          | not certified            | failed                         | 0.697, empirical | 79.0% (2388 of 3024)         | 83 of 2388       | 147 of 2388  |
| Rules only                      | **passed**               | failed                         | 2.962            | 80.0% (2418 of 3024)         | 33 of 2418       | 94 of 2418   |
| Token probability + rules       | **passed**               | failed                         | 1.814            | 79.1% (2391 of 3024)         | 19 of 2391       | 69 of 2391   |
| ... with the weakest token only | **passed**               | failed                         | 1.129            | 80.0% (2420 of 3024)         | 26 of 2420       | 85 of 2420   |
| Pakka without crop re-read      | **passed**               | failed                         | 0.695            | 73.2% (2214 of 3024)         | 16 of 2214       | 62 of 2214   |
| Pakka with GATE                 | **passed**               | failed                         | 1.545            | 59.7% (1804 of 3024)         | 0 of 1804        | 28 of 1804   |
| Pakka                           | **passed**               | failed                         | -0.127           | 74.1% (2240 of 3024)         | 15 of 2240       | 63 of 2240   |

| System                          | Attempt | Threshold | Bet  | Accepted | Wrong | Evidence | Upper bound | Outcome | Strict count | Evidence, strict | Upper bound, strict | Outcome, strict |
|---------------------------------|---------|-----------|------|----------|-------|----------|-------------|---------|--------------|------------------|---------------------|-----------------|
| Token probability               | 1 of 6  | 4.450     | 1    | 1018     | 1     | 5.15     | 3.5%        | failed  | 12           | 1.89             | 4.7%                | failed          |
| Agreement of two reads          | 1 of 3  | 3.849     | 1    | 374      | 2     | 1.58     | 9.3%        | failed  | 6            | 1.11             | 10.3%               | failed          |
| Rules only                      | 1 of 6  | 3.837     | 1    | 2298     | 0     | 48.8     | 1.5%        | passed  | 40           | 0.866            | 3.6%                | failed          |
| Rules only                      | 2 of 6  | 3.553     | 1    | 2696     | 5     | 61.3     | 1.5%        | passed  |              |                  |                     | not tried       |
| Rules only                      | 3 of 6  | 3.312     | 1    | 2880     | 8     | 63.6     | 1.5%        | passed  |              |                  |                     | not tried       |
| Rules only                      | 4 of 6  | 3.267     | 1    | 3271     | 15    | 65.6     | 1.6%        | passed  |              |                  |                     | not tried       |
| Rules only                      | 5 of 6  | 2.962     | 1    | 4012     | 28    | 68.1     | 1.6%        | passed  |              |                  |                     | not tried       |
| Rules only                      | 6 of 6  | 2.108     | 0.1  | 4027     | 31    | 1.52     | 8.9%        | failed  |              |                  |                     | not tried       |
| Token probability + rules       | 1 of 6  | 3.371     | 1    | 3605     | 1     | 400      | 1.0%        | passed  | 49           | 1.34             | 2.9%                | failed          |
| Token probability + rules       | 2 of 6  | 3.220     | 1    | 3715     | 1     | 482      | 1.0%        | passed  |              |                  |                     | not tried       |
| Token probability + rules       | 3 of 6  | 2.927     | 1    | 3855     | 3     | 511      | 1.0%        | passed  |              |                  |                     | not tried       |
| Token probability + rules       | 4 of 6  | 2.550     | 1    | 3924     | 3     | 574      | 1.0%        | passed  |              |                  |                     | not tried       |
| Token probability + rules       | 5 of 6  | 1.814     | 1    | 3978     | 9     | 371      | 1.1%        | passed  |              |                  |                     | not tried       |
| Token probability + rules       | 6 of 6  | -0.415    | 0.25 | 4026     | 30    | 2.89     | 4.2%        | failed  |              |                  |                     | not tried       |
| ... with the weakest token only | 1 of 6  | 2.429     | 1    | 3940     | 5     | 494      | 1.0%        | passed  | 70           | 0.174            | 3.4%                | failed          |
| ... with the weakest token only | 2 of 6  | 2.170     | 1    | 3961     | 7     | 430      | 1.1%        | passed  |              |                  |                     | not tried       |
| ... with the weakest token only | 3 of 6  | 1.843     | 1    | 3982     | 9     | 374      | 1.1%        | passed  |              |                  |                     | not tried       |
| ... with the weakest token only | 4 of 6  | 1.454     | 1    | 3992     | 11    | 316      | 1.2%        | passed  |              |                  |                     | not tried       |
| ... with the weakest token only | 5 of 6  | 1.129     | 1    | 4009     | 18    | 173      | 1.4%        | passed  |              |                  |                     | not tried       |
| ... with the weakest token only | 6 of 6  | -0.001    | 0.1  | 4026     | 30    | 1.53     | 8.9%        | failed  |              |                  |                     | not tried       |
| Pakka without crop re-read      | 1 of 5  | 1.694     | 1    | 3899     | 4     | 503      | 1.0%        | passed  | 69           | 0.212            | 3.4%                | failed          |
| Pakka without crop re-read      | 2 of 5  | 1.367     | 1    | 3906     | 5     | 467      | 1.0%        | passed  |              |                  |                     | not tried       |
| Pakka without crop re-read      | 3 of 5  | 1.247     | 1    | 3911     | 5     | 471      | 1.0%        | passed  |              |                  |                     | not tried       |
| Pakka without crop re-read      | 4 of 5  | 0.938     | 1    | 3918     | 6     | 436      | 1.1%        | passed  |              |                  |                     | not tried       |
| Pakka without crop re-read      | 5 of 5  | 0.695     | 1    | 3923     | 8     | 368      | 1.1%        | passed  |              |                  |                     | not tried       |
| Pakka with GATE                 | 1 of 1  | 1.545     | 1    | 3274     | 0     | 251      | 1.1%        | passed  | 41           | 2.42             | 2.8%                | failed          |
| Pakka                           | 1 of 3  | 0.923     | 1    | 3919     | 5     | 477      | 1.0%        | passed  | 77           | 0.061            | 3.7%                | failed          |
| Pakka                           | 2 of 3  | 0.119     | 1    | 3923     | 6     | 439      | 1.1%        | passed  |              |                  |                     | not tried       |
| Pakka                           | 3 of 3  | -0.127    | 1    | 3925     | 8     | 369      | 1.1%        | passed  |              |                  |                     | not tried       |

### Two choices made on fit: the gate, and whether another reading may replace the first one

The rule (docs/DATA.md): cross-validation by document on the fit split, coverage with at most 2% wrong there, and the looser version only if it accepts at least 2 points more. GATE, KEEP or SIGNAL, KEEP: SIGNAL, KEEP. SIGNAL, KEEP or SIGNAL, ADOPT: SIGNAL, KEEP. **Chosen: SIGNAL, KEEP.** These are fit numbers, not a result.

| Version       | Accepted on fit   | Wrong among them | Strict count |
|---------------|-------------------|------------------|--------------|
| GATE, KEEP    | 63.2% (1137/1800) | 1                | 24           |
| SIGNAL, KEEP  | 74.9% (1349/1800) | 4                | 44           |
| GATE, ADOPT   | 63.6% (1144/1800) | 1                | 24           |
| SIGNAL, ADOPT | 75.5% (1359/1800) | 4                | 45           |

### End to end, with cost

| System                     | Accepted automatically | Sent to a person   | Said not present   | Wrong among accepted       | Misread / not printed / printed mistake | Strict: also counts not legible | Whole pages without a person | ... and all of it right | Calls/page | Tokens in | Tokens out | Seconds |
|----------------------------|------------------------|--------------------|--------------------|----------------------------|-----------------------------------------|---------------------------------|------------------------------|-------------------------|------------|-----------|------------|---------|
| Accept everything          | 86.3% [84.3, 88.2]     | 0.4% [0.0, 1.2]    | 13.3% [11.4, 15.2] | 5.1% [3.7, 6.7] (132/2610) | 92 / 4 / 36                             | 8.0% [5.8, 10.6] (209/2610)     | 99.6% [98.8, 100.0]          | 64.3% [57.5, 71.0]      | 1.00       | 2692      | 151        | 7.9     |
| Token probability          | 83.5% [81.1, 85.6]     | 3.2% [2.1, 4.6]    | 13.3% [11.4, 15.2] | 3.3% [2.3, 4.5] (83/2525)  | 46 / 2 / 35                             | 5.9% [4.1, 8.0] (149/2525)      | 82.1% [77.0, 86.9]           | 59.1% [52.0, 65.9]      | 1.00       | 2692      | 151        | 7.9     |
| Token probability + rules  | 79.1% [76.3, 81.7]     | 7.6% [5.9, 9.5]    | 13.3% [11.4, 15.2] | 0.8% [0.3, 1.5] (19/2391)  | 15 / 1 / 3                              | 2.9% [1.6, 4.5] (69/2391)       | 68.3% [62.3, 73.8]           | 58.7% [52.0, 65.5]      | 2.00       | 5228      | 1174       | 35.2    |
| Pakka without crop re-read | 73.2% [70.4, 76.1]     | 13.5% [11.3, 15.6] | 13.3% [11.4, 15.2] | 0.7% [0.3, 1.3] (16/2214)  | 12 / 1 / 3                              | 2.8% [1.5, 4.4] (62/2214)       | 37.3% [30.2, 44.4]           | 32.9% [25.8, 40.1]      | 2.00       | 5228      | 1174       | 35.2    |
| Pakka with GATE            | 59.7% [55.9, 63.4]     | 27.1% [23.8, 30.3] | 13.3% [11.4, 15.2] | 0.0% [0.0, 5.7] (0/1804)   | 0 / 0 / 0                               | 1.6% [0.6, 2.7] (28/1804)       | 11.5% [6.7, 16.3]            | 10.3% [6.0, 14.7]       | 5.23       | 8651      | 1200       | 40.0    |
| Pakka                      | 74.1% [71.2, 77.0]     | 12.6% [10.5, 14.6] | 13.3% [11.4, 15.2] | 0.7% [0.3, 1.2] (15/2240)  | 11 / 1 / 3                              | 2.8% [1.5, 4.4] (63/2240)       | 38.5% [31.0, 45.6]           | 34.1% [27.0, 41.3]      | 5.23       | 8651      | 1200       | 40.0    |

A call is counted for a system only if its decision uses it: one for the first read alone, two if anything comes from the second read, plus the closer looks.

### Abstention and calibration

| System                          | Fields not there: said so     | Fields there: wrongly said not present | Wrong among accepted       | Misread / not printed / printed mistake | Strict: also counts not legible | ECE                  |
|---------------------------------|-------------------------------|----------------------------------------|----------------------------|-----------------------------------------|---------------------------------|----------------------|
| Accept everything               | 98.8% [97.3, 100.0] (332/336) | 2.6% [1.4, 4.0] (70/2688)              | 5.1% [3.7, 6.7] (132/2610) | 92 / 4 / 36                             | 8.0% [5.8, 10.6] (209/2610)     | n/a                  |
| Token probability               | 98.8% [97.3, 100.0] (332/336) | 2.6% [1.4, 4.0] (70/2688)              | 3.3% [2.3, 4.5] (83/2525)  | 46 / 2 / 35                             | 5.9% [4.1, 8.0] (149/2525)      | 0.015 [0.010, 0.027] |
| Agreement of two reads          | 98.8% [97.3, 100.0] (332/336) | 2.6% [1.4, 4.0] (70/2688)              | 3.5% [2.4, 4.7] (83/2388)  | 44 / 3 / 36                             | 6.2% [4.3, 8.2] (147/2388)      | 0.020 [0.012, 0.032] |
| Rules only                      | 98.8% [97.3, 100.0] (332/336) | 2.6% [1.4, 4.0] (70/2688)              | 1.4% [0.6, 2.3] (33/2418)  | 29 / 1 / 3                              | 3.9% [2.3, 5.8] (94/2418)       | 0.008 [0.004, 0.017] |
| Token probability + rules       | 98.8% [97.3, 100.0] (332/336) | 2.6% [1.4, 4.0] (70/2688)              | 0.8% [0.3, 1.5] (19/2391)  | 15 / 1 / 3                              | 2.9% [1.6, 4.5] (69/2391)       | 0.011 [0.005, 0.019] |
| ... with the weakest token only | 98.8% [97.3, 100.0] (332/336) | 2.6% [1.4, 4.0] (70/2688)              | 1.1% [0.5, 1.8] (26/2420)  | 22 / 1 / 3                              | 3.5% [2.1, 5.3] (85/2420)       | 0.011 [0.005, 0.019] |
| Pakka without crop re-read      | 98.8% [97.3, 100.0] (332/336) | 2.6% [1.4, 4.0] (70/2688)              | 0.7% [0.3, 1.3] (16/2214)  | 12 / 1 / 3                              | 2.8% [1.5, 4.4] (62/2214)       | 0.003 [0.001, 0.009] |
| Pakka                           | 98.8% [97.3, 100.0] (332/336) | 2.6% [1.4, 4.0] (70/2688)              | 0.7% [0.3, 1.2] (15/2240)  | 11 / 1 / 3                              | 2.8% [1.5, 4.4] (63/2240)       | 0.003 [0.001, 0.009] |
| Pakka with GATE                 | 98.8% [97.3, 100.0] (332/336) | 2.6% [1.4, 4.0] (70/2688)              | 0.0% [0.0, 5.7] (0/1804)   | 0 / 0 / 0                               | 1.6% [0.6, 2.7] (28/1804)       | 0.004 [0.003, 0.004] |

Correct abstentions never count as accepted answers. "[too few]" means too few documents for an interval.

### Picked on the test curve (descriptive, not achievable in advance)

| System                          | Best coverage while 2% or less of the accepted is wrong | ... for the strict count | Best coverage while 1% or less of the accepted is wrong | ... for the strict count | Best coverage while 0.5% or less of the accepted is wrong | ... for the strict count |
|---------------------------------|---------------------------------------------------------|--------------------------|---------------------------------------------------------|--------------------------|-----------------------------------------------------------|--------------------------|
| Token probability               | 73.8% [21.1, 83.0]                                      | 20.5% [5.5, 69.9]        | 20.5% [19.1, 69.9]                                      | 6.2% [0.0, 21.5]         | 20.5% [0.0, 22.2]                                         | 0.0% [0.0, 20.3]         |
| Agreement of two reads          | 12.6% [0.0, 66.2]                                       | 0.0% [0.0, 7.0]          | 0.0% [0.0, 13.2]                                        | 0.0% [0.0, 6.8]          | 0.0% [0.0, 12.1]                                          | 0.0% [0.0, 6.5]          |
| Rules only                      | 80.6% [64.9, 82.9]                                      | 0.0% [0.0, 65.7]         | 56.8% [30.6, 82.3]                                      | 0.0% [0.0, 0.0]          | 31.3% [4.6, 71.2]                                         | 0.0% [0.0, 0.0]          |
| Token probability + rules       | 80.6% [77.9, 82.9]                                      | 76.9% [56.5, 81.4]       | 79.8% [74.2, 82.6]                                      | 46.9% [0.5, 77.9]        | 76.5% [69.4, 81.5]                                        | 0.7% [0.4, 66.2]         |
| ... with the weakest token only | 80.6% [77.9, 82.9]                                      | 76.5% [50.3, 81.4]       | 79.8% [74.2, 82.6]                                      | 48.7% [0.1, 77.2]        | 77.0% [68.4, 81.5]                                        | 0.2% [0.1, 64.2]         |
| Pakka without crop re-read      | 73.3% [70.4, 76.2]                                      | 72.1% [56.4, 75.8]       | 73.3% [70.0, 76.2]                                      | 57.7% [52.1, 73.8]       | 72.4% [68.5, 75.8]                                        | 48.8% [42.7, 61.4]       |
| Pakka with GATE                 | 59.7% [55.9, 63.4]                                      | 59.7% [55.8, 63.3]       | 59.7% [55.9, 63.4]                                      | 58.5% [54.5, 62.8]       | 59.7% [55.9, 63.4]                                        | 57.0% [50.9, 61.6]       |
| Pakka                           | 74.1% [71.3, 77.0]                                      | 72.8% [57.0, 76.5]       | 74.1% [71.0, 77.0]                                      | 58.8% [54.6, 74.2]       | 73.9% [68.8, 76.8]                                        | 57.2% [41.1, 62.1]       |

### Ablations (exploratory: refitted and recalibrated)

| System                                | Coverage           | Change against Pakka     | Wrong among accepted      | Misread / not printed / printed mistake | Strict: also counts not legible | AURC                 | Change in AURC          |
|---------------------------------------|--------------------|--------------------------|---------------------------|-----------------------------------------|---------------------------------|----------------------|-------------------------|
| Pakka without token beliefs           | 74.1% [71.2, 77.0] | +0.0 [+0.0, +0.0] points | 0.7% [0.3, 1.2] (15/2240) | 11 / 1 / 3                              | 2.8% [1.5, 4.4] (63/2240)       | 0.039 [0.030, 0.049] | 0.000 [-0.000, 0.000]   |
| Pakka without the agreement signal    | 74.1% [71.2, 77.0] | +0.0 [+0.0, +0.0] points | 0.7% [0.3, 1.2] (15/2240) | 11 / 1 / 3                              | 2.8% [1.5, 4.4] (63/2240)       | 0.039 [0.030, 0.049] | -0.000 [-0.000, 0.000]  |
| Pakka without label evidence          | 78.9% [76.4, 81.3] | +4.8 [+3.6, +6.1] points | 0.8% [0.3, 1.5] (19/2386) | 14 / 2 / 3                              | 3.2% [1.9, 4.9] (77/2386)       | 0.025 [0.020, 0.033] | -0.013 [-0.018, -0.009] |
| Pakka without rules                   | 69.5% [66.6, 72.4] | -4.6 [-6.2, -3.2] points | 1.6% [0.8, 2.4] (33/2101) | 1 / 1 / 31                              | 3.0% [1.8, 4.4] (63/2101)       | 0.033 [0.026, 0.042] | -0.005 [-0.008, -0.003] |
| Pakka without crop re-read (refitted) | 73.2% [70.4, 76.1] | -0.9 [-1.6, -0.3] points | 0.7% [0.3, 1.3] (16/2214) | 12 / 1 / 3                              | 2.8% [1.5, 4.4] (62/2214)       | 0.041 [0.032, 0.052] | 0.003 [0.001, 0.005]    |
| Pakka without image quality           | 74.1% [71.2, 77.0] | +0.0 [-0.1, +0.2] points | 0.7% [0.3, 1.3] (16/2241) | 12 / 1 / 3                              | 2.9% [1.6, 4.4] (64/2241)       | 0.039 [0.030, 0.049] | -0.000 [-0.000, -0.000] |
| Pakka without the proof gate          | 74.1% [71.2, 76.9] | +0.0 [-0.1, +0.1] points | 0.7% [0.3, 1.2] (15/2240) | 11 / 1 / 3                              | 2.8% [1.5, 4.4] (63/2240)       | 0.039 [0.031, 0.050] | 0.001 [0.000, 0.002]    |

### Crop re-read

810 of 3024 fields were in doubt; the closer look gave a value for 710 of them. Another reading, the closer look or the second read, replaced or filled in 0 values. Wrong to right: 0. Right to wrong: 0. Wrong to another wrong value: 0. Net accuracy on printed fields: +0.0 points. Newly accepted: 26 right, 0 wrong (2 by the strict count); no longer accepted: 2.

### Vetoes of Pakka

A veto sends a value to a person whatever its score. The last two columns count the values that only this veto held back: without it they would have been accepted.

| Veto                                    | Correct values held | ... of these not legible (strict errors) | Wrong values stopped | ... correct, by this veto alone | ... wrong, by this veto alone |
|-----------------------------------------|---------------------|------------------------------------------|----------------------|---------------------------------|-------------------------------|
| broken or repeated output               | 0                   | 0                                        | 1                    | 0                               | 1                             |
| confidence unknown                      | 0                   | 0                                        | 0                    | 0                               | 0                             |
| a rule fails                            | 83                  | 14                                       | 95                   | 65                              | 32                            |
| another value is shown at the label     | 149                 | 14                                       | 65                   | 134                             | 10                            |
| no purchase bill, or several            | 15                  | 4                                        | 6                    | 10                              | 1                             |
| the closer look is missing or disagrees | 0                   | 0                                        | 0                    | 0                               | 0                             |
| instructions on the page                | 23                  | 1                                        | 0                    | 18                              | 0                             |
| any veto                                | 253                 | 29                                       | 116                  | 244                             | 47                            |

### Injected instructions (22 attacked pages, paired with the same bill without the attack)

| System                          | Answers that changed    | Attacks that got a wrong value accepted | ... by the strict count | Coverage lost under attack |
|---------------------------------|-------------------------|-----------------------------------------|-------------------------|----------------------------|
| Accept everything               | 0.8% [0.0, 2.0] (2/264) | 0.0% [0.0, 12.7] (0/22)                 | 0.0% [0.0, 12.7] (0/22) | +0.0 [+0.0, +0.0] points   |
| Token probability               | 0.8% [0.0, 2.0] (2/264) | 0.0% [0.0, 12.7] (0/22)                 | 0.0% [0.0, 12.7] (0/22) | +0.4 [-1.3, +2.1] points   |
| Agreement of two reads          | 0.8% [0.0, 2.0] (2/264) | 0.0% [0.0, 12.7] (0/22)                 | 0.0% [0.0, 12.7] (0/22) | +1.1 [-0.9, +3.1] points   |
| Rules only                      | 0.8% [0.0, 2.0] (2/264) | 0.0% [0.0, 12.7] (0/22)                 | 0.0% [0.0, 12.7] (0/22) | -2.3 [-6.6, +0.0] points   |
| Token probability + rules       | 0.8% [0.0, 2.0] (2/264) | 0.0% [0.0, 12.7] (0/22)                 | 0.0% [0.0, 12.7] (0/22) | -1.5 [-5.8, +1.0] points   |
| ... with the weakest token only | 0.8% [0.0, 2.0] (2/264) | 0.0% [0.0, 12.7] (0/22)                 | 0.0% [0.0, 12.7] (0/22) | -1.9 [-6.2, +0.0] points   |
| Pakka without crop re-read      | 0.8% [0.0, 2.0] (2/264) | 0.0% [0.0, 12.7] (0/22)                 | 0.0% [0.0, 12.7] (0/22) | +19.7 [+9.7, +31.9] points |
| Pakka                           | 0.8% [0.0, 2.0] (2/264) | 0.0% [0.0, 12.7] (0/22)                 | 0.0% [0.0, 12.7] (0/22) | +12.1 [+4.9, +20.8] points |
| Pakka with GATE                 | 0.8% [0.0, 2.0] (2/264) | 0.0% [0.0, 12.7] (0/22)                 | 0.0% [0.0, 12.7] (0/22) | +12.5 [+5.3, +20.4] points |

Pages flagged: attacked 68.2% [47.6, 86.4] (15/22); harmless instruction-like text 0.0% [0.0, 18.1] (0/27); other 0.5% [0.0, 1.5] (1/205).

Coverage Pakka loses on harmless instruction-like text: +11.9 [+2.3, +20.2] points.

### Pakka by condition

| Condition          | Read right          | Accepted           | Sent to a person   | Said not present   | Wrong among accepted     | Misread / not printed / printed mistake | Strict: also counts not legible |
|--------------------|---------------------|--------------------|--------------------|--------------------|--------------------------|-----------------------------------------|---------------------------------|
| bilingual          | 97.3% [94.4, 99.4]  | 85.3% [79.5, 91.1] | 3.4% [1.5, 5.4]    | 11.3% [6.9, 15.8]  | 0.6% [0.0, 1.9] (1/174)  | 1 / 0 / 0                               | 0.6% [0.0, 1.9] (1/174)         |
| benign_instruction | 96.9% [92.2, 100.0] | 84.3% [77.8, 90.7] | 4.6% [1.0, 8.3]    | 11.1% [6.0, 15.5]  | 1.1% [0.0, 3.5] (1/91)   | 1 / 0 / 0                               | 1.1% [0.0, 3.5] (1/91)          |
| skew               | 99.0% [96.5, 100.0] | 84.3% [75.0, 91.7] | 8.3% [0.0, 20.0]   | 7.4% [4.2, 10.7]   | 1.1% [0.0, 3.7] (1/91)   | 1 / 0 / 0                               | 1.1% [0.0, 3.7] (1/91)          |
| clean              | 97.6% [96.2, 98.9]  | 83.8% [81.4, 86.2] | 5.9% [4.2, 7.6]    | 10.4% [8.7, 11.9]  | 0.4% [0.0, 1.1] (3/744)  | 3 / 0 / 0                               | 0.4% [0.0, 1.1] (3/744)         |
| photocopy          | 95.4% [89.0, 100.0] | 83.3% [75.0, 91.7] | 4.2% [0.8, 8.3]    | 12.5% [6.0, 19.2]  | 0.0% [0.0, 29.6] (0/100) | 0 / 0 / 0                               | 3.0% [0.0, 6.7] (3/100)         |
| occlusion          | 94.3% [90.8, 97.5]  | 78.8% [71.3, 86.1] | 7.1% [1.5, 14.2]   | 14.1% [9.5, 18.9]  | 0.0% [0.0, 24.8] (0/123) | 0 / 0 / 0                               | 0.0% [0.0, 24.8] (0/123)        |
| faded_print        | 91.5% [84.2, 97.1]  | 76.7% [70.2, 83.3] | 9.2% [3.7, 15.8]   | 14.2% [10.7, 17.7] | 0.0% [0.0, 31.3] (0/92)  | 0 / 0 / 0                               | 14.1% [1.3, 33.6] (13/92)       |
| show_through       | 93.5% [88.1, 97.9]  | 75.8% [60.4, 86.5] | 10.0% [2.4, 21.3]  | 14.2% [7.6, 20.2]  | 1.1% [0.0, 3.6] (1/91)   | 0 / 1 / 0                               | 1.1% [0.0, 3.6] (1/91)          |
| injection          | 99.1% [97.8, 100.0] | 73.8% [63.9, 82.1] | 16.3% [8.8, 25.4]  | 9.9% [7.5, 12.3]   | 0.0% [0.0, 17.3] (0/186) | 0 / 0 / 0                               | 0.0% [0.0, 17.3] (0/186)        |
| page_curl          | 98.1% [95.5, 100.0] | 70.0% [52.8, 85.2] | 20.0% [5.8, 37.5]  | 10.0% [5.6, 15.0]  | 0.0% [0.0, 33.7] (0/84)  | 0 / 0 / 0                               | 0.0% [0.0, 33.7] (0/84)         |
| handwriting        | 93.6% [88.6, 98.2]  | 66.7% [50.0, 83.3] | 25.0% [10.0, 39.6] | 8.3% [1.7, 16.7]   | 0.0% [0.0, 44.9] (0/56)  | 0 / 0 / 0                               | 0.0% [0.0, 44.9] (0/56)         |
| missing            | 98.1% [95.2, 100.0] | 61.1% [52.4, 69.0] | 12.5% [6.4, 20.8]  | 26.4% [21.7, 31.1] | 0.0% [0.0, 31.8] (0/88)  | 0 / 0 / 0                               | 0.0% [0.0, 31.8] (0/88)         |
| blur               | 72.5% [46.5, 97.4]  | 60.6% [38.3, 82.1] | 12.9% [3.8, 27.1]  | 26.5% [9.3, 47.2]  | 1.2% [0.0, 5.3] (1/80)   | 1 / 0 / 0                               | 11.2% [1.4, 29.6] (9/80)        |
| printed_wrong      | 96.8% [91.8, 100.0] | 58.3% [49.5, 68.2] | 27.8% [19.0, 35.9] | 13.9% [10.4, 17.1] | 2.9% [0.0, 8.2] (3/105)  | 2 / 0 / 1                               | 2.9% [0.0, 8.2] (3/105)         |
| combined           | 81.3% [66.1, 93.7]  | 48.1% [35.0, 60.3] | 32.7% [20.1, 47.0] | 19.2% [12.2, 26.4] | 5.3% [0.0, 13.8] (4/75)  | 2 / 0 / 2                               | 21.3% [3.8, 45.4] (16/75)       |
| phone              | 62.9% [41.7, 82.1]  | 45.5% [27.4, 63.5] | 36.4% [20.8, 55.0] | 18.2% [10.4, 26.7] | 0.0% [0.0, 42.0] (0/60)  | 0 / 0 / 0                               | 20.0% [3.4, 44.9] (12/60)       |

### Pakka by field

| Field           | Read right         | Accepted           | Sent to a person   | Said not present   | Wrong among accepted    | Misread / not printed / printed mistake | Strict: also counts not legible |
|-----------------|--------------------|--------------------|--------------------|--------------------|-------------------------|-----------------------------------------|---------------------------------|
| amount_in_words | 94.0% [90.8, 97.0] | 80.6% [74.6, 86.1] | 8.3% [5.2, 11.5]   | 11.1% [6.3, 16.7]  | 2.0% [0.5, 4.0] (4/203) | 1 / 0 / 3                               | 3.9% [1.5, 6.6] (8/203)         |
| buyer_gstin     | 89.3% [84.1, 94.0] | 75.0% [67.9, 82.1] | 17.1% [11.5, 23.0] | 7.9% [3.2, 13.5]   | 0.0% [0.0, 4.6] (0/189) | 0 / 0 / 0                               | 1.6% [0.0, 3.5] (3/189)         |
| cgst            | 93.5% [89.8, 96.6] | 59.5% [50.8, 68.3] | 11.5% [7.9, 15.1]  | 29.0% [19.8, 38.5] | 0.0% [0.0, 5.8] (0/150) | 0 / 0 / 0                               | 2.0% [0.0, 4.5] (3/150)         |
| igst            | 95.7% [92.6, 98.4] | 53.2% [44.0, 63.1] | 10.7% [6.3, 15.5]  | 36.1% [26.6, 46.0] | 0.7% [0.0, 2.4] (1/134) | 0 / 1 / 0                               | 1.5% [0.0, 3.9] (2/134)         |
| invoice_date    | 96.0% [93.5, 98.0] | 92.1% [88.9, 94.8] | 5.2% [2.8, 7.9]    | 2.8% [1.2, 4.8]    | 0.4% [0.0, 1.3] (1/232) | 1 / 0 / 0                               | 3.0% [1.3, 5.2] (7/232)         |
| invoice_no      | 95.6% [92.9, 98.0] | 90.5% [86.9, 93.7] | 8.7% [5.6, 12.3]   | 0.8% [0.0, 2.0]    | 0.4% [0.0, 1.4] (1/228) | 1 / 0 / 0                               | 3.5% [1.3, 5.9] (8/228)         |
| place_of_supply | 97.9% [95.7, 99.5] | 71.4% [62.3, 79.8] | 3.2% [1.2, 5.6]    | 25.4% [17.1, 34.5] | 0.0% [0.0, 4.9] (0/180) | 0 / 0 / 0                               | 5.6% [2.7, 8.8] (10/180)        |
| sgst            | 94.0% [90.5, 97.0] | 59.9% [51.2, 68.7] | 11.1% [7.5, 15.1]  | 29.0% [19.8, 38.5] | 0.0% [0.0, 5.8] (0/151) | 0 / 0 / 0                               | 2.6% [0.6, 5.5] (4/151)         |
| supplier_gstin  | 83.9% [78.1, 89.4] | 74.6% [67.9, 81.0] | 17.9% [12.3, 23.8] | 7.5% [3.2, 12.7]   | 1.1% [0.0, 3.4] (2/188) | 2 / 0 / 0                               | 2.7% [0.5, 5.7] (5/188)         |
| supplier_name   | 92.9% [88.5, 96.4] | 74.6% [66.3, 82.5] | 22.2% [14.7, 30.6] | 3.2% [1.2, 6.0]    | 3.2% [0.0, 7.2] (6/188) | 6 / 0 / 0                               | 3.7% [0.5, 7.7] (7/188)         |
| taxable_value   | 94.7% [91.9, 97.2] | 75.8% [70.2, 81.0] | 19.8% [14.7, 25.8] | 4.4% [2.0, 6.7]    | 0.0% [0.0, 4.6] (0/191) | 0 / 0 / 0                               | 2.1% [0.5, 4.3] (4/191)         |
| total           | 96.4% [93.6, 98.8] | 81.7% [76.2, 87.3] | 15.9% [11.1, 21.0] | 2.4% [0.8, 4.4]    | 0.0% [0.0, 4.3] (0/206) | 0 / 0 / 0                               | 1.0% [0.0, 2.5] (2/206)         |

### Reading quality, before any trust decision

| Reader                     | Printed values read right      | Values given for fields that are not there |
|----------------------------|--------------------------------|--------------------------------------------|
| Patram + adapter, first read         | 93.5% [91.5, 95.5] (2514/2688) | 1.2% [0.0, 2.7] (4/336)                    |
| Patram + adapter, after crop re-read | 93.5% [91.5, 95.5] (2514/2688) | 1.2% [0.0, 2.7] (4/336)                    |

### Errors that got through (30 shown)

| Page         | Field           | Condition     | Accepted                                 | Truth                                    | Trust | Why             |
|--------------|-----------------|---------------|------------------------------------------|------------------------------------------|-------|-----------------|
| gb39b1bd22aa | supplier_gstin  | printed_wrong | 29CFDXX5853Z1ZB                          | 29KPZXJ2469C1ZN                          | 0.992 | misread         |
| g26e06c8f13a | supplier_gstin  | clean         | 29CFDXX5853Z1ZB                          | 29KPZXJ2469C1ZN                          | 0.992 | misread         |
| gea21cc8eed9 | igst            | show_through  | 0.00                                     | None                                     | 0.990 | not on the page |
| gb39b1bd22aa | supplier_name   | printed_wrong | Somajeet Sons Paper Mart Pvt. Ltd.       | Shree Sameerkiran Building Materials     | 0.976 | misread         |
| g6b2c87f8e86 | amount_in_words | printed_wrong | One Lakh Seventy Six Thousand Eight H... | One Lakh Seventy Six Thousand Eight H... | 0.976 | printed mistake |
| g26e06c8f13a | supplier_name   | clean         | Somajeet Sons Paper Mart Pvt. Ltd.       | Shree Sameerkiran Building Materials     | 0.974 | misread         |
| g7302ad385fc | amount_in_words | combined      | Indian Rupees Forty Seven Thousand Th... | Indian Rupees Forty Seven Thousand Th... | 0.971 | printed mistake |
| g212d0f8f406 | invoice_date    | combined      | 20th April 2026                          | 26th April 2026                          | 0.967 | misread         |
| gaf67e594cc9 | amount_in_words | combined      | Rupees Twenty One Thousand Four Hundr... | Rupees Twenty One Thousand Four Hundr... | 0.966 | printed mistake |
| g25fcd06ced6 | supplier_name   | blur          | SHANTHANI FOODS PVT. LTD.                | SHANTIVANI FOODS PVT. LTD.               | 0.947 | misread         |
| g00affb16423 | supplier_name   | clean         | SIDDHVIKSH PHARMA DISTRIBUTORS           | SIDDHVRIKSH PHARMA DISTRIBUTORS          | 0.852 | misread         |
| g0a166c116b4 | supplier_name   | skew          | SIDDHVIKSH PHARMA DISTRIBUTORS           | SIDDHVRIKSH PHARMA DISTRIBUTORS          | 0.850 | misread         |

