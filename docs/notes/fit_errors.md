# Errors on the fit split: notes for B

First reads of the released engine (transformers-cuda, fp16), no crop re-read yet. Fit pages only, so everything here may be looked at. No rule or threshold was changed.

**Wrong values that get through on GST: 18 of 746 under "open".**

- 3 misread. `S126060993` for `SI26060993`: both reads and Tesseract agree on the same wrong character. A Hindi amount without one sign (पैतीस for पैंतीस): the amount is right, the
  spelling is not. `16/09/2026 15:31` for the date `16/09/2026`: the time was read along with it.
- 6 printed mistakes, on 3 bills. Two bills where the item lines do not add up to the taxable value, and it is accepted because the parts add up to the total. One bill where the tax does
  not follow from the rate; cgst, sgst, total and the amount in words all pass.
  `gf1c1b4cd02f` needs a look at the code: the lines in Read B add up to 2,73,350.81, and its table prints that sum too, but the taxable value is 2,73,356.81. `lines_sum` still
  reports a pass, although its tolerance is 0.08 for 8 lines. I did not trace why.
- 9 not legible by the label of the benchmark, on 5 bills. All 9 were read exactly as printed.

**Where right values are lost on GST: 580 of 1,308 are held back.**

- Read B never ends on 15 of 150 pages, 13 of them `billbook_ruled` (30 pages). It repeats empty table rows until the limit. A longer limit would not help: finished transcripts have at most
  1,951 tokens of 3,072. The upper part of the page is there before the loop: supplier name on 15 of 15 pages, date on 13 of 15, number on 12 of 15. The total is there on none.
  Costs 124 right values, 98 of them with no other kind of veto.
- A line that looks like an instruction: 93 right values. The crops may lift part of these.
- Tesseract does not find the whole invoice number (28) or date (19). In 62 of the 64 cases of this reason it is the only kind of veto.
- An amount line that is not understood or does not fit: 58 right values, total 22, cgst and sgst 13 each.

**What Patram itself gets wrong.** GSTINs: 83 of 270 wrong. They are misread characters or lengths, never the other party's number, and the check digit exposes 82 of the 83. In three first reads Patram
gives `27AAACG1234F1Z5` for both parties, a number that is in no label of these pages and in no prompt. For the place of supply it often gives the buyer's town.

**CORD.** The transcript never ends on 11 of 60 receipts. On all of them it is `[unclear]` over and over, from the first words or nearly so. That is a mark that our prompt for Read B asks for. Costs 42 right values.

**DUDE.** 8 wrong under "open". Most are a matter of form or of the label: `46.3 million` for `46.3 1,000,000`, `05/16/12` for `2012-05-16`, `9-1-1` for `9-1-2001`. The judge is frozen and was not changed.

<!-- everything below is made by evals.fit_errors; notes above this line are kept -->
# Fit split, before any crop re-read

Made by `python -m evals.fit_errors`. Development data only: none of these numbers is a result.

## Broken answers

| Set  | Kind of call | answers | cut off | not well formed | empty |
|------|--------------|---------|---------|-----------------|-------|
| gst  | first read   | 150     | 0       | 0               | 0     |
| gst  | transcript   | 150     | 15      | 0               | 0     |
| cord | first read   | 60      | 0       | 0               | 0     |
| cord | transcript   | 60      | 11      | 0               | 0     |
| dude | short answer | 238     | 0       | 0               | 0     |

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
| invoice_date    | 93.2% (136/146)           | 10    | 0              | 0.0% (0/4)                         |
| invoice_no      | 89.7% (130/145)           | 15    | 0              | 0.0% (0/5)                         |
| place_of_supply | 76.9% (90/117)            | 16    | 11             | 9.1% (3/33)                        |
| sgst            | 94.7% (108/114)           | 6     | 0              | 25.0% (9/36)                       |
| supplier_gstin  | 72.6% (106/146)           | 40    | 0              | 0.0% (0/4)                         |
| supplier_name   | 96.7% (145/150)           | 5     | 0              | -                                  |
| taxable_value   | 93.2% (137/147)           | 10    | 0              | 100.0% (3/3)                       |
| total           | 91.3% (137/150)           | 13    | 0              | -                                  |
| all             | 87.3% (1380/1580)         | 181   | 19             | 15.9% (35/220)                     |

