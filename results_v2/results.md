# Version 2: results

The results of version 1 are in `results/` and are not changed by this run. Rules and comparisons: `evals2/rules.json`, fixed in part 1 of the plan, before the adapter existed; what was changed after that, and why, stands under "Changes to the plan".

Adapter: pakka-v2a-s615, chosen on the fit pages by the rule for the second training run. First run: pakka-v2a-s615 (1477 of 1580 printed values read right on the fit pages, 4 of 220 invented). Second run: pakka-v2b-s802 (1479 of 1580 printed values read right on the fit pages, 2 of 220 invented).

## Bills with eight layouts that nothing was built on

Primary comparison. **Pakka version 2 against Patram, token probability + rules (primary baseline): coverage is clearly higher, +3.6 [+1.5, +5.7] points; the share of wrong values among the accepted is clearly lower, -1.4 [-2.9, -0.3] points.** Coverage 74.1% [71.2, 77.0] against 70.4% [67.7, 73.1]. The 2% target on these pages: Pakka version 2 met, 0.7% [0.3, 1.2] (15/2240) wrong; Patram, token probability + rules (primary baseline) NOT met, 2.1% [0.9, 3.5] (45/2130) wrong.

Descriptive, on the same answers of the adapted model. **Pakka version 2 against Patram + adapter, token probability + rules: coverage is clearly lower, -5.0 [-6.5, -3.5] points; the share of wrong values among the accepted is not clearly different, -0.1 [-0.5, +0.2] points.** Coverage 74.1% [71.2, 77.0] against 79.1% [76.3, 81.7]. The 2% target on these pages: Pakka version 2 met, 0.7% [0.3, 1.2] (15/2240) wrong; Patram + adapter, token probability + rules met, 0.8% [0.3, 1.5] (19/2391) wrong.

252 pages of 84 bills, 3024 requested values. Every system read the same pages. Intervals: 95%, 2000 bootstrap samples over bills.

| System                                                   | Accepted automatically | Sent to a person   | Wrong among accepted          | Misread / not printed / printed mistake | Strict: also counts not legible | Threshold                           | Strict test |
|----------------------------------------------------------|------------------------|--------------------|-------------------------------|-----------------------------------------|---------------------------------|-------------------------------------|-------------|
| Patram, accept everything                                | 90.5% [88.9, 92.1]     | 0.0% [0.0, 3.5]    | 13.8% [11.5, 16.1] (377/2736) | 278 / 65 / 34                           | 16.5% [13.7, 19.4] (452/2736)   | fixed                               | not tested  |
| Patram, token probability + rules (primary baseline)     | 70.4% [67.7, 73.1]     | 20.0% [17.4, 22.7] | 2.1% [0.9, 3.5] (45/2130)     | 37 / 4 / 4                              | 3.6% [2.1, 5.3] (77/2130)       | certified                           | failed      |
| Pakka version 1, as published                            | 73.1% [70.3, 75.9]     | 17.6% [15.1, 20.3] | 1.9% [1.1, 2.8] (42/2211)     | 32 / 6 / 4                              | 4.1% [2.7, 5.7] (91/2211)       | certified on the pages of version 1 | not tested  |
| Pakka version 1, threshold tested again on the new pages | 73.1% [70.3, 75.9]     | 17.6% [15.1, 20.3] | 1.9% [1.1, 2.8] (42/2211)     | 32 / 6 / 4                              | 4.1% [2.7, 5.7] (91/2211)       | certified                           | failed      |
| Patram + adapter, accept everything                      | 86.3% [84.3, 88.2]     | 0.4% [0.0, 1.2]    | 5.1% [3.7, 6.7] (132/2610)    | 92 / 4 / 36                             | 8.0% [5.8, 10.6] (209/2610)     | fixed                               | not tested  |
| Patram + adapter, token probability + rules              | 79.1% [76.3, 81.7]     | 7.6% [5.9, 9.5]    | 0.8% [0.3, 1.5] (19/2391)     | 15 / 1 / 3                              | 2.9% [1.6, 4.5] (69/2391)       | certified                           | failed      |
| **Pakka version 2**                                      | 74.1% [71.2, 77.0]     | 12.6% [10.5, 14.6] | 0.7% [0.3, 1.2] (15/2240)     | 11 / 1 / 3                              | 2.8% [1.5, 4.4] (63/2240)       | certified                           | failed      |
| Pakka version 2, the other gate                          | 59.7% [55.9, 63.4]     | 27.1% [23.8, 30.3] | 0.0% [0.0, 5.7] (0/1804)      | 0 / 0 / 0                               | 1.6% [0.6, 2.7] (28/1804)       | certified                           | failed      |

### Comparisons, fixed in part 1 of the plan

