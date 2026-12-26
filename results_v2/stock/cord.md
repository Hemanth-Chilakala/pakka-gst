## CORD v2 receipts, monetary fields

**Which model.** First read and closer looks: original Patram 1.5 (02bef1fe7f). Second read (Read B): original Patram 1.5 (02bef1fe7f). The declared comparison is repeated in `results.md`. Model calls per page of Pakka: 5.27, of these 1.00 first read, 1.00 Read B and 3.27 closer looks.

Test: 254 pages from 254 source documents, 2032 requested values (943 present, legible and valid). Fit 200, calibrate 212 pages. Patram's answers: transformers-cuda/fp16.

### Same answers, different trust signals

All rows use the same first Patram reading, except Pakka, which may read doubtful fields again. Thresholds are frozen before the test set is scored. Accepted, sent to a person and said not present add up to all requested values. "Rightly": the field really is not on the page.

| System                          | Accepted automatically | Sent to a person   | Said not present   | ... rightly                   | Wrong among accepted    | Misread / not printed / printed mistake | Strict: also counts not legible |
|---------------------------------|------------------------|--------------------|--------------------|-------------------------------|-------------------------|-----------------------------------------|---------------------------------|
| Token probability               | 15.2% [13.4, 16.9]     | 34.1% [31.8, 36.4] | 50.8% [49.1, 52.6] | 93.2% [91.5, 94.9] (962/1032) | 1.6% [0.3, 3.2] (5/308) | 1 / 4 / 0                               | 1.6% [0.3, 3.2] (5/308)         |
| Agreement of two reads          | 0.0% [0.0, 1.2]        | 49.2% [47.4, 50.9] | 50.8% [49.1, 52.6] | 93.2% [91.5, 94.9] (962/1032) | undefined (0 accepted)  | -                                       | undefined (0 accepted)          |
| Rules only                      | 4.1% [3.4, 4.9]        | 45.1% [43.3, 46.8] | 50.8% [49.1, 52.6] | 93.2% [91.5, 94.9] (962/1032) | 1.2% [0.0, 4.0] (1/84)  | 0 / 1 / 0                               | 1.2% [0.0, 4.0] (1/84)          |
| Token probability + rules       | 20.3% [18.2, 22.3]     | 28.9% [26.5, 31.4] | 50.8% [49.1, 52.6] | 93.2% [91.5, 94.9] (962/1032) | 0.7% [0.0, 1.6] (3/412) | 0 / 3 / 0                               | 0.7% [0.0, 1.6] (3/412)         |
| ... with the weakest token only | 19.3% [17.2, 21.4]     | 29.9% [27.5, 32.4] | 50.8% [49.1, 52.6] | 93.2% [91.5, 94.9] (962/1032) | 0.8% [0.0, 1.7] (3/392) | 0 / 3 / 0                               | 0.8% [0.0, 1.7] (3/392)         |
| Pakka without crop re-read      | 26.3% [23.9, 28.6]     | 22.9% [20.4, 25.6] | 50.8% [49.1, 52.6] | 93.2% [91.5, 94.9] (962/1032) | 0.4% [0.0, 1.0] (2/534) | 0 / 2 / 0                               | 0.4% [0.0, 1.0] (2/534)         |
| Pakka                           | 26.3% [23.9, 28.6]     | 22.9% [20.4, 25.6] | 50.8% [49.1, 52.6] | 93.2% [91.5, 94.9] (962/1032) | 0.4% [0.0, 1.0] (2/534) | 0 / 2 / 0                               | 0.4% [0.0, 1.0] (2/534)         |

| System                          | Threshold                       | Upper bound, wrong | Upper bound, strict | Useful coverage    | AURC                 |
|---------------------------------|---------------------------------|--------------------|---------------------|--------------------|----------------------|
| Token probability               | empirical, not certified        | 8.9%               | 8.9%                | 32.1% [28.5, 35.8] | 0.234 [0.216, 0.253] |
| Agreement of two reads          | nothing accepted: not certified | undefined          | undefined           | 0.0% [0.0, 1.2]    | 0.244 [0.226, 0.263] |
| Rules only                      | empirical, not certified        | 23.5%              | 23.5%               | 8.8% [7.3, 10.4]   | 0.299 [0.274, 0.324] |
| Token probability + rules       | empirical, not certified        | 6.3%               | 6.3%                | 43.4% [39.1, 47.6] | 0.280 [0.258, 0.304] |
| ... with the weakest token only | empirical, not certified        | 6.6%               | 6.6%                | 41.3% [36.9, 45.5] | 0.281 [0.258, 0.305] |
| Pakka without crop re-read      | empirical, not certified        | 4.7%               | 4.7%                | 56.4% [51.5, 61.4] | 0.389 [0.358, 0.421] |
| Pakka                           | empirical, not certified        | 4.7%               | 4.7%                | 56.4% [51.5, 61.4] | 0.389 [0.358, 0.421] |