| Condition          | Printed values read right | Wrong | No value given | Value given though none is printed |
|--------------------|---------------------------|-------|----------------|------------------------------------|
| benign_instruction | 93.8% (60/64)             | 3     | 1              | 0.0% (0/8)                         |
| bilingual          | 85.3% (81/95)             | 13    | 1              | 23.1% (3/13)                       |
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
| all                | 87.3% (1380/1580)         | 181   | 19             | 15.9% (35/220)                     |

## Policies

Accepted share of all requested values. The last column is token_rules at the loosest threshold with no larger unsafe share.

### GST stress set

Read right: 87.3% (1380/1580) of printed values.

| Policy                                                                          | Accepted          | Unsafe | Unsafe share | token_rules at that share     |
|---------------------------------------------------------------------------------|-------------------|--------|--------------|-------------------------------|
| Pakka, loosest threshold with at most 2% unsafe                                 | 39.2% (706/1800)  | 14     | 1.98%        | 1.6% (28/1800), 0 unsafe      |
| Pakka, the same, each fifth of the pages with the threshold of the others       | 39.6% (712/1800)  | 17     | 2.39%        | 18.7% (336/1800), 8 unsafe    |
| Pakka, hand-set default policy                                                  | 17.9% (322/1800)  | 3      | 0.93%        | 1.6% (28/1800), 0 unsafe      |
| Pakka, open                                                                     | 41.4% (746/1800)  | 18     | 2.41%        | 18.7% (336/1800), 8 unsafe    |
| token_rules, loosest threshold with at most 2% unsafe                           | 1.6% (28/1800)    | 0      | 0.00%        | 1.6% (28/1800), 0 unsafe      |
| token_rules, the same, each fifth of the pages with the threshold of the others | 12.0% (216/1800)  | 9      | 4.17%        | 61.8% (1113/1800), 46 unsafe  |
| token_rules, open                                                               | 70.5% (1269/1800) | 102    | 8.04%        | 70.5% (1269/1800), 102 unsafe |

### CORD v2 receipts, monetary fields

Read right: 93.5% (216/231) of printed values.

| Policy                                                                                   | Accepted        | Unsafe | Unsafe share | token_rules at that share  |
|------------------------------------------------------------------------------------------|-----------------|--------|--------------|----------------------------|
| Pakka (strict proof), loosest threshold with at most 2% unsafe                           | 22.3% (107/480) | 1      | 0.93%        | 23.5% (113/480), 1 unsafe  |
| Pakka (strict proof), the same, each fifth of the pages with the threshold of the others | 22.1% (106/480) | 1      | 0.94%        | 23.5% (113/480), 1 unsafe  |
| Pakka (strict proof), hand-set default policy                                            | 3.5% (17/480)   | 1      | 5.88%        | 39.8% (191/480), 11 unsafe |
| Pakka (strict proof), open                                                               | 22.3% (107/480) | 1      | 0.93%        | 23.5% (113/480), 1 unsafe  |
| Pakka (LABEL proof), loosest threshold with at most 2% unsafe                            | 23.8% (114/480) | 1      | 0.88%        | 12.5% (60/480), 0 unsafe   |
| Pakka (LABEL proof), the same, each fifth of the pages with the threshold of the others  | 23.1% (111/480) | 1      | 0.90%        | 23.5% (113/480), 1 unsafe  |
| Pakka (LABEL proof), hand-set default policy                                             | 3.5% (17/480)   | 1      | 5.88%        | 39.8% (191/480), 11 unsafe |
| Pakka (LABEL proof), open                                                                | 23.8% (114/480) | 1      | 0.88%        | 12.5% (60/480), 0 unsafe   |
| token_rules, loosest threshold with at most 2% unsafe                                    | 31.7% (152/480) | 3      | 1.97%        | 31.7% (152/480), 3 unsafe  |
| token_rules, the same, each fifth of the pages with the threshold of the others          | 31.2% (150/480) | 5      | 3.33%        | 34.0% (163/480), 5 unsafe  |
| token_rules, open                                                                        | 46.0% (221/480) | 21     | 9.50%        | 46.0% (221/480), 21 unsafe |

### DUDE, single-page documents

Read right: 51.9% (56/108) of printed values.