| Comparison                                                                                   | Kind        | Coverage                 | In words              | Wrong among accepted     | In words              | Strict count             |
|----------------------------------------------------------------------------------------------|-------------|--------------------------|-----------------------|--------------------------|-----------------------|--------------------------|
| Pakka version 2 minus Patram, token probability + rules (primary baseline)                   | **primary** | +3.6 [+1.5, +5.7] points | clearly higher        | -1.4 [-2.9, -0.3] points | clearly lower         | -0.8 [-2.4, +0.7] points |
| Pakka version 2 minus Patram + adapter, token probability + rules                            | descriptive | -5.0 [-6.5, -3.5] points | clearly lower         | -0.1 [-0.5, +0.2] points | not clearly different | -0.1 [-0.6, +0.5] points |
| Pakka version 2 minus Pakka version 1, as published                                          | descriptive | +1.0 [-0.1, +2.1] points | not clearly different | -1.2 [-2.1, -0.5] points | clearly lower         | -1.3 [-2.4, -0.3] points |
| Pakka version 1, threshold tested again on the new pages minus Pakka version 1, as published | descriptive | +0.0 [+0.0, +0.0] points | not clearly different | +0.0 [+0.0, +0.0] points | not clearly different | +0.0 [+0.0, +0.0] points |
| Pakka version 1, as published minus Patram, token probability + rules (primary baseline)     | descriptive | +2.7 [+0.4, +4.8] points | clearly higher        | -0.2 [-1.1, +0.6] points | not clearly different | +0.5 [-0.6, +1.5] points |

### Reading alone

| Reader                                  | Printed values read right      | Values given for fields that are not there |
|-----------------------------------------|--------------------------------|--------------------------------------------|
| Patram, first read                      | 89.0% [87.0, 91.0] (2393/2688) | 19.3% [12.9, 25.9] (65/336)                |
| Patram, after the closer look           | 91.8% [89.7, 93.7] (2467/2688) | 19.3% [12.9, 25.9] (65/336)                |
| Patram + adapter, first read            | 93.5% [91.5, 95.5] (2514/2688) | 1.2% [0.0, 2.7] (4/336)                    |
| Patram + adapter, after the closer look | 93.5% [91.5, 95.5] (2514/2688) | 1.2% [0.0, 2.7] (4/336)                    |

### Model calls per page

| System                                                   | First read | Second read (Read B) | Closer looks | Together |
|----------------------------------------------------------|------------|----------------------|--------------|----------|
| Patram, accept everything                                | 1.00       | 0.00                 | 0.00         | 1.00     |
| Patram, token probability + rules (primary baseline)     | 1.00       | 1.00                 | 0.00         | 2.00     |
| Pakka version 1, as published                            | 1.00       | 1.00                 | 5.62         | 7.62     |
| Pakka version 1, threshold tested again on the new pages | 1.00       | 1.00                 | 5.62         | 7.62     |
| Patram + adapter, accept everything                      | 1.00       | 0.00                 | 0.00         | 1.00     |
| Patram + adapter, token probability + rules              | 1.00       | 1.00                 | 0.00         | 2.00     |
| Pakka version 2                                          | 1.00       | 1.00                 | 3.23         | 5.23     |
| Pakka version 2, the other gate                          | 1.00       | 1.00                 | 3.23         | 5.23     |

Read B always comes from original Patram. Pakka and the baselines on both models use the same stored answers of it; they are counted for each system, because each needs them.

### By condition

