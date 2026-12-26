# Version 2: phone photos

Secondary and descriptive. Declared before the plan of version 1, frozen before Patram read one, and far too few for a certificate.

## Phone photos of 16 printed bills

Descriptive, not the primary comparison. **Pakka version 2 against Patram, token probability + rules (primary baseline): coverage is clearly higher, +11.7 [+5.7, +17.7] points; the share of wrong values among the accepted is not clearly different, -0.4 [-3.8, +3.0] points.** Coverage 56.5% [49.5, 63.8] against 44.8% [37.8, 52.3]. The 2% target on these pages: Pakka version 2 NOT met, 3.7% [0.9, 7.3] (8/217) wrong; Patram, token probability + rules (primary baseline) NOT met, 4.1% [1.0, 7.9] (7/172) wrong.

32 pages of 16 bills, 384 requested values. Every system read the same pages. Intervals: 95%, 2000 bootstrap samples over bills.

| System                                                   | Accepted automatically | Sent to a person   | Wrong among accepted         | Misread / not printed / printed mistake | Strict: also counts not legible | Threshold                           | Strict test |
|----------------------------------------------------------|------------------------|--------------------|------------------------------|-----------------------------------------|---------------------------------|-------------------------------------|-------------|
| Patram, accept everything                                | 89.6% [85.9, 92.4]     | 0.0% [0.0, 17.1]   | 34.0% [25.3, 42.4] (117/344) | 99 / 18 / 0                             | 34.3% [25.4, 42.7] (118/344)    | fixed                               | not tested  |
| Patram, token probability + rules (primary baseline)     | 44.8% [37.8, 52.3]     | 44.8% [35.4, 53.6] | 4.1% [1.0, 7.9] (7/172)      | 7 / 0 / 0                               | 4.1% [1.0, 7.9] (7/172)         | certified                           | failed      |
| Pakka version 1, as published                            | 52.9% [44.5, 61.2]     | 36.7% [27.6, 45.8] | 2.0% [0.5, 3.8] (4/203)      | 4 / 0 / 0                               | 2.0% [0.5, 3.8] (4/203)         | certified on the pages of version 1 | not tested  |
| Pakka version 1, threshold tested again on the new pages | 52.9% [44.5, 61.2]     | 36.7% [27.6, 45.8] | 2.0% [0.5, 3.8] (4/203)      | 4 / 0 / 0                               | 2.0% [0.5, 3.8] (4/203)         | certified                           | failed      |
| Patram + adapter, accept everything                      | 84.6% [81.5, 87.5]     | 0.0% [0.0, 17.1]   | 20.6% [13.2, 28.6] (67/325)  | 67 / 0 / 0                              | 20.6% [13.2, 28.6] (67/325)     | fixed                               | not tested  |
| Patram + adapter, token probability + rules              | 60.4% [53.6, 67.4]     | 24.2% [17.2, 31.2] | 5.2% [0.9, 10.6] (12/232)    | 12 / 0 / 0                              | 5.2% [0.9, 10.6] (12/232)       | certified                           | failed      |
| **Pakka version 2**                                      | 56.5% [49.5, 63.8]     | 28.1% [21.4, 35.2] | 3.7% [0.9, 7.3] (8/217)      | 8 / 0 / 0                               | 3.7% [0.9, 7.3] (8/217)         | certified                           | failed      |
| Pakka version 2, the other gate                          | 38.8% [32.8, 45.6]     | 45.8% [39.6, 52.6] | 0.7% [0.0, 2.3] (1/149)      | 1 / 0 / 0                               | 0.7% [0.0, 2.3] (1/149)         | certified                           | failed      |

### Comparisons, fixed in part 1 of the plan

| Comparison                                                                                   | Kind        | Coverage                   | In words              | Wrong among accepted     | In words              | Strict count             |
|----------------------------------------------------------------------------------------------|-------------|----------------------------|-----------------------|--------------------------|-----------------------|--------------------------|
| Pakka version 2 minus Patram, token probability + rules (primary baseline)                   | descriptive | +11.7 [+5.7, +17.7] points | clearly higher        | -0.4 [-3.8, +3.0] points | not clearly different | -0.4 [-3.8, +3.0] points |
| Pakka version 2 minus Patram + adapter, token probability + rules                            | descriptive | -3.9 [-8.6, +0.8] points   | not clearly different | -1.5 [-4.8, +2.1] points | not clearly different | -1.5 [-4.8, +2.1] points |
| Pakka version 2 minus Pakka version 1, as published                                          | descriptive | +3.6 [-1.8, +9.1] points   | not clearly different | +1.7 [-1.3, +5.4] points | not clearly different | +1.7 [-1.3, +5.4] points |
| Pakka version 1, threshold tested again on the new pages minus Pakka version 1, as published | descriptive | +0.0 [+0.0, +0.0] points   | not clearly different | +0.0 [+0.0, +0.0] points | not clearly different | +0.0 [+0.0, +0.0] points |
| Pakka version 1, as published minus Patram, token probability + rules (primary baseline)     | descriptive | +8.1 [+1.6, +14.8] points  | clearly higher        | -2.1 [-5.3, +0.8] points | not clearly different | -2.1 [-5.3, +0.8] points |