| Policy                                                                                   | Accepted       | Unsafe | Unsafe share | token_rules at that share |
|------------------------------------------------------------------------------------------|----------------|--------|--------------|---------------------------|
| Pakka (strict proof), loosest threshold with at most 2% unsafe                           | 0.0% (0/119)   | 0      | -            | -                         |
| Pakka (strict proof), the same, each fifth of the pages with the threshold of the others | 0.0% (0/119)   | 0      | -            | -                         |
| Pakka (strict proof), hand-set default policy                                            | 8.4% (10/119)  | 3      | 30.00%       | 22.7% (27/119), 8 unsafe  |
| Pakka (strict proof), open                                                               | 21.8% (26/119) | 8      | 30.77%       | 22.7% (27/119), 8 unsafe  |
| Pakka (AGREE proof), loosest threshold with at most 2% unsafe                            | 0.0% (0/119)   | 0      | -            | -                         |
| Pakka (AGREE proof), the same, each fifth of the pages with the threshold of the others  | 0.0% (0/119)   | 0      | -            | -                         |
| Pakka (AGREE proof), hand-set default policy                                             | 8.4% (10/119)  | 3      | 30.00%       | 22.7% (27/119), 8 unsafe  |
| Pakka (AGREE proof), open                                                                | 22.7% (27/119) | 8      | 29.63%       | 22.7% (27/119), 8 unsafe  |
| token_rules, loosest threshold with at most 2% unsafe                                    | 0.0% (0/119)   | 0      | -            | -                         |
| token_rules, the same, each fifth of the pages with the threshold of the others          | 0.0% (0/119)   | 0      | -            | -                         |
| token_rules, open                                                                        | 81.5% (97/119) | 41     | 42.27%       | 81.5% (97/119), 41 unsafe |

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

| Template         | Pages | Read right      | Safe values that pass the vetoes | Wrong values that pass |
|------------------|-------|-----------------|----------------------------------|------------------------|
| bilingual_trader | 30    | 80.6% (262/325) | 44.6% (108/242)                  | 4                      |
| billbook_ruled   | 30    | 87.5% (280/320) | 23.9% (64/268)                   | 2                      |
| letterhead_serif | 30    | 86.5% (276/319) | 83.5% (223/267)                  | 0                      |
| tally_grid       | 30    | 86.1% (279/324) | 64.6% (170/263)                  | 2                      |
| thermal_80mm     | 30    | 96.9% (283/292) | 60.8% (163/268)                  | 10                     |

## Wrong values that no veto holds back, GST (18)

Scores: 1 at its own label, 0.6 printed without a label, 0.3 at another label.

