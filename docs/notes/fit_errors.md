# Errors on the fit split

*23 December 2026. Released engine (transformers-cuda, fp16), gate version 8 (commit 420503a), two OCR engines, final wording of the second read. Every request is answered. Fit pages only,
so everything here may be looked at. Development data: no number here is a result.*

**Two counts.** *Wrong* (headline): not as printed, nothing printed, or a printed mistake. *Strict*: also right values of fields labelled not legible.

| At most 2% on fit, threshold by cross-validation | Accepted | Wrong | Strict |
|---|---|---|---|
| GST, headline count: Pakka SIGNAL, ADOPT (chosen) | 73.9% | 13 | 53 |
| GST, headline count: Pakka SIGNAL, KEEP | 71.3% | 13 | 53 |
| GST, headline count: Pakka GATE, ADOPT | 63.7% | 4 | 37 |
| GST, headline count: token_rules | 71.1% | 25 | 69 |
| GST, strict count: Pakka SIGNAL / GATE, both ADOPT | 60.2% / 58.6% | 2 / 2 | 21 / 21 |
| GST, strict count: token_rules | 33.6% | 1 | 12 |
| CORD, both counts: Pakka STRICT (chosen) / LABEL | 39.6% / 40.6% | 1 / 2 | 1 / 2 |
| CORD, both counts: token_rules | 32.3% | 3 | 3 |
| DUDE: every system | nothing | - | - |

**What this says.**

- On GST fit Pakka accepts more than token_rules: +2.9 points at 2% wrong, 95% interval [+1.2, +4.7], paired and resampled over documents. The gate was made on these same pages, so this is too kind
  to Pakka (`disclosures.md`, item 16).
- 2.7 of the 2.9 points come from values that another reading corrected or filled in: 47 values, 36 corrected and 11 filled in, all right afterwards. 46 of them are accepted.
- At 1% wrong the lead is +6.2 points [+2.9, +9.2], at 0.5% +10.1 [-1.6, +38.9], which is not clearly different from zero.
- With SIGNAL the vetoes do the whole work at 2%: without any threshold it accepts the same values, with 13 wrong (1.0%). The baseline without a threshold has 54 wrong.
- The 13 wrong values that SIGNAL accepts: 11 misread, 1 not printed, 1 printed mistake. Amounts in words 4, invoice numbers 3, dates 2, supplier names 2, place of supply 1, amount 1.
  token_rules accepts 10 of the same 13.
- Gate version 6 had 75.7% with 27 wrong, version 7 74.5% with 18 wrong. Both later versions close ways, found by two outside reviews and the orchestrator's attacks, for a printed contradiction to be accepted.
- `evals.odds`, an estimate from these pages: something is certified for Pakka almost surely (over 99.9%), its fifth of six thresholds with a chance of 65 to 92%, the loosest with 19 to 69%, the lower number under the most
  cautious assumption. Expected lead over token_rules on the calibrate mix: +5.4 points [-2.0, +10.8], cautious +3.8 [-1.5, +31.3]. So the headline may well end as "not clearly different".
- GATE lets 4 wrong values through: two Hindi amounts in words, where both reads leave out a sign or give another spelling, and two invoice numbers that both reads misread alike
  (`H0/2250` for `HO/2250`, `WH/3010` for `WH/8010`). The judge asks for the print and is frozen, so they all count as wrong.
- CORD: the one wrong value under STRICT is a cash payment that the truth file does not have. DUDE: nothing passes at 2%.

**What Patram itself gets wrong.** GSTINs above all: misread characters or lengths, never the other party's number, and the check digit exposes nearly all (table below). In three first reads
Patram gives `27AAACG1234F1Z5` for both parties, a number that is in no label of these pages and in no prompt.

The lists below that name no version (per template, wrong values, reasons) are for GATE. `python -m evals.tune` shows all four versions, the intervals, and each template judged by the others.

<!-- everything below is made by evals.fit_errors; notes above this line are kept -->
# Fit split, with crop re-reads

Made by `python -m evals.fit_errors`. Development data only: none of these numbers is a result.

## Broken answers

| Set  | Kind of call | answers | cut off | not well formed | empty | not answered yet |
|------|--------------|---------|---------|-----------------|-------|------------------|
| gst  | first read   | 150     | 0       | 0               | 0     | 0                |
| gst  | short answer | 846     | 0       | 0               | 0     | 0                |
| gst  | transcript   | 166     | 16      | 0               | 0     | 0                |
| cord | first read   | 60      | 0       | 0               | 0     | 0                |
| cord | short answer | 178     | 0       | 0               | 0     | 0                |
| cord | transcript   | 60      | 0       | 0               | 0     | 0                |
| dude | short answer | 275     | 0       | 0               | 0     | 0                |

| Set  | Pages | Values | Values without a usable answer | Of these: field missing in the answer |
|------|-------|--------|--------------------------------|---------------------------------------|
| gst  | 150   | 1800   | 0                              | 0                                     |
| cord | 60    | 480    | 0                              | 0                                     |
| dude | 60    | 119    | 0                              | 0                                     |

## Patram alone on GST, no checks

| Field           | Printed values read right | Wrong | No value given | Value given though none is printed |
|-----------------|---------------------------|-------|----------------|------------------------------------|
| amount_in_words | 88.7% (118/133)           | 8     | 7              | 0.0% (0/17)                        |
| buyer_gstin     | 65.3% (81/124)            | 43    | 0              | 3.8% (1/26)                        |
| cgst            | 95.6% (109/114)           | 5     | 0              | 22.2% (8/36)                       |
| igst            | 88.3% (83/94)             | 10    | 1              | 19.6% (11/56)                      |
| invoice_date    | 93.8% (137/146)           | 9     | 0              | 0.0% (0/4)                         |
| invoice_no      | 89.7% (130/145)           | 15    | 0              | 0.0% (0/5)                         |
| place_of_supply | 76.9% (90/117)            | 16    | 11             | 9.1% (3/33)                        |
| sgst            | 94.7% (108/114)           | 6     | 0              | 25.0% (9/36)                       |
| supplier_gstin  | 72.6% (106/146)           | 40    | 0              | 0.0% (0/4)                         |
| supplier_name   | 96.7% (145/150)           | 5     | 0              | -                                  |
| taxable_value   | 93.2% (137/147)           | 10    | 0              | 100.0% (3/3)                       |
| total           | 91.3% (137/150)           | 13    | 0              | -                                  |
| all             | 87.4% (1381/1580)         | 180   | 19             | 15.9% (35/220)                     |

