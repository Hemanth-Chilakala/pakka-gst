# Handoff B: rules, signals, trust, pipeline, prompts, qa (23 December 2026)

State: the fault classes of the real fit reads are worked through. My tests pass. Waiting for 20 crop answers and the second OCR engine.

## How it works now
- Gate: `pakka/trust/proof.py`, `prove(name, Facts) -> Proof(proven, missing)`. Block group `"proof"`, `signals["proven"]` 1 or 0.
- Questions: `blocks["proof"]` (STRICT) and `blocks["proof_loose"]` (AGREE), before and after the crop, key left out when proven. `BLOCK_GROUPS`
  has only "proof". Neither key makes a field doubtful.
- A value is proven only if everything around it is understood (`pakka/signals/closed.py`, `block.py`, `party.py`): the line, the totals block,
  the party block. When a harmless layout loses its proof, extend the grammar in `labels.py`; never add tolerance.
- Page gate (`pakka/signals/document.py`): the page flag `not_a_purchase_bill` (credit or debit note, proforma, quotation, estimate, challan,
  order, receipt, statement, cancelled bill; in a title, a cell "Document Type | Quotation" or a sentence such as "not valid for input tax credit") or `several_documents` sends every field to review. The reason text in each field says why.
- Unknown short text beside a number or date is a rival label (`strangers`). Goods rows, money and addresses are not.
- A value must itself be found on the page by the OCR engine. A rule only adds to that. Without an OCR engine nothing is proven.
- `GATE_VERSION` is 5: older policies are refused, refit them. A policy also carries its `task` and `gate`.
- `Policy.load` refuses a policy file of the full system that was made before the gate.
- `pakka/signals/normalise.py`: a value whose parts contradict each other or cannot exist is never parsed ("86-Telangana" is not 36), so it equals
  nothing else. In free answers the currency, unit, percent sign, minus and decimal point count. An impossible place fails `place_consistent`.
- Crop prompt: null wording for buyer_gstin, cgst, sgst and igst, old wording for the rest. READ_A and READ_B are unchanged.

## Decisions
- Name, number, date, place: both sources must show the whole value. For a number, date or place, Read B must have it at its own label; for a
  name, either source may identify the seller. Neither source may contradict that. Amounts need their own label in Read B.
- A sum that works only up to rounding proves the last digits only if the OCR engine shows the exact value.
- `TesseractWitness.look()`: one more OCR look at the enlarged part, for number, date and place only. It feeds only the proof.
- A missing proof does NOT trigger a crop re-read, because a Patram crop cannot supply any missing proof.
- A second OCR pass over the whole page was tried and dropped: few gains for twice the time.

## New since the real fit reads
- `Pipeline(reader, witness=one or a list)`. A value is there when one engine shows it whole. Another engine's sure, different value at the same
  place blocks. Only the first engine decides where crops go and which instruction lines a crop hides.
- `layout.finished_part`: of a transcript that never ended, only the part above the loop counts, and never for sums or words.
- `injection.touched`: an instruction line holds only the fields that it could change. The line itself is no evidence for anything.
- `_Sheet.odd_ones`: a wrong amount of Read A falls alone when the bill closes exactly as Read B shows it. `_Sheet.slipped`: the same for one tax in
  which Read B lost a digit.
- Signal `twins`: look-alike characters at a letter-digit boundary of a number (I/1, O/0, S/5, B/8, Z/2). It lowers the trust and blocks nothing.
- `signals/upright.py`: a page on its side or upside down is turned first (flag `page_turned_90`). Boxes refer to the page as it came in.
  Bills only: receipts and free questions are not turned.
- `_Sheet.mended`: a first reading that cannot be a GSTIN yields to the crop's GSTIN when that one passes the check digit and the OCR engine shows
  exactly it and never the first one. Not when they differ by a doubled character, because all readers drop those.
- A crop reply that is no GSTIN counts as no answer when the first reading is a valid one.
- Place of supply: a city from an address yields to the state that both sources and the crop show at the label.
- `evals/receipts.py` (D's file): item rows as printed, rounding and discount inside the sum, more label words. `evals/tesseract.py` shares the row
  code, so that baseline moves too.

## Fit split with the real reads (every score accepted; development numbers, not a result)
| Set (values asked) | First run: accepted / unsafe | Now, no crops | Now, with crops, 20 answers missing |
|---|---|---|---|
| Bills (1,800) | 746 / 18 | 959 / 15 | 957 / 14 |
| Receipts (480) | 107 / 1 | 153 / 1 | 144 / 1 |
| Free questions (119) | 26 / 8 | 26 / 8 | 26 / 8 |

- The 14 unsafe bill values: 11 are read as printed but labelled "not legible", 2 are another common spelling of the same Hindi word, 1 is a
  misspelt Hindi amount in words.
- Of 377 right bill values still held: 121 only because Tesseract does not find them, 63 because the transcript never ended, 17 only because the
  crop disagrees.
- The 20 missing crops are queued on the VM in `~/work/B/queue_crops2`.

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
Answer the 20 crops, refit the policies (gate 5), and measure with the second OCR engine.
