# Handoff B: rules, signals, trust, pipeline, prompts, qa (22 December 2026)

State: second review, "Proof before trust" (SPEC section 3, step 8). The GST gate works, but the tests are not all updated and the
reviewer's scripts have not been run against it. The QA proof is not started. Work in progress, not ready for another review.

## Done
- Gate: `pakka/trust/proof.py`, `prove(name, Facts) -> Proof(proven, missing)`. Block group `"proof"`, `signals["proven"]`.
- Rules: explicit Add/Less, zero tax with a printed rate, unresolved rules keep all their fields, reverse charge and untaxed bills,
  Hindi number words, numeric paise. `RuleResult.loose` names the fields whose last digits a sum does not settle.
- Signals: GSTIN roles by position, side-by-side headings, third-party roles, signs and foreign currency, spaced ids, titles are not names,
  Hindi names, narrower injection patterns, neighbouring lines masked, top-level JSON keys only, finite probabilities.
- Pipeline: `Config.live(today=None)` for the app, adoption against raw OCR text. `certify` rejects bad bets and unequal plans.

## Decisions
- Name, number, date, place: both sources must show the whole value. For a number, date or place, Read B must have it at its own label; for a
  name, either source may identify the seller. Neither source may contradict that.
- A sum that works only up to rounding proves the last digits only if the OCR engine shows the exact value.
- New `TesseractWitness.look()`: one more OCR look at the enlarged part, for number, date and place only. It feeds only the proof.
- A missing proof does NOT trigger a crop re-read, because a Patram crop cannot supply any missing proof. `doubtful` ignores it.
- A mixed-rate bill with two or more item lines and no printed rate is not blocked by the rate rule. The other proofs still apply.
- A second OCR pass over the whole page was tried and dropped: few gains for twice the time.

## Measured on fit (120 bills, printed truth as readings, so no model errors)
- Proven: 965 of 1,154 (84%), clean bills 134 of 138. Default policy accepts 584.
- Planted wrong values: 0 of 652 accepted, even by a policy that accepts every score.
- Proven, all bills: name 90%, supplier GSTIN 92%, buyer GSTIN 91%, invoice no 47%, date 67%, place 85%, taxable 95%, CGST 89%, SGST 88%,
  IGST 87%, total 87%, words 92%. Below 80% on clean bills: only invoice no, 10 of 13. Main cause: the OCR engine misreads the characters.

## Failing tests (last run: 307 pass, 10 fail (the WIP commit message says "of 270", which is wrong); the reader, eval and app tests were not run on this code)
- Expect the old rules, so change the test: test_rules_engine `test_reverse_charge_must_be_stated`; test_signals `test_json_positions`,
  `test_top_level_keys_win_over_nested_ones`.
- Probably a lone total with no sum or words, not yet confirmed one by one: test_pipeline `test_malformed_truncated_and_missing_output`;
  test_review_findings `..caught_by_any_one_of_three[page]`, `test_a_doubtful_witness_..`, `test_a_crop_answer_the_page_does_not_show_..`,
  `test_an_honest_field_next_to_a_masked_instruction_..`, `test_a_rupee_sign_explains_an_extra_digit`.
- Look at the code first: test_review_findings `test_right_values_pass_the_vetoes[composition without tax]`. A correct bill may be blocked.

## Left, in order
1. Fix or update the 10 tests above.
2. Run the second reviewer's new.py, more.py, fitted.py and the first reviewer's repro.py. Every reported wrong accept must be closed under the
   default, the fitted and an accept-everything policy. Harmless notes ("User: Admin", "RCM: Yes", postal text) must not cost a review.
3. Add regression tests for the gate per field type and for each finding of the second review.
4. `pakka/qa.py`: `blocks["proof"]` = missing under STRICT, `blocks["proof_loose"]` = missing under AGREE, before and after the crop, key left out
   when proven. `BLOCK_GROUPS` keeps only "proof". Neither key may make a field doubtful (`bool(before.blocks)` does today). Follow docs/DATA.md. A
   partial name does not answer a full-name question; several answers in the JSON mean no proof; the answer type comes from a documented rule.
5. Run all tests, also the eval and reader tests, and `without("proof")`. Measure fit again, then report.
6. Later: retune on real fit reads.

## For others
- D: `field_value` and `field_matches` count top-level keys only. `look()` adds OCR files to the witness cache, named after the crop's hash, so a
  replay without Tesseract needs them too. The evals writer and report wording from the review are D's.
- App: use `Config.live()`, so that invoice dates are checked against today.

## Exact next step
Run `test_right_values_pass_the_vetoes[composition without tax]` and print the blocks of the failing field; start in `parts_sum` (`untaxed`).
