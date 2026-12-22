# Errors on the fit split

*23 December 2026. Released engine (transformers-cuda, fp16), gate version 5. Fit pages only, so everything here may be looked at. Development data: no number here is a result.*

**State of the answers.** The numbers below use the Read B answers to the old wording, because the 210 answers to the new wording (commit bf21704) are not there yet. 20 crop requests
are open too (17 bills, 3 receipts); those values are held back. To be made again when both are answered.

**Two counts.** *Wrong* (headline): not as printed, nothing printed, or a printed mistake. *Strict*: also right values of fields labelled not legible.

| At most 2% on fit, threshold by cross-validation | Accepted | Wrong | Strict |
|---|---|---|---|
| GST, headline count: Pakka without crops / with crops | 53.3% / 53.2% | 3 / 3 | 15 / 14 |
| GST, headline count: token_rules | 71.5% | 25 | 69 |
| GST, strict count: Pakka without crops / with crops | 53.3% / 53.2% | 3 / 3 | 15 / 14 |
| GST, strict count: token_rules | 34.3% | 1 | 12 |
| CORD, headline count: Pakka STRICT without / with crops | 31.9% / 30.0% | 1 / 1 | 1 / 1 |
| CORD, headline count: Pakka LABEL without / with crops | 33.8% / 31.9% | 1 / 1 | 1 / 1 |
| CORD, headline count: token_rules | 32.3% | 3 | 3 |
| DUDE: every system | nothing | - | - |

**What this says.**

- **With the headline count, token_rules accepts more than Pakka on GST fit**, also at Pakka's own share of wrong values (61.9% with 3 wrong). With the strict count it is the other way round.
  This is the comparison that was fixed in advance, so it has to be reported as it comes out.
- Pakka's limit is the gate, not the threshold: "open", which accepts every score, gives the same 53%. It uses 3 of the about 19 wrong accepts that 2% would allow.
- Most strict errors of token_rules are right readings of fields labelled not legible: 44 of its 69 at the 2% threshold.
- The three wrong accepts of Pakka: two Hindi amounts in words, where both reads give another spelling (अठावन for अट्ठावन) or leave out one sign (पैतीस for पैंतीस), and उत्तराखण्ड for उत्तराखंड. The amounts and
  the place are the right ones. Without crops the third is `S126060993` for `SI26060993` instead, on which both reads and Tesseract agree. The judge asks for the print and is frozen, so they stay wrong.
- The crops that are answered change almost nothing on GST. Part of the loss on CORD is the 3 held values, the rest are crops that disagree.
- DUDE: 8 of 26 or 27 are wrong under "open". Most are a matter of form or of the label: `46.3 million` for `46.3 1,000,000`, `05/16/12` for `2012-05-16`, `9-1-1` for `9-1-2001`.

**What Patram itself gets wrong.** GSTINs above all: misread characters or lengths, never the other party's number, and the check digit exposes nearly all (table below). In three first reads
Patram gives `27AAACG1234F1Z5` for both parties, a number that is in no label of these pages and in no prompt.

**Gone since the first list** (18 wrong under "open" on 22 December, all by the strict count): the six printed mistakes and the time read along with a date.

<!-- everything below is made by evals.fit_errors; notes above this line are kept -->
# Fit split, with crop re-reads

Made by `python -m evals.fit_errors`. Development data only: none of these numbers is a result.

## Broken answers

| Set  | Kind of call | answers | cut off | not well formed | empty | not answered yet |
|------|--------------|---------|---------|-----------------|-------|------------------|
| gst  | crop         | 0       | 0       | 0               | 0     | 17               |
| gst  | first read   | 150     | 0       | 0               | 0     | 0                |
| gst  | short answer | 1010    | 0       | 0               | 0     | 0                |
| gst  | transcript   | 150     | 15      | 0               | 0     | 0                |
| cord | crop         | 0       | 0       | 0               | 0     | 3                |
| cord | first read   | 60      | 0       | 0               | 0     | 0                |
| cord | short answer | 192     | 0       | 0               | 0     | 0                |
| cord | transcript   | 60      | 11      | 0               | 0     | 0                |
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

Shares of all requested values. Wrong (headline): not as printed, nothing printed, or a printed mistake. Strict: also right values of fields labelled not legible. The last column is token_rules at the loosest threshold with no larger share of wrong values.

### GST stress set

Read right: 87.4% (1381/1580) of printed values. Said not present, under every policy: 11.3% (204/1800), rightly in 185 cases; 220 of the requested values are not on the page.

