# Handoff B: rules, signals, trust, pipeline, prompts, qa (22 December 2026)

State: the third review and the five classes from the attack generator are closed. My own tests pass. Waiting for real fit reads.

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
- `GATE_VERSION` is 4: older policies are refused, refit them. A policy also carries its `task` and `gate`.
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

## Measured on fit (120 bills, printed truth as readings, so no model errors)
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
Retune on the real fit reads. Look first at invoice numbers and dates that lack proof, and at bills whose Read B is cut off by repeated empty rows.