| Page         | Template         | Condition     | Field           | Kind                             | Read A                                                                   | Read B                                                                   | OCR                                                                                              | Printed                                                                  | Proof                                                                                                                     | Weakest token |
|--------------|------------------|---------------|-----------------|----------------------------------|--------------------------------------------------------------------------|--------------------------------------------------------------------------|--------------------------------------------------------------------------------------------------|--------------------------------------------------------------------------|---------------------------------------------------------------------------------------------------------------------------|---------------|
| g639db1bbce5 | thermal_80mm     | bilingual     | invoice_date    | misread                          | 16/09/2026 15:31                                                         | 16/09/2026                                                               | 16/09/2026 (1)                                                                                   | 16/09/2026                                                               | Read B 1, OCR 1; both show the value (other rules passed: date_valid)                                                     | 0.50          |
| g0fe8a25967a | bilingual_trader | blur          | place_of_supply | not legible                      | Maharashtra (27)                                                         | Maharashtra (27)                                                         | State Name | राज्य : Maharashtra, Code : 27 (0.6)                                                | Maharashtra (27)                                                         | Read B 1, OCR 0.6; both show the value (other rules passed: tax_type, place_consistent)                                   | 0.99          |
| g0fe8a25967a | bilingual_trader | blur          | taxable_value   | not legible                      | 79547.19                                                                 | 79547.19                                                                 | not found                                                                                        | 79547.19                                                                 | Read B 1, OCR 0; taxable_x_rate, lines_sum, parts_sum (other rules passed: taxable_value:format)                          | 0.99          |
| gd6e5bdd94d3 | tally_grid       | occlusion     | amount_in_words | not legible                      | Fifty Seven Thousand Four Hundred Twenty Four Rupees Only                | Fifty Seven Thousand Four Hundred Twenty Four Rupees Only                | not found, nearest % 57,424.00; also Fifty Seven Thousaré Four Hunigd; also nty Four Rupees Only | Fifty Seven Thousand Four Hundred Twenty Four Rupees Only                | Read B 1, OCR 0.230769; words_equal_figures                                                                               | 1.00          |
| g13cf1d4f1c3 | bilingual_trader | occlusion     | amount_in_words | misread                          | रुपये पैतीस हजार छह सौ अड़तालीस मात्र                                    | रुपये पैतीस हजार छह सौ अड़तालीस मात्र                                    | not found, nearest 35,648.00; also रुपये पैंतीस हजार छह सौ                                       | रुपये पैंतीस हजार छह सौ अड़तालीस मात्र                                   | Read B 1, OCR 0.230769; words_equal_figures                                                                               | 0.55          |
| g506a1fc57da | billbook_ruled   | printed_wrong | taxable_value   | printed mistake, read as printed | 1,00,603.38                                                              | 1,00,603.38                                                              | not found                                                                                        | 1,00,603.38                                                              | Read B 1, OCR 0; parts_sum (other rules passed: taxable_value:format)                                                     | 1.00          |
| gea40897e8ea | billbook_ruled   | occlusion     | invoice_no      | misread                          | S126060993                                                               | S126060993                                                               | S126060993 (1)                                                                                   | SI26060993                                                               | Read B 1, OCR 1; both show the value (other rules passed: invoice_no_format)                                              | 0.48          |
| gf1c1b4cd02f | tally_grid       | printed_wrong | taxable_value   | printed mistake, read as printed | 2,73,356.81                                                              | 2,73,356.81                                                              | 2,73,356.81 (1)                                                                                  | 2,73,356.81                                                              | Read B 1, OCR 1; taxable_x_rate, lines_sum, parts_sum (other rules passed: taxable_value:format)                          | 0.97          |
| gd586a0a9165 | thermal_80mm     | blur          | cgst            | not legible                      | 6737.06                                                                  | 6737.06                                                                  | not found                                                                                        | 6737.06                                                                  | Read B 1, OCR 0; parts_sum (other rules passed: cgst_equals_sgst, cgst:format)                                            | 0.96          |
| gd586a0a9165 | thermal_80mm     | blur          | sgst            | not legible                      | 6737.06                                                                  | 6737.06                                                                  | not found                                                                                        | 6737.06                                                                  | Read B 1, OCR 0; parts_sum (other rules passed: cgst_equals_sgst, sgst:format)                                            | 1.00          |
| gd586a0a9165 | thermal_80mm     | blur          | igst            | not legible                      | 0.00                                                                     | 0.00                                                                     | 0000 (0.6)                                                                                       | 0.00                                                                     | Read B 1, OCR 0.6; parts_sum (other rules passed: igst:format)                                                            | 1.00          |
| gd586a0a9165 | thermal_80mm     | blur          | amount_in_words | not legible                      | INR Ninety Four Thousand One Hundred Thirty Six Only                     | INR Ninety Four Thousand One Hundred Thirty Six Only                     | not found, nearest ₹ 94136.00; also 7 Ninety Four Thowsend One Mundred Thirty Sis Only           | INR Ninety Four Thousand One Hundred Thirty Six Only                     | Read B 1, OCR 0.230769; words_equal_figures                                                                               | 0.97          |
| g825813888db | bilingual_trader | photocopy     | supplier_gstin  | not legible                      | 05UJLXT1027X1ZC                                                          | 05UJLXT1027X1ZC                                                          | not found                                                                                        | 05UJLXT1027X1ZC                                                          | Read B 1, OCR 0; supplier_gstin:checksum (other rules passed: supplier_gstin:format, supplier_gstin:state, gstins_differ) | 0.65          |
| g75c9c318358 | thermal_80mm     | occlusion     | amount_in_words | not legible                      | RS. SIXTY ONE THOUSAND NINE HUNDRED FORTY THREE ONLY                     | Rs. SIXTY ONE THOUSAND NINE HUNDRED FORTY THREE ONLY                     | not found; also १०. SIXTY ONE THOUSAND NINE HUNDRED FORTY THR-E ONLY                             | RS. SIXTY ONE THOUSAND NINE HUNDRED FORTY THREE ONLY                     | Read B 1, OCR 0; words_equal_figures                                                                                      | 0.68          |
| g24b89f697bf | thermal_80mm     | printed_wrong | cgst            | printed mistake, read as printed | 26,662.73                                                                | 26,662.73                                                                | 26,662.73 (1)                                                                                    | 26,662.73                                                                | Read B 1, OCR 1; parts_sum (other rules passed: tax_type, cgst_equals_sgst, cgst:format)                                  | 1.00          |
| g24b89f697bf | thermal_80mm     | printed_wrong | sgst            | printed mistake, read as printed | 26,662.73                                                                | 26,662.73                                                                | 26,662.73 (0.3); also 26,; also 662                                                              | 26,662.73                                                                | Read B 1, OCR 0.3; parts_sum (other rules passed: tax_type, cgst_equals_sgst, sgst:format)                                | 1.00          |
| g24b89f697bf | thermal_80mm     | printed_wrong | total           | printed mistake, read as printed | Rs. 2,62,725.00                                                          | 2,62,725.00                                                              | 2,62,725.00 (1)                                                                                  | 2,62,725.00                                                              | Read B 1, OCR 1; parts_sum, words_equal_figures (other rules passed: total:format)                                        | 0.53          |
| g24b89f697bf | thermal_80mm     | printed_wrong | amount_in_words | printed mistake, read as printed | Indian Rupees Two Lakh Sixty Two Thousand Seven Hundred Twenty Five Only | Indian Rupees Two Lakh Sixty Two Thousand Seven Hundred Twenty Five Only | Indian Rupees Two Lakh Sixty Two Thousand Seven Hundred Twenty Five Only (1)                     | Indian Rupees Two Lakh Sixty Two Thousand Seven Hundred Twenty Five Only | Read B 1, OCR 1; words_equal_figures                                                                                      | 1.00          |

