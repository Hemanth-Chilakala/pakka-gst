# Pakka

*Pakka* (पक्का) means certain, confirmed.

Pakka reads an Indian GST purchase bill with the open model Patram 1.5 7B and marks each of 12 fields **accept**, **review** or **abstain**.
An accepted value goes straight to the export. A doubtful one goes to a person, with the reason and the piece of the page it came from.

Entry for the Patram Innovision Hackathon by BharatGen, Track 3 "Zero silent errors" (the name of the track, not a claim of ours).

> **Status, 23 December 2026:** the final test has not been run. Every final number below is a marked place, `[[RESULT: ...]]`. `[[PENDING: ...]]` marks other things that are still missing.

![The review desk: the bill on the left, the field that needs a look on the right](app/screenshots/review_math_1280.png)

*The review desk. The total does not follow from the amounts above it, so it waits for a person. The screenshots show hand-prepared sample data, as the banner says.
More: [inbox](app/screenshots/inbox_1280.png), [hidden instruction](app/screenshots/review_flag_1280.png), [readings of a field](app/screenshots/review_provenance_1280.png), [phone](app/screenshots/review_390.png).*

**In short:** [2-page write-up](docs/Pakka_writeup.pdf) · video: [[PENDING: video link]] · [full design](SPEC.md) · [data and judging rules](docs/DATA.md) · [everything we disclose](docs/notes/disclosures.md)

## Why

