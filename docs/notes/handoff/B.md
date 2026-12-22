# Handoff B: rules, signals, trust, pipeline, prompts, qa (22 December 2026)

State: the second review is closed, for bills and for questions. All my tests pass. Waiting for real fit reads.

## How it works now
- Gate: `pakka/trust/proof.py`, `prove(name, Facts) -> Proof(proven, missing)`. Block group `"proof"`, `signals["proven"]` 1 or 0.
- Questions: `blocks["proof"]` (STRICT) and `blocks["proof_loose"]` (AGREE), before and after the crop, key left out when proven. `BLOCK_GROUPS`
  has only "proof". Neither key makes a field doubtful.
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
- Proven: 948 of 1,154 (82%), clean bills 134 of 138. Default policy accepts 592. Planted wrong values accepted: 0 of 674, by the default policy and by one that accepts every score.
- Proven, all bills: name 90%, supplier GSTIN 92%, buyer GSTIN 91%, invoice no 51%, date 67%, place 79%, taxable 95%, CGST 86%, SGST 84%,
  IGST 87%, total 78%, words 92%. Below 80% on clean bills: only invoice no, 10 of 13. Main cause: the OCR engine misreads the characters.

## Smoke bills with real reads (debugging only, never a result)
- 10 of 12 bills have both page reads. No crop key matches: the prompt probe cut its crops around the truth boxes, the pipeline aims by OCR words.
- Without crops: 38 right accepted, 0 wrong accepted, 62 right and 7 wrong sent to review, 12 correct abstentions, 1 wrong abstention.

## For others
- D: `field_value` and `field_matches` count top-level keys only. `look()` adds OCR files to the witness cache, named after the crop's hash, so a
  replay without Tesseract needs them too.
- A: `probe.smoke_calls` builds C0 from `crop_question`, so for the four fields above C0 now equals C1.
- App: use `Config.live()`, so that invoice dates are checked against today.

## Next
Retune on the real fit reads. Look first at invoice numbers and dates that lack proof, and at bills whose Read B is cut off by repeated empty rows.