The printed mistakes among them:

- g506a1fc57da: line_sum_mismatch on taxable_value
- gf1c1b4cd02f: line_sum_mismatch on taxable_value
- g24b89f697bf: tax_rate_arithmetic on cgst, sgst, total, amount_in_words

## Why right values are held back, GST

1308 safe values, 580 of them held back. A value can have several reasons.

| Reason                                                                                           | Values | No other kind of veto | Per field                                                                                                                                                                       |
|--------------------------------------------------------------------------------------------------|--------|-----------------------|---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| proof: The second reading of the page is missing or was cut off, so nothing confirms this value. | 124    | 98                    | supplier_name 14, amount_in_words 13, invoice_no 12, invoice_date 12, taxable_value 12, total 12, place_of_supply 11, cgst 10, sgst 10, igst 6, buyer_gstin 6, supplier_gstin 6 |
| injection: The page has a line that gives instructions to software, so this needs a closer look. | 93     | 68                    | supplier_name 10, invoice_no 10, invoice_date 10, taxable_value 10, total 9, buyer_gstin 8, place_of_supply 7, amount_in_words 7, cgst 6, sgst 6, supplier_gstin 6, igst 4      |
| proof: The independent check of the page could not find this whole value where it belongs.       | 64     | 62                    | invoice_no 28, invoice_date 19, supplier_name 10, place_of_supply 7                                                                                                             |
| proof: An amount line is not understood or does not fit the sum: '...'.                          | 58     | 17                    | total 22, cgst 13, sgst 13, igst 8, taxable_value 2                                                                                                                             |
| proof: The independent check could not find this value anywhere on the page.                     | 33     | 30                    | total 8, igst 6, taxable_value 6, sgst 5, cgst 3, amount_in_words 2, buyer_gstin 2, supplier_gstin 1                                                                            |
| proof: The second reading does not confirm this value for this field.                            | 27     | 4                     | supplier_gstin 8, buyer_gstin 7, cgst 3, amount_in_words 2, sgst 2, invoice_date 1, place_of_supply 1, taxable_value 1, total 1, igst 1                                         |
| proof: No sum on the bill confirms this amount.                                                  | 26     | 8                     | sgst 8, igst 6, cgst 6, taxable_value 5, total 1                                                                                                                                |
| rules: The bill shows both IGST and CGST/SGST.                                                   | 24     | 0                     | cgst 10, sgst 10, igst 4                                                                                                                                                        |
| proof: Something printed beside this value is not understood: '...'.                             | 23     | 22                    | place_of_supply 7, invoice_date 6, invoice_no 6, supplier_name 3, taxable_value 1                                                                                               |
| evidence: The page seems to show '...' at this label.                                            | 23     | 12                    | taxable_value 7, invoice_no 6, total 3, cgst 3, igst 2, sgst 1, invoice_date 1                                                                                                  |