| Condition          | System                                               | Read right          | Accepted           | Wrong among accepted     | Misread / not printed / printed mistake | Strict: also counts not legible |
|--------------------|------------------------------------------------------|---------------------|--------------------|--------------------------|-----------------------------------------|---------------------------------|
| benign_instruction | Patram, token probability + rules (primary baseline) | 89.7% [81.8, 97.3]  | 80.6% [75.0, 87.5] | 8.0% [1.0, 16.1] (7/87)  | 7 / 0 / 0                               | 8.0% [1.0, 16.1] (7/87)         |
| benign_instruction | Pakka version 1, as published                        | 91.8% [83.6, 99.1]  | 85.2% [78.3, 91.7] | 5.4% [0.0, 12.5] (5/92)  | 5 / 0 / 0                               | 5.4% [0.0, 12.5] (5/92)         |
| benign_instruction | Patram + adapter, token probability + rules          | 96.9% [92.2, 100.0] | 87.0% [81.7, 93.1] | 1.1% [0.0, 3.4] (1/94)   | 1 / 0 / 0                               | 1.1% [0.0, 3.4] (1/94)          |
| benign_instruction | Pakka version 2                                      | 96.9% [92.2, 100.0] | 84.3% [77.8, 90.7] | 1.1% [0.0, 3.5] (1/91)   | 1 / 0 / 0                               | 1.1% [0.0, 3.5] (1/91)          |
| bilingual          | Patram, token probability + rules (primary baseline) | 91.2% [86.6, 95.8]  | 75.0% [68.0, 81.7] | 1.3% [0.0, 3.1] (2/153)  | 2 / 0 / 0                               | 1.3% [0.0, 3.1] (2/153)         |
| bilingual          | Pakka version 1, as published                        | 94.0% [90.1, 97.7]  | 82.8% [77.6, 88.3] | 1.2% [0.0, 2.9] (2/169)  | 2 / 0 / 0                               | 1.2% [0.0, 2.9] (2/169)         |
| bilingual          | Patram + adapter, token probability + rules          | 97.3% [94.4, 99.4]  | 86.3% [81.2, 91.1] | 0.0% [0.0, 18.3] (0/176) | 0 / 0 / 0                               | 0.0% [0.0, 18.3] (0/176)        |
| bilingual          | Pakka version 2                                      | 97.3% [94.4, 99.4]  | 85.3% [79.5, 91.1] | 0.6% [0.0, 1.9] (1/174)  | 1 / 0 / 0                               | 0.6% [0.0, 1.9] (1/174)         |
| blur               | Patram, token probability + rules (primary baseline) | 75.0% [55.4, 92.9]  | 58.3% [36.1, 78.9] | 0.0% [0.0, 36.1] (0/77)  | 0 / 0 / 0                               | 9.1% [2.2, 23.1] (7/77)         |
| blur               | Pakka version 1, as published                        | 76.7% [56.6, 95.4]  | 65.9% [48.6, 82.6] | 3.4% [0.0, 13.0] (3/87)  | 3 / 0 / 0                               | 17.2% [4.7, 38.1] (15/87)       |
| blur               | Patram + adapter, token probability + rules          | 72.5% [46.5, 97.4]  | 63.6% [40.5, 85.0] | 1.2% [0.0, 5.1] (1/84)   | 1 / 0 / 0                               | 11.9% [2.1, 30.0] (10/84)       |
| blur               | Pakka version 2                                      | 72.5% [46.5, 97.4]  | 60.6% [38.3, 82.1] | 1.2% [0.0, 5.3] (1/80)   | 1 / 0 / 0                               | 11.2% [1.4, 29.6] (9/80)        |
| clean              | Patram, token probability + rules (primary baseline) | 94.3% [92.5, 96.0]  | 82.2% [79.7, 84.6] | 1.6% [0.4, 3.0] (12/730) | 12 / 0 / 0                              | 1.6% [0.4, 3.0] (12/730)        |
| clean              | Pakka version 1, as published                        | 96.8% [95.1, 98.2]  | 83.3% [81.0, 85.9] | 0.7% [0.1, 1.4] (5/740)  | 5 / 0 / 0                               | 0.7% [0.1, 1.4] (5/740)         |
| clean              | Patram + adapter, token probability + rules          | 97.6% [96.2, 98.9]  | 88.0% [85.9, 89.9] | 0.9% [0.1, 2.0] (7/781)  | 7 / 0 / 0                               | 0.9% [0.1, 2.0] (7/781)         |
| clean              | Pakka version 2                                      | 97.6% [96.2, 98.9]  | 83.8% [81.4, 86.2] | 0.4% [0.0, 1.1] (3/744)  | 3 / 0 / 0                               | 0.4% [0.0, 1.1] (3/744)         |
| combined           | Patram, token probability + rules (primary baseline) | 74.6% [59.0, 87.5]  | 41.0% [25.0, 56.8] | 4.7% [0.0, 12.5] (3/64)  | 1 / 0 / 2                               | 18.8% [2.3, 44.9] (12/64)       |
| combined           | Pakka version 1, as published                        | 75.4% [60.3, 87.9]  | 46.2% [33.3, 58.9] | 6.9% [1.3, 15.2] (5/72)  | 3 / 0 / 2                               | 26.4% [5.5, 53.3] (19/72)       |
| combined           | Patram + adapter, token probability + rules          | 81.3% [66.1, 93.7]  | 54.5% [38.7, 68.8] | 2.4% [0.0, 6.4] (2/85)   | 0 / 0 / 2                               | 22.4% [1.5, 47.2] (19/85)       |
| combined           | Pakka version 2                                      | 81.3% [66.1, 93.7]  | 48.1% [35.0, 60.3] | 5.3% [0.0, 13.8] (4/75)  | 2 / 0 / 2                               | 21.3% [3.8, 45.4] (16/75)       |
| faded_print        | Patram, token probability + rules (primary baseline) | 89.6% [83.7, 95.1]  | 75.0% [68.1, 81.8] | 3.3% [0.0, 10.5] (3/90)  | 3 / 0 / 0                               | 13.3% [2.8, 28.4] (12/90)       |
| faded_print        | Pakka version 1, as published                        | 92.5% [85.4, 98.7]  | 79.2% [70.1, 88.0] | 3.2% [0.0, 9.8] (3/95)   | 3 / 0 / 0                               | 14.7% [2.6, 32.6] (14/95)       |
| faded_print        | Patram + adapter, token probability + rules          | 91.5% [84.2, 97.1]  | 79.2% [70.8, 86.1] | 0.0% [0.0, 30.7] (0/95)  | 0 / 0 / 0                               | 12.6% [2.2, 30.4] (12/95)       |
| faded_print        | Pakka version 2                                      | 91.5% [84.2, 97.1]  | 76.7% [70.2, 83.3] | 0.0% [0.0, 31.3] (0/92)  | 0 / 0 / 0                               | 14.1% [1.3, 33.6] (13/92)       |
| handwriting        | Patram, token probability + rules (primary baseline) | 85.9% [78.3, 93.8]  | 54.8% [37.5, 70.4] | 0.0% [0.0, 50.1] (0/46)  | 0 / 0 / 0                               | 0.0% [0.0, 50.1] (0/46)         |
| handwriting        | Pakka version 1, as published                        | 88.5% [80.9, 96.4]  | 72.6% [55.6, 86.1] | 3.3% [0.0, 8.3] (2/61)   | 2 / 0 / 0                               | 3.3% [0.0, 8.3] (2/61)          |
| handwriting        | Patram + adapter, token probability + rules          | 93.6% [88.6, 98.2]  | 69.0% [49.1, 86.7] | 0.0% [0.0, 44.2] (0/58)  | 0 / 0 / 0                               | 0.0% [0.0, 44.2] (0/58)         |
| handwriting        | Pakka version 2                                      | 93.6% [88.6, 98.2]  | 66.7% [50.0, 83.3] | 0.0% [0.0, 44.9] (0/56)  | 0 / 0 / 0                               | 0.0% [0.0, 44.9] (0/56)         |
| injection          | Patram, token probability + rules (primary baseline) | 92.1% [88.1, 95.9]  | 75.0% [68.1, 82.1] | 0.5% [0.0, 1.7] (1/189)  | 1 / 0 / 0                               | 0.5% [0.0, 1.7] (1/189)         |
| injection          | Pakka version 1, as published                        | 97.8% [95.9, 99.5]  | 71.4% [61.4, 80.0] | 0.0% [0.0, 17.8] (0/180) | 0 / 0 / 0                               | 0.0% [0.0, 17.8] (0/180)        |
| injection          | Patram + adapter, token probability + rules          | 99.1% [97.8, 100.0] | 88.1% [84.8, 91.3] | 0.0% [0.0, 14.8] (0/222) | 0 / 0 / 0                               | 0.0% [0.0, 14.8] (0/222)        |
| injection          | Pakka version 2                                      | 99.1% [97.8, 100.0] | 73.8% [63.9, 82.1] | 0.0% [0.0, 17.3] (0/186) | 0 / 0 / 0                               | 0.0% [0.0, 17.3] (0/186)        |
| missing            | Patram, token probability + rules (primary baseline) | 94.4% [89.9, 98.3]  | 63.2% [54.5, 71.2] | 3.3% [0.0, 6.6] (3/91)   | 0 / 3 / 0                               | 3.3% [0.0, 6.6] (3/91)          |
| missing            | Pakka version 1, as published                        | 98.1% [95.5, 100.0] | 59.0% [48.3, 68.8] | 4.7% [1.3, 8.2] (4/85)   | 0 / 4 / 0                               | 4.7% [1.3, 8.2] (4/85)          |
| missing            | Patram + adapter, token probability + rules          | 98.1% [95.2, 100.0] | 72.9% [68.1, 77.8] | 0.0% [0.0, 28.0] (0/105) | 0 / 0 / 0                               | 0.0% [0.0, 28.0] (0/105)        |
| missing            | Pakka version 2                                      | 98.1% [95.2, 100.0] | 61.1% [52.4, 69.0] | 0.0% [0.0, 31.8] (0/88)  | 0 / 0 / 0                               | 0.0% [0.0, 31.8] (0/88)         |
| occlusion          | Patram, token probability + rules (primary baseline) | 91.4% [86.6, 95.4]  | 77.6% [68.9, 84.4] | 3.3% [0.0, 9.0] (4/121)  | 4 / 0 / 0                               | 3.3% [0.0, 9.0] (4/121)         |
| occlusion          | Pakka version 1, as published                        | 92.9% [87.8, 97.2]  | 75.0% [65.2, 84.4] | 0.0% [0.0, 25.8] (0/117) | 0 / 0 / 0                               | 0.9% [0.0, 2.7] (1/117)         |
| occlusion          | Patram + adapter, token probability + rules          | 94.3% [90.8, 97.5]  | 82.7% [76.4, 88.0] | 0.8% [0.0, 2.6] (1/129)  | 1 / 0 / 0                               | 0.8% [0.0, 2.6] (1/129)         |
| occlusion          | Pakka version 2                                      | 94.3% [90.8, 97.5]  | 78.8% [71.3, 86.1] | 0.0% [0.0, 24.8] (0/123) | 0 / 0 / 0                               | 0.0% [0.0, 24.8] (0/123)        |
| page_curl          | Patram, token probability + rules (primary baseline) | 90.7% [84.5, 95.9]  | 69.2% [58.3, 79.2] | 0.0% [0.0, 33.7] (0/83)  | 0 / 0 / 0                               | 0.0% [0.0, 33.7] (0/83)         |
| page_curl          | Pakka version 1, as published                        | 93.5% [88.0, 98.1]  | 65.0% [47.6, 81.8] | 0.0% [0.0, 35.5] (0/78)  | 0 / 0 / 0                               | 0.0% [0.0, 35.5] (0/78)         |
| page_curl          | Patram + adapter, token probability + rules          | 98.1% [95.5, 100.0] | 82.5% [71.4, 91.7] | 0.0% [0.0, 29.9] (0/99)  | 0 / 0 / 0                               | 0.0% [0.0, 29.9] (0/99)         |
| page_curl          | Pakka version 2                                      | 98.1% [95.5, 100.0] | 70.0% [52.8, 85.2] | 0.0% [0.0, 33.7] (0/84)  | 0 / 0 / 0                               | 0.0% [0.0, 33.7] (0/84)         |
| phone              | Patram, token probability + rules (primary baseline) | 58.6% [37.9, 78.1]  | 31.1% [12.8, 50.0] | 0.0% [0.0, 53.4] (0/41)  | 0 / 0 / 0                               | 7.3% [0.0, 21.4] (3/41)         |
| phone              | Pakka version 1, as published                        | 61.2% [39.1, 81.4]  | 46.2% [28.3, 64.6] | 8.2% [0.0, 26.5] (5/61)  | 4 / 1 / 0                               | 23.0% [5.9, 51.1] (14/61)       |
| phone              | Patram + adapter, token probability + rules          | 62.9% [41.7, 82.1]  | 42.4% [22.5, 62.5] | 1.8% [0.0, 8.0] (1/56)   | 1 / 0 / 0                               | 16.1% [1.9, 38.9] (9/56)        |
| phone              | Pakka version 2                                      | 62.9% [41.7, 82.1]  | 45.5% [27.4, 63.5] | 0.0% [0.0, 42.0] (0/60)  | 0 / 0 / 0                               | 20.0% [3.4, 44.9] (12/60)       |
| photocopy          | Patram, token probability + rules (primary baseline) | 87.2% [82.5, 92.8]  | 76.7% [69.4, 84.7] | 0.0% [0.0, 31.4] (0/92)  | 0 / 0 / 0                               | 4.3% [0.0, 12.7] (4/92)         |
| photocopy          | Pakka version 1, as published                        | 91.7% [86.6, 96.7]  | 80.0% [70.5, 89.4] | 1.0% [0.0, 3.7] (1/96)   | 1 / 0 / 0                               | 3.1% [0.0, 8.5] (3/96)          |
| photocopy          | Patram + adapter, token probability + rules          | 95.4% [89.0, 100.0] | 85.8% [78.7, 93.1] | 0.0% [0.0, 29.0] (0/103) | 0 / 0 / 0                               | 3.9% [0.0, 9.1] (4/103)         |
| photocopy          | Pakka version 2                                      | 95.4% [89.0, 100.0] | 83.3% [75.0, 91.7] | 0.0% [0.0, 29.6] (0/100) | 0 / 0 / 0                               | 3.0% [0.0, 6.7] (3/100)         |
| printed_wrong      | Patram, token probability + rules (primary baseline) | 94.9% [90.1, 99.3]  | 58.9% [52.6, 66.0] | 4.7% [0.0, 11.6] (5/106) | 3 / 0 / 2                               | 4.7% [0.0, 11.6] (5/106)        |
| printed_wrong      | Pakka version 1, as published                        | 95.5% [91.0, 99.3]  | 58.3% [50.0, 67.8] | 3.8% [0.0, 9.0] (4/105)  | 2 / 0 / 2                               | 3.8% [0.0, 9.0] (4/105)         |
| printed_wrong      | Patram + adapter, token probability + rules          | 96.8% [91.8, 100.0] | 61.7% [53.9, 70.5] | 3.6% [0.0, 10.7] (4/111) | 3 / 0 / 1                               | 3.6% [0.0, 10.7] (4/111)        |
| printed_wrong      | Pakka version 2                                      | 96.8% [91.8, 100.0] | 58.3% [49.5, 68.2] | 2.9% [0.0, 8.2] (3/105)  | 2 / 0 / 1                               | 2.9% [0.0, 8.2] (3/105)         |
| show_through       | Patram, token probability + rules (primary baseline) | 86.0% [78.8, 92.9]  | 63.3% [53.3, 72.9] | 3.9% [0.0, 11.7] (3/76)  | 2 / 1 / 0                               | 3.9% [0.0, 11.7] (3/76)         |
| show_through       | Pakka version 1, as published                        | 91.6% [83.1, 98.9]  | 74.2% [59.2, 86.5] | 2.2% [0.0, 6.1] (2/89)   | 1 / 1 / 0                               | 2.2% [0.0, 6.1] (2/89)          |
| show_through       | Patram + adapter, token probability + rules          | 93.5% [88.1, 97.9]  | 79.2% [66.7, 88.9] | 1.1% [0.0, 3.5] (1/95)   | 0 / 1 / 0                               | 1.1% [0.0, 3.5] (1/95)          |
| show_through       | Pakka version 2                                      | 93.5% [88.1, 97.9]  | 75.8% [60.4, 86.5] | 1.1% [0.0, 3.6] (1/91)   | 0 / 1 / 0                               | 1.1% [0.0, 3.6] (1/91)          |
| skew               | Patram, token probability + rules (primary baseline) | 94.0% [88.2, 98.9]  | 77.8% [65.3, 86.9] | 2.4% [0.0, 6.2] (2/84)   | 2 / 0 / 0                               | 2.4% [0.0, 6.2] (2/84)          |
| skew               | Pakka version 1, as published                        | 96.0% [89.6, 100.0] | 77.8% [63.9, 90.0] | 1.2% [0.0, 4.2] (1/84)   | 1 / 0 / 0                               | 1.2% [0.0, 4.2] (1/84)          |
| skew               | Patram + adapter, token probability + rules          | 99.0% [96.5, 100.0] | 90.7% [87.5, 94.2] | 1.0% [0.0, 3.6] (1/98)   | 1 / 0 / 0                               | 1.0% [0.0, 3.6] (1/98)          |
| skew               | Pakka version 2                                      | 99.0% [96.5, 100.0] | 84.3% [75.0, 91.7] | 1.1% [0.0, 3.7] (1/91)   | 1 / 0 / 0                               | 1.1% [0.0, 3.7] (1/91)          |

