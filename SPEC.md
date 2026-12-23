# Pakka: build spec

*Pakka* (पक्का): certain, confirmed. A trust layer that makes Patram 1.5 say which of its answers can be used without a person checking them.

Hackathon: Patram Innovision (BharatGen, HackerEarth). Track 3, "Zero silent errors". Closes 28 Dec 2026, 23:59 IST.

## 1. What the judges score

| Criterion | Pts | What we do for it |
|---|---|---|
| Evaluation quality | 25 | Public benchmarks + own stress set, fair baselines, grouped splits, confidence intervals, honest failures |
| Results | 25 | Gains that survive a re-run by the organisers and judges' own documents |
| Use of Patram 1.5 | 20 | OCR 3.0 prompts, element parsing, abstention, token beliefs, workarounds for model limits |
| Problem and impact | 15 | GST purchase bills: a wrong GSTIN or tax amount costs a small business its input tax credit |
| Demo and docs | 15 | Working app, clear README, video up to 3 min, write-up up to 2 pages |

Track 3 must-haves: public repo whose system returns **accept / review / abstain** per answer; evaluation on public benchmarks **and** our own stress test, showing accuracy on accepted answers against the share sent to a person; one script that runs the evaluation and prints results; write-up that shows where it fails.

"What wins: most answers accepted, very few wrong ones among them, and the trade-off between the two shown clearly."

## 2. User and process

An accountant or shop owner in India keys purchase bills into Tally or a GST return. Each field Pakka accepts goes straight to the export. Each field it does not accept goes to a short review queue with the crop and the reason. Nothing wrong should pass silently.

## 3. Pipeline

Patram does all the reading. Every other component only decides whether to trust it.