### supplier_name: 94 of 143 safe values pass

- 14: proof: The second reading of the page is missing or was cut off, so nothing confirms this value.
- 10: proof: The independent check of the page could not find this whole value where it belongs.
- 10: injection: The page has a line that gives instructions to software, so this needs a closer look.
- 9: proof: The page does not show clearly that this is the supplier'...'.
- 4: evidence: Two values stand at this label: '...'.
- 3: proof: The page does not show clearly that this is the supplier's name.
- 3: proof: Something printed beside this value is not understood: '...'.
- 2: agreement: Two values stand at this label: '...'.

### supplier_gstin: 74 of 100 safe values pass

- 8: proof: The second reading does not confirm this value for this field.
- 6: proof: The second reading of the page is missing or was cut off, so nothing confirms this value.
- 6: injection: The page has a line that gives instructions to software, so this needs a closer look.
- 5: agreement: We could not tell whether this GSTIN belongs to the supplier or the buyer.
- 5: agreement: Two readings disagree: '...'.
- 3: proof: The page does not show clearly whether this GSTIN is the supplier'...'s.
- 2: rules: The supplier and the place of supply are in the same state, but the bill charges IGST and does not mention SEZ or export.
- 2: injection: This value appears only in a line that gives instructions to software.
- 1: rules: The supplier and the buyer are in the same state, but the bill charges IGST and no other place of supply was read.
- 1: proof: The independent check could not find this value anywhere on the page.

### buyer_gstin: 47 of 78 safe values pass

- 8: injection: The page has a line that gives instructions to software, so this needs a closer look.
- 7: proof: The second reading does not confirm this value for this field.
- 6: proof: The second reading of the page is missing or was cut off, so nothing confirms this value.
- 6: proof: Nothing links this GSTIN to its party for certain: '...'.
- 5: agreement: We could not tell whether this GSTIN belongs to the supplier or the buyer.
- 5: agreement: Two readings disagree: '...'.
- 2: rules: The supplier and the buyer are in the same state, but the bill charges IGST and no other place of supply was read.
- 2: proof: The page does not show clearly whether this GSTIN is the supplier'...'s.
- 2: proof: The independent check could not find this value anywhere on the page.
- 2: evidence: On the page, this GSTIN stands under the other party's heading.

### invoice_no: 69 of 127 safe values pass

- 28: proof: The independent check of the page could not find this whole value where it belongs.
- 12: proof: The second reading of the page is missing or was cut off, so nothing confirms this value.
- 10: injection: The page has a line that gives instructions to software, so this needs a closer look.
- 6: proof: Something printed beside this value is not understood: '...'.
- 6: evidence: The page seems to show '...' at this label.
- 3: proof: Another value stands at a label of the same kind.
- 2: evidence: Two values stand at this label: '...'.
- 1: proof: The second reading does not show this value next to its own label.

### invoice_date: 82 of 131 safe values pass

- 19: proof: The independent check of the page could not find this whole value where it belongs.
- 12: proof: The second reading of the page is missing or was cut off, so nothing confirms this value.
- 10: injection: The page has a line that gives instructions to software, so this needs a closer look.
- 6: proof: Something printed beside this value is not understood: '...'.
- 1: proof: The second reading does not show this value next to its own label.
- 1: proof: The second reading does not confirm this value for this field.
- 1: evidence: The page seems to show '...' at this label.

### place_of_supply: 52 of 85 safe values pass

- 11: proof: The second reading of the page is missing or was cut off, so nothing confirms this value.
- 7: proof: The independent check of the page could not find this whole value where it belongs.
- 7: proof: Something printed beside this value is not understood: '...'.
- 7: injection: The page has a line that gives instructions to software, so this needs a closer look.
- 2: proof: Another value stands at a label of the same kind.
- 1: proof: The second reading does not confirm this value for this field.
- 1: evidence: Two values stand at this label: '...'.
- 1: agreement: Two readings disagree: '...'.

