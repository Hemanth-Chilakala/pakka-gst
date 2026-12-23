# Handoff B: rules, signals, trust, pipeline, prompts, qa (23 December 2026)

State: gate version 8 is final and measured on the fit split. No answer is missing. The policies have to be fitted again (version 7 files are
refused). It only closes the silent errors of the two re-checks of 23 December; every finding is a test in `tests/test_prints.py` or `tests/test_property.py`.

## New in gate version 8
Right lost / wrong stopped on fit (1,800 values), rule by rule. On fit the same 846 bill fields and 178 receipt fields get a crop as with version 7. On other pages a charge that only an engine shows, or another label, can ask for a few new crops.
| Rule | Where | Price |
|---|---|---|
| Another valid GSTIN in this party's block | `prints.another_gstin` | 0 / 0 |
| A firm that the page shows, but not as the supplier | `prints.not_the_supplier` | 0 / 0 |
| Words against figures, also when the words wrap | `in_print`, `odd_amounts` | 0 / 0 |
| A place label that only Patram sees on a well-read page | `names_the_supply` | 1 / 0 |
| A number without a label of its own in any source | `_speaks_against` | 2 / 2 |
| A date without one | `_speaks_against` | 0 / 3 |
| A piece of a longer number | `prints.longer` | 0 / 0 |
| A charge or discount that only an engine shows, also in whole rupees, counts in every sum | `block.unheard`, `_Sheet.paper` | 0 / 0 |
| A rate, percentage, quantity or another charge is no tax; a zero needs the label of its tax | `evidence._names_a_rate`, `prints.placed` | 0 / 0 |
| Rate before or behind the label, or in its own cell; also when Read A left the tax out | `prints._tax_rates` | 0 / 0 |
| "Invoice Status: CANCELLED", "Cancelled on ..." | `document._CANCELLED` | 0 / 0 |
| "Grand Total (in words)" and other labels of the words | `labels.py` | 0 / 0 |
| "E-Way" above "Bill No", "Previous Doc No" | `labels.opened_above` | 0 / 0 |
| `1,180.00Cr`, `INR Cr` from any engine | `prints.glued` | 0 / 0 |
| A digit in front that every engine shows | `_Sheet.settle` | 0 / 0 |
| A figure inside an account number or product code is not seen | `compare._another` | 0 / 0 |
| A GSTIN that every engine shows alike and otherwise | `_speaks_against` | 0 / 0 |
| A correction of a number, date or name needs Read B | `may_adopt` | 2 corrections fewer |

- **Left out because of its price:** "no repair at all when the crop repeats the first reading" costs 14 right values and 4 right corrections. Instead a crop that repeats
  the first reading stops the repair unless every engine shows the other amount at the label: 0 / 0.
- **Also left out:** "the firm below the GSTIN is the supplier" for letterheads that open with the GSTIN: 11 / 0. So there a printer's name that all of Patram's readings
  take for the supplier passes (`OPEN` in the property test).
- **Known limits.** Two bills with the same date and the same total on one page are not told apart. A GSTIN that is *printed* wrong in a character that the engines
  often confuse (Z and 2) looks like a misreading and is accepted when Patram "corrects" it. A minus behind the figure that only one engine shows is taken for a speck.

## Since gate version 7: what the page prints, whatever Read A says (`pakka/signals/prints.py`)
- **Sources.** `Source` is one frozen record per look at the page: Read B, its lower part, each engine that found words. Corrections live in
  `_Sheet.values`, repairs in `_Sheet.odd`; Read B is never rewritten (`mend` is gone).
- **`_Sheet.confirmed(field)`**: parsed values that Read B shows at the label and an engine shows where they can belong to the field, or that both
  engines show at the label. **`print_checks`** puts them in the place of what Read A said, or left out, and applies the rules: every field of a
  failed rule gets `checks`. It also tests each single printed tax rate, also of the lower part.