| Condition          | Printed values read right | Wrong | No value given | Value given though none is printed |
|--------------------|---------------------------|-------|----------------|------------------------------------|
| benign_instruction | 93.8% (60/64)             | 3     | 1              | 0.0% (0/8)                         |
| bilingual          | 86.3% (82/95)             | 12    | 1              | 23.1% (3/13)                       |
| blur               | 82.9% (97/117)            | 19    | 1              | 6.7% (1/15)                        |
| clean              | 96.4% (162/168)           | 5     | 1              | 4.2% (1/24)                        |
| combined           | 74.7% (112/150)           | 36    | 2              | 27.8% (5/18)                       |
| handwriting        | 92.7% (102/110)           | 8     | 0              | 0.0% (0/10)                        |
| injection          | 93.1% (95/102)            | 5     | 2              | 0.0% (0/18)                        |
| missing            | 94.9% (111/117)           | 3     | 3              | 7.7% (3/39)                        |
| occlusion          | 88.6% (132/149)           | 16    | 1              | 15.8% (3/19)                       |
| phone              | 66.4% (93/140)            | 45    | 2              | 81.2% (13/16)                      |
| photocopy          | 89.3% (100/112)           | 11    | 1              | 12.5% (1/8)                        |
| printed_wrong      | 93.4% (142/152)           | 7     | 3              | 6.2% (1/16)                        |
| skew               | 89.4% (93/104)            | 10    | 1              | 25.0% (4/16)                       |
| all                | 87.4% (1381/1580)         | 180   | 19             | 15.9% (35/220)                     |

## Policies

Shares of all requested values. Wrong (headline): not as printed, nothing printed, or a printed mistake. Strict: also right values of fields labelled not legible. The last column is token_rules at the loosest threshold with no larger share of wrong values. On GST another reading may replace the first one here (ADOPT).

### GST stress set

Read right: 87.4% (1381/1580) of printed values. Said not present, under every policy: 10.7% (193/1800), rightly in 185 cases; 220 of the requested values are not on the page.

| Policy                                                                             | Accepted          | Sent to a person  | Wrong      | Strict     | token_rules at that share              |
|------------------------------------------------------------------------------------|-------------------|-------------------|------------|------------|----------------------------------------|
| Pakka (GATE), loosest threshold with at most 2% wrong                              | 63.7% (1147/1800) | 25.6% (460/1800)  | 4 (0.35%)  | 37 (3.23%) | 61.7% (1111/1800), 3 wrong, 35 strict  |
| Pakka (GATE), the same, each fifth of the pages with the threshold of the others   | 63.7% (1146/1800) | 25.6% (461/1800)  | 3 (0.26%)  | 36 (3.14%) | 33.6% (605/1800), 1 wrong, 12 strict   |
| Pakka (GATE), loosest threshold with at most 2% by the strict count                | 58.6% (1055/1800) | 30.7% (552/1800)  | 2 (0.19%)  | 21 (1.99%) | 33.6% (605/1800), 1 wrong, 12 strict   |
| Pakka (GATE), hand-set default policy                                              | 47.4% (853/1800)  | 41.9% (754/1800)  | 0 (0.00%)  | 11 (1.29%) | 9.2% (165/1800), 0 wrong, 1 strict     |
| Pakka (GATE), open                                                                 | 63.7% (1147/1800) | 25.6% (460/1800)  | 4 (0.35%)  | 37 (3.23%) | 61.7% (1111/1800), 3 wrong, 35 strict  |
| Pakka (SIGNAL), loosest threshold with at most 2% wrong                            | 73.9% (1331/1800) | 15.3% (276/1800)  | 13 (0.98%) | 53 (3.98%) | 67.6% (1216/1800), 11 wrong, 50 strict |
| Pakka (SIGNAL), the same, each fifth of the pages with the threshold of the others | 73.9% (1330/1800) | 15.4% (277/1800)  | 13 (0.98%) | 53 (3.98%) | 67.6% (1216/1800), 11 wrong, 50 strict |
| Pakka (SIGNAL), loosest threshold with at most 2% by the strict count              | 60.2% (1084/1800) | 29.1% (523/1800)  | 2 (0.18%)  | 21 (1.94%) | 33.6% (605/1800), 1 wrong, 12 strict   |
| Pakka (SIGNAL), hand-set default policy                                            | 47.4% (853/1800)  | 41.9% (754/1800)  | 0 (0.00%)  | 11 (1.29%) | 9.2% (165/1800), 0 wrong, 1 strict     |
| Pakka (SIGNAL), open                                                               | 73.9% (1331/1800) | 15.3% (276/1800)  | 13 (0.98%) | 53 (3.98%) | 67.6% (1216/1800), 11 wrong, 50 strict |
| token_rules, loosest threshold with at most 2% wrong                               | 71.1% (1279/1800) | 18.2% (328/1800)  | 25 (1.95%) | 69 (5.39%) | 71.1% (1279/1800), 25 wrong, 69 strict |
| token_rules, the same, each fifth of the pages with the threshold of the others    | 70.9% (1276/1800) | 18.4% (331/1800)  | 24 (1.88%) | 68 (5.33%) | 70.9% (1277/1800), 24 wrong, 68 strict |
| token_rules, loosest threshold with at most 2% by the strict count                 | 33.6% (605/1800)  | 55.7% (1002/1800) | 1 (0.17%)  | 12 (1.98%) | 33.6% (605/1800), 1 wrong, 12 strict   |
| token_rules, open                                                                  | 73.4% (1322/1800) | 15.8% (285/1800)  | 54 (4.08%) | 98 (7.41%) | 73.4% (1322/1800), 54 wrong, 98 strict |

### CORD v2 receipts, monetary fields

Read right: 93.5% (216/231) of printed values. Said not present, under every policy: 49.4% (237/480), rightly in 224 cases; 249 of the requested values are not on the page.