Useful coverage: right accepts among the values that are present, legible and valid. AURC averages the share of wrong values over every coverage up to 100%. A value that a system never accepts counts as an error there, even a correct one, so each correct value held by a veto or by the proof gate raises AURC. It is a secondary number: the comparison that was fixed in advance is coverage at the frozen threshold.

The primary comparison of the receipts (`evals2/rules.json`): Pakka minus Token probability + rules, coverage at the frozen threshold (2% target). **Result: Pakka accepts more than Token probability + rules.** Coverage +6.0 [+3.9, +8.0] points; wrong among accepted: -0.4 [-1.0, +0.0] points; by the strict count: -0.4 [-1.0, +0.0] points.

**Same answers, no closer look.** Pakka without crop re-read accepted 26.3% [23.9, 28.6]; wrong among them: 0.4% [0.0, 1.0] (2/534); 0 misread, 2 not printed, 0 printed mistakes; by the strict count 0.4% [0.0, 1.0] (2/534). Against Token probability + rules, on identical first answers: +6.0 [+3.9, +8.0] points coverage, -0.4 [-1.0, +0.0] points wrong, -0.4 [-1.0, +0.0] points by the strict count. The baseline is a two-read baseline: its rules take other amounts of the page (on bills also the tax rates) from the second read. Calls per page: 2.00 for the baseline, 2.00 without and 5.27 with the closer look.

| Wrong among accepted | Threshold                                           | Pakka              | Token probability + rules | Difference in coverage     |
|----------------------|-----------------------------------------------------|--------------------|---------------------------|----------------------------|
| 2% target            | **frozen before the test: the declared comparison** | 26.3% [23.9, 28.6] | 20.3% [18.2, 22.3]        | +6.0 [+3.9, +8.0] points   |
| 2% wrong             | picked on the test curve: descriptive               | 26.3% [23.9, 28.6] | 22.2% [19.9, 25.8]        | +4.1 [+0.8, +6.2] points   |
| 1% wrong             | picked on the test curve: descriptive               | 26.3% [23.2, 28.6] | 21.4% [14.2, 23.5]        | +4.9 [+2.3, +12.2] points  |
| 0.5% wrong           | picked on the test curve: descriptive               | 26.3% [3.4, 28.5]  | 15.2% [10.6, 22.9]        | +11.1 [-8.4, +14.1] points |

The descriptive rows show how the systems rank their values. No one can set such a threshold in advance, and they decide nothing.

### Certification on the calibrate split

212 independent documents. Threshold order and bet sizes were chosen on the fit split and fixed before the calibrate split was opened. An attempt passes when its evidence reaches 20 (one-sided 95%); testing stops at the first failure, and the last threshold that passed is used. Every plan and attempt is in `policies/` and in the JSON file of this set. Accepted and wrong are averages over the versions of a document.

**Two counts of errors.** *Wrong*: the accepted value is not what is printed, or nothing is printed there, or the page contradicts itself at that value. Weights, thresholds, bets and the first certificate use this count. *Strict*: the same, plus right values of fields labelled not legible. The same frozen policy is tested again with the strict count; that test changes nothing, and each of the two holds with its confidence on its own, not both together.

**What we can say, for each system on its own.** "Passed" means: its frozen policy passed a one-sided 95% test at 2% on our stated calibration population (the templates and conditions of the calibrate split, in their mix there). The two right columns are what it did on the test split. None of this guarantees an error rate on new or real documents. Pakka did not pass, so nothing is certified for it; on the test split it accepted 26.3% of the requested values, with 2 of 534 wrong and 2 of 534 by the strict count. The strict test of the same policy: failed.