### Reading alone

| Reader                                  | Printed values read right    | Values given for fields that are not there |
|-----------------------------------------|------------------------------|--------------------------------------------|
| Patram, first read                      | 68.0% [59.9, 76.1] (227/334) | 36.0% [19.6, 52.4] (18/50)                 |
| Patram, after the closer look           | 73.1% [64.5, 81.2] (244/334) | 36.0% [19.6, 52.4] (18/50)                 |
| Patram + adapter, first read            | 77.2% [69.4, 85.0] (258/334) | 0.0% [0.0, 17.1] (0/50)                    |
| Patram + adapter, after the closer look | 77.2% [69.4, 85.0] (258/334) | 0.0% [0.0, 17.1] (0/50)                    |

### Model calls per page

| System                                                   | First read | Second read (Read B) | Closer looks | Together |
|----------------------------------------------------------|------------|----------------------|--------------|----------|
| Patram, accept everything                                | 1.00       | 0.00                 | 0.00         | 1.00     |
| Patram, token probability + rules (primary baseline)     | 1.00       | 1.00                 | 0.00         | 2.00     |
| Pakka version 1, as published                            | 1.00       | 1.00                 | 8.38         | 10.38    |
| Pakka version 1, threshold tested again on the new pages | 1.00       | 1.00                 | 8.38         | 10.38    |
| Patram + adapter, accept everything                      | 1.00       | 0.00                 | 0.00         | 1.00     |
| Patram + adapter, token probability + rules              | 1.00       | 1.00                 | 0.00         | 2.00     |
| Pakka version 2                                          | 1.00       | 1.00                 | 6.19         | 8.19     |
| Pakka version 2, the other gate                          | 1.00       | 1.00                 | 6.19         | 8.19     |

Read B always comes from original Patram. Pakka and the baselines on both models use the same stored answers of it; they are counted for each system, because each needs them.

### By condition

| Condition       | System                                               | Read right         | Accepted           | Wrong among accepted     | Misread / not printed / printed mistake | Strict: also counts not legible |
|-----------------|------------------------------------------------------|--------------------|--------------------|--------------------------|-----------------------------------------|---------------------------------|
| difficult photo | Patram, token probability + rules (primary baseline) | 61.1% [47.6, 73.7] | 35.9% [26.0, 46.4] | 4.3% [0.0, 9.2] (3/69)   | 3 / 0 / 0                               | 4.3% [0.0, 9.2] (3/69)          |
| difficult photo | Pakka version 1, as published                        | 65.3% [50.9, 78.6] | 42.2% [28.6, 55.7] | 3.7% [0.0, 9.1] (3/81)   | 3 / 0 / 0                               | 3.7% [0.0, 9.1] (3/81)          |
| difficult photo | Patram + adapter, token probability + rules          | 70.7% [56.3, 82.9] | 51.6% [38.5, 63.0] | 6.1% [1.7, 11.8] (6/99)  | 6 / 0 / 0                               | 6.1% [1.7, 11.8] (6/99)         |
| difficult photo | Pakka version 2                                      | 70.7% [56.3, 82.9] | 46.9% [34.4, 58.9] | 6.7% [1.1, 14.5] (6/90)  | 6 / 0 / 0                               | 6.7% [1.1, 14.5] (6/90)         |
| ordinary photo  | Patram, token probability + rules (primary baseline) | 74.9% [68.0, 81.7] | 53.6% [45.8, 61.5] | 3.9% [0.0, 8.9] (4/103)  | 4 / 0 / 0                               | 3.9% [0.0, 8.9] (4/103)         |
| ordinary photo  | Pakka version 1, as published                        | 80.8% [74.6, 87.0] | 63.5% [57.3, 68.8] | 0.8% [0.0, 2.5] (1/122)  | 1 / 0 / 0                               | 0.8% [0.0, 2.5] (1/122)         |
| ordinary photo  | Patram + adapter, token probability + rules          | 83.8% [77.4, 90.6] | 69.3% [62.0, 76.6] | 4.5% [0.0, 10.2] (6/133) | 6 / 0 / 0                               | 4.5% [0.0, 10.2] (6/133)        |
| ordinary photo  | Pakka version 2                                      | 83.8% [77.4, 90.6] | 66.1% [59.9, 72.4] | 1.6% [0.0, 4.0] (2/127)  | 2 / 0 / 0                               | 1.6% [0.0, 4.0] (2/127)         |