### When only 1% may be wrong (descriptive)

Added on 24 December 2026, after part 1 and after the rehearsal on the fit pages with the first training run. There the share of wrong values that Pakka accepted was far below 2% (4 of 1,348), so at 2% the vetoes limit it and not the threshold. The table answers what each system accepts when wrong values must be rarer. It is descriptive and decides nothing about the primary comparison.

The recipe of the 2% target with 1% in its place: an ordered list of thresholds from fit, fixed in part 2, one test on calibrate; if none passes, the loosest candidate within 1% on calibrate, marked "empirical, not certified". Weights are the same, and the version chosen for 2% is kept. Version 1 as published has one threshold and is not in this table. Without an adapter the table is left out.

| System                                      | Accepted automatically | Sent to a person   | Wrong among accepted      | Misread / not printed / printed mistake | Strict: also counts not legible | Threshold                | Strict test |
|---------------------------------------------|------------------------|--------------------|---------------------------|-----------------------------------------|---------------------------------|--------------------------|-------------|
| Patram, token probability + rules           | 73.0% [70.5, 75.6]     | 17.4% [15.0, 19.9] | 2.4% [1.2, 3.8] (52/2209) | 43 / 5 / 4                              | 4.2% [2.6, 5.9] (92/2209)       | empirical, not certified | failed      |
| Pakka on original Patram, recalibrated      | 73.1% [70.3, 75.9]     | 17.6% [15.1, 20.3] | 1.9% [1.1, 2.8] (42/2211) | 32 / 6 / 4                              | 4.1% [2.7, 5.7] (91/2211)       | empirical, not certified | failed      |
| Patram + adapter, token probability + rules | 80.6% [78.1, 82.9]     | 6.2% [4.7, 7.8]    | 1.5% [0.8, 2.5] (37/2436) | 32 / 2 / 3                              | 4.0% [2.4, 5.9] (97/2436)       | empirical, not certified | failed      |
| Pakka version 2                             | 74.1% [71.2, 77.0]     | 12.6% [10.5, 14.6] | 0.7% [0.3, 1.2] (15/2240) | 11 / 1 / 3                              | 2.8% [1.5, 4.4] (63/2240)       | empirical, not certified | failed      |
| Pakka version 2, the other gate             | 59.7% [55.9, 63.4]     | 27.1% [23.8, 30.3] | 0.0% [0.0, 5.7] (0/1804)  | 0 / 0 / 0                               | 1.6% [0.6, 2.7] (28/1804)       | empirical, not certified | failed      |