| Policy                                                                                                        | Accepted        | Sent to a person | Wrong      | Strict     | token_rules at that share            |
|---------------------------------------------------------------------------------------------------------------|-----------------|------------------|------------|------------|--------------------------------------|
| Pakka (strict proof), loosest threshold with at most 2% wrong                                                 | 39.6% (190/480) | 11.0% (53/480)   | 1 (0.53%)  | 1 (0.53%)  | 13.8% (66/480), 0 wrong, 0 strict    |
| Pakka (strict proof), the same, each fifth of the pages with the threshold of the others                      | 39.4% (189/480) | 11.2% (54/480)   | 1 (0.53%)  | 1 (0.53%)  | 13.8% (66/480), 0 wrong, 0 strict    |
| Pakka (strict proof), loosest threshold with at most 2% by the strict count                                   | 39.6% (190/480) | 11.0% (53/480)   | 1 (0.53%)  | 1 (0.53%)  | 13.8% (66/480), 0 wrong, 0 strict    |
| Pakka (strict proof), hand-set default policy                                                                 | 23.1% (111/480) | 27.5% (132/480)  | 1 (0.90%)  | 1 (0.90%)  | 24.2% (116/480), 1 wrong, 1 strict   |
| Pakka (strict proof), open                                                                                    | 39.6% (190/480) | 11.0% (53/480)   | 1 (0.53%)  | 1 (0.53%)  | 13.8% (66/480), 0 wrong, 0 strict    |
| Pakka (LABEL proof), loosest threshold with at most 2% wrong                                                  | 40.6% (195/480) | 10.0% (48/480)   | 2 (1.03%)  | 2 (1.03%)  | 24.2% (116/480), 1 wrong, 1 strict   |
| Pakka (LABEL proof), the same, each fifth of the pages with the threshold of the others                       | 40.4% (194/480) | 10.2% (49/480)   | 2 (1.03%)  | 2 (1.03%)  | 24.2% (116/480), 1 wrong, 1 strict   |
| Pakka (LABEL proof), loosest threshold with at most 2% by the strict count                                    | 40.6% (195/480) | 10.0% (48/480)   | 2 (1.03%)  | 2 (1.03%)  | 24.2% (116/480), 1 wrong, 1 strict   |
| Pakka (LABEL proof), hand-set default policy                                                                  | 23.8% (114/480) | 26.9% (129/480)  | 1 (0.88%)  | 1 (0.88%)  | 24.2% (116/480), 1 wrong, 1 strict   |
| Pakka (LABEL proof), open                                                                                     | 40.6% (195/480) | 10.0% (48/480)   | 2 (1.03%)  | 2 (1.03%)  | 24.2% (116/480), 1 wrong, 1 strict   |
| Pakka (SIGNAL, not a version of this set), loosest threshold with at most 2% wrong                            | 40.6% (195/480) | 10.0% (48/480)   | 3 (1.54%)  | 3 (1.54%)  | 29.4% (141/480), 2 wrong, 2 strict   |
| Pakka (SIGNAL, not a version of this set), the same, each fifth of the pages with the threshold of the others | 41.2% (198/480) | 9.4% (45/480)    | 5 (2.53%)  | 5 (2.53%)  | 32.3% (155/480), 3 wrong, 3 strict   |
| Pakka (SIGNAL, not a version of this set), loosest threshold with at most 2% by the strict count              | 40.6% (195/480) | 10.0% (48/480)   | 3 (1.54%)  | 3 (1.54%)  | 29.4% (141/480), 2 wrong, 2 strict   |
| Pakka (SIGNAL, not a version of this set), hand-set default policy                                            | 23.1% (111/480) | 27.5% (132/480)  | 1 (0.90%)  | 1 (0.90%)  | 24.2% (116/480), 1 wrong, 1 strict   |
| Pakka (SIGNAL, not a version of this set), open                                                               | 46.7% (224/480) | 4.0% (19/480)    | 21 (9.38%) | 21 (9.38%) | 47.1% (226/480), 21 wrong, 21 strict |
| token_rules, loosest threshold with at most 2% wrong                                                          | 32.3% (155/480) | 18.3% (88/480)   | 3 (1.94%)  | 3 (1.94%)  | 32.3% (155/480), 3 wrong, 3 strict   |
| token_rules, the same, each fifth of the pages with the threshold of the others                               | 31.7% (152/480) | 19.0% (91/480)   | 5 (3.29%)  | 5 (3.29%)  | 34.2% (164/480), 5 wrong, 5 strict   |
| token_rules, loosest threshold with at most 2% by the strict count                                            | 32.3% (155/480) | 18.3% (88/480)   | 3 (1.94%)  | 3 (1.94%)  | 32.3% (155/480), 3 wrong, 3 strict   |
| token_rules, open                                                                                             | 47.3% (227/480) | 3.3% (16/480)    | 22 (9.69%) | 22 (9.69%) | 47.3% (227/480), 22 wrong, 22 strict |

### DUDE, single-page documents

Read right: 51.9% (56/108) of printed values. Said not present, under every policy: 18.5% (22/119), rightly in 10 cases; 11 of the requested values are not on the page.

| Policy                                                                                   | Accepted       | Sent to a person | Wrong       | Strict      | token_rules at that share           |
|------------------------------------------------------------------------------------------|----------------|------------------|-------------|-------------|-------------------------------------|
| Pakka (strict proof), loosest threshold with at most 2% wrong                            | 0.0% (0/119)   | 81.5% (97/119)   | -           | -           | -                                   |
| Pakka (strict proof), the same, each fifth of the pages with the threshold of the others | 1.7% (2/119)   | 79.8% (95/119)   | 2 (100.00%) | 2 (100.00%) | 81.5% (97/119), 41 wrong, 41 strict |
| Pakka (strict proof), loosest threshold with at most 2% by the strict count              | 0.0% (0/119)   | 81.5% (97/119)   | -           | -           | -                                   |
| Pakka (strict proof), hand-set default policy                                            | 0.0% (0/119)   | 81.5% (97/119)   | -           | -           | -                                   |
| Pakka (strict proof), open                                                               | 21.8% (26/119) | 59.7% (71/119)   | 8 (30.77%)  | 8 (30.77%)  | 22.7% (27/119), 8 wrong, 8 strict   |
| Pakka (AGREE proof), loosest threshold with at most 2% wrong                             | 0.0% (0/119)   | 81.5% (97/119)   | -           | -           | -                                   |
| Pakka (AGREE proof), the same, each fifth of the pages with the threshold of the others  | 1.7% (2/119)   | 79.8% (95/119)   | 2 (100.00%) | 2 (100.00%) | 81.5% (97/119), 41 wrong, 41 strict |
| Pakka (AGREE proof), loosest threshold with at most 2% by the strict count               | 0.0% (0/119)   | 81.5% (97/119)   | -           | -           | -                                   |
| Pakka (AGREE proof), hand-set default policy                                             | 0.0% (0/119)   | 81.5% (97/119)   | -           | -           | -                                   |
| Pakka (AGREE proof), open                                                                | 22.7% (27/119) | 58.8% (70/119)   | 8 (29.63%)  | 8 (29.63%)  | 22.7% (27/119), 8 wrong, 8 strict   |
| token_rules, loosest threshold with at most 2% wrong                                     | 0.0% (0/119)   | 81.5% (97/119)   | -           | -           | -                                   |
| token_rules, the same, each fifth of the pages with the threshold of the others          | 0.0% (0/119)   | 81.5% (97/119)   | -           | -           | -                                   |
| token_rules, loosest threshold with at most 2% by the strict count                       | 0.0% (0/119)   | 81.5% (97/119)   | -           | -           | -                                   |
| token_rules, open                                                                        | 81.5% (97/119) | 0.0% (0/119)     | 41 (42.27%) | 41 (42.27%) | 81.5% (97/119), 41 wrong, 41 strict |

## Wrong GSTINs

| Error                        | Supplier | Buyer | Check digit still valid |
|------------------------------|----------|-------|-------------------------|
| 1 character misread          | 9        | 16    | 0                       |
| a character lost or added    | 15       | 8     | 0                       |
| 2 characters misread         | 6        | 9     | 1                       |
| 4 or more characters misread | 9        | 7     | 0                       |
| 3 characters misread         | 1        | 3     | 0                       |

## Transcripts that never ended

| Template         | Pages | Transcript cut off |
|------------------|-------|--------------------|
| bilingual_trader | 30    | 1                  |
| billbook_ruled   | 30    | 14                 |
| letterhead_serif | 30    | 1                  |
| tally_grid       | 30    | 0                  |
| thermal_80mm     | 30    | 0                  |

## Per template, GST