- **`placed` / `in_print`**: a figure at the label of another field is no place for this one. It feeds `printed`, `crop_same`, `located`, `nowhere`.
- **`speaks_against`** (block `against`): `Cr` or a currency from one engine, "Revised Total", a place of supply without a label of its own in any source, and `nowhere`
  (engines find at least half of the other values of the page, `WELL_READ`, and not this one).
- These vetoes ask for no crop (`_Sheet.asked`), so the set of model calls is the one of version 6.
- **Repairs**: values come from Read B or the crop only. Two or three fields only when the page prints each new value at its label.
- **Corrections**: never when an engine shows the first reading in a place of its own. Number, date and name need Read B, the crop and an engine.
- **Policy.setup**: the configuration that made the rows, `setup_of(config, engines)`. `Pipeline` drops `certified` and its wording when it runs with
  another one; `DocResult.certified` is also false when an engine did not run on the page (flag `ocr_missing`). `config_from(policy.setup)` gives the
  configuration back; the command line uses it.
- **Odd input**: under `MIN_SIDE` = 64 pixels no question is asked (flag `image_too_small`); without any text in Read B and the engines nothing is
  accepted (flag `no_second_source`).
- **Property test** (`tests/test_property.py`): plain bill and ten attack layouts, every field: another printed value, a printed contradiction, or
  a value that stands nowhere is never accepted by SIGNAL with an open threshold.

## Kept from version 6
- **Two versions.** SIGNAL: `proven` is a feature. GATE: `proof` blocks. `Policy.with_mode("GATE")` makes the strict one out of a fitted SIGNAL policy.
- **Two OCR engines** (`witness=[Tesseract, Rapid]`). Tesseract alone decides turning and crops. A rival counts when both show it, or when one shows
  it surely and none shows ours. `rules` and `agreement` are the plain forms, only for the baselines.
- **Lower part**: when Read B of a bill is cut off, `lower_part(page, 0.35)` is read once more (`READ_B`, `LOWER_TOKENS`). It confirms amounts and
  words, and what it prints can contradict them.
- **Faint print**: `FEATURES["clarity"]` saturates at `FAINT` = 0.25 and has a minimum weight of 2.
- **Receipts**: a payment line with the total's amount, and no change, is proof for the total. New: a minus, another currency, "ribu" and a payment
  by phone (UPI, QRIS, GoPay ...) as cash are vetoes (`not_that`).

## Fit split, gate version 8 (share accepted at 0.31 / 0.5 / 1 / 2% wrong; cross-validated; development numbers, not a result)
| GST, 1,800 values | documents left out | whole templates left out | strict count, 2% (documents / templates) |
|---|---|---|---|
| token_rules (unchanged) | 61.7 / 62.6 / 67.8 / 71.1 | 55.6 / 57.0 / 67.8 / 71.1 | 33.6 / 25.4 |
| GATE | 63.7 / 63.7 / 63.7 / 63.7 | 63.6 / 63.7 / 63.7 / 63.7 | 58.6 / 57.4 |
| SIGNAL | 63.7 / 72.7 / 73.9 / 73.9 | 64.4 / 71.9 / 73.9 / 73.9 | 60.2 / 48.0 |

- SIGNAL at 2%: 75.7 with version 6 (27 wrong), 74.5 with version 7 (18 wrong), 73.9 now (13 wrong). Against version 7 it accepts 5 right and 5 wrong values
  fewer. It now accepts everything without a veto, so its share at 1 and 2% is the same.
- Receipts (480 values): token_rules 13.8 / 13.8 / 24.2 / 32.3, SIGNAL 0.6 / 0.6 / 40.2 / 40.6.
- Corrections on bills: 47, of which 36 wrong to right, 11 empty to right, 0 broken.
- Public attacks (320 per seed; seeds 42, 2026, 7, 31337, 90210; attacked values as sure as right ones or as real errors): GATE 0 and SIGNAL 0
  wrong pages, token_rules 97 to 106 (real) and 151 to 163 (worst). Honest bills there: 97.8 to 99.3% accepted; what is held is a place of supply
  labelled only "State Name & Code", which can be any party's address.