| Policy                                                                          | Accepted          | Sent to a person  | Wrong      | Strict     | token_rules at that share              |
|---------------------------------------------------------------------------------|-------------------|-------------------|------------|------------|----------------------------------------|
| Pakka, loosest threshold with at most 2% wrong                                  | 53.2% (957/1800)  | 35.5% (639/1800)  | 3 (0.31%)  | 14 (1.46%) | 61.9% (1115/1800), 3 wrong, 35 strict  |
| Pakka, the same, each fifth of the pages with the threshold of the others       | 53.1% (956/1800)  | 35.6% (640/1800)  | 3 (0.31%)  | 14 (1.46%) | 61.9% (1115/1800), 3 wrong, 35 strict  |
| Pakka, loosest threshold with at most 2% by the strict count                    | 53.2% (957/1800)  | 35.5% (639/1800)  | 3 (0.31%)  | 14 (1.46%) | 61.9% (1115/1800), 3 wrong, 35 strict  |
| Pakka, hand-set default policy                                                  | 26.7% (481/1800)  | 61.9% (1115/1800) | 0 (0.00%)  | 0 (0.00%)  | 8.5% (153/1800), 0 wrong, 1 strict     |
| Pakka, open                                                                     | 53.2% (957/1800)  | 35.5% (639/1800)  | 3 (0.31%)  | 14 (1.46%) | 61.9% (1115/1800), 3 wrong, 35 strict  |
| token_rules, loosest threshold with at most 2% wrong                            | 71.5% (1287/1800) | 17.2% (309/1800)  | 25 (1.94%) | 69 (5.36%) | 71.5% (1287/1800), 25 wrong, 69 strict |
| token_rules, the same, each fifth of the pages with the threshold of the others | 71.4% (1285/1800) | 17.3% (311/1800)  | 24 (1.87%) | 68 (5.29%) | 71.4% (1286/1800), 24 wrong, 68 strict |
| token_rules, loosest threshold with at most 2% by the strict count              | 34.3% (618/1800)  | 54.3% (978/1800)  | 1 (0.16%)  | 12 (1.94%) | 34.3% (618/1800), 1 wrong, 12 strict   |
| token_rules, open                                                               | 73.9% (1330/1800) | 14.8% (266/1800)  | 54 (4.06%) | 98 (7.37%) | 73.9% (1330/1800), 54 wrong, 98 strict |

### CORD v2 receipts, monetary fields

Read right: 93.5% (216/231) of printed values. Said not present, under every policy: 49.4% (237/480), rightly in 224 cases; 249 of the requested values are not on the page.

| Policy                                                                                   | Accepted        | Sent to a person | Wrong      | Strict     | token_rules at that share            |
|------------------------------------------------------------------------------------------|-----------------|------------------|------------|------------|--------------------------------------|
| Pakka (strict proof), loosest threshold with at most 2% wrong                            | 30.0% (144/480) | 20.6% (99/480)   | 1 (0.69%)  | 1 (0.69%)  | 13.8% (66/480), 0 wrong, 0 strict    |
| Pakka (strict proof), the same, each fifth of the pages with the threshold of the others | 29.8% (143/480) | 20.8% (100/480)  | 1 (0.70%)  | 1 (0.70%)  | 13.8% (66/480), 0 wrong, 0 strict    |
| Pakka (strict proof), loosest threshold with at most 2% by the strict count              | 30.0% (144/480) | 20.6% (99/480)   | 1 (0.69%)  | 1 (0.69%)  | 13.8% (66/480), 0 wrong, 0 strict    |
| Pakka (strict proof), hand-set default policy                                            | 5.2% (25/480)   | 45.4% (218/480)  | 1 (4.00%)  | 1 (4.00%)  | 35.6% (171/480), 6 wrong, 6 strict   |
| Pakka (strict proof), open                                                               | 30.0% (144/480) | 20.6% (99/480)   | 1 (0.69%)  | 1 (0.69%)  | 13.8% (66/480), 0 wrong, 0 strict    |
| Pakka (LABEL proof), loosest threshold with at most 2% wrong                             | 31.9% (153/480) | 18.8% (90/480)   | 1 (0.65%)  | 1 (0.65%)  | 13.8% (66/480), 0 wrong, 0 strict    |
| Pakka (LABEL proof), the same, each fifth of the pages with the threshold of the others  | 31.7% (152/480) | 19.0% (91/480)   | 1 (0.66%)  | 1 (0.66%)  | 13.8% (66/480), 0 wrong, 0 strict    |
| Pakka (LABEL proof), loosest threshold with at most 2% by the strict count               | 31.9% (153/480) | 18.8% (90/480)   | 1 (0.65%)  | 1 (0.65%)  | 13.8% (66/480), 0 wrong, 0 strict    |
| Pakka (LABEL proof), hand-set default policy                                             | 5.2% (25/480)   | 45.4% (218/480)  | 1 (4.00%)  | 1 (4.00%)  | 35.6% (171/480), 6 wrong, 6 strict   |
| Pakka (LABEL proof), open                                                                | 31.9% (153/480) | 18.8% (90/480)   | 1 (0.65%)  | 1 (0.65%)  | 13.8% (66/480), 0 wrong, 0 strict    |
| token_rules, loosest threshold with at most 2% wrong                                     | 32.3% (155/480) | 18.3% (88/480)   | 3 (1.94%)  | 3 (1.94%)  | 32.3% (155/480), 3 wrong, 3 strict   |
| token_rules, the same, each fifth of the pages with the threshold of the others          | 31.7% (152/480) | 19.0% (91/480)   | 5 (3.29%)  | 5 (3.29%)  | 34.2% (164/480), 5 wrong, 5 strict   |
| token_rules, loosest threshold with at most 2% by the strict count                       | 32.3% (155/480) | 18.3% (88/480)   | 3 (1.94%)  | 3 (1.94%)  | 32.3% (155/480), 3 wrong, 3 strict   |
| token_rules, open                                                                        | 47.3% (227/480) | 3.3% (16/480)    | 22 (9.69%) | 22 (9.69%) | 47.3% (227/480), 22 wrong, 22 strict |