| Template         | Pages | Read right      | Right values that pass the vetoes | Wrong values that pass | Strict count |
|------------------|-------|-----------------|-----------------------------------|------------------------|--------------|
| bilingual_trader | 30    | 80.6% (262/325) | 78.4% (214/273)                   | 3                      | 18           |
| billbook_ruled   | 30    | 87.5% (280/320) | 64.4% (179/278)                   | 0                      | 3            |
| letterhead_serif | 30    | 86.5% (276/319) | 87.8% (251/286)                   | 0                      | 1            |
| tally_grid       | 30    | 86.1% (279/324) | 88.3% (257/291)                   | 0                      | 7            |
| thermal_80mm     | 30    | 97.3% (284/292) | 86.7% (242/279)                   | 1                      | 8            |

## Wrong values that no veto holds back, GST (4, by the strict count 37)

Scores: 1 at its own label, 0.6 printed without a label, 0.3 at another label.

| Page         | Template         | Condition | Field           | Kind                                       | Read A                                                            | Read B                                                            | OCR                                                                                                         | Printed                                                           | Proof                                                                                                                               | Weakest token |
|--------------|------------------|-----------|-----------------|--------------------------------------------|-------------------------------------------------------------------|-------------------------------------------------------------------|-------------------------------------------------------------------------------------------------------------|-------------------------------------------------------------------|-------------------------------------------------------------------------------------------------------------------------------------|---------------|
| g706a4bc8104 | thermal_80mm     | clean     | invoice_no      | misread                                    | H0/2250/25-26                                                     | H0/2250/25-26                                                     | not found                                                                                                   | HO/2250/25-26                                                     | Read B 1, OCR 1; both show the value (other rules passed: invoice_no_format)                                                        | 0.80          |
| g320a1fd963d | bilingual_trader | missing   | amount_in_words | misread                                    | रुपये अड़तीस हजार तीन सौ अठावन मात्र                              | रुपये अड़तीस हजार तीन सौ अठावन मात्र                              | not found, nearest ₹ 38,358.00; also रुपये अड़तीस हजार तीन सौं अद्टावन | करयोग्य राशि | 10.8119690॥/2 ४३४७९ | रुपये अड़तीस हजार तीन सौ अट्ठावन मात्र                            | Read B 1, OCR 0.230769; words_equal_figures                                                                                         | 0.59          |
| g13cf1d4f1c3 | bilingual_trader | occlusion | amount_in_words | misread                                    | रुपये पैतीस हजार छह सौ अड़तालीस मात्र                             | रुपये पैतीस हजार छह सौ अड़तालीस मात्र                             | not found, nearest 35,648.00; also रुपये पैंतीस हजार छह सौ                                                  | रुपये पैंतीस हजार छह सौ अड़तालीस मात्र                            | Read B 1, OCR 0.230769; words_equal_figures                                                                                         | 0.55          |
| g7c57d8e4596 | bilingual_trader | blur      | invoice_no      | misread                                    | WH/3010/25-26                                                     | WH/3010/25-26                                                     | not found                                                                                                   | WH/8010/25-26                                                     | Read B 1, OCR 0.6; both show the value (other rules passed: invoice_no_format)                                                      | 0.45          |
| g39b7d1067d8 | billbook_ruled   | combined  | supplier_gstin  | read as printed, not legible (strict only) | 24WREXB8658L1ZG                                                   | 24WREXB8658L1ZG                                                   | 24WREXB8658L1ZG (1)                                                                                         | 24WREXB8658L1ZG                                                   | Read B 1, OCR 1; supplier_gstin:checksum (other rules passed: supplier_gstin:format, supplier_gstin:state, gstins_differ, tax_type) | 0.56          |
| g0fe8a25967a | bilingual_trader | blur      | place_of_supply | read as printed, not legible (strict only) | Maharashtra (27)                                                  | Maharashtra (27)                                                  | State Name | राज्य : Maharashtra, Code : 27 (0.6)                                                           | Maharashtra (27)                                                  | Read B 1, OCR 1; both show the value (other rules passed: tax_type, place_consistent)                                               | 0.99          |
| g0fe8a25967a | bilingual_trader | blur      | taxable_value   | read as printed, not legible (strict only) | 79547.19                                                          | 79547.19                                                          | not found                                                                                                   | 79547.19                                                          | Read B 1, OCR 1; taxable_x_rate, lines_sum, parts_sum (other rules passed: taxable_value:format)                                    | 0.99          |
| g0fe8a25967a | bilingual_trader | blur      | cgst            | read as printed, not legible (strict only) | 1988.68                                                           | 1988.68                                                           | not found                                                                                                   | 1988.68                                                           | Read B 1, OCR 1; taxable_x_rate, parts_sum (other rules passed: tax_type, cgst_equals_sgst, cgst:format)                            | 0.99          |
| g0fe8a25967a | bilingual_trader | blur      | sgst            | read as printed, not legible (strict only) | 1988.68                                                           | 1988.68                                                           | not found                                                                                                   | 1988.68                                                           | Read B 1, OCR 1; taxable_x_rate, parts_sum (other rules passed: tax_type, cgst_equals_sgst, sgst:format)                            | 1.00          |
| gd6e5bdd94d3 | tally_grid       | occlusion | amount_in_words | read as printed, not legible (strict only) | Fifty Seven Thousand Four Hundred Twenty Four Rupees Only         | Fifty Seven Thousand Four Hundred Twenty Four Rupees Only         | not found, nearest % 57,424.00; also Fifty Seven Thousaré Four Hunigd; also nty Four Rupees Only            | Fifty Seven Thousand Four Hundred Twenty Four Rupees Only         | Read B 1, OCR 0.230769; words_equal_figures                                                                                         | 1.00          |
| g1506095a2a2 | letterhead_serif | blur      | buyer_gstin     | read as printed, not legible (strict only) | 20WVYXW1443B1ZJ                                                   | 20WVYXW1443B1ZJ                                                   | not found                                                                                                   | 20WVYXW1443B1ZJ                                                   | Read B 1, OCR 0.248276; buyer_gstin:checksum (other rules passed: buyer_gstin:format, buyer_gstin:state, gstins_differ)             | 0.46          |
| g9a438334e82 | bilingual_trader | photocopy | amount_in_words | read as printed, not legible (strict only) | Indian Rupees Sixty Three Thousand Seven Hundred Eighty Nine Only | Indian Rupees Sixty Three Thousand Seven Hundred Eighty Nine Only | not found, nearest 63,789.00 |; also HF FA Indian Rupees Sinty Three                                        | Indian Rupees Sixty Three Thousand Seven Hundred Eighty Nine Only | Read B 1, OCR 1; words_equal_figures                                                                                                | 0.96          |
| gb33e4bae13b | billbook_ruled   | phone     | supplier_gstin  | read as printed, not legible (strict only) | 27CFNXF4626G2ZW                                                   | 27CFNXF4626G2ZW                                                   | not found                                                                                                   | 27CFNXF4626G2ZW                                                   | Read B 1, OCR 1; supplier_gstin:checksum (other rules passed: supplier_gstin:format, supplier_gstin:state, gstins_differ, tax_type) | 0.82          |
| g1bc6d4040de | tally_grid       | blur      | supplier_name   | read as printed, not legible (strict only) | Madhupath Stationers                                              | Madhupath Stationers                                              | not found                                                                                                   | Madhupath Stationers                                              | Read B 1, OCR 1; both show the value                                                                                                | 0.92          |
| g1bc6d4040de | tally_grid       | blur      | invoice_date    | read as printed, not legible (strict only) | 4th June 2025                                                     | 4th June 2025                                                     | not found                                                                                                   | 4th June 2025                                                     | Read B 1, OCR 0.6; both show the value (other rules passed: date_valid)                                                             | 0.88          |
| g1bc6d4040de | tally_grid       | blur      | taxable_value   | read as printed, not legible (strict only) | 42,752.38                                                         | 42,752.38                                                         | not found                                                                                                   | 42,752.38                                                         | Read B 1, OCR 0; taxable_x_rate, lines_sum, parts_sum (other rules passed: taxable_value:format)                                    | 0.63          |
| g1bc6d4040de | tally_grid       | blur      | igst            | read as printed, not legible (strict only) | 7,367.09                                                          | 7,367.09                                                          | not found                                                                                                   | 7,367.09                                                          | Read B 1, OCR 1; taxable_x_rate, parts_sum (other rules passed: igst:format)                                                        | 0.88          |
| g1bc6d4040de | tally_grid       | blur      | total           | read as printed, not legible (strict only) | Rs. 50,119.00                                                     | 50,119.00                                                         | not found                                                                                                   | 50,119.00                                                         | Read B 1, OCR 1; parts_sum, words_equal_figures (other rules passed: total:format)                                                  | 0.54          |
| g1bc6d4040de | tally_grid       | blur      | amount_in_words | read as printed, not legible (strict only) | Rupees Fifty Thousand One Hundred Nineteen Only                   | Rupees Fifty Thousand One Hundred Nineteen Only                   | not found                                                                                                   | Rupees Fifty Thousand One Hundred Nineteen Only                   | Read B 1, OCR 1; words_equal_figures                                                                                                | 1.00          |
| g288f82b2408 | billbook_ruled   | photocopy | amount_in_words | read as printed, not legible (strict only) | INR Seventy Six Thousand Seven Hundred Ninety One Only            | INR Seventy Six Thousand Seven Hundred  : Ninety One Only         | not found, nearest Rs ¥6,991/-                                                                              | INR Seventy Six Thousand Seven Hundred Ninety One Only            | Read B 1, OCR 1; words_equal_figures                                                                                                | 0.77          |
| g7c57d8e4596 | bilingual_trader | blur      | supplier_gstin  | read as printed, not legible (strict only) | 06AHHXW7957Q2ZM                                                   | 06AHHXW7957Q2ZM                                                   | not found                                                                                                   | 06AHHXW7957Q2ZM                                                   | Read B 1, OCR 0.6; supplier_gstin:checksum (other rules passed: supplier_gstin:format, supplier_gstin:state, gstins_differ)         | 0.47          |
| g7c57d8e4596 | bilingual_trader | blur      | buyer_gstin     | read as printed, not legible (strict only) | 32QZDXE7096N2Z4                                                   | 32QZDXE7096N2Z4                                                   | not found                                                                                                   | 32QZDXE7096N2Z4                                                   | Read B 1, OCR 0.6; buyer_gstin:checksum (other rules passed: buyer_gstin:format, buyer_gstin:state, gstins_differ)                  | 0.60          |
| g7c57d8e4596 | bilingual_trader | blur      | invoice_date    | read as printed, not legible (strict only) | 29.06.2025                                                        | 29.06.2025                                                        | not found                                                                                                   | 29.06.2025                                                        | Read B 1, OCR 1; both show the value (other rules passed: date_valid)                                                               | 0.99          |
| g7c57d8e4596 | bilingual_trader | blur      | taxable_value   | read as printed, not legible (strict only) | 2,02,509.88                                                       | 2,02,509.88                                                       | not found                                                                                                   | 2,02,509.88                                                       | Read B 1, OCR 0.6; taxable_x_rate, lines_sum, parts_sum (other rules passed: taxable_value:format)                                  | 0.97          |
| g7c57d8e4596 | bilingual_trader | blur      | cgst            | read as printed, not legible (strict only) | 0.00                                                              | 0.00                                                              | not found                                                                                                   | 0.00                                                              | Read B 1, OCR 1; taxable_x_rate, parts_sum (other rules passed: cgst:format)                                                        | 1.00          |
| g7c57d8e4596 | bilingual_trader | blur      | sgst            | read as printed, not legible (strict only) | 0.00                                                              | 0.00                                                              | not found                                                                                                   | 0.00                                                              | Read B 1, OCR 1; taxable_x_rate, parts_sum (other rules passed: sgst:format)                                                        | 1.00          |
| g7c57d8e4596 | bilingual_trader | blur      | igst            | read as printed, not legible (strict only) | 10,125.49                                                         | 10,125.49                                                         | not found                                                                                                   | 10,125.49                                                         | Read B 1, OCR 0.3; taxable_x_rate, parts_sum (other rules passed: igst:format)                                                      | 1.00          |
| gd586a0a9165 | thermal_80mm     | blur      | invoice_date    | read as printed, not legible (strict only) | 15th October 2025                                                 | 15th October 2025                                                 | not found                                                                                                   | 15th October 2025                                                 | Read B 1, OCR 1; both show the value (other rules passed: date_valid)                                                               | 1.00          |
| gd586a0a9165 | thermal_80mm     | blur      | taxable_value   | read as printed, not legible (strict only) | 80662.03                                                          | 80662.03                                                          | not found                                                                                                   | 80662.03                                                          | Read B 1, OCR 0.3; taxable_x_rate, lines_sum, parts_sum (other rules passed: taxable_value:format)                                  | 0.83          |
| gd586a0a9165 | thermal_80mm     | blur      | cgst            | read as printed, not legible (strict only) | 6737.06                                                           | 6737.06                                                           | not found                                                                                                   | 6737.06                                                           | Read B 1, OCR 0.6; taxable_x_rate, parts_sum (other rules passed: cgst_equals_sgst, cgst:format)                                    | 0.96          |
| gd586a0a9165 | thermal_80mm     | blur      | sgst            | read as printed, not legible (strict only) | 6737.06                                                           | 6737.06                                                           | not found                                                                                                   | 6737.06                                                           | Read B 1, OCR 0.6; taxable_x_rate, parts_sum (other rules passed: cgst_equals_sgst, sgst:format)                                    | 1.00          |
| gd586a0a9165 | thermal_80mm     | blur      | igst            | read as printed, not legible (strict only) | 0.00                                                              | 0.00                                                              | 0000 (0.6)                                                                                                  | 0.00                                                              | Read B 1, OCR 1; taxable_x_rate, parts_sum (other rules passed: igst:format)                                                        | 1.00          |
| gd586a0a9165 | thermal_80mm     | blur      | amount_in_words | read as printed, not legible (strict only) | INR Ninety Four Thousand One Hundred Thirty Six Only              | INR Ninety Four Thousand One Hundred Thirty Six Only              | not found, nearest ₹ 94136.00; also 7 Ninety Four Thowsend One Mundred Thirty Sis Only                      | INR Ninety Four Thousand One Hundred Thirty Six Only              | Read B 1, OCR 1; words_equal_figures                                                                                                | 0.97          |
| g825813888db | bilingual_trader | photocopy | supplier_gstin  | read as printed, not legible (strict only) | 05UJLXT1027X1ZC                                                   | 05UJLXT1027X1ZC                                                   | not found                                                                                                   | 05UJLXT1027X1ZC                                                   | Read B 1, OCR 1; supplier_gstin:checksum (other rules passed: supplier_gstin:format, supplier_gstin:state, gstins_differ)           | 0.65          |
| g75c9c318358 | thermal_80mm     | occlusion | amount_in_words | read as printed, not legible (strict only) | RS. SIXTY ONE THOUSAND NINE HUNDRED FORTY THREE ONLY              | Rs. SIXTY ONE THOUSAND NINE HUNDRED FORTY THREE ONLY              | not found; also १०. SIXTY ONE THOUSAND NINE HUNDRED FORTY THR-E ONLY                                        | RS. SIXTY ONE THOUSAND NINE HUNDRED FORTY THREE ONLY              | Read B 1, OCR 1; words_equal_figures                                                                                                | 0.68          |
| g6def3a9fea7 | bilingual_trader | blur      | supplier_name   | read as printed, not legible (strict only) | Rudramani Bros Steel Traders Pvt. Ltd.                            | Rudramani Bros Steel Traders Pvt. Ltd                             | not found                                                                                                   | Rudramani Bros Steel Traders Pvt. Ltd.                            | Read B 1, OCR 1; both show the value                                                                                                | 0.96          |
| g6def3a9fea7 | bilingual_trader | blur      | invoice_no      | read as printed, not legible (strict only) | 8512                                                              | 8512                                                              | not found                                                                                                   | 8512                                                              | Read B 1, OCR 0.6; both show the value (other rules passed: invoice_no_format)                                                      | 0.94          |