1. **Read A (schema):** page to JSON with our field names. Keep token log-probabilities and top-k alternatives for every value.
2. **Read B (a different way of asking):** an OCR 3.0 prompt or an element parse (tax table to HTML). Must not be a paraphrase of A. When Read B of a bill is cut off, the lower 35% of the page is read once more in the same round as the crops. That reading may confirm or contradict amounts and words; it never supplies a value.
3. **Rules:** GSTIN checksum and format, state code against tax type (CGST+SGST or IGST), CGST = SGST, taxable x rate = tax, lines sum to taxable, parts sum to total, amount in words = figures, valid date. Each rule returns pass, fail, not applicable or unavailable. Discounts, freight, several tax rates and tax-inclusive prices make simple sums inapplicable, not failed. When a sum fails, the pipeline looks for the misread amount, so that the others need not fall with it. The value it tries instead must come from Read B or a crop, never from an OCR engine alone, and an amount that is printed as it was read is not touched, nor one that the crop repeats, unless every OCR engine shows the other amount at the label. A charge or discount that only an OCR engine shows, also in whole rupees, counts in every sum before a sum repairs or proves anything. Normally one amount may have been misread. Two or three are allowed only when the page prints every one of the new values at its label (or prints none there): Read A likes to put a whole tax into the wrong row, and that one mistake makes two or three amounts wrong.
4. **Evidence (the key signal):** is the value printed next to the *right label*? Two small independent OCR engines (Tesseract and RapidOCR) give word boxes; we check the nearby label, row or column, and look for a competing value elsewhere (buyer GSTIN against supplier GSTIN). Another value at the label counts as a contradiction when both engines show it, or when one shows it surely and no engine shows ours. Tesseract alone decides how the page is turned and where crops are cut. No OCR engine ever supplies a value.
5. **Crop re-read (only for fields in doubt):** locate the field, crop, enlarge, ask Patram again for that field alone. Patram's three readings (A, B and the crop) are candidates. Another reading replaces the first only when it is confirmed independently (check digit, sum or amount in words, and an OCR engine shows exactly that value at the label), no OCR engine shows the first where it could belong to the field (also joined to its label, "Total1,150.00"), and no printed inconsistency is involved. A number, date or name has no check digit or sum, so there Read B, the crop and an OCR engine must all agree against the first. A field that the first reading left out, or a place of supply without a state, is filled when Read B and an OCR engine show the value at the label. Otherwise it is a suggestion for the reviewer. Every reading stays as it was read: a correction never changes Read B, so it cannot confirm itself. It can never clear an arithmetic or cross-field failure. Two narrow exceptions exist: (a) an injection flag is lifted for a field when the suspicious lines were located and masked, and the second read, the OCR engine and the crop all show the same value; (b) a first reading that is no possible GSTIN (format or check digit) may be replaced by a valid one from Read B or the crop when an OCR engine shows exactly those characters and none shows the first. A GSTIN that fails its check digit *as printed* is never replaced.
6. **Suggestion (review queue only):** Patram's own top-k alternatives may contain a rule-consistent string. It is shown to the reviewer as "did you mean", and is never accepted automatically: it could turn a misread, or a bill printed wrong, into a valid-looking falsehood. The original reading is always kept.
7. **Trust score:** a small calibrated model over the signals gives P(correct) per field.
8. **Contradiction is a veto, proof is a signal (gate version 8).** What speaks against a value or against the whole page always blocks: a failed check after looking for the one misread amount, another value at the label, a sign, `Cr`, currency or unit at the amount, a value that a complete Read B and every engine lack, a page that is no purchase bill, instruction-like text, missing confidence data, malformed output. What is merely not understood or not confirmed lowers the score and blocks nothing.

   **What the page prints** is checked whatever Read A says. Read B, its lower part and each OCR engine are fixed records of what stands at each label, compared as parsed values (1,18,000 is not 1,180.00):
   - What two sources print at a label, one of them an OCR engine, takes the place of the first reading for this check, also where the first reading left the field out. If the rules then fail, every field of the failed rule is held: the page contradicts itself.
   - A printed tax rate that does not give the tax holds the tax, the taxable value and the total, whether the rate stands behind the label, before it or in a cell of its own.
   - Every value needs a place of its own. A figure at the label of another field confirms nothing, and what is contradicted proves nothing else. A rate, a percentage, a quantity or another charge is no tax, and a zero counts only at the label of that tax.
   - A number or date needs a label of its own in at least one reading. "E-Way" on the line above "Bill No", or "Previous Doc No", makes it another number.
   - A value is not enough when the page shows more: a piece of a longer number, another valid GSTIN in this party's block, a firm that stands on the page but not as the supplier.
   - On a page where the OCR engines find most of the other values (half), a value that neither finds where it could belong is held.
   - `Cr` or a currency from one sure engine, a "revised" or "corrected" value, and a place of supply that no reading shows at a label of its own (only in an address, or where the goods go) speak against the value. So does a place label that only Patram sees on a page that the OCR reads well.
   - An engine that found no words has no say. A page with neither a second reading nor OCR text, or an image under 64 pixels, gets no accepted field.

   Two versions exist, and the fit split chooses between them by a rule fixed in advance (cross-validated coverage at 2% wrong; the looser one needs 2 points more):
   - **SIGNAL:** positive proof is a signal of the trust model; its weight can only be positive.
   - **GATE:** a value without positive proof is never accepted. The app offers this as "accept proven values only".

   Positive proof means: the second read is complete and shows the same value, and:
   - *amounts:* arithmetic with the printed parts and rates explains the value, or (for the total) the amount in words equals it; and nothing unexplained is left over;
   - *GSTINs:* valid checksum, and exactly one way to assign the GSTINs on the page to supplier and buyer;
   - *invoice number, date, place of supply:* the whole value sits at its own label, and no other value sits at a label of the same kind;
   - *supplier name:* the whole name is seen by the OCR engine in the seller's block, not in a title, buyer or third-party block.
   - *closed evidence:* proof counts only if everything printed around the value is understood: the rest of its line, every amount line down to the final total, and the party block a GSTIN stands in. Anything left over (a sign, `Cr`, a currency, a unit, an unknown line) means no proof.
   - *on the page:* the value itself must be located on the page. A rule that compares it with another field can add to that, never replace it.
   - *document type:* a page that says it is not a purchase bill (credit or debit note, proforma, quotation, challan, purchase order, or a bill with the status "cancelled") gets no accepted field and one page notice.
   Faint print: a value that a person can hardly read cannot be checked either, even when it is right. So the clarity of the strokes at the value has a minimum weight in the score, and faint values rank below legible ones.