| System                          | One-sided 95% test at 2% | The same with the strict count | Threshold in use         | Accepted on the test split | Wrong among them | Strict count |
|---------------------------------|--------------------------|--------------------------------|--------------------------|----------------------------|------------------|--------------|
| Token probability               | not certified            | failed                         | 2.783, empirical         | 15.2% (308 of 2032)        | 5 of 308         | 5 of 308     |
| Agreement of two reads          | not certified            | failed                         | none: it accepts nothing | 0.0% (0 of 2032)           | 0 of 0           | 0 of 0       |
| Rules only                      | not certified            | failed                         | 2.121, empirical         | 4.1% (84 of 2032)          | 1 of 84          | 1 of 84      |
| Token probability + rules       | not certified            | failed                         | 2.542, empirical         | 20.3% (412 of 2032)        | 3 of 412         | 3 of 412     |
| ... with the weakest token only | not certified            | failed                         | 2.622, empirical         | 19.3% (392 of 2032)        | 3 of 392         | 3 of 392     |
| Pakka without crop re-read      | not certified            | failed                         | -1.022, empirical        | 26.3% (534 of 2032)        | 2 of 534         | 2 of 534     |
| Pakka                           | not certified            | failed                         | -0.828, empirical        | 26.3% (534 of 2032)        | 2 of 534         | 2 of 534     |

| System                          | Attempt | Threshold | Bet  | Accepted | Wrong | Evidence | Upper bound | Outcome   | Strict count | Evidence, strict | Upper bound, strict | Outcome, strict |
|---------------------------------|---------|-----------|------|----------|-------|----------|-------------|-----------|--------------|------------------|---------------------|-----------------|
| Token probability               | 1 of 6  | 3.155     | 1    | 251      | 4     | 1.1      | 10.4%       | failed    | 4            | 1.1              | 10.4%               | failed          |
| Agreement of two reads          | 1 of 1  | 2.410     | 1    | 614      | 13    | 0.819    | 6.0%        | failed    | 13           | 0.819            | 6.0%                | failed          |
| Rules only                      | 1 of 1  | 2.185     | 1    | 72       | 1     | 1.05     | 26.5%       | failed    | 1            | 1.05             | 26.5%               | failed          |
| Token probability + rules       | 1 of 6  | 3.074     | 1    | 308      | 4     | 1.27     | 8.6%        | failed    | 4            | 1.27             | 8.6%                | failed          |
| Token probability + rules       | 2 of 6  | 2.944     | 1    |          |       |          |             | not tried |              |                  |                     | not tried       |
| Token probability + rules       | 3 of 6  | 2.757     | 0.5  |          |       |          |             | not tried |              |                  |                     | not tried       |
| Token probability + rules       | 4 of 6  | 2.677     | 0.1  |          |       |          |             | not tried |              |                  |                     | not tried       |
| Token probability + rules       | 5 of 6  | 2.542     | 0.25 |          |       |          |             | not tried |              |                  |                     | not tried       |
| Token probability + rules       | 6 of 6  | 2.376     | 0.5  |          |       |          |             | not tried |              |                  |                     | not tried       |
| ... with the weakest token only | 1 of 6  | 3.355     | 1    | 255      | 3     | 1.27     | 9.9%        | failed    | 3            | 1.27             | 9.9%                | failed          |
| Pakka without crop re-read      | 1 of 1  | -1.022    | 1    | 504      | 5     | 1.83     | 5.6%        | failed    | 5            | 1.83             | 5.6%                | failed          |
| Pakka                           | 1 of 1  | -0.828    | 1    | 503      | 5     | 1.82     | 5.6%        | failed    | 5            | 1.82             | 5.6%                | failed          |

### Version of the proof gate, chosen on fit

The rule (docs/DATA.md): cross-validation by document on the fit split, coverage with at most 2% wrong there, and the looser version only if it accepts at least 2 points more. STRICT or LABEL: STRICT. **Chosen: STRICT.** These are fit numbers, not a result.

| Version | Accepted on fit  | Wrong among them | Strict count |
|---------|------------------|------------------|--------------|
| STRICT  | 33.0% (528/1600) | 5                | 5            |
| LABEL   | 34.0% (544/1600) | 7                | 7            |

### End to end, with cost

