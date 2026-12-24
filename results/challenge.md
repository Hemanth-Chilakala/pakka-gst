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

