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

