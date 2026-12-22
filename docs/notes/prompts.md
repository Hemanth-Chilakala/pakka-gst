# Prompt probe

Which wording works with Patram 1.5 7B? All answers here are from the CPU in bf16, greedy. Two sets of bills with known content:
the 12 bills of `bench/gst/smoke` (one per condition) and 6 plain rendered bills. Both are synthetic. No calibrate or test bill was used.
Every raw answer: [prompts_raw.md](prompts_raw.md). Code: `pakka/reader/probe.py`.

## Findings
1. **The prompts in `pakka/prompts.py` stayed after this probe** (Read B changed later, see below). On the smoke bills Read A finds 117 of 126 printed values, as many as the best alternative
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

## Read B changed after the first fit run (22 December 2026)
On the fit pages 26 of 210 page reads never finished: 15 of 150 bills (mostly bill books, endless empty table rows) and 11 of 60 receipts
(the mark `[unclear]` over and over). Three other wordings were tried on those 26 pages and on 24 fit pages that had finished (14 bills, 10
receipts, drawn at random), with the released engine. Set beforehand: a new wording must at least halve the unfinished answers and find at
least as many values on the 24 control pages. Values count only in finished answers.

| Wording | Unfinished: bills | Unfinished: receipts | Values, control pages | Values, looping pages | Rule |
|---|---|---|---|---|---|
| Old | 15 of 15 | 11 of 11 | 153 of 164 | 0 of 193 | |
| Skip what cannot be read | 15 of 15 | 0 of 11 | 154 of 164 | 43 of 193 | not met |
| **The same, and leave out empty rows** | 12 of 15 | 0 of 11 | 154 of 164 | 70 of 193 | met |
| "give me ocr for this page" | 14 of 15 | 4 of 11, and 1 control | 147 of 164 | 29 of 193 | not met |

New wording: "Extract all text from this page in reading order. Write tables as HTML and leave out empty rows. Copy every character exactly as it
is printed. If a part cannot be read, skip it."

It solves the receipts. On bill books it helps little: 12 of 15 still loop, so it met the rule narrowly (26 to 12, at most 13 allowed). The 26
pages were chosen because the old wording failed on them, which favours any new one; none of the 24 other pages began to loop. The runner now
stops endless answers early and marks them as cut off. Code: `pakka/reader/probe_b.py`.

## When Read B is still cut off: one more call on the lower part of the page (23 December 2026)
Tried on the 12 GST fit pages that still loop and on 12 that finish (drawn at random), released engine, the new Read B wording, limit 1,536.
The cut is a straight line, moved by up to 4% of the page height to a gap between lines. Fields: taxable value, CGST, SGST, IGST, total,
amount in words. A value counts only in a finished answer. Values "below" have their whole printed box below the cut.

| Pages | Lower part | Finished | Values below the cut | All six fields of the page | Totals |
|---|---|---|---|---|---|
| Looping | **35%** | 12 of 12 | 18 of 18 | 28 of 58 | 9 of 12 |
| Looping | 50% | 7 of 12 | 25 of 56 | 25 of 58 | 6 of 12 |
| Finishing | 35% | 12 of 12 | 13 of 13 | 16 of 47 | 5 of 9 |
| Finishing | 50% | 10 of 12 | 30 of 38 | 36 of 47 | 7 of 9 |

The whole-page answer gives 0 of 58 on the looping pages, because it does not count when it is cut off. The lower 50% still begins in the
empty table rows, and loops on them. The lower 35% begins below them, but often inside the totals: taxable value and amount in words are
mostly above the cut (2 of 11 each). Dangers seen at 35%: an amount in words that starts above the cut is shown in part, one blurred phone
photo got invented bank details and one empty page part got a description of the photo. At 50% one page got wrong amounts (3,372.77 for
3,872.19). So a value that is missing or different there is no proof against Read A. Code: `pakka/reader/probe_lower.py`.

## Smoke bills
A0, B0 and C0 are the pipeline's own prompts at the time of the probe.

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