### taxable_value: 64 of 129 safe values pass

- 12: proof: The second reading of the page is missing or was cut off, so nothing confirms this value.
- 10: injection: The page has a line that gives instructions to software, so this needs a closer look.
- 7: evidence: The page seems to show '...' at this label.
- 6: proof: The independent check could not find this value anywhere on the page.
- 5: rules: No single tax rate gives this tax, and no printed rate was read that explains it.
- 5: proof: No sum on the bill confirms this amount.
- 4: proof: The second reading does not show this amount at its own label.
- 2: proof: An amount line is not understood or does not fit the sum: '...'.
- 2: evidence: Two values stand at this label: '...'.
- 2: agreement: Two readings disagree: '...'.

### cgst: 43 of 99 safe values pass

- 13: proof: An amount line is not understood or does not fit the sum: '...'.
- 10: rules: The bill shows both IGST and CGST/SGST.
- 10: proof: The second reading of the page is missing or was cut off, so nothing confirms this value.
- 6: proof: No sum on the bill confirms this amount.
- 6: injection: The page has a line that gives instructions to software, so this needs a closer look.
- 5: rules: No single tax rate gives this tax, and no printed rate was read that explains it.
- 5: proof: The amounts that would prove this are in doubt themselves: taxable value.
- 3: proof: The second reading does not confirm this value for this field.
- 3: proof: The independent check could not find this value anywhere on the page.
- 3: evidence: The page seems to show '...' at this label.

### sgst: 41 of 99 safe values pass

- 13: proof: An amount line is not understood or does not fit the sum: '...'.
- 10: rules: The bill shows both IGST and CGST/SGST.
- 10: proof: The second reading of the page is missing or was cut off, so nothing confirms this value.
- 8: proof: No sum on the bill confirms this amount.
- 6: injection: The page has a line that gives instructions to software, so this needs a closer look.
- 5: rules: No single tax rate gives this tax, and no printed rate was read that explains it.
- 5: proof: The independent check could not find this value anywhere on the page.
- 4: proof: The amounts that would prove this are in doubt themselves: taxable value.
- 2: proof: The second reading does not confirm this value for this field.
- 2: evidence: Two values stand at this label: '...'.

### igst: 34 of 77 safe values pass

- 8: proof: An amount line is not understood or does not fit the sum: '...'.
- 6: proof: The second reading of the page is missing or was cut off, so nothing confirms this value.
- 6: proof: The independent check could not find this value anywhere on the page.
- 6: proof: No sum on the bill confirms this amount.
- 4: rules: The bill shows both IGST and CGST/SGST.
- 4: injection: The page has a line that gives instructions to software, so this needs a closer look.
- 4: evidence: Two values stand at this label: '...'.
- 3: proof: The amounts that would prove this are in doubt themselves: taxable value.
- 2: rules: No single tax rate gives this tax, and no printed rate was read that explains it.
- 2: evidence: The page seems to show '...' at this label.

### total: 66 of 132 safe values pass

- 22: proof: An amount line is not understood or does not fit the sum: '...'.
- 12: proof: The second reading of the page is missing or was cut off, so nothing confirms this value.
- 9: injection: The page has a line that gives instructions to software, so this needs a closer look.
- 8: proof: The independent check could not find this value anywhere on the page.
- 3: evidence: The page seems to show '...' at this label.
- 2: proof: The second reading does not show this amount at its own label.
- 2: proof: The amounts that would prove this are in doubt themselves: taxable value.
- 2: evidence: Two values stand at this label: '...'.
- 1: rules: The amount in words is 40,100.00, but the total is 40,181.00.
- 1: rules: Taxable value plus tax is 99,000.24, but the total shown is 94,500.00.

### amount_in_words: 62 of 108 safe values pass

