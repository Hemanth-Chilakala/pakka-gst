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
2. **Read B (a different way of asking):** an OCR 3.0 prompt or an element parse (tax table to HTML). Must not be a paraphrase of A.
3. **Rules:** GSTIN checksum and format, state code against tax type (CGST+SGST or IGST), CGST = SGST, taxable x rate = tax, lines sum to taxable, parts sum to total, amount in words = figures, valid date.
4. **Witness:** a small independent OCR engine. It never supplies a value; it only says whether Patram's value is visible on the page.
5. **Crop re-read (only for fields in doubt):** locate the field, crop, enlarge, ask Patram again for that field alone.
6. **Belief repair (only for fields in doubt):** search Patram's own top-k alternatives for the most probable string that satisfies the rules. Used only if the crop re-read independently gives the same string. A bill that is *printed* wrong must stay as printed and be flagged, never "corrected".
7. **Trust score:** a small calibrated model over the signals gives P(correct) per field.
8. **Decision:** accept if the score passes a threshold chosen on held-out calibration documents for a target error rate; abstain if Patram abstains or the field is absent; otherwise review. Hard rule failures can never be accepted.

Cost control: steps 5 and 6 run only for doubtful fields. Report Patram calls and tokens per page.

**Prompt injection:** text on the page is data. The model never takes the approve/reject decision, output is schema-bound, crop re-reads exclude the injected text, and instruction-like text raises a page flag. Measure attack success with and without the defence.

## 4. Evaluation

- **Public:** DUDE (has unanswerable questions; its official metrics include AURC and ECE), plus a receipt extraction set (CORD or SROIE). Confirm the licence of each at its source and record it in `docs/DATA.md`. Never train or tune on test splits.
- **Own stress set:** synthetic GST bills. Conditions: clean, blur, skew, photocopy, low-resolution phone photo, stamp or fold over a field, handwriting-style entries, mixed Hindi and English, missing field, printed-wrong (bad checksum or bad arithmetic), prompt injection. Ground truth is *what is printed*, plus whether each field is present and legible.
- **Synthetic identity safety:** GSTINs have a valid checksum but an unassigned PAN holder-type letter (`X` in the 4th PAN position), so none can belong to a real taxpayer. All names and addresses are invented.
- **Splits:** fit / calibrate / test, grouped by source document and by template family. Test templates are never seen in fit or calibrate. The test set is frozen, hashed and scored once per release.
- **Systems compared:** (B0) Patram, accept everything; (B1) Patram with an abstention prompt; (B2) token-probability threshold; (B3) agreement of two reads; (B4) rules only; (Ours) full; plus leave-one-signal-out ablations. Every baseline gets the same calibration data and target.
- **Metrics:** coverage, silent error rate (wrong among accepted), AURC, coverage at 1% and 2% error, whole-bill straight-through rate, attack success rate, accuracy recovered by re-read and repair. 95% intervals by bootstrap over documents.
- **Reproducible:** every model call is cached under a hash of model revision, image bytes, prompt and settings. `python evaluate.py` recomputes every number in the README from the released cache on a laptop; `python evaluate.py --live` re-runs the model.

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
bench/public/         public benchmark loaders and licences                    [D]
evaluate.py, evals/   metrics, baselines, tables, figures                      [D]
app/                  review desk UI                                           [E]
docs/                 write-up, data statement, video script                   [orchestrator]
```

## 6. Contract

```python
class Status(str, Enum): ACCEPT="accept"; REVIEW="review"; ABSTAIN="abstain"

@dataclass
class Token:       text: str; logprob: float; topk: list[tuple[str, float]]
@dataclass
class Generation:  text: str; tokens: list[Token]; prompt_tokens: int; seconds: float; cache_key: str
class Reader(Protocol):
    def generate(self, images: list[Image], prompt: str, *, max_new_tokens: int = 512, topk: int = 5) -> Generation: ...

@dataclass
class FieldResult: name: str; value: str | None; status: Status; trust: float
                   reasons: list[str]; signals: dict[str, float]; box: tuple[int,int,int,int] | None
@dataclass
class DocResult:   doc_id: str; fields: list[FieldResult]; flags: list[str]; calls: int; tokens: int; seconds: float
```

GST fields: `supplier_name, supplier_gstin, buyer_gstin, invoice_no, invoice_date, place_of_supply, taxable_value, cgst, sgst, igst, total, amount_in_words`.

## 7. Working rules for every contributor

- Heavy work (model, OCR, rendering, benchmark downloads) runs on `pakka-vm`, not on the PC. Do not touch any other VM. Do not change billing.
- Never print, log or commit tokens. No personal names, emails or cloud project ids in the repo.
- Long jobs are resumable and run in `tmux`; split independent work so it runs in parallel within the VM's 8 vCPUs.
- Stay inside your own folders. Contract changes go through the orchestrator.
- Report failures as they are.