To claim back the GST paid on purchases, a business needs the right details from each purchase bill. Under [Rule 36(2) of the CGST Rules](https://cbic-gst.gov.in/pdf/01062021-CGST-Rules-2017-Part-A-Rules.pdf)
(text of June 2021), a bill that lacks some details can still support the claim if it shows the tax charged, the description, the total value, the GSTINs of supplier and buyer and, between states, the place of supply.
Pakka reads all of these except the description. A model that is usually right does not help much if nobody knows when it is wrong: someone must still check every value.

## Quick start on a laptop, without the model

Python 3.12. No GPU, no PyTorch, about 230 MB of packages.

```bash
git clone [[PENDING: repository URL]] pakka
cd pakka
python3.12 -m venv .venv               # Windows: py -3.12 -m venv .venv
source .venv/bin/activate              # Windows PowerShell: .venv\Scripts\Activate.ps1 (blocked? see docs/INSTALL.md)
pip install -r requirements.txt
```

**Open the review desk** with 12 stored bills, then go to <http://127.0.0.1:8765>:

```bash
python -m app --demo --port 8765
```

**Run the evaluation** from the stored answers of Patram. One command recomputes every table and figure and prints them:

```bash
python evaluate.py
```

It writes `results/results.md`, one JSON file per benchmark, and the figures. It stops with an error, not with a number, if a stored answer, a test set, a prompt, a setting or the code is not
the one that was frozen. [[PENDING: where the stored answers (`cache/`) come from, if they are not in the repository]]

`python evaluate.py --quick` tries the same code on made-up data. Its numbers are not results.

## Read your own bill with Patram

You need a CUDA GPU with 20 GB or more, access to the [model on Hugging Face](https://huggingface.co/bharatgenai/Patram1.5-7B) (you must log in and accept its terms; about 15 GB), Tesseract with English and Hindi, and the RapidOCR models.
[docs/INSTALL.md](docs/INSTALL.md) has every step for Linux and Windows. In short, on Linux:

```bash
sudo apt-get install -y tesseract-ocr tesseract-ocr-hin libgl1 libglib2.0-0
pip install -r requirements-gpu.txt
python -m pakka.signals.download_rapid_models                      # 40 MB, checked by hash
huggingface-cli login
huggingface-cli download bharatgenai/Patram1.5-7B --local-dir weights
```

In the browser (images and PDF):

```bash
python -m app --model weights --device cuda --dtype fp16 --policy results/policies/gst_ours.json --plan evals/frozen_plan.json
```

On the command line (one image, result as JSON):

```bash
python -m pakka.pipeline my_bill.jpg --model weights --device cuda --policy results/policies/gst_ours.json --cache local/my_bills
```

Without `--policy`, Pakka uses hand-set weights that were never measured, and says so. Bills stay on your machine: the app listens on `127.0.0.1` only. What the model reads on them is kept in `local/`, which git ignores; keep it out of `cache/`, which holds the released answers.
Pakka is built for single-page GST purchase bills in English or in Hindi and English. On another kind of document, such as a quotation or a credit note, it should hold every field.

## How a decision is made

Patram does all the reading. Everything else only decides whether to trust it.

1. **Read twice.** Patram reads the page as JSON with our field names, then again as plain page text. The two questions are different on purpose: in our prompt tests, similar prompts repeated the same misreading.
2. **Check with rules.** GSTIN check digit, state against type of tax, rate × taxable value = tax, parts = total, words = figures, a valid date.
3. **Ask two witnesses.** Two small OCR engines, Tesseract and RapidOCR, look for the value beside the right label. They confirm or contradict. They never supply a value.
4. **Look closer.** A doubtful field is cut out, enlarged and read again by Patram.
5. **Decide.** A contradiction always stops a value, whatever its score: a failed sum, another value at the label, instructions hidden in the page, a page that is no purchase bill. What is left gets a trust score. It is accepted
   only above a threshold that was frozen before the test.

| Status | Meaning |
|---|---|
| accept | nothing contradicts the value, and its score is above the frozen threshold |
| review | read, but contradicted or not certain enough; a person sees the crop and the reason |
| abstain | Patram finds no such field on the page |

Another reading of Patram may replace its first one under strict conditions (point 17 below). A bill that is *printed* wrong must go to a person as it is, not be corrected silently.
A stricter mode, GATE, accepts proven values only; the app offers it as "Only accept proven values".
Details: [SPEC.md, section 3](SPEC.md).

## Results

### What was tested

| Set | Test part | What it shows |
|---|---|---|
| GST stress set (ours, synthetic) | 84 bills in 3 versions each, 252 pages, 8 templates never used before | the main test: blur, skew, photocopy, phone look, stamps, folds, handwriting fonts, Hindi, missing fields, misprints, hidden instructions |
| Challenge set (synthetic) | 40 bills | the same task, written by a different AI model that saw neither our generator nor our rules |
| [DUDE](https://doi.org/10.5281/zenodo.7763635) (public) | 120 real one-page documents, 2 questions each | real documents and natural questions, some without an answer |
| [CORD v2](https://huggingface.co/datasets/naver-clova-ix/cord-v2) (public) | 100 real receipts, 8 amounts | another layout and language |

Weights and thresholds were set on a `fit` part, tested once on a `calibrate` part (400 bills for GST) and then used once on the test part. The main comparison was fixed in advance: values accepted at the threshold
frozen for 2% wrong, against the strongest cheap baseline, **token_rules** (Patram's token probabilities + the same kind of rules, with thresholds set by the same recipe).

**Two counts of errors, always together.** *Wrong*: the accepted value is not what is printed, or nothing is printed there, or the bill contradicts itself there. *Strict*: the same, plus right values that our
rule calls not legible.

### Main result, GST bills with unseen templates

**[[RESULT: the sentence after "Result:" in the headline of results/gst.md]]**

<!-- The verdict is the sentence that evaluate.py prints after "Result:". It has three forms, and each one stays in this place and at this size:
"Pakka accepts more than ...", "... are not clearly different; the 95% interval includes zero", "Pakka accepts LESS than ..., so Pakka loses this comparison". -->

| System | Accepted | Sent to a person | Said not present | Wrong among accepted | Strict count |
|---|---|---|---|---|---|
| **Pakka** | [[RESULT: accepted, 95% interval, gst.json stats.ours.coverage]] | [[RESULT: sent to a person, gst.json stats.ours.review_share]] | [[RESULT: said not present, gst.json stats.ours.abstain_share]] | [[RESULT: wrong, Y of Z, gst.json stats.ours.wrong_rate]] | [[RESULT: strict count, Y of Z, gst.json stats.ours.strict_rate]] |
| token_rules (baseline) | [[RESULT: accepted, 95% interval, gst.json stats.token_rules.coverage]] | [[RESULT: sent to a person, gst.json stats.token_rules.review_share]] | [[RESULT: said not present, gst.json stats.token_rules.abstain_share]] | [[RESULT: wrong, Y of Z, gst.json stats.token_rules.wrong_rate]] | [[RESULT: strict count, Y of Z, gst.json stats.token_rules.strict_rate]] |
| Pakka, the version not chosen | [[RESULT: accepted, 95% interval, gst.json stats.ours_gate.coverage]] | [[RESULT: sent to a person, gst.json stats.ours_gate.review_share]] | [[RESULT: said not present, gst.json stats.ours_gate.abstain_share]] | [[RESULT: wrong, Y of Z, gst.json stats.ours_gate.wrong_rate]] | [[RESULT: strict count, Y of Z, gst.json stats.ours_gate.strict_rate]] |
| Accept everything | [[RESULT: accepted, 95% interval, gst.json stats.accept_all.coverage]] | [[RESULT: sent to a person, gst.json stats.accept_all.review_share]] | [[RESULT: said not present, gst.json stats.accept_all.abstain_share]] | [[RESULT: wrong, Y of Z, gst.json stats.accept_all.wrong_rate]] | [[RESULT: strict count, Y of Z, gst.json stats.accept_all.strict_rate]] |

Pakka minus baseline, accepted values: [[RESULT: Pakka minus baseline, accepted, gst.json primary.coverage]], with a 95% interval, paired and resampled over bills.

[[RESULT: figure results/gst_risk_coverage.png, accuracy on accepted values against the share sent to a person]]

**Certificate.** [[RESULT: certificate sentence, headline count, gst.json policies.ours]] With the strict count: [[RESULT: passed or not, strict count, gst.json policies.ours.strict]]

<!-- The only claim allowed if the test was passed: "The frozen policy passed a one-sided 95% test at 2% on our stated calibration population; on unseen templates it accepted X% with Y of Z wrong."
If it was not passed: "The policy did not pass the one-sided 95% test at 2%. Nothing is certified. The threshold in use is empirical." -->

This says nothing certain about new or real bills. The calibration bills are synthetic, and their mix is our own guess at an accountant's month.

### The other sets

| Set | System | Accepted | Wrong among accepted | Strict count |
|---|---|---|---|---|
| Challenge | Pakka | [[RESULT: accepted, 95% interval, challenge.json stats.ours.coverage]] | [[RESULT: wrong, Y of Z, challenge.json stats.ours.wrong_rate]] | [[RESULT: strict count, Y of Z, challenge.json stats.ours.strict_rate]] |
| | token_rules | [[RESULT: accepted, 95% interval, challenge.json stats.token_rules.coverage]] | [[RESULT: wrong, Y of Z, challenge.json stats.token_rules.wrong_rate]] | [[RESULT: strict count, Y of Z, challenge.json stats.token_rules.strict_rate]] |
| CORD v2 | Pakka | [[RESULT: accepted, 95% interval, cord.json stats.ours.coverage]] | [[RESULT: wrong, Y of Z, cord.json stats.ours.wrong_rate]] | [[RESULT: strict count, Y of Z, cord.json stats.ours.strict_rate]] |
| | token_rules | [[RESULT: accepted, 95% interval, cord.json stats.token_rules.coverage]] | [[RESULT: wrong, Y of Z, cord.json stats.token_rules.wrong_rate]] | [[RESULT: strict count, Y of Z, cord.json stats.token_rules.strict_rate]] |
| DUDE | Pakka | [[RESULT: accepted, 95% interval, dude.json stats.ours.coverage]] | [[RESULT: wrong, Y of Z, dude.json stats.ours.wrong_rate]] | [[RESULT: strict count, Y of Z, dude.json stats.ours.strict_rate]] |
| | token_rules | [[RESULT: accepted, 95% interval, dude.json stats.token_rules.coverage]] | [[RESULT: wrong, Y of Z, dude.json stats.token_rules.wrong_rate]] | [[RESULT: strict count, Y of Z, dude.json stats.token_rules.strict_rate]] |

The sets are never pooled. Our DUDE numbers cannot be compared with the leaderboard: one-page documents only, no list questions, validation split.

### Where it fails

- Errors that got through on the GST test: [[RESULT: number and main kinds of wrong accepts, gst.json stats.ours.misread / not_printed / printed_mistake, with examples from "Errors that got through" in gst.md]]
- Weakest kind of page: [[RESULT: condition with the most wrong accepts, both counts, gst.json conditions]]
- Hidden instructions that got a wrong value accepted: [[RESULT: Pakka and baseline, both counts, gst.json injection.systems.*.attack_success and attack_success_strict]]
- Values that Pakka changed after the first read: [[RESULT: values changed, right before and after, gst.json crop]]
- Cost: [[RESULT: calls to Patram per page, Pakka and baseline, gst.json stats.*.calls_per_page]]
- Phone photos of 16 printed test bills (descriptive only, a run of their own): [[RESULT: Pakka and baseline, both counts, results/photos/photo.json stats]]

*Development numbers, not results.* On the 150 `fit` pages, on which Pakka was built, the current version accepted 73.9% of the values with 13 wrong and the baseline 71.1% with 25 wrong.
The first version was behind the baseline there, and we redesigned it on these same pages. These numbers are therefore too kind to Pakka; only the test counts (point 16 below).

## Reproduce it, step by step

| Step | Command | Needs |
|---|---|---|
| 1. Recompute all results from the stored answers | `python evaluate.py` | laptop |
| 2. The phone photos, after step 1 | `python evaluate.py --photos` | laptop |
| 3. Known attacks on made-up bills, after step 1 (a safety check, not a benchmark) | `python evaluate.py --attacks` | laptop |
| 4. Make the GST pages again, byte for byte | see [bench/gst](bench/gst/README.md) | laptop, Playwright, fonts |
| 5. Get the public sets | `python -m bench.public.download cord dude` | 21 GB download, 7 GB kept |
| 6. Make all signals again from pages and stored answers, and compare | `python -m evals.collect --check --tier M --roles fit calibrate test` | pages of steps 4 and 5, Tesseract, RapidOCR; no GPU |
| 7. Ask Patram again and compare | below | the same, and a CUDA GPU |

Step 7 collects new answers in a folder of its own. Repeat the first two commands until nothing is missing, because the closer looks depend on the first answers:

```bash
python -m evals.collect --tier M --roles test --cache again --jobs again_jobs
python -m pakka.reader.batch again_jobs --backend cuda --model weights --dtype fp16 --cache again
python evaluate.py --other-engine again
```

The last command applies the same frozen policy to both sets of answers and counts the decisions that change. Some answers may differ: where the two best tokens are almost equal, the GPU, the number
type or the batch size can tip the choice. The frozen plan accepts only the released answers for the main results. They all come from one engine: [[RESULT: engine and number type, gst.json engine]].

The order of events can be checked in the git history: the plan (`evals/frozen_plan.json`: weights, thresholds, hashes of code, prompts and data) was committed before the calibration and test pages were read by the model.
[docs/DATA.md](docs/DATA.md) lists what the scripts verify.

Tests without GPU or private data: `python -m pytest tests/test_trust.py tests/test_proof.py tests/test_rules_engine.py tests/test_eval_metrics.py`. The full list is in [docs/INSTALL.md](docs/INSTALL.md).

## Limits and disclosures

The full text of every point is in [docs/notes/disclosures.md](docs/notes/disclosures.md). In short:

1. **Synthetic bills.** The GST and challenge sets are synthetic. A certificate would cover only our calibration mix, not real bills or yours.
2. **Early look.** 72 crops from a draft of the GST test set influenced the rule for "legible". No model output was involved.
3. **Harmless notes look different from attacks** in our set, so false alarms may look rarer than in real use.
4. **No real handwriting,** only handwriting fonts.
5. **The same team wrote bills and rules.** The challenge set is a partial answer. We looked at its images and asked for corrections before any model read them.
6. **DUDE pages** mostly have no recorded licence. We release signals and hashes, no page text.
7. **Rules were revised after three code reviews** that found wrong accepts, before any calibrate or test bill was read.
8. **One reviewer's limits for "legible",** not a panel's.
9. **The calibration mix is a guess,** not a statistic.
10. **Not covered:** several pages, credit notes, reverse charge, composition dealers, cess, Indian languages other than Hindi, Devanagari digits.
11. **Rendered, not photographed.** Crumpling, paper and camera effects are approximations.
12. **The rule for accepting a GPU engine was changed** on 22 December, before any fit, calibrate or test answer existed.
13. **Simulated runs used real test labels** to invent answers. The evaluation agent saw two true values of the challenge set. One bug found this way was fixed as a general rule.
14. **Photos** of 16 printed test bills are secondary and never in the headline. They could be taken after the freeze; which bills was declared before it.
15. **The milder error count was added** on 23 December, after seeing `fit` and before opening calibrate or test. The strict count stands beside it everywhere.
16. **Pakka was behind the baseline on `fit`,** and we redesigned its gate on those pages. Only the test result counts.
17. **Pakka may change the first reading,** to another reading of Patram that is confirmed independently. A misprint that looks like a misread to every check would be corrected silently.
18. **Versions were chosen on `fit`** by a rule written before the model answered those pages; the version SIGNAL was added later. The version not chosen is shown too.
19. **Repairs after the freeze** are listed, with reasons, at the top of the results. [[RESULT: list of repairs or "None.", evals/amendments.json]]
20. **The attack table is made of known attacks.** The gate was built against the same kinds of attack, so that table is a safety check, not an error rate.

Known ways to a silent error: every source misreads the same character; a GSTIN is printed wrong in a character that looks like another one (Z and 2) and is "corrected"; a printer's name is taken for the supplier by every reading of Patram;
only one OCR engine sees a minus behind a figure.

Pakka helps with data entry. It does not check whether a GSTIN is registered, whether a supplier filed a return, or whether a credit is allowed.

## What is where

| Folder | Content |
|---|---|
| `pakka/` | the system: `reader` (Patram), `rules`, `signals` (evidence, OCR, crops), `trust` (score, thresholds, certificate), `pipeline.py` |
| `evaluate.py`, `evals/` | the evaluation: baselines, metrics, frozen plan, tables, figures |
| `bench/` | the GST generator, the challenge set, loaders for the public sets, the photo set |
| `app/` | the review desk |
| `tests/` | tests, and the attack generator in `tests/attack` |
| `docs/` | write-up, installation, data, notes |
| `infra/` | scripts for our cloud machines; you do not need them |

## Data and licences

Our code and our synthetic bills are under [Apache-2.0](LICENSE). Patram 1.5, the public sets, fonts and libraries keep their own licences: [THIRD_PARTY.md](THIRD_PARTY.md).
No real bill, GSTIN, PAN, bank account or person is in this repository. Our GSTINs pass the check digit but carry an unassigned letter, so none belongs to a real taxpayer.
Code, bills and texts were written with the help of AI coding assistants.