- Seed 31337 found a place of supply taken from the supplier's address. Since then a place of supply needs a label of its own (0 right lost, 4 wrong
  stopped on fit). Seed 90210 was first used after that.
- Price of the vetoes of version 7 on fit (right lost / wrong stopped): stands nowhere on a well-read page 5 / 3, place without a label 0 / 4, GSTIN printed wrong
  alike in both engines 2 / 0, second bill on the page 1 / 2, stricter repairs and corrections 1 / 1, an engine without words has no vote 1 / 0, others 0 / 0.
- Sensitivity of SIGNAL, measured with version 7 (documents left out; one constant changed at a time, about a quarter up and down, `FAINT`, `REACH` and the clarity weight by a factor
  of two): 62.1 to 64.1% at 0.31%, 73.9 to 74.2% (13 wrong) at 1%, 74.3 to 74.8% (17 to 21 wrong) at 2%; now 63.4, 74.1 (13) and 74.5 (18). Tried:
  `FAINT` .125 .5, clarity weight 1 4, `REACH` 7 28, similarity of figures .7 .9, words .45 .65, text .5 .7, closeness .7 .9, `witness_sure` 80 97, `WELL_READ` .25 .75.

## Proof, unchanged since version 5
- Gate: `pakka/trust/proof.py`, `prove(name, Facts) -> Proof(proven, missing)`. Block group `"proof"`, `signals["proven"]` 1 or 0.
- Questions: `blocks["proof"]` (STRICT) and `blocks["proof_loose"]` (AGREE), before and after the crop, key left out when proven. `BLOCK_GROUPS`
  has only "proof". Neither key makes a field doubtful.
- A value is proven only if everything around it is understood (`pakka/signals/closed.py`, `block.py`, `party.py`): the line, the totals block,
  the party block. When a harmless layout loses its proof, extend the grammar in `labels.py`; never add tolerance.
- Page gate (`pakka/signals/document.py`): the page flag `not_a_purchase_bill` (credit or debit note, proforma, quotation, estimate, challan,
  order, receipt, statement, cancelled bill; in a title, a cell "Document Type | Quotation" or a sentence such as "not valid for input tax credit") or `several_documents` sends every field to review. The reason text in each field says why.
- Unknown short text beside a number or date is a rival label (`strangers`). Goods rows, money and addresses are not.
- A value must itself be found on the page by an OCR engine. A rule only adds to that. Without an OCR engine nothing is proven.
- `GATE_VERSION` is 8: older policies are refused, refit them. A policy also carries its `task` and `gate`.
- `Policy.load` refuses a policy file of the full system that was made before the gate.
- `pakka/signals/normalise.py`: a value whose parts contradict each other or cannot exist is never parsed ("86-Telangana" is not 36), so it equals
  nothing else. In free answers the currency, unit, percent sign, minus and decimal point count. An impossible place fails `place_consistent`.
- Crop prompt: null wording for buyer_gstin, cgst, sgst and igst, old wording for the rest. READ_A is unchanged.

## Decisions
- Name, number, date, place: both sources must show the whole value. For a number, date or place, Read B must have it at its own label; for a
  name, either source may identify the seller. Neither source may contradict that. Amounts need their own label in Read B.
- A sum that works only up to rounding proves the last digits only if the OCR engine shows the exact value.
- `TesseractWitness.look()`: one more OCR look at the enlarged part, for number, date and place only. It feeds only the proof.
- A missing proof does NOT trigger a crop re-read, because a Patram crop cannot supply any missing proof.
- A second OCR pass over the whole page was tried and dropped: few gains for twice the time.