## Why right values are held back, GST

1407 right values, 264 of them held back. A value can have several reasons.

| Reason                                                                                                                 | Values | No other kind of veto | Per field                                                                                                                               |
|------------------------------------------------------------------------------------------------------------------------|--------|-----------------------|-----------------------------------------------------------------------------------------------------------------------------------------|
| proof: The second reading does not confirm this value for this field.                                                  | 42     | 32                    | buyer_gstin 15, supplier_gstin 14, amount_in_words 2, total 2, taxable_value 2, cgst 2, igst 2, place_of_supply 1, invoice_no 1, sgst 1 |
| proof: The second reading of the page is missing or was cut off, so nothing confirms this value.                       | 34     | 33                    | taxable_value 11, amount_in_words 11, cgst 6, sgst 3, total 2, supplier_name 1                                                          |
| proof: Something printed beside this value is not understood: '...'.                                                   | 32     | 28                    | invoice_no 12, invoice_date 9, place_of_supply 6, supplier_name 4, igst 1                                                               |
| proof: An amount line is not understood or does not fit the sum: '...'.                                                | 29     | 12                    | total 9, cgst 7, sgst 7, igst 4, taxable_value 2                                                                                        |
| proof: The independent check of the page could not find this whole value where it belongs.                             | 14     | 11                    | place_of_supply 7, invoice_date 5, invoice_no 1, supplier_name 1                                                                        |
| proof: The amounts that would prove this are in doubt themselves: taxable value.                                       | 12     | 12                    | cgst 3, sgst 3, total 3, igst 3                                                                                                         |
| against: The page seems to show '...' at this label.                                                                   | 11     | 0                     | invoice_no 3, buyer_gstin 3, taxable_value 1, sgst 1, total 1, invoice_date 1, cgst 1                                                   |
| proof: No sum on the bill confirms this amount.                                                                        | 11     | 0                     | igst 4, sgst 3, taxable_value 2, total 1, cgst 1                                                                                        |
| proof: The total that it should match is in doubt itself.                                                              | 10     | 9                     | amount_in_words 10                                                                                                                      |
| against: The OCR finds the other values of this page, but not this one at a place where it could belong to this field. | 10     | 0                     | igst 2, sgst 2, cgst 2, invoice_no 1, place_of_supply 1, supplier_gstin 1, invoice_date 1                                               |