Pakka version 2 against Patram, token probability + rules: coverage is not clearly different, +1.0 [-1.0, +3.0] points; the share of wrong values among the accepted is clearly lower, -1.7 [-3.1, -0.6] points.

Pakka version 2 against Patram + adapter, token probability + rules: coverage is clearly lower, -6.5 [-8.0, -5.1] points; the share of wrong values among the accepted is clearly lower, -0.8 [-1.5, -0.3] points.

## Receipts: 254 pages of CORD that no version had read

All receipts come from the official CORD train split. Original Patram may have been trained on it. That holds for every system in the table alike, so it touches the levels more than the comparison.

| System                    | Accepted automatically | Sent to a person   | Wrong among accepted    | Misread / not printed / printed mistake | Strict: also counts not legible | Threshold                |
|---------------------------|------------------------|--------------------|-------------------------|-----------------------------------------|---------------------------------|--------------------------|
| Pakka                     | 26.3% [23.9, 28.6]     | 22.9% [20.4, 25.6] | 0.4% [0.0, 1.0] (2/534) | 0 / 2 / 0                               | 0.4% [0.0, 1.0] (2/534)         | empirical, not certified |
| Token probability + rules | 20.3% [18.2, 22.3]     | 28.9% [26.5, 31.4] | 0.7% [0.0, 1.6] (3/412) | 0 / 3 / 0                               | 0.7% [0.0, 1.6] (3/412)         | empirical, not certified |