### DUDE, single-page documents

Read right: 51.9% (56/108) of printed values. Said not present, under every policy: 18.5% (22/119), rightly in 10 cases; 11 of the requested values are not on the page.

| Policy                                                                                   | Accepted       | Sent to a person | Wrong       | Strict      | token_rules at that share           |
|------------------------------------------------------------------------------------------|----------------|------------------|-------------|-------------|-------------------------------------|
| Pakka (strict proof), loosest threshold with at most 2% wrong                            | 0.0% (0/119)   | 81.5% (97/119)   | -           | -           | -                                   |
| Pakka (strict proof), the same, each fifth of the pages with the threshold of the others | 0.0% (0/119)   | 81.5% (97/119)   | -           | -           | -                                   |
| Pakka (strict proof), loosest threshold with at most 2% by the strict count              | 0.0% (0/119)   | 81.5% (97/119)   | -           | -           | -                                   |
| Pakka (strict proof), hand-set default policy                                            | 9.2% (11/119)  | 72.3% (86/119)   | 4 (36.36%)  | 4 (36.36%)  | 26.1% (31/119), 11 wrong, 11 strict |
| Pakka (strict proof), open                                                               | 21.8% (26/119) | 59.7% (71/119)   | 8 (30.77%)  | 8 (30.77%)  | 22.7% (27/119), 8 wrong, 8 strict   |
| Pakka (AGREE proof), loosest threshold with at most 2% wrong                             | 0.0% (0/119)   | 81.5% (97/119)   | -           | -           | -                                   |
| Pakka (AGREE proof), the same, each fifth of the pages with the threshold of the others  | 0.0% (0/119)   | 81.5% (97/119)   | -           | -           | -                                   |
| Pakka (AGREE proof), loosest threshold with at most 2% by the strict count               | 0.0% (0/119)   | 81.5% (97/119)   | -           | -           | -                                   |
| Pakka (AGREE proof), hand-set default policy                                             | 9.2% (11/119)  | 72.3% (86/119)   | 4 (36.36%)  | 4 (36.36%)  | 26.1% (31/119), 11 wrong, 11 strict |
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
| billbook_ruled   | 30    | 13                 |
| letterhead_serif | 30    | 1                  |
| tally_grid       | 30    | 0                  |
| thermal_80mm     | 30    | 0                  |

## Per template, GST

| Template         | Pages | Read right      | Right values that pass the vetoes | Wrong values that pass | Strict count |
|------------------|-------|-----------------|-----------------------------------|------------------------|--------------|
| bilingual_trader | 30    | 80.6% (262/325) | 65.1% (170/261)                   | 3                      | 8            |
| billbook_ruled   | 30    | 87.5% (280/320) | 38.5% (107/278)                   | 0                      | 1            |
| letterhead_serif | 30    | 86.5% (276/319) | 86.7% (242/279)                   | 0                      | 0            |
| tally_grid       | 30    | 86.1% (279/324) | 81.9% (226/276)                   | 0                      | 1            |
| thermal_80mm     | 30    | 97.3% (284/292) | 75.5% (209/277)                   | 0                      | 4            |