## What was checked

**stock.** **Order of events.** Weights, thresholds, their order and bet sizes of every system come from `evals2/frozen_plan_stock.json` (sha256 8366e3e260b6), made on 2026-12-24T04:10:14+00:00 from commit 9f0cfa3b5c and from the fit split only (gst 150 pages, cord 200 pages). Code, prompts, settings, splits and fit data match that file, and the plan recomputed from the fit data here is the same. First read and closer looks: original Patram 1.5 (02bef1fe7f), engine transformers-cuda/fp16. Second read (Read B): original Patram 1.5 (02bef1fe7f), engine transformers-cuda/fp16. Commit 9f0cfa3b5c is in the history of this copy. The plan file was last committed in 193639f2 of 2026-12-24T09:40:30+05:30. **Repaired after the plan was frozen** (2026-12-24T06:40:41+00:00; evals2/world.py): The review of the version 2 evaluation asked for these changes, and one descriptive table was added. All of it was made before part 2 and before any number was computed from a calibrate or test page. No signal, weight or threshold of part 1 changes. All 816 pages of signals stored by then came out the same afterwards. **Repaired after the plan was frozen** (2026-12-24T07:05:51+00:00; evals2/world.py): The second look of the review asked for these changes, all made before part 2 and before any number was computed from a calibrate or test page. No signal, weight or threshold of part 1 changes. All 816 pages of signals stored by then came out the same afterwards. **Repaired after the plan was frozen** (2026-12-24T07:28:52+00:00; ): The comparison of a second run with the stored results was too strict for a judge on another system. Changed before part 2 and before any number was computed from a calibrate or test page. No signal, weight, threshold or result changes. All 816 pages of signals stored by then came out the same afterwards.

**What was scored.** Every answer of the model and every file of OCR words behind these numbers was compared with the hash of its content that was noted when the signals were made. Of everything outside the fit split together: sha256 `344385d57f1d5a52a755755824d297a314921b6aa667b593ee6b703ed693955b`. Anyone who runs `python evaluate.py` on the published cache gets these hashes only if the published answers are the scored ones. Full hashes: `main_run.json` (`photos/photos_run.json` for the photos).

| Split | Answers | sha256 | Files of OCR words | sha256 |
|---|---:|---|---:|---|
| photo/test | 332 | `61d722ddcfdf8a61` | 122 | `3c9dfbb9193dc4e9` |

**adapted.** **Order of events.** Weights, thresholds, their order and bet sizes of every system come from `evals2/frozen_plan_adapted.json` (sha256 6defa13da331), made on 2026-12-24T09:09:08+00:00 from commit caa45f1dad and from the fit split only (gst 150 pages). Code, prompts, settings, splits and fit data match that file, and the plan recomputed from the fit data here is the same. First read and closer looks: Patram 1.5 with our adapter pakka-v2a-s615 (weights 85f03ca039cb, configuration d9a161d93ad3), engine transformers-cuda+pakka-v2a-s615/fp16. Second read (Read B): original Patram 1.5 (02bef1fe7f), engine transformers-cuda/fp16. Commit caa45f1dad is in the history of this copy. The plan file was last committed in be25dc5c of 2026-12-24T14:39:28+05:30.

**What was scored.** Every answer of the model and every file of OCR words behind these numbers was compared with the hash of its content that was noted when the signals were made. Of everything outside the fit split together: sha256 `93522c638cb52b0be53904374902ca4f2ab861594d91f01293848eb76c29493c`. Anyone who runs `python evaluate.py` on the published cache gets these hashes only if the published answers are the scored ones. Full hashes: `main_run.json` (`photos/photos_run.json` for the photos).

| Split | Answers | sha256 | Files of OCR words | sha256 |
|---|---:|---|---:|---|
| photo/test | 262 | `68aa471fa45a5d98` | 120 | `5c40c3fd187df706` |