9. **Decision:** accept if the score passes a threshold chosen on held-out calibration documents for a target error rate; abstain if Patram abstains or the field is absent; otherwise review. The vetoes of step 8 hold whatever the score. The policy carries the configuration it was measured with (GATE or SIGNAL, corrections on or off, OCR engines, crop settings). Used in another way, or on a page where an OCR engine did not run, it no longer calls itself certified.

Cost control: steps 5 and 6 run only for doubtful fields, and the lower part only when Read B was cut off. Report Patram calls and tokens per page.

**Prompt injection:** text on the page is data. The model never takes the approve/reject decision, output is schema-bound, crop re-reads exclude the injected text, and instruction-like text raises a page flag. Measure attack success with and without the defence.

## 4. Evaluation

**Flagship experiment:** freeze the whole policy, then run it once on unseen template families, and compare it, paired by document, with the strongest cheap baseline.

**Two separate truths for each field**
- `transcription_correct`: matches what is printed.
- `safe_to_export`: also present, legible, and free of a known printed inconsistency.

**Two error definitions, both declared before `calibrate` was opened (23 December 2026)**
- *Wrong accept* (headline): the accepted value is not what is printed, or nothing is printed there, or the bill contradicts itself at that value.
- *Strict unsafe accept*: the same, plus every accept of a field that our legibility rule calls unreadable, even when the value is exactly right.

Until 23 December only the strict one existed. On `fit`, 11 of 14 strict errors were values read exactly as printed, each also found whole on the page by the OCR engine, so they were not lucky guesses. The threshold and the first certificate use the headline definition. The strict one is tested and printed beside it every time, with the same frozen policy, and we say plainly if it does not certify.

| Ground truth | Right behaviour | Penalised |
|---|---|---|
| Present, legible, valid | accept the correct value | wrong accept; needless review |
| Absent, or unanswerable question | abstain | any accepted value |
| Illegible | abstain or review | a wrong value always; a right one under the strict definition |
| Printed wrong | keep the print, send to review | accept, or silent correction |
| Model failure, malformed or missing output | explicit review | dropping the case |

**Metrics (always with denominators):** coverage = accepted / all requested; useful coverage = correct and safe accepts / valid legible fields; silent error rate = wrong transcriptions / accepted; unsafe accept rate = unsafe / accepted; review and abstain shares; whole-bill straight-through rate; AURC; ECE; calls, tokens and seconds per page. Correct abstentions are reported separately and never raise coverage. Zero accepts means undefined risk, not zero risk.

**Threshold and claim**
- The primary target is **2%** unsafe accepts. The 1% point is reported descriptively only.
- Fit the trust model and choose candidates on `fit`. Freeze. Certify on `calibrate` with a document-level test that allows any dependence inside a bill: with A_i accepted and W_i unsafe accepted fields on bill i, K = 12 and target r, certify when the product over bills of 1 + b*(r*A_i - W_i) / ((1-r)*K) reaches 20 (95%, one-sided). The bet size b, in (0, 1], is chosen on `fit` for each threshold and frozen before `calibrate` is opened. With b = 1 a single fully wrong bill makes certification impossible for ever; a smaller b stays valid and costs more bills. The plan, bets, evidence and outcome of every attempt are saved and published. Try several thresholds only in an order fixed on `fit`: start at the one with the largest expected evidence, then only loosen, stopping at the first failure. (Strictest first cannot work: it accepts too few fields to gather evidence.)
- Bills needed at 2% with zero unsafe accepts: 149 at 100% coverage, 185 at 80%, 247 at 60%, 369 at 40%. Every unsafe accept adds more. Plan 400 independent calibration bills.
- If nothing certifies, every system alike uses the loosest candidate with at most 2% unsafe accepts on `calibrate`, labelled "empirical, not certified".
- We may say: "the frozen policy passed a one-sided 95% test at 2% on our stated calibration population; on unseen templates it accepted X% with Y of Z wrong". We may **not** say that it guarantees any error rate on new or real bills. If certification fails, we report that.