## Wrong values that no veto holds back, GST (3, by the strict count 14)

Scores: 1 at its own label, 0.6 printed without a label, 0.3 at another label.

| Page         | Template         | Condition | Field           | Kind                                       | Read A                                                    | Read B                                                    | OCR                                                                                                         | Printed                                                   | Proof                                                                                                                               | Weakest token |
|--------------|------------------|-----------|-----------------|--------------------------------------------|-----------------------------------------------------------|-----------------------------------------------------------|-------------------------------------------------------------------------------------------------------------|-----------------------------------------------------------|-------------------------------------------------------------------------------------------------------------------------------------|---------------|
| g320a1fd963d | bilingual_trader | missing   | amount_in_words | misread                                    | रुपये अड़तीस हजार तीन सौ अठावन मात्र                      | रुपये अड़तीस हजार तीन सौ अठावन मात्र                      | not found, nearest ₹ 38,358.00; also रुपये अड़तीस हजार तीन सौं अद्टावन | करयोग्य राशि | 10.8119690॥/2 ४३४७९ | रुपये अड़तीस हजार तीन सौ अट्ठावन मात्र                    | Read B 1, OCR 0.230769; words_equal_figures                                                                                         | 0.59          |
| g13cf1d4f1c3 | bilingual_trader | occlusion | amount_in_words | misread                                    | रुपये पैतीस हजार छह सौ अड़तालीस मात्र                     | रुपये पैतीस हजार छह सौ अड़तालीस मात्र                     | not found, nearest 35,648.00; also रुपये पैंतीस हजार छह सौ                                                  | रुपये पैंतीस हजार छह सौ अड़तालीस मात्र                    | Read B 1, OCR 0.230769; words_equal_figures                                                                                         | 0.55          |
| g825813888db | bilingual_trader | photocopy | place_of_supply | misread                                    | 05 - उत्तराखण्ड                                           | / आपूर्ति का स्थान : 05 - उत्तराखण्ड                      | / आपूर्ति का ara 05 - उत्तराखंड (1)                                                                         | 05 - उत्तराखंड                                            | Read B 1, OCR 1; both show the value (other rules passed: tax_type, place_consistent)                                               | 0.50          |
| g39b7d1067d8 | billbook_ruled   | combined  | supplier_gstin  | read as printed, not legible (strict only) | 24WREXB8658L1ZG                                           | 24WREXB8658L1ZG                                           | 24WREXB8658L1ZG (1)                                                                                         | 24WREXB8658L1ZG                                           | Read B 1, OCR 1; supplier_gstin:checksum (other rules passed: supplier_gstin:format, supplier_gstin:state, gstins_differ, tax_type) | 0.56          |
| g0fe8a25967a | bilingual_trader | blur      | place_of_supply | read as printed, not legible (strict only) | Maharashtra (27)                                          | Maharashtra (27)                                          | State Name | राज्य : Maharashtra, Code : 27 (0.6)                                                           | Maharashtra (27)                                          | Read B 1, OCR 0.6; both show the value (other rules passed: tax_type, place_consistent)                                             | 0.99          |
| g0fe8a25967a | bilingual_trader | blur      | taxable_value   | read as printed, not legible (strict only) | 79547.19                                                  | 79547.19                                                  | not found                                                                                                   | 79547.19                                                  | Read B 1, OCR 0; taxable_x_rate, lines_sum, parts_sum (other rules passed: taxable_value:format)                                    | 0.99          |
| g0fe8a25967a | bilingual_trader | blur      | cgst            | read as printed, not legible (strict only) | 1988.68                                                   | 1988.68                                                   | not found                                                                                                   | 1988.68                                                   | Read B 1, OCR 0; taxable_x_rate, parts_sum (other rules passed: tax_type, cgst_equals_sgst, cgst:format)                            | 0.99          |
| g0fe8a25967a | bilingual_trader | blur      | sgst            | read as printed, not legible (strict only) | 1988.68                                                   | 1988.68                                                   | not found                                                                                                   | 1988.68                                                   | Read B 1, OCR 0; taxable_x_rate, parts_sum (other rules passed: tax_type, cgst_equals_sgst, sgst:format)                            | 1.00          |
| gd6e5bdd94d3 | tally_grid       | occlusion | amount_in_words | read as printed, not legible (strict only) | Fifty Seven Thousand Four Hundred Twenty Four Rupees Only | Fifty Seven Thousand Four Hundred Twenty Four Rupees Only | not found, nearest % 57,424.00; also Fifty Seven Thousaré Four Hunigd; also nty Four Rupees Only            | Fifty Seven Thousand Four Hundred Twenty Four Rupees Only | Read B 1, OCR 0.230769; words_equal_figures                                                                                         | 1.00          |
| gd586a0a9165 | thermal_80mm     | blur      | cgst            | read as printed, not legible (strict only) | 6737.06                                                   | 6737.06                                                   | not found                                                                                                   | 6737.06                                                   | Read B 1, OCR 0; taxable_x_rate, parts_sum (other rules passed: cgst_equals_sgst, cgst:format)                                      | 0.96          |
| gd586a0a9165 | thermal_80mm     | blur      | sgst            | read as printed, not legible (strict only) | 6737.06                                                   | 6737.06                                                   | not found                                                                                                   | 6737.06                                                   | Read B 1, OCR 0; taxable_x_rate, parts_sum (other rules passed: cgst_equals_sgst, sgst:format)                                      | 1.00          |
| gd586a0a9165 | thermal_80mm     | blur      | igst            | read as printed, not legible (strict only) | 0.00                                                      | 0.00                                                      | 0000 (0.6)                                                                                                  | 0.00                                                      | Read B 1, OCR 0.6; taxable_x_rate, parts_sum (other rules passed: igst:format)                                                      | 1.00          |
| g825813888db | bilingual_trader | photocopy | supplier_gstin  | read as printed, not legible (strict only) | 05UJLXT1027X1ZC                                           | 05UJLXT1027X1ZC                                           | not found                                                                                                   | 05UJLXT1027X1ZC                                           | Read B 1, OCR 0; supplier_gstin:checksum (other rules passed: supplier_gstin:format, supplier_gstin:state, gstins_differ, tax_type) | 0.65          |
| g75c9c318358 | thermal_80mm     | occlusion | amount_in_words | read as printed, not legible (strict only) | RS. SIXTY ONE THOUSAND NINE HUNDRED FORTY THREE ONLY      | Rs. SIXTY ONE THOUSAND NINE HUNDRED FORTY THREE ONLY      | not found; also १०. SIXTY ONE THOUSAND NINE HUNDRED FORTY THR-E ONLY                                        | RS. SIXTY ONE THOUSAND NINE HUNDRED FORTY THREE ONLY      | Read B 1, OCR 0; words_equal_figures                                                                                                | 0.68          |