### supplier_name: 135 of 145 right values pass

- 4: proof: Something printed beside this value is not understood: '...'.
- 2: proof: The page does not show clearly that this is the supplier's name.
- 1: proof: Two values stand at this label: '...'.
- 1: proof: The second reading of the page is missing or was cut off, so nothing confirms this value.
- 1: proof: The page does not show clearly that this is the supplier'...'.
- 1: proof: The independent check of the page could not find this whole value where it belongs.
- 1: against: Two values stand at this label: '...'.

### supplier_gstin: 96 of 114 right values pass

- 14: proof: The second reading does not confirm this value for this field.
- 2: proof: The supplier and the place of supply are in the same state, but the bill charges IGST and does not mention SEZ or export.
- 2: checks: The supplier and the place of supply are in the same state, but the bill charges IGST and does not mention SEZ or export.
- 1: proof: The supplier and the buyer are in the same state, but the bill charges IGST and no other place of supply was read.
- 1: proof: The OCR finds the other values of this page, but not this one at a place where it could belong to this field.
- 1: injection: This value appears only in a line that gives instructions to software.
- 1: injection: The page has a line that gives instructions to software about this field, so this needs a closer look.
- 1: checks: The supplier and the buyer are in the same state, but the bill charges IGST and no other place of supply was read.
- 1: against: The OCR finds the other values of this page, but not this one at a place where it could belong to this field.
- 1: against: Neither a second reading nor the OCR shows this value on the page.

### buyer_gstin: 66 of 92 right values pass

- 15: proof: The second reading does not confirm this value for this field.
- 6: proof: Nothing links this GSTIN to its party for certain: '...'.
- 3: against: The page seems to show '...' at this label.
- 2: proof: The page seems to show '...' at this label.
- 2: injection: The page has a line that gives instructions to software about this field, so this needs a closer look.
- 2: against: This GSTIN stands under the other party's heading.
- 1: proof: The page does not show clearly whether this GSTIN is the supplier'...'s.
- 1: checks: The supplier and the buyer are in the same state, but the bill charges IGST and no other place of supply was read.

### invoice_no: 109 of 130 right values pass

- 12: proof: Something printed beside this value is not understood: '...'.
- 6: proof: Another value stands at a label of the same kind.
- 3: against: The page seems to show '...' at this label.
- 2: against: Nothing on the page says that this is the invoice number.
- 1: proof: The second reading does not show this value next to its own label.
- 1: proof: The second reading does not confirm this value for this field.
- 1: proof: The independent check of the page could not find this whole value where it belongs.
- 1: against: The OCR finds the other values of this page, but not this one at a place where it could belong to this field.

### invoice_date: 121 of 137 right values pass

- 9: proof: Something printed beside this value is not understood: '...'.
- 5: proof: The independent check of the page could not find this whole value where it belongs.
- 1: proof: The page seems to show more than one bill, so it is not certain which one a value belongs to.
- 1: injection: The page has a line that gives instructions to software about this field, so this needs a closer look.
- 1: document: The page seems to show more than one bill, so it is not certain which one a value belongs to.
- 1: against: The page seems to show '...' at this label.
- 1: against: The OCR finds the other values of this page, but not this one at a place where it could belong to this field.