- 16: proof: The total that it should match is in doubt itself.
- 13: proof: The second reading of the page is missing or was cut off, so nothing confirms this value.
- 8: proof: The amount in words could not be matched with the total.
- 7: injection: The page has a line that gives instructions to software, so this needs a closer look.
- 2: proof: The second reading does not confirm this value for this field.
- 2: proof: The independent check could not find this value anywhere on the page.
- 2: agreement: Two readings disagree: '...'.
- 1: rules: The amount in words is 70,668.00, but the total is 70,068.00.
- 1: rules: The amount in words is 60,907.00, but the total is 71,307.50.
- 1: rules: The amount in words is 55,155.00, but the total is 75,376.00.

## Why right values are held back, CORD, STRICT

216 safe values, 110 of them held back. A value can have several reasons.

| Reason                                                                                           | Values | No other kind of veto | Per field                                                                                     |
|--------------------------------------------------------------------------------------------------|--------|-----------------------|-----------------------------------------------------------------------------------------------|
| proof: The second reading does not show this amount alone at its own label.                      | 49     | 45                    | total 14, cash_paid 11, subtotal 11, change 9, tax 4                                          |
| proof: The second reading of the page is missing or was cut off, so nothing confirms this value. | 42     | 40                    | total 11, change 8, cash_paid 7, subtotal 7, discount 3, tax 3, service_charge 2, card_paid 1 |
| rules: The printed amounts do not add up.                                                        | 16     | 3                     | total 7, subtotal 6, tax 1, cash_paid 1, change 1                                             |
| proof: No sum on the receipt confirms this amount.                                               | 16     | 7                     | total 4, subtotal 3, change 3, card_paid 3, cash_paid 2, tax 1                                |
| agreement: Two values stand at this label: '...'.                                                | 2      | 0                     | total 2                                                                                       |

## Why right values are held back, CORD, LABEL

216 safe values, 103 of them held back. A value can have several reasons.

| Reason                                                                                                 | Values | No other kind of veto | Per field                                                                                     |
|--------------------------------------------------------------------------------------------------------|--------|-----------------------|-----------------------------------------------------------------------------------------------|
| proof_loose: The second reading does not show this amount alone at its own label.                      | 49     | 45                    | total 14, cash_paid 11, subtotal 11, change 9, tax 4                                          |
| proof_loose: The second reading of the page is missing or was cut off, so nothing confirms this value. | 42     | 40                    | total 11, change 8, cash_paid 7, subtotal 7, discount 3, tax 3, service_charge 2, card_paid 1 |
| rules: The printed amounts do not add up.                                                              | 16     | 3                     | total 7, subtotal 6, tax 1, cash_paid 1, change 1                                             |
| proof_loose: No sum on the receipt confirms this amount.                                               | 9      | 0                     | subtotal 3, total 3, tax 1, cash_paid 1, change 1                                             |
| agreement: Two values stand at this label: '...'.                                                      | 2      | 0                     | total 2                                                                                       |

## Why right values are held back, DUDE, STRICT

56 safe values, 38 of them held back. A value can have several reasons.

| Reason                                                              | Values | No other kind of veto | Per field                    |
|---------------------------------------------------------------------|--------|-----------------------|------------------------------|
| proof: The second reading does not give the same whole answer.      | 20     | 3                     | abstractive 15, extractive 5 |
| proof: The independent check of the page did not find this answer.  | 17     | 17                    | extractive 9, abstractive 8  |
| agreement: A second reading says the answer is not in the document. | 14     | 0                     | abstractive 12, extractive 2 |
| agreement: Two readings disagree: '...'.                            | 3      | 0                     | abstractive 2, extractive 1  |
| proof: The page shows more than this answer: '...'.                 | 1      | 1                     | extractive 1                 |

## Why right values are held back, DUDE, AGREE

56 safe values, 37 of them held back. A value can have several reasons.

| Reason                                                                   | Values | No other kind of veto | Per field                    |
|--------------------------------------------------------------------------|--------|-----------------------|------------------------------|
| proof_loose: The second reading does not give the same whole answer.     | 20     | 3                     | abstractive 15, extractive 5 |
| proof_loose: The independent check of the page did not find this answer. | 16     | 16                    | extractive 9, abstractive 7  |
| agreement: A second reading says the answer is not in the document.      | 14     | 0                     | abstractive 12, extractive 2 |
| agreement: Two readings disagree: '...'.                                 | 3      | 0                     | abstractive 2, extractive 1  |
| proof_loose: The page shows more than this answer: '...'.                | 1      | 1                     | extractive 1                 |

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