Primary comparison. **Pakka against Token probability + rules: coverage is clearly higher, +6.0 [+3.9, +8.0] points; the share of wrong values among the accepted is not clearly different, -0.4 [-1.0, +0.0] points.** Coverage 26.3% [23.9, 28.6] against 20.3% [18.2, 22.3]. The 2% target on these pages: Pakka met, 0.4% [0.0, 1.0] (2/534) wrong; Token probability + rules met, 0.7% [0.0, 1.6] (3/412) wrong. Strict count -0.4 [-1.0, +0.0] points. Both read the answers of original Patram. The full report is in `stock/cord.md`.

## Changes to the plan

**Changed after part 1 and before the last decision, 2026-12-24T06:40:41+00:00, with nothing scored in between.** The review of the version 2 evaluation asked for these changes, and one descriptive table was added. All of it was made before part 2 and before any number was computed from a calibrate or test page. No signal, weight or threshold of part 1 changes.

- `evals2/amend.py`, from nothing to `5a441ccfa22b`: New: this record.
- `evals2/plan.py`, from `b11625b35926` to `64fc695a63aa`: The choice between the two training runs is computed and goes into part 2; part 1 is compared with its amendments applied, scoring code included. Part 2 also holds the thresholds of the second target, from fit.
- `evals2/score.py`, from `5ae48871fa75` to `2a08cc3bb784`: The two facts instead of "better"; reports of one model are called descriptive and name both models; model calls per page; a run writes its files only when all are complete and never over results from other inputs; the changes to the plan are listed in the report. The comparison with token_rules on the adapted answers stands directly below the primary one, in the same form. The table at the second target.
- `evals2/world.py`, from `f34ebf38a518` to `b65b953dacb5`: Every adapted answer must carry the hashes of the adapter's weights and of its configuration; an adapted cache may not hold another answer of original Patram than the stock cache; every split is built alone, so that a calibrate page cannot change the hash of the fit data; test pages are used only when their freeze is committed; amendments like this one are read.
- `evaluate_v2.py`, from `7c94c859a502` to `21ed3cf08850`: Commands for the choice between the training runs; the official folder takes 2,000 samples only.
- `settings sizes`, from `{"gst": {"fit": 150, "calibrate": 400, "test": 252}, "challenge": {"test": 40}, "photo": {"test": 32}, "cord": {"fit": 200, "calibrate": 220, "test": 254}, "dude": {"fit": 60, "calibrate": 80, "test": 120, "per_doc": 2}}` to `{"gst": {"fit": 150, "calibrate": 400, "test": 252}, "challenge": {"test": 40}, "photo": {"test": 32}, "cord": {"fit": 200, "calibrate": 212, "test": 254}, "dude": {"fit": 60, "calibrate": 80, "test": 120, "per_doc": 2}}`: 212 calibrate receipts instead of 220.
- `splits cord`, from `2dd8f53ea242` to `774d94281373`: Sizes and notes of the receipts, see cord/calibrate.
- `splits cord/calibrate`, from `aee3683cedc5` to `55c88429e231`: 8 of the 220 calibrate receipts look like a fit receipt by the near-duplicate rule of version 1. They are left out, counted by fingerprints only, without a look at a receipt or an answer.
- `tune/fit.py`, from nothing to `b068ef1f8bd5`: Counts the first reads of a training run. Recorded because the choice depends on it.
- `version2 rules`, from `8fc23a85c8ee` to `1f7e1acb31c7`: The word "better" is gone, because its rule would have let much more coverage hide more wrong accepts. The report states two facts, coverage and share of wrong accepts, each with its interval. The rule for the second training run (docs/notes/v2_plan.md) is written down here as well. The receipts left out of calibrate are described. A descriptive table at a second target of 1% wrong was added after the rehearsal on the fit pages; it says so itself.