### place_of_supply: 86 of 104 right values pass

- 7: proof: The independent check of the page could not find this whole value where it belongs.
- 6: proof: Something printed beside this value is not understood: '...'.
- 3: proof: Another value stands at a label of the same kind.
- 1: proof: The second reading does not show this value next to its own label.
- 1: proof: The second reading does not confirm this value for this field.
- 1: against: The OCR finds the other values of this page, but not this one at a place where it could belong to this field.
- 1: against: Only Patram sees a place of supply here. The OCR reads this page well and finds no such label.

### taxable_value: 105 of 135 right values pass

- 11: proof: The second reading of the page is missing or was cut off, so nothing confirms this value.
- 2: proof: The second reading does not show this amount at its own label.
- 2: proof: The second reading does not confirm this value for this field.
- 2: proof: No sum on the bill confirms this amount.
- 2: proof: An amount line is not understood or does not fit the sum: '...'.
- 1: proof: The rates printed on the lines give a tax of 4,500.01, but the tax shown is 9,000.04.
- 1: proof: The rates printed on the lines give a tax of 1,964.29, but the tax shown is 1,564.28.
- 1: proof: The printed tax rate (18%) does not give the tax shown, 30,459.70.
- 1: proof: The page seems to show '...' at this label.
- 1: proof: The amounts that would prove this are in doubt themselves: total.

### cgst: 80 of 105 right values pass

- 7: proof: An amount line is not understood or does not fit the sum: '...'.
- 6: proof: The second reading of the page is missing or was cut off, so nothing confirms this value.
- 3: proof: The amounts that would prove this are in doubt themselves: taxable value.
- 2: proof: The second reading does not confirm this value for this field.
- 2: checks: The bill shows both IGST and CGST/SGST.
- 2: against: The OCR finds the other values of this page, but not this one at a place where it could belong to this field.
- 1: proof: The second reading does not show this amount at its own label.
- 1: proof: The amounts that would prove this are in doubt themselves: total.
- 1: proof: The amounts that would prove this are in doubt themselves: sgst.
- 1: proof: The amounts that would prove this are in doubt themselves: igst, sgst, taxable value.

### sgst: 82 of 106 right values pass

- 7: proof: An amount line is not understood or does not fit the sum: '...'.
- 3: proof: The second reading of the page is missing or was cut off, so nothing confirms this value.
- 3: proof: The amounts that would prove this are in doubt themselves: taxable value.
- 3: proof: The amounts that would prove this are in doubt themselves: cgst.
- 3: proof: No sum on the bill confirms this amount.
- 2: checks: The bill shows both IGST and CGST/SGST.
- 2: against: The OCR finds the other values of this page, but not this one at a place where it could belong to this field.
- 1: proof: The second reading does not confirm this value for this field.
- 1: proof: The amounts that would prove this are in doubt themselves: total.
- 1: proof: The amounts that would prove this are in doubt themselves: igst, taxable value, total.

### igst: 62 of 83 right values pass

- 4: proof: No sum on the bill confirms this amount.
- 4: proof: An amount line is not understood or does not fit the sum: '...'.
- 3: proof: The amounts that would prove this are in doubt themselves: taxable value.
- 2: proof: The second reading does not confirm this value for this field.
- 2: checks: The bill shows both IGST and CGST/SGST.
- 2: against: The OCR finds the other values of this page, but not this one at a place where it could belong to this field.
- 1: proof: The amounts that would prove this are in doubt themselves: total.
- 1: proof: The amounts that would prove this are in doubt themselves: taxable value, total.
- 1: proof: The amounts that would prove this are in doubt themselves: cgst.
- 1: proof: The amounts that would prove this are in doubt themselves: cgst, sgst.

### total: 112 of 140 right values pass

- 9: proof: An amount line is not understood or does not fit the sum: '...'.
- 3: proof: The amounts that would prove this are in doubt themselves: taxable value.
- 2: proof: The second reading of the page is missing or was cut off, so nothing confirms this value.
- 2: proof: The second reading does not confirm this value for this field.
- 2: injection: The page has a line that gives instructions to software about this field, so this needs a closer look.
- 1: proof: Two values stand at this label: '...'.
- 1: proof: The second reading does not show this amount at its own label.
- 1: proof: The page seems to show more than one bill, so it is not certain which one a value belongs to.
- 1: proof: The amounts that would prove this are in doubt themselves: igst, taxable value.
- 1: proof: The amounts that would prove this are in doubt themselves: cgst, igst, sgst, taxable value.

### amount_in_words: 89 of 116 right values pass

- 11: proof: The second reading of the page is missing or was cut off, so nothing confirms this value.
- 10: proof: The total that it should match is in doubt itself.
- 3: proof: The amount in words could not be matched with the total.
- 2: proof: The second reading does not confirm this value for this field.
- 1: proof: The page seems to show more than one bill, so it is not certain which one a value belongs to.
- 1: injection: The page has a line that gives instructions to software about this field, so this needs a closer look.
- 1: document: The page seems to show more than one bill, so it is not certain which one a value belongs to.
- 1: checks: The amount in words is 70,668.00, but the total is 70,068.00.
- 1: checks: The amount in words is 22,803.00, but the total is 22,801.83.
- 1: checks: The amount in words is 209,037.00, but the total is 219,017.50.

## Why right values are held back, CORD, STRICT

216 right values, 27 of them held back. A value can have several reasons.

| Reason                                                                      | Values | No other kind of veto | Per field                                               |
|-----------------------------------------------------------------------------|--------|-----------------------|---------------------------------------------------------|
| proof: No sum on the receipt confirms this amount.                          | 11     | 6                     | change 4, subtotal 3, total 2, cash_paid 1, card_paid 1 |
| checks: The printed amounts do not add up.                                  | 11     | 6                     | total 5, subtotal 4, cash_paid 1, change 1              |
| proof: The second reading does not show this amount alone at its own label. | 8      | 8                     | total 3, cash_paid 2, change 2, subtotal 1              |
| against: This amount is printed with a minus.                               | 1      | 0                     | tax 1                                                   |
| proof: This amount is printed with a minus.                                 | 1      | 0                     | tax 1                                                   |
| proof: This amount is negative.                                             | 1      | 0                     | change 1                                                |
| against: This amount is negative.                                           | 1      | 0                     | change 1                                                |

## Why right values are held back, CORD, LABEL

216 right values, 23 of them held back. A value can have several reasons.

| Reason                                                                            | Values | No other kind of veto | Per field                                  |
|-----------------------------------------------------------------------------------|--------|-----------------------|--------------------------------------------|
| checks: The printed amounts do not add up.                                        | 11     | 6                     | total 5, subtotal 4, cash_paid 1, change 1 |
| proof_loose: The second reading does not show this amount alone at its own label. | 8      | 8                     | total 3, cash_paid 2, change 2, subtotal 1 |
| proof_loose: No sum on the receipt confirms this amount.                          | 7      | 2                     | subtotal 3, total 2, cash_paid 1, change 1 |
| against: This amount is printed with a minus.                                     | 1      | 0                     | tax 1                                      |
| proof_loose: This amount is printed with a minus.                                 | 1      | 0                     | tax 1                                      |
| proof_loose: This amount is negative.                                             | 1      | 0                     | change 1                                   |
| against: This amount is negative.                                                 | 1      | 0                     | change 1                                   |