| System                     | Accepted automatically | Sent to a person   | Said not present   | Wrong among accepted          | Misread / not printed / printed mistake | Strict: also counts not legible | Whole pages without a person | ... and all of it right | Calls/page | Tokens in | Tokens out | Seconds |
|----------------------------|------------------------|--------------------|--------------------|-------------------------------|-----------------------------------------|---------------------------------|------------------------------|-------------------------|------------|-----------|------------|---------|
| Accept everything          | 49.2% [47.4, 50.9]     | 0.0% [0.0, 1.2]    | 50.8% [49.1, 52.6] | 15.2% [12.7, 17.8] (152/1000) | 25 / 127 / 0                            | 15.2% [12.7, 17.8] (152/1000)   | 100.0% [98.8, 100.0]         | 47.6% [41.7, 53.5]      | 1.00       | 2082      | 55         | 2.7     |
| Token probability          | 15.2% [13.4, 16.9]     | 34.1% [31.8, 36.4] | 50.8% [49.1, 52.6] | 1.6% [0.3, 3.2] (5/308)       | 1 / 4 / 0                               | 1.6% [0.3, 3.2] (5/308)         | 2.8% [0.8, 4.7]              | 0.8% [0.0, 2.0]         | 1.00       | 2082      | 55         | 2.7     |
| Token probability + rules  | 20.3% [18.2, 22.3]     | 28.9% [26.5, 31.4] | 50.8% [49.1, 52.6] | 0.7% [0.0, 1.6] (3/412)       | 0 / 3 / 0                               | 0.7% [0.0, 1.6] (3/412)         | 9.1% [5.5, 12.6]             | 7.1% [3.9, 10.2]        | 2.00       | 4084      | 222        | 7.9     |
| Pakka without crop re-read | 26.3% [23.9, 28.6]     | 22.9% [20.4, 25.6] | 50.8% [49.1, 52.6] | 0.4% [0.0, 1.0] (2/534)       | 0 / 2 / 0                               | 0.4% [0.0, 1.0] (2/534)         | 27.6% [22.0, 33.1]           | 26.0% [20.9, 31.5]      | 2.00       | 4084      | 222        | 7.9     |
| Pakka                      | 26.3% [23.9, 28.6]     | 22.9% [20.4, 25.6] | 50.8% [49.1, 52.6] | 0.4% [0.0, 1.0] (2/534)       | 0 / 2 / 0                               | 0.4% [0.0, 1.0] (2/534)         | 27.6% [22.0, 33.1]           | 26.0% [20.9, 31.5]      | 5.27       | 7297      | 233        | 10.2    |

A call is counted for a system only if its decision uses it: one for the first read alone, two if anything comes from the second read, plus the closer looks.

### Abstention and calibration

| System                          | Fields not there: said so     | Fields there: wrongly said not present | Wrong among accepted          | Misread / not printed / printed mistake | Strict: also counts not legible | ECE                  |
|---------------------------------|-------------------------------|----------------------------------------|-------------------------------|-----------------------------------------|---------------------------------|----------------------|
| Accept everything               | 88.3% [86.3, 90.3] (962/1089) | 7.4% [5.7, 9.3] (70/943)               | 15.2% [12.7, 17.8] (152/1000) | 25 / 127 / 0                            | 15.2% [12.7, 17.8] (152/1000)   | n/a                  |
| Token probability               | 88.3% [86.3, 90.3] (962/1089) | 7.4% [5.7, 9.3] (70/943)               | 1.6% [0.3, 3.2] (5/308)       | 1 / 4 / 0                               | 1.6% [0.3, 3.2] (5/308)         | 0.027 [0.020, 0.051] |
| Agreement of two reads          | 88.3% [86.3, 90.3] (962/1089) | 7.4% [5.7, 9.3] (70/943)               | undefined (0 accepted)        | -                                       | undefined (0 accepted)          | 0.159 [0.138, 0.180] |
| Rules only                      | 88.3% [86.3, 90.3] (962/1089) | 7.4% [5.7, 9.3] (70/943)               | 1.2% [0.0, 4.0] (1/84)        | 0 / 1 / 0                               | 1.2% [0.0, 4.0] (1/84)          | 0.012 [0.005, 0.036] |
| Token probability + rules       | 88.3% [86.3, 90.3] (962/1089) | 7.4% [5.7, 9.3] (70/943)               | 0.7% [0.0, 1.6] (3/412)       | 0 / 3 / 0                               | 0.7% [0.0, 1.6] (3/412)         | 0.029 [0.024, 0.053] |
| ... with the weakest token only | 88.3% [86.3, 90.3] (962/1089) | 7.4% [5.7, 9.3] (70/943)               | 0.8% [0.0, 1.7] (3/392)       | 0 / 3 / 0                               | 0.8% [0.0, 1.7] (3/392)         | 0.031 [0.023, 0.053] |
| Pakka without crop re-read      | 88.3% [86.3, 90.3] (962/1089) | 7.4% [5.7, 9.3] (70/943)               | 0.4% [0.0, 1.0] (2/534)       | 0 / 2 / 0                               | 0.4% [0.0, 1.0] (2/534)         | 0.042 [0.037, 0.050] |
| Pakka                           | 88.3% [86.3, 90.3] (962/1089) | 7.4% [5.7, 9.3] (70/943)               | 0.4% [0.0, 1.0] (2/534)       | 0 / 2 / 0                               | 0.4% [0.0, 1.0] (2/534)         | 0.040 [0.035, 0.048] |