## Details since the real fit reads
- Only the first engine decides where crops go and which instruction lines a crop hides.
- `layout.finished_part`: of a transcript that never ended, only the part above the loop counts, and never for sums or words.
- `injection.touched`: an instruction line holds only the fields that it could change. The line itself is no evidence for anything.
- `_Sheet.odd_ones`: a wrong amount of Read A falls alone when the bill closes exactly as Read B shows it. `_Sheet.slipped`: the same for one tax in
  which Read B lost a digit.
- Signal `twins`: look-alike characters at a letter-digit boundary of a number (I/1, O/0, S/5, B/8, Z/2). It lowers the trust and blocks nothing.
- `signals/upright.py`: a page on its side or upside down is turned first (flag `page_turned_90`). Boxes refer to the page as it came in.
  Bills only: receipts and free questions are not turned.
- `_Sheet.mended`: a first reading that cannot be a GSTIN yields to the one of Read B or the crop when that passes the check digit and an engine shows
  exactly it and never the first one. Not when they differ by a doubled character, because all readers drop those.
- A crop reply that is no GSTIN counts as no answer when the first reading is a valid one.
- Place of supply: a city from an address yields to the state that both sources and the crop show at the label.
- `evals/receipts.py` (D's file): item rows as printed, rounding and discount inside the sum, more label words. `evals/tesseract.py` shares the row
  code, so that baseline moves too.

## Older: fit split under gate version 5 (every score accepted)
| Set (values asked) | First run: accepted / unsafe | Now, no crops | Now, with crops, 20 answers missing |
|---|---|---|---|
| Bills (1,800) | 746 / 18 | 959 / 15 | 957 / 14 |
| Receipts (480) | 107 / 1 | 153 / 1 | 144 / 1 |
| Free questions (119) | 26 / 8 | 26 / 8 | 26 / 8 |

- The 14 unsafe bill values: 11 are read as printed but labelled "not legible", 2 are another common spelling of the same Hindi word, 1 is a
  misspelt Hindi amount in words.
- Of 377 right bill values still held: 121 only because Tesseract does not find them, 63 because the transcript never ended, 17 only because the
  crop disagrees.

## Older: fit with printed truth as readings, so no model errors (120 bills)
- Proven: 892 of 1,154 (77%), clean bills 136 of 138. Accepted: 602 by the default policy, 793 when every score is accepted.
- It was 948 before "the value must be on the page". That rule alone costs about 6 points: blurred, phone, photocopied and covered pages where the
  OCR engine sees nothing, even enlarged. Weakest: invoice no 58%, IGST 68%, date 72%.
- Planted wrong values accepted: 0 of 674, by both policies.
- Attack generator, 3 new seeds, 800 attacks and 200 honest bills each: 0 wrong accepts under both policies. Honest fields accepted: 98% with every
  score accepted, 76% by the default policy. What is left is place of supply (about 82%): "State Name & Code" does not say whose state it is.

- Time of the trust layer per fit bill, without model calls and with the OCR words from the cache: 0.47 s (was 1.36 s, on a busy VM). The figures,
  labels and spots of a page are kept in `layout.Page.memo`, and the parsers remember their results. No decision, signal or reason changed.
  Tesseract on a new page takes another 2 to 4 s, plus a second look at some fields.

## Smoke bills with real reads (debugging only, never a result)
- 12 bills. Every score accepted: 75 right, 0 wrong. Default policy: 36 right, 0 wrong.

## For others
- D: `field_value` and `field_matches` count top-level keys only. `look()` adds OCR files to the witness cache, named after the crop's hash, so a
  replay without Tesseract needs them too.
- A: `probe.smoke_calls` builds C0 from `crop_question`, so for the four fields above C0 now equals C1.
- App: show a page notice for the two new flags. Also use `Config.live()`, so that invoice dates are checked against today.

## Next
Refit and certify the policies with gate version 8 (D), with `freeze(..., setup=setup_of(...))`. The app should build its `Config` with
`config_from(policy.setup, today=date.today())`. Nothing is open in `pakka/`.