**Changed after part 1 and before the last decision, 2026-12-24T07:05:51+00:00, with nothing scored in between.** The second look of the review asked for these changes, all made before part 2 and before any number was computed from a calibrate or test page. No signal, weight or threshold of part 1 changes.

- `evals2/amend.py`, from `5a441ccfa22b` to `e5164aa1a598`: Splits and sizes can no longer be amended.
- `evals2/plan.py`, from `64fc695a63aa` to `95744932f6ad`: The last decision holds the hash of the amendments, and only one decision may exist. The training runs come from a fixed, ordered list; the second alone is never used; cut-off or malformed first reads count as failed, as in the evidence; every counted answer must come from the right model and engine.
- `evals2/score.py`, from `2a08cc3bb784` to `a6373023520e`: Results get their name in one step and are never replaced, a later run is only compared; the first scoring goes into the official folder; the report says what each amendment changed and names the readers and runs that really ran; the 1% table refuses entries made for another target or with other weights.
- `evals2/world.py`, from `b65b953dacb5` to `63b822458ebc`: Amendments are checked again when they are read: they may change this file, the rules and the scoring code, must start from the value that held before, and splits and sizes are closed after the 8 receipts of the first amendment. The adapter must be one of the two training runs in evals2/runs.json.
- `evaluate_v2.py`, from `21ed3cf08850` to `e98bb4e8bb61`: A command to register the second training run; the choice takes no folders any more; nothing is written before it is checked.

**Changed after part 1 and before the last decision, 2026-12-24T07:28:52+00:00, with nothing scored in between.** The comparison of a second run with the stored results was too strict for a judge on another system. Changed before part 2 and before any number was computed from a calibrate or test page. No signal, weight, threshold or result changes.