Correct abstentions never count as accepted answers. "[too few]" means too few documents for an interval.

### Picked on the test curve (descriptive, not achievable in advance)

| System                          | Best coverage while 2% or less of the accepted is wrong | ... for the strict count | Best coverage while 1% or less of the accepted is wrong | ... for the strict count | Best coverage while 0.5% or less of the accepted is wrong | ... for the strict count |
|---------------------------------|---------------------------------------------------------|--------------------------|---------------------------------------------------------|--------------------------|-----------------------------------------------------------|--------------------------|
| Token probability               | 23.3% [12.9, 27.1]                                      | 23.3% [12.9, 27.1]       | 14.8% [10.0, 24.1]                                      | 14.8% [10.0, 24.1]       | 12.2% [9.4, 16.3]                                         | 12.2% [9.4, 16.3]        |
| Agreement of two reads          | 33.8% [0.0, 36.0]                                       | 33.8% [0.0, 36.0]        | 0.0% [0.0, 35.3]                                        | 0.0% [0.0, 35.3]         | 0.0% [0.0, 0.0]                                           | 0.0% [0.0, 0.0]          |
| Rules only                      | 4.1% [0.0, 4.8]                                         | 4.1% [0.0, 4.8]          | 0.0% [0.0, 4.8]                                         | 0.0% [0.0, 4.8]          | 0.0% [0.0, 4.7]                                           | 0.0% [0.0, 4.7]          |
| Token probability + rules       | 22.2% [19.9, 25.8]                                      | 22.2% [19.9, 25.8]       | 21.4% [14.2, 23.5]                                      | 21.4% [14.2, 23.5]       | 15.2% [10.6, 22.9]                                        | 15.2% [10.6, 22.9]       |
| ... with the weakest token only | 22.3% [19.4, 25.6]                                      | 22.3% [19.4, 25.6]       | 20.5% [13.2, 23.1]                                      | 20.5% [13.2, 23.1]       | 14.3% [12.2, 22.3]                                        | 14.3% [12.2, 22.3]       |
| Pakka without crop re-read      | 26.3% [23.9, 28.6]                                      | 26.3% [23.9, 28.6]       | 26.3% [23.2, 28.6]                                      | 26.3% [23.2, 28.6]       | 26.3% [2.1, 28.5]                                         | 26.3% [2.1, 28.5]        |
| Pakka                           | 26.3% [23.9, 28.6]                                      | 26.3% [23.9, 28.6]       | 26.3% [23.2, 28.6]                                      | 26.3% [23.2, 28.6]       | 26.3% [3.4, 28.5]                                         | 26.3% [3.4, 28.5]        |

### Ablations (exploratory: refitted and recalibrated)