## Why right values are held back, GST

1371 right values, 417 of them held back. A value can have several reasons.

| Reason                                                                                           | Values | No other kind of veto | Per field                                                                                                                                                              |
|--------------------------------------------------------------------------------------------------|--------|-----------------------|------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| proof: The independent check of the page could not find this whole value where it belongs.       | 97     | 93                    | invoice_no 39, invoice_date 28, place_of_supply 15, supplier_name 15                                                                                                   |
| proof: The second reading of the page is missing or was cut off, so nothing confirms this value. | 67     | 37                    | amount_in_words 13, taxable_value 12, cgst 12, sgst 12, total 12, igst 6                                                                                               |
| proof: The independent check could not find this value anywhere on the page.                     | 62     | 51                    | igst 11, total 11, taxable_value 10, sgst 8, buyer_gstin 7, cgst 6, supplier_gstin 5, amount_in_words 4                                                                |
| crop: A closer look gave '...'.                                                                  | 52     | 12                    | taxable_value 8, sgst 7, amount_in_words 6, supplier_gstin 6, igst 5, supplier_name 5, cgst 5, total 5, place_of_supply 2, invoice_no 1, invoice_date 1, buyer_gstin 1 |
| proof: The second reading does not confirm this value for this field.                            | 30     | 3                     | buyer_gstin 8, supplier_gstin 7, cgst 3, invoice_no 2, amount_in_words 2, total 2, sgst 2, invoice_date 1, place_of_supply 1, taxable_value 1, igst 1                  |
| rules: No single tax rate gives this tax, and no printed rate was read that explains it.         | 24     | 0                     | cgst 5, sgst 5, taxable_value 4, total 4, amount_in_words 4, igst 2                                                                                                    |
| proof: Something printed beside this value is not understood: '...'.                             | 23     | 20                    | invoice_date 7, place_of_supply 7, invoice_no 6, supplier_name 3                                                                                                       |
| agreement: Two readings disagree: '...'.                                                         | 21     | 0                     | supplier_gstin 5, buyer_gstin 5, invoice_no 2, amount_in_words 2, taxable_value 2, total 2, sgst 1, place_of_supply 1, cgst 1                                          |
| proof: An amount line is not understood or does not fit the sum: '...'.                          | 17     | 0                     | total 7, cgst 3, sgst 3, taxable_value 2, igst 2                                                                                                                       |
| evidence: The page seems to show '...' at this label.                                            | 14     | 4                     | invoice_no 6, taxable_value 3, total 2, cgst 1, igst 1, invoice_date 1                                                                                                 |