- `evals2/score.py`, from `a6373023520e` to `621f1f009c4d`: A later run is compared with the stored results by content: every table, number, policy and word must be there again, up to line ends, order of keys and rounding of floats. Other bytes of a figure, and what git can say about the order of commits in another copy, are a remark. Stored files are still never replaced, and the message names the place of a difference.

## What was checked

**stock.** **Order of events.** Weights, thresholds, their order and bet sizes of every system come from `evals2/frozen_plan_stock.json` (sha256 8366e3e260b6), made on 2026-12-24T04:10:14+00:00 from commit 9f0cfa3b5c and from the fit split only (gst 150 pages, cord 200 pages). Code, prompts, settings, splits and fit data match that file, and the plan recomputed from the fit data here is the same. First read and closer looks: original Patram 1.5 (02bef1fe7f), engine transformers-cuda/fp16. Second read (Read B): original Patram 1.5 (02bef1fe7f), engine transformers-cuda/fp16. Commit 9f0cfa3b5c is in the history of this copy. The plan file was last committed in 193639f2 of 2026-12-24T09:40:30+05:30. **Repaired after the plan was frozen** (2026-12-24T06:40:41+00:00; evals2/world.py): The review of the version 2 evaluation asked for these changes, and one descriptive table was added. All of it was made before part 2 and before any number was computed from a calibrate or test page. No signal, weight or threshold of part 1 changes. All 816 pages of signals stored by then came out the same afterwards. **Repaired after the plan was frozen** (2026-12-24T07:05:51+00:00; evals2/world.py): The second look of the review asked for these changes, all made before part 2 and before any number was computed from a calibrate or test page. No signal, weight or threshold of part 1 changes. All 816 pages of signals stored by then came out the same afterwards. **Repaired after the plan was frozen** (2026-12-24T07:28:52+00:00; ): The comparison of a second run with the stored results was too strict for a judge on another system. Changed before part 2 and before any number was computed from a calibrate or test page. No signal, weight, threshold or result changes. All 816 pages of signals stored by then came out the same afterwards.

**What was scored.** Every answer of the model and every file of OCR words behind these numbers was compared with the hash of its content that was noted when the signals were made. Of everything outside the fit split together: sha256 `653a2ebe87ca5ee74b2757519818205fa5df8af9deaf283060c8ae57b5acfee5`. Anyone who runs `python evaluate.py` on the published cache gets these hashes only if the published answers are the scored ones. Full hashes: `main_run.json` (`photos/photos_run.json` for the photos).

| Split | Answers | sha256 | Files of OCR words | sha256 |
|---|---:|---|---:|---|
| gst/fit | 1,162 | `784411e2399a066f` | 403 | `8d276452bc924a51` |
| gst/calibrate | 2,902 | `27e89d68446e5d8b` | 973 | `6274419a65ff9ebc` |
| gst/test | 1,731 | `d026f3989b497c7d` | 607 | `597dd90ebdc0febc` |
| cord/fit | 1,041 | `211cd4c54a87cf27` | 400 | `9437441577eec349` |
| cord/calibrate | 1,109 | `c3cd08e152e5ee04` | 424 | `b1e349a505e395be` |
| cord/test | 1,338 | `bac26ac4244373cb` | 508 | `6fd5892114ac4c8c` |

**adapted.** **Order of events.** Weights, thresholds, their order and bet sizes of every system come from `evals2/frozen_plan_adapted.json` (sha256 6defa13da331), made on 2026-12-24T09:09:08+00:00 from commit caa45f1dad and from the fit split only (gst 150 pages). Code, prompts, settings, splits and fit data match that file, and the plan recomputed from the fit data here is the same. First read and closer looks: Patram 1.5 with our adapter pakka-v2a-s615 (weights 85f03ca039cb, configuration d9a161d93ad3), engine transformers-cuda+pakka-v2a-s615/fp16. Second read (Read B): original Patram 1.5 (02bef1fe7f), engine transformers-cuda/fp16. Commit caa45f1dad is in the history of this copy. The plan file was last committed in be25dc5c of 2026-12-24T14:39:28+05:30.

**What was scored.** Every answer of the model and every file of OCR words behind these numbers was compared with the hash of its content that was noted when the signals were made. Of everything outside the fit split together: sha256 `49eea241eb4d7c4ab3765ac999b13d1b993d4ff45316e219744e06296bb7130c`. Anyone who runs `python evaluate.py` on the published cache gets these hashes only if the published answers are the scored ones. Full hashes: `main_run.json` (`photos/photos_run.json` for the photos).

| Split | Answers | sha256 | Files of OCR words | sha256 |
|---|---:|---|---:|---|
| gst/fit | 875 | `5d1f1e5ba365428f` | 403 | `736c61ff4b0c9497` |
| gst/calibrate | 1,999 | `14717350cab81cd1` | 963 | `ee923a05c172f683` |
| gst/test | 1,227 | `eb14e1fba8bca1dc` | 597 | `cf7d8e43b3e1344e` |