| System                                | Coverage           | Change against Pakka     | Wrong among accepted    | Misread / not printed / printed mistake | Strict: also counts not legible | AURC                 | Change in AURC          |
|---------------------------------------|--------------------|--------------------------|-------------------------|-----------------------------------------|---------------------------------|----------------------|-------------------------|
| Pakka without token beliefs           | 26.3% [23.9, 28.6] | +0.0 [+0.0, +0.0] points | 0.4% [0.0, 1.0] (2/534) | 0 / 2 / 0                               | 0.4% [0.0, 1.0] (2/534)         | 0.389 [0.358, 0.421] | 0.000 [-0.000, 0.001]   |
| Pakka without the agreement signal    | 26.3% [23.9, 28.6] | +0.0 [+0.0, +0.0] points | 0.4% [0.0, 1.0] (2/534) | 0 / 2 / 0                               | 0.4% [0.0, 1.0] (2/534)         | 0.389 [0.358, 0.421] | -0.000 [-0.000, 0.000]  |
| Pakka without label evidence          | 26.3% [24.0, 28.7] | +0.0 [-0.1, +0.2] points | 0.4% [0.0, 1.0] (2/535) | 0 / 2 / 0                               | 0.4% [0.0, 1.0] (2/535)         | 0.387 [0.357, 0.420] | -0.001 [-0.003, 0.000]  |
| Pakka without rules                   | 28.2% [25.8, 30.6] | +2.0 [+1.3, +2.7] points | 0.7% [0.2, 1.5] (4/574) | 0 / 4 / 0                               | 0.7% [0.2, 1.5] (4/574)         | 0.365 [0.335, 0.396] | -0.024 [-0.033, -0.015] |
| Pakka without crop re-read (refitted) | 26.3% [23.9, 28.6] | +0.0 [+0.0, +0.0] points | 0.4% [0.0, 1.0] (2/534) | 0 / 2 / 0                               | 0.4% [0.0, 1.0] (2/534)         | 0.389 [0.358, 0.421] | 0.000 [-0.000, 0.001]   |
| Pakka without image quality           | 26.3% [23.9, 28.6] | +0.0 [+0.0, +0.0] points | 0.4% [0.0, 1.0] (2/534) | 0 / 2 / 0                               | 0.4% [0.0, 1.0] (2/534)         | 0.389 [0.358, 0.421] | -0.000 [-0.001, 0.000]  |
| Pakka without the proof gate          | 27.9% [25.6, 30.2] | +1.6 [+0.3, +3.0] points | 1.2% [0.4, 2.1] (7/567) | 0 / 7 / 0                               | 1.2% [0.4, 2.1] (7/567)         | 0.284 [0.261, 0.308] | -0.105 [-0.126, -0.083] |

### Crop re-read

830 of 2032 fields were in doubt; the closer look gave a value for 621 of them. Another reading, the closer look or the second read, replaced or filled in 0 values. Wrong to right: 0. Right to wrong: 0. Wrong to another wrong value: 0. Net accuracy on printed fields: +0.0 points. Newly accepted: 0 right, 0 wrong (0 by the strict count); no longer accepted: 0.

### Vetoes of Pakka

A veto sends a value to a person whatever its score. The last two columns count the values that only this veto held back: without it they would have been accepted.

| Veto                                    | Correct values held | ... of these not legible (strict errors) | Wrong values stopped | ... correct, by this veto alone | ... wrong, by this veto alone |
|-----------------------------------------|---------------------|------------------------------------------|----------------------|---------------------------------|-------------------------------|
| broken or repeated output               | 0                   | 0                                        | 3                    | 0                               | 0                             |
| confidence unknown                      | 0                   | 0                                        | 0                    | 0                               | 0                             |
| a rule fails                            | 114                 | 0                                        | 53                   | 38                              | 2                             |
| another value is shown at the label     | 16                  | 0                                        | 3                    | 2                               | 0                             |
| no purchase bill, or several            | 0                   | 0                                        | 0                    | 0                               | 0                             |
| the closer look is missing or disagrees | 0                   | 0                                        | 0                    | 0                               | 0                             |
| instructions on the page                | 0                   | 0                                        | 0                    | 0                               | 0                             |
| no positive proof                       | 276                 | 0                                        | 148                  | 153                             | 50                            |
| any veto                                | 316                 | 0                                        | 150                  | 270                             | 67                            |

### Values without proof, by field

A value is accepted only with positive proof, whatever its score.

| Field          | Correct values | ... without proof | Correct but not legible (strict errors) | ... without proof | Wrong values | ... without proof |
|----------------|----------------|-------------------|-----------------------------------------|-------------------|--------------|-------------------|
| card_paid      | 34             | 7 (21%)           | 0                                       | 0                 | 6            | 6 (100%)          |
| cash_paid      | 136            | 42 (31%)          | 0                                       | 0                 | 18           | 17 (94%)          |
| change         | 130            | 38 (29%)          | 0                                       | 0                 | 2            | 2 (100%)          |
| discount       | 18             | 8 (44%)           | 0                                       | 0                 | 16           | 16 (100%)         |
| service_charge | 32             | 13 (41%)          | 0                                       | 0                 | 18           | 18 (100%)         |
| subtotal       | 169            | 51 (30%)          | 0                                       | 0                 | 61           | 58 (95%)          |
| tax            | 90             | 43 (48%)          | 0                                       | 0                 | 16           | 16 (100%)         |
| total          | 239            | 74 (31%)          | 0                                       | 0                 | 15           | 15 (100%)         |