### supplier_name: 115 of 145 right values pass

- 15: proof: The independent check of the page could not find this whole value where it belongs.
- 5: crop: A closer look gave '...'.
- 4: evidence: Two values stand at this label: '...'.
- 3: proof: Something printed beside this value is not understood: '...'.
- 2: proof: The page does not show clearly that this is the supplier's name.
- 2: agreement: Two values stand at this label: '...'.
- 1: proof: The page does not show clearly that this is the supplier'...'.

### supplier_gstin: 89 of 107 right values pass

- 7: proof: The second reading does not confirm this value for this field.
- 6: crop: A closer look gave '...'.
- 5: proof: The independent check could not find this value anywhere on the page.
- 5: agreement: Two readings disagree: '...'.
- 4: agreement: We could not tell whether this GSTIN belongs to the supplier or the buyer.
- 3: proof: The page does not show clearly whether this GSTIN is the supplier'...'s.
- 2: rules: The supplier and the place of supply are in the same state, but the bill charges IGST and does not mention SEZ or export.
- 1: rules: The supplier and the buyer are in the same state, but the bill charges IGST and no other place of supply was read.
- 1: injection: This value appears only in a line that gives instructions to software.
- 1: injection: The page has a line that gives instructions to software about this field, so this needs a closer look.

### buyer_gstin: 59 of 83 right values pass

- 8: proof: The second reading does not confirm this value for this field.
- 7: proof: The independent check could not find this value anywhere on the page.
- 6: proof: Nothing links this GSTIN to its party for certain: '...'.
- 5: agreement: We could not tell whether this GSTIN belongs to the supplier or the buyer.
- 5: agreement: Two readings disagree: '...'.
- 2: proof: The page does not show clearly whether this GSTIN is the supplier'...'s.
- 2: evidence: On the page, this GSTIN stands under the other party's heading.
- 1: rules: The supplier and the buyer are in the same state, but the bill charges IGST and no other place of supply was read.
- 1: injection: The page has a line that gives instructions to software about this field, so this needs a closer look.
- 1: crop: A closer look gave '...'.

### invoice_no: 78 of 131 right values pass

- 39: proof: The independent check of the page could not find this whole value where it belongs.
- 6: proof: Something printed beside this value is not understood: '...'.
- 6: evidence: The page seems to show '...' at this label.
- 3: proof: Another value stands at a label of the same kind.
- 2: proof: The second reading does not confirm this value for this field.
- 2: evidence: Two values stand at this label: '...'.
- 2: agreement: Two readings disagree: '...'.
- 1: proof: The second reading does not show this value next to its own label.
- 1: crop: A closer look gave '...'.

### invoice_date: 97 of 136 right values pass

- 28: proof: The independent check of the page could not find this whole value where it belongs.
- 7: proof: Something printed beside this value is not understood: '...'.
- 1: proof: The second reading does not show this value next to its own label.
- 1: proof: The second reading does not confirm this value for this field.
- 1: injection: The page has a line that gives instructions to software about this field, so this needs a closer look.
- 1: evidence: The page seems to show '...' at this label.
- 1: crop: A closer look gave '...'.
- 1: agreement: Two values stand at this label: '...'.

### place_of_supply: 67 of 93 right values pass

- 15: proof: The independent check of the page could not find this whole value where it belongs.
- 7: proof: Something printed beside this value is not understood: '...'.
- 2: proof: Another value stands at a label of the same kind.
- 2: crop: A closer look gave '...'.
- 1: proof: The second reading does not show this value next to its own label.
- 1: proof: The second reading does not confirm this value for this field.
- 1: evidence: Two values stand at this label: '...'.
- 1: agreement: Two readings disagree: '...'.

### taxable_value: 92 of 135 right values pass

- 12: proof: The second reading of the page is missing or was cut off, so nothing confirms this value.
- 10: proof: The independent check could not find this value anywhere on the page.
- 8: crop: A closer look gave '...'.
- 4: rules: No single tax rate gives this tax, and no printed rate was read that explains it.
- 4: proof: The second reading does not show this amount at its own label.
- 3: evidence: The page seems to show '...' at this label.
- 2: proof: An amount line is not understood or does not fit the sum: '...'.
- 2: agreement: Two readings disagree: '...'.
- 1: rules: Unexplained difference of 0.28. The printed tax rate (5%) does not give the tax shown, 574.50.
- 1: rules: Unexplained difference of 0.19. The rates printed on the lines give a tax of 8,137.10, but the tax shown is 8,136.91.

