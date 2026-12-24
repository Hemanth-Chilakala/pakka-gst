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

