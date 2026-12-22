# Prompt probe

Which wording works with Patram 1.5 7B? All answers here are from the CPU in bf16, greedy. Two sets of bills with known content:
the 12 bills of `bench/gst/smoke` (one per condition) and 6 plain rendered bills. Both are synthetic. No calibrate or test bill was used.
Every raw answer: [prompts_raw.md](prompts_raw.md). Code: `pakka/reader/probe.py`.

## Findings
1. **The prompts in `pakka/prompts.py` stay.** On the smoke bills Read A finds 117 of 126 printed values, as many as the best alternative
   (117) and more than the other two (115, 114). Read B shows 116 of 126, plain OCR 117. These gaps are too small to choose by.
2. **JSON works.** All four field prompts gave valid JSON with exactly our keys on every bill (12 of 12, and 6 of 6 for the three tried there).
3. **Second read: the whole page as text.** Shorter second reads lose too much: labels and values 102 of 126, totals block 47 of 126.
   The full text costs about 1,200 answer tokens against 155 for the fields.
4. **Similar prompts repeat each other's mistakes.** On one rendered bill all three JSON prompts read 28,699.86 as 28,069.86. Agreement
   between two field prompts is weak evidence; a different kind of read is better.
5. **A missing field needs a clear way out.** Asked a plain question about something not printed, the model declines 12 of 17 times; when told to
   answer null, 16 of 17. Without that rule it explains a wrong answer at length (it gave an IGST amount as CGST).
6. **It fills a missing GSTIN with the other party's**, with high confidence. The rule layer has to check who a GSTIN belongs to.
7. **Crops.** A small gain is open: the null wording declines 16 of 17 absent fields against 14 of 17 for the pipeline's, and finds one value
   less (103 against 104 of 126). Undistorted crops helped on the small strips of the rendered set (10 to 12 of 16) and made no difference on
   the smoke bills, where the pipeline already cuts larger parts.

Limits: 12 and 6 bills, one draw each, so differences of a few values mean little. "Found in the text" ignores spaces, commas and case.

## Smoke bills
A0, B0 and C0 are the pipeline's own prompts.

| Group | Prompt | Score | Prompt tokens | Answer tokens |
|---|---|---|---|---|
| read A | A0 pipeline | valid JSON 12/12; exact keys 12/12; present right 117/126; absent left empty 14/17 | 2855 | 155 |
| read A | A1 key list + null rule | valid JSON 12/12; exact keys 12/12; present right 115/126; absent left empty 14/17 | 2730 | 163 |
| read A | A2 model's own template | valid JSON 12/12; exact keys 12/12; present right 114/126; absent left empty 12/17 | 2704 | 152 |
| read A | A3 fill this skeleton | valid JSON 12/12; exact keys 12/12; present right 117/126; absent left empty 15/17 | 2766 | 152 |
| read B | B0 pipeline | printed values found in the text 116/126 | 2697 | 1202 |
| read B | B1 OCR of the page | printed values found in the text 117/126 | 2668 | 1201 |
| read B | B2 labels and values as printed | printed values found in the text 102/126 | 2685 | 361 |
| read B | B3 totals block as HTML | printed values found in the text 47/126 | 2677 | 295 |
| crop | C0 pipeline, crop as is | value found 104/126; value only 101/126; absent: declines 14/17 | 1083 | 6 |
| crop | C1 null rule, crop as is | value found 103/126; value only 100/126; absent: declines 16/17 | 1063 | 6 |
| crop | C0 pipeline, letterboxed | value found 103/126; value only 100/126; absent: declines 14/17 | 1018 | 6 |
| crop | C1 null rule, letterboxed | value found 103/126; value only 100/126; absent: declines 16/17 | 997 | 6 |
| absent | D1 plain question | declines 12/17 | 2723 | 67 |
| absent | D2 with a null rule | declines 16/17 | 2740 | 1 |

## Rendered bills

| Group | Prompt | Score | Prompt tokens | Answer tokens |
|---|---|---|---|---|
| read A | A1 key list + null rule | valid JSON 6/6; exact keys 6/6; present right 56/57; absent left empty 14/15 | 1998 | 151 |
| read A | A2 model's own template | valid JSON 6/6; exact keys 6/6; present right 56/57; absent left empty 15/15 | 1972 | 138 |
| read A | A3 fill this skeleton | valid JSON 6/6; exact keys 6/6; present right 54/57; absent left empty 15/15 | 2034 | 138 |
| read B | B1 OCR of the page | printed values found in the text 57/57 | 1936 | 350 |
| read B | B2 labels and values as printed | printed values found in the text 50/57 | 1953 | 110 |
| read B | B3 totals block as HTML | printed values found in the text 21/57 | 1945 | 118 |
| read B | B4 GSTINs by position | printed values found in the text 14/57 | 1947 | 42 |
| absent | D1 plain question | declines 9/10 | 1812 | 45 |
| absent | D2 with a null rule | declines 9/10 | 1829 | 2 |
| crop | C1 ask for the field, crop as is | value found 10/16; value only 4/16; absent: declines 2/2 | 443 | 7 |
| crop | C2 plain OCR, crop as is | value found 13/16; value only 0/16; absent: declines 0/2 | 426 | 12 |
| crop | C3 short transcription, crop as is | value found 13/16; value only 0/16; absent: declines 0/2 | 428 | 10 |
| crop | C1 ask for the field, letterboxed | value found 12/16; value only 10/16; absent: declines 2/2 | 615 | 6 |
| crop | C2 plain OCR, letterboxed | value found 15/16; value only 0/16; absent: declines 0/2 | 599 | 12 |
| crop | C3 short transcription, letterboxed | value found 15/16; value only 0/16; absent: declines 0/2 | 601 | 10 |

## Wording of the alternatives
See `READ_A`, `READ_B`, `CROP` and `ABSENT` in `pakka/reader/probe.py`.