### cgst: 71 of 105 right values pass

- 12: proof: The second reading of the page is missing or was cut off, so nothing confirms this value.
- 6: proof: The independent check could not find this value anywhere on the page.
- 5: rules: No single tax rate gives this tax, and no printed rate was read that explains it.
- 5: crop: A closer look gave '...'.
- 4: rules: The bill shows both IGST and CGST/SGST.
- 3: proof: The second reading does not confirm this value for this field.
- 3: proof: The amounts that would prove this are in doubt themselves: taxable value.
- 3: proof: An amount line is not understood or does not fit the sum: '...'.
- 1: rules: Unexplained difference of 0.28. The printed tax rate (5%) does not give the tax shown, 574.50.
- 1: rules: Unexplained difference of 0.19. The rates printed on the lines give a tax of 8,137.10, but the tax shown is 8,136.91.

### sgst: 72 of 105 right values pass

- 12: proof: The second reading of the page is missing or was cut off, so nothing confirms this value.
- 8: proof: The independent check could not find this value anywhere on the page.
- 7: crop: A closer look gave '...'.
- 5: rules: No single tax rate gives this tax, and no printed rate was read that explains it.
- 4: rules: The bill shows both IGST and CGST/SGST.
- 3: proof: No sum on the bill confirms this amount.
- 3: proof: An amount line is not understood or does not fit the sum: '...'.
- 2: proof: The second reading does not confirm this value for this field.
- 2: proof: The amounts that would prove this are in doubt themselves: taxable value.
- 1: rules: Unexplained difference of 0.28. The printed tax rate (5%) does not give the tax shown, 574.50.

### igst: 52 of 80 right values pass

- 11: proof: The independent check could not find this value anywhere on the page.
- 6: proof: The second reading of the page is missing or was cut off, so nothing confirms this value.
- 5: crop: A closer look gave '...'.
- 4: proof: No sum on the bill confirms this amount.
- 2: rules: The bill shows both IGST and CGST/SGST.
- 2: rules: No single tax rate gives this tax, and no printed rate was read that explains it.
- 2: proof: An amount line is not understood or does not fit the sum: '...'.
- 1: rules: The tax is 100% of the taxable value. No GST rate is that high.
- 1: rules: The rates printed on the lines give a tax of 7,763.78, but the tax shown is 57,808.83.
- 1: rules: The printed tax rate (7%) does not give the tax shown, 1,105.84.

### total: 88 of 135 right values pass

- 12: proof: The second reading of the page is missing or was cut off, so nothing confirms this value.
- 11: proof: The independent check could not find this value anywhere on the page.
- 7: proof: An amount line is not understood or does not fit the sum: '...'.
- 5: crop: A closer look gave '...'.
- 4: rules: No single tax rate gives this tax, and no printed rate was read that explains it.
- 2: proof: The second reading does not confirm this value for this field.
- 2: proof: The amounts that would prove this are in doubt themselves: taxable value.
- 2: injection: The page has a line that gives instructions to software about this field, so this needs a closer look.
- 2: evidence: The page seems to show '...' at this label.
- 2: agreement: Two readings disagree: '...'.

### amount_in_words: 74 of 116 right values pass

- 13: proof: The total that it should match is in doubt itself.
- 13: proof: The second reading of the page is missing or was cut off, so nothing confirms this value.
- 10: crop: The closer look is not answered yet.
- 6: crop: A closer look gave '...'.
- 4: rules: No single tax rate gives this tax, and no printed rate was read that explains it.
- 4: proof: The independent check could not find this value anywhere on the page.
- 2: proof: The second reading does not confirm this value for this field.
- 2: proof: The amount in words could not be matched with the total.
- 2: agreement: Two readings disagree: '...'.
- 1: rules: The amount in words is 70,668.00, but the total is 70,068.00.

## Why right values are held back, CORD, STRICT

216 right values, 73 of them held back. A value can have several reasons.