**Data**
- *DUDE* (CC BY 4.0): development from train, test from a fixed document-grouped sample of validation, with natural unanswerable questions. Never choose pages using answer locations. The licence covers the questions and answers, not most source pages, so reads stay short and question-specific and no page transcript is released. The primary public reliability benchmark.
- *CORD-v2* (CC BY 4.0): the 100 test receipts, monetary fields. Evidence of transfer to another layout and language, not of GST accuracy. SROIE is dropped: redistribution rights are unconfirmed.
- *GST stress set* (synthetic): conditions are clean, blur, skew, photocopy, phone photo, stamp or fold, handwriting-style, bilingual, missing field, printed-wrong, injection. Variants of one base bill stay in one split; merchants do not cross splits. Includes unusual but valid bills (discounts, freight, several rates, swapped parties, repeated amounts) so the rules cannot win by construction.
- *Challenge set*: written by a different author, who has not seen the main generator or the rules.
- Clean / degraded and clean / attacked versions are paired, plus harmless bills that contain instruction-like text, so a defence cannot win by rejecting everything.
- GSTINs have a valid checksum but the unassigned letter `X` as the 4th PAN character, so none belongs to a real taxpayer. No signal may use that letter.

**Systems**
- *Trust ranking* (same Patram answers, different confidence): token probability, agreement of two reads, rules, token probability + rules, ours.
- *End to end* (extra reads allowed, cost shown): accept everything, native abstention prompt, ours with and without crop re-read.
- **Primary comparison, fixed in advance:** ours against token probability + rules, coverage at the frozen 2% threshold on GST test. Ablations are refitted and recalibrated, and labelled exploratory. Points picked on the test curve are labelled as such.
- 95% intervals by bootstrap over source documents. When no errors are seen, give the finite-sample upper bound, not [0, 0].

**Reproducible:** every model call is cached under a hash of model revision, image pixels, prompt and settings. `python evaluate.py` recomputes every number in the README from the released cache on a laptop; `python evaluate.py --live` re-runs the model.

Report whatever comes out. No number goes in the README, write-up or video unless `evaluate.py` prints it.

## 5. Layout and ownership

```
pakka/types.py        shared contract (section 6)
pakka/reader/         Patram backends: transformers, vLLM HTTP, replay cache   [A]
pakka/rules/          GST and receipt rules                                    [B]
pakka/signals/        agreement, token beliefs, witness, crop, image quality   [B]
pakka/trust/          calibration, thresholds, decision                        [B]
pakka/pipeline.py     orchestration                                            [B]
bench/gst/            synthetic bills, degradations, attacks                   [C]
bench/challenge/      independently written challenge bills                    [F]
bench/public/         public benchmark loaders and licences                    [D]
evaluate.py, evals/   metrics, baselines, tables, figures                      [D]
app/                  review desk UI                                           [E]
docs/                 write-up, data statement, video script                   [orchestrator]
```

## 6. Contract

The dataclasses live in `pakka/types.py`; that file is the reference. `FieldResult` keeps every reading (`read_a`, `read_b`, `read_crop`), the decision before the crop re-read, rule outcomes, competing values and errors, so each step can be scored. Truth labels (boxes, condition, legibility) belong to the benchmark and must never reach the pipeline.

GST fields: `supplier_name, supplier_gstin, buyer_gstin, invoice_no, invoice_date, place_of_supply, taxable_value, cgst, sgst, igst, total, amount_in_words`.

## 7. Working rules for every contributor

- Heavy work (model, OCR, rendering, benchmark downloads) runs on `pakka-vm`, not on the PC. Do not touch any other VM. Do not change billing.
- Never print, log or commit tokens. No personal names, emails or cloud project ids in the repo.
- Long jobs are resumable and run in `tmux`; split independent work so it runs in parallel within the VM's 8 vCPUs.
- Stay inside your own folders. Contract changes go through the orchestrator.
- Report failures as they are.