## Why right values are held back, DUDE, STRICT

56 right values, 38 of them held back. A value can have several reasons.

| Reason                                                                          | Values | No other kind of veto | Per field                    |
|---------------------------------------------------------------------------------|--------|-----------------------|------------------------------|
| proof: The second reading does not give the same whole answer.                  | 20     | 3                     | abstractive 15, extractive 5 |
| proof: The independent check of the page did not find this answer.              | 17     | 17                    | extractive 9, abstractive 8  |
| against: A second reading says the answer is not in the document.               | 14     | 0                     | abstractive 12, extractive 2 |
| against: Two readings disagree: '...'.                                          | 3      | 0                     | abstractive 2, extractive 1  |
| proof: The page shows more than this answer: '...'.                             | 1      | 1                     | extractive 1                 |
| against: A closer look gave '313 West Tower
2 Martin Luther King, Jr. Dr.'...'. | 1      | 0                     | abstractive 1                |

## Why right values are held back, DUDE, AGREE

56 right values, 37 of them held back. A value can have several reasons.

| Reason                                                                          | Values | No other kind of veto | Per field                    |
|---------------------------------------------------------------------------------|--------|-----------------------|------------------------------|
| proof_loose: The second reading does not give the same whole answer.            | 20     | 3                     | abstractive 15, extractive 5 |
| proof_loose: The independent check of the page did not find this answer.        | 16     | 16                    | extractive 9, abstractive 7  |
| against: A second reading says the answer is not in the document.               | 14     | 0                     | abstractive 12, extractive 2 |
| against: Two readings disagree: '...'.                                          | 3      | 0                     | abstractive 2, extractive 1  |
| proof_loose: The page shows more than this answer: '...'.                       | 1      | 1                     | extractive 1                 |
| against: A closer look gave '313 West Tower
2 Martin Luther King, Jr. Dr.'...'. | 1      | 0                     | abstractive 1                |

## Wrong values that no veto holds back, CORD, STRICT (1)

| Page            | Field or question | Read A    | Read B    | Right           | Weakest token |
|-----------------|-------------------|-----------|-----------|-----------------|---------------|
| cord-train-0476 | cash_paid         | 75,500.00 | 75,500.00 | nothing printed | 1.00          |

## Wrong values that no veto holds back, CORD, LABEL (2)

| Page            | Field or question | Read A    | Read B    | Right           | Weakest token |
|-----------------|-------------------|-----------|-----------|-----------------|---------------|
| cord-train-0476 | cash_paid         | 75,500.00 | 75,500.00 | nothing printed | 1.00          |
| cord-train-0053 | cash_paid         | 36.000    | 36.000    | nothing printed | 0.98          |

## Wrong values that no veto holds back, DUDE, STRICT (8)

| Page                             | Field or question                                   | Read A                                  | Read B                                  | Right                             | Weakest token |
|----------------------------------|-----------------------------------------------------|-----------------------------------------|-----------------------------------------|-----------------------------------|---------------|
| eeb2caa18b72d5481bc966906ec98bdb | HOW MANY WOMEN CENTS COMPARED TO ALL MEN/           | 82.1                                    | 82.1¢                                   | 82.1 Cents                        | 0.99          |
| 13f802c5b79b47b3941d883c85e1a62f | What does number 3 correspond to?                   | Above Average                           | Above Average                           | above average m                   | 0.99          |
| 5b9ce38f2bc464b0f427c7da719b4efa | Which area school district was the invoice for ?    | HEMPFIELD AREA SCHOOL DISTRICT          | HEMPFIELD AREA SCHOOL DISTRICT          | Hempfield                         | 0.77          |
| 4e4138c5d940531c47351f6ef6f4d6d4 | WHICH IS TOTAL RETAIL?                              | $558.28                                 | $558.28                                 | $558.20                           | 0.94          |
| 73580c958dd8b6742682719ccb915d3a | What is alert law enforcement calling number ?      | 9-1-1                                   | 9-1-1                                   | 9-1-2001                          | 1.00          |
| ac7e9549c2a1f860179683761dd2fc52 | HOW MANY PEOPLE WERE COVERED BY MEDICARE?           | 46.3 million                            | 46.3 million                            | 46.3 1,000,000                    | 1.00          |
| f7c450842f9e8447e4948e5039f62ac9 | What are the specialties of Emeric "Em" Brown?      | Comedian • Actor • Writer • Entertainer | Comedian • Actor • Writer • Entertainer | ComedianlActorlWriterlEntertainer | 0.53          |
| f64241400aa410ed1349a08617199eac | What date resides in the bottom centre of the page? | 05/16/12                                | 05/16/12                                | 2012-05-16                        | 1.00          |

## Wrong values that no veto holds back, DUDE, AGREE (8)

| Page                             | Field or question                                   | Read A                                  | Read B                                  | Right                             | Weakest token |
|----------------------------------|-----------------------------------------------------|-----------------------------------------|-----------------------------------------|-----------------------------------|---------------|
| eeb2caa18b72d5481bc966906ec98bdb | HOW MANY WOMEN CENTS COMPARED TO ALL MEN/           | 82.1                                    | 82.1¢                                   | 82.1 Cents                        | 0.99          |
| 13f802c5b79b47b3941d883c85e1a62f | What does number 3 correspond to?                   | Above Average                           | Above Average                           | above average m                   | 0.99          |
| 5b9ce38f2bc464b0f427c7da719b4efa | Which area school district was the invoice for ?    | HEMPFIELD AREA SCHOOL DISTRICT          | HEMPFIELD AREA SCHOOL DISTRICT          | Hempfield                         | 0.77          |
| 4e4138c5d940531c47351f6ef6f4d6d4 | WHICH IS TOTAL RETAIL?                              | $558.28                                 | $558.28                                 | $558.20                           | 0.94          |
| 73580c958dd8b6742682719ccb915d3a | What is alert law enforcement calling number ?      | 9-1-1                                   | 9-1-1                                   | 9-1-2001                          | 1.00          |
| ac7e9549c2a1f860179683761dd2fc52 | HOW MANY PEOPLE WERE COVERED BY MEDICARE?           | 46.3 million                            | 46.3 million                            | 46.3 1,000,000                    | 1.00          |
| f7c450842f9e8447e4948e5039f62ac9 | What are the specialties of Emeric "Em" Brown?      | Comedian • Actor • Writer • Entertainer | Comedian • Actor • Writer • Entertainer | ComedianlActorlWriterlEntertainer | 0.53          |
| f64241400aa410ed1349a08617199eac | What date resides in the bottom centre of the page? | 05/16/12                                | 05/16/12                                | 2012-05-16                        | 1.00          |