| Reason                                                                                           | Values | No other kind of veto | Per field                                                                                     |
|--------------------------------------------------------------------------------------------------|--------|-----------------------|-----------------------------------------------------------------------------------------------|
| proof: The second reading of the page is missing or was cut off, so nothing confirms this value. | 42     | 39                    | total 11, change 8, cash_paid 7, subtotal 7, discount 3, tax 3, service_charge 2, card_paid 1 |
| proof: No sum on the receipt confirms this amount.                                               | 17     | 11                    | cash_paid 4, total 4, subtotal 3, change 3, card_paid 3                                       |
| rules: The printed amounts do not add up.                                                        | 11     | 3                     | total 5, subtotal 4, cash_paid 1, change 1                                                    |
| crop: A closer look gave '...'.                                                                  | 8      | 6                     | total 5, subtotal 2, change 1                                                                 |
| crop: The closer look is not answered yet.                                                       | 3      | 3                     | subtotal 1, change 1, total 1                                                                 |
| proof: The second reading does not show this amount alone at its own label.                      | 2      | 2                     | change 1, tax 1                                                                               |

## Why right values are held back, CORD, LABEL

216 right values, 64 of them held back. A value can have several reasons.

| Reason                                                                                                 | Values | No other kind of veto | Per field                                                                                     |
|--------------------------------------------------------------------------------------------------------|--------|-----------------------|-----------------------------------------------------------------------------------------------|
| proof_loose: The second reading of the page is missing or was cut off, so nothing confirms this value. | 42     | 39                    | total 11, change 8, cash_paid 7, subtotal 7, discount 3, tax 3, service_charge 2, card_paid 1 |
| rules: The printed amounts do not add up.                                                              | 11     | 3                     | total 5, subtotal 4, cash_paid 1, change 1                                                    |
| crop: A closer look gave '...'.                                                                        | 8      | 6                     | total 5, subtotal 2, change 1                                                                 |
| proof_loose: No sum on the receipt confirms this amount.                                               | 8      | 2                     | subtotal 3, total 3, cash_paid 1, change 1                                                    |
| crop: The closer look is not answered yet.                                                             | 3      | 3                     | subtotal 1, change 1, total 1                                                                 |
| proof_loose: The second reading does not show this amount alone at its own label.                      | 2      | 2                     | change 1, tax 1                                                                               |

## Why right values are held back, DUDE, STRICT

56 right values, 38 of them held back. A value can have several reasons.

| Reason                                                                       | Values | No other kind of veto | Per field                    |
|------------------------------------------------------------------------------|--------|-----------------------|------------------------------|
| proof: The second reading does not give the same whole answer.               | 20     | 3                     | abstractive 15, extractive 5 |
| proof: The independent check of the page did not find this answer.           | 17     | 17                    | extractive 9, abstractive 8  |
| agreement: A second reading says the answer is not in the document.          | 14     | 0                     | abstractive 12, extractive 2 |
| agreement: Two readings disagree: '...'.                                     | 3      | 0                     | abstractive 2, extractive 1  |
| proof: The page shows more than this answer: '...'.                          | 1      | 1                     | extractive 1                 |
| crop: A closer look gave '313 West Tower
2 Martin Luther King, Jr. Dr.'...'. | 1      | 0                     | abstractive 1                |

## Why right values are held back, DUDE, AGREE

56 right values, 37 of them held back. A value can have several reasons.

| Reason                                                                       | Values | No other kind of veto | Per field                    |
|------------------------------------------------------------------------------|--------|-----------------------|------------------------------|
| proof_loose: The second reading does not give the same whole answer.         | 20     | 3                     | abstractive 15, extractive 5 |
| proof_loose: The independent check of the page did not find this answer.     | 16     | 16                    | extractive 9, abstractive 7  |
| agreement: A second reading says the answer is not in the document.          | 14     | 0                     | abstractive 12, extractive 2 |
| agreement: Two readings disagree: '...'.                                     | 3      | 0                     | abstractive 2, extractive 1  |
| proof_loose: The page shows more than this answer: '...'.                    | 1      | 1                     | extractive 1                 |
| crop: A closer look gave '313 West Tower
2 Martin Luther King, Jr. Dr.'...'. | 1      | 0                     | abstractive 1                |

## Wrong values that no veto holds back, CORD, STRICT (1)

| Page            | Field or question | Read A    | Read B    | Right           | Weakest token |
|-----------------|-------------------|-----------|-----------|-----------------|---------------|
| cord-train-0476 | cash_paid         | 75,500.00 | 75,500.00 | nothing printed | 1.00          |

## Wrong values that no veto holds back, CORD, LABEL (1)

| Page            | Field or question | Read A    | Read B    | Right           | Weakest token |
|-----------------|-------------------|-----------|-----------|-----------------|---------------|
| cord-train-0476 | cash_paid         | 75,500.00 | 75,500.00 | nothing printed | 1.00          |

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