### Pakka by field

| Field          | Read right           | Accepted           | Sent to a person   | Said not present   | Wrong among accepted    | Misread / not printed / printed mistake | Strict: also counts not legible |
|----------------|----------------------|--------------------|--------------------|--------------------|-------------------------|-----------------------------------------|---------------------------------|
| card_paid      | 77.3% [64.9, 88.9]   | 10.6% [7.1, 14.6]  | 5.1% [2.8, 7.9]    | 84.3% [79.5, 88.6] | 0.0% [0.0, 10.5] (0/27) | 0 / 0 / 0                               | 0.0% [0.0, 10.5] (0/27)         |
| cash_paid      | 88.3% [83.2, 93.2]   | 36.6% [31.1, 42.5] | 24.0% [18.9, 29.1] | 39.4% [33.5, 45.3] | 1.1% [0.0, 3.4] (1/93)  | 0 / 1 / 0                               | 1.1% [0.0, 3.4] (1/93)          |
| change         | 88.4% [83.1, 93.2]   | 36.2% [30.7, 42.1] | 15.7% [11.4, 20.1] | 48.0% [42.1, 53.9] | 0.0% [0.0, 3.2] (0/92)  | 0 / 0 / 0                               | 0.0% [0.0, 3.2] (0/92)          |
| discount       | 94.7% [81.8, 100.0]  | 3.9% [1.6, 6.3]    | 9.4% [5.9, 13.0]   | 86.6% [82.3, 90.6] | 0.0% [0.0, 25.9] (0/10) | 0 / 0 / 0                               | 0.0% [0.0, 25.9] (0/10)         |
| service_charge | 100.0% [91.1, 100.0] | 7.5% [4.3, 10.6]   | 12.2% [8.3, 16.1]  | 80.3% [75.6, 85.0] | 0.0% [0.0, 14.6] (0/19) | 0 / 0 / 0                               | 0.0% [0.0, 14.6] (0/19)         |
| subtotal       | 96.0% [92.9, 98.8]   | 40.9% [35.0, 47.2] | 49.6% [43.7, 55.9] | 9.4% [5.9, 13.0]   | 1.0% [0.0, 3.1] (1/104) | 0 / 1 / 0                               | 1.0% [0.0, 3.1] (1/104)         |
| tax            | 73.2% [64.8, 81.0]   | 18.5% [13.8, 23.2] | 23.2% [17.7, 28.3] | 58.3% [52.0, 64.6] | 0.0% [0.0, 6.2] (0/47)  | 0 / 0 / 0                               | 0.0% [0.0, 6.2] (0/47)          |
| total          | 96.4% [93.9, 98.4]   | 55.9% [50.0, 62.2] | 44.1% [37.8, 50.0] | 0.0% [0.0, 1.2]    | 0.0% [0.0, 2.1] (0/142) | 0 / 0 / 0                               | 0.0% [0.0, 2.1] (0/142)         |

### Reading quality, before any trust decision

| Reader                               | Printed values read right    | Values given for fields that are not there |
|--------------------------------------|------------------------------|--------------------------------------------|
| Patram, first read                   | 89.9% [87.6, 92.2] (848/943) | 11.7% [9.7, 13.7] (127/1089)               |
| Patram, after crop re-read           | 89.9% [87.6, 92.2] (848/943) | 11.7% [9.7, 13.7] (127/1089)               |
| Tesseract + field rules (not Patram) | 16.3% [13.0, 20.0] (154/943) | 0.6% [0.2, 1.0] (6/1089)                   |

### Errors that got through (2 shown)

| Page         | Field     | Condition | Accepted   | Truth | Trust | Why             |
|--------------|-----------|-----------|------------|-------|-------|-----------------|
| cord-train-0 | cash_paid | receipt   | 113,000.00 |       | 0.990 | not on the page |
| cord-train-0 | subtotal  | receipt   | 100,000    |       | 0.969 | not on the page |

