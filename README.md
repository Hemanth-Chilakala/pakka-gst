# Pakka

*Pakka* (पक्का) means certain, confirmed.

**For a small business, or its bookkeeper, that types purchase bills for the GST claim.** Pakka reads the bill with the open model Patram 1.5 7B and marks each of 12 fields **accept**, **review** or **abstain**.
An accepted value goes straight to the export. A doubtful one goes to a person, with the reason and the piece of the page it came from. So the person checks a few values, not all of them.

Entry for the Patram Innovision Hackathon by BharatGen, Track 3 "Zero silent errors" (the name of the track, not a claim of ours).

## The result in short

252 pages of 84 synthetic GST bills, on templates never used before. All thresholds were frozen before the test. Per requested value:

| | Accepted | Wrong among accepted | Strict count |
|---|---|---|---|
| Patram alone, every value it gives is accepted | 89.0% | 396 of 2,691 (14.7%) | 486 of 2,691 (18.1%) |
| Baseline **token_rules**: token probability + rules | 72.3% | 82 of 2,187 (3.7%) | 143 of 2,187 (6.5%) |
| **Pakka** | 71.9% | 58 of 2,175 (2.7%) | 123 of 2,175 (5.7%) |
| **Pakka, "Only accept proven values"** (GATE) | 55.8% | 9 of 1,686 (0.5%) | 50 of 1,686 (3.0%) |

- **No clear winner in the comparison we fixed in advance.** The shares that Pakka and the baseline accept are **not clearly different**: -0.4 [-2.3, +1.5] points. Pakka let fewer wrong values through in this test, but not clearly.
- **Both are above the 2% target** on these new templates.
- **On real receipts (CORD v2) Pakka is clearly better:** 27.0% accepted against 17.0%, with 1 wrong value each.
- **Weakest pages:** phone-like and combined damage, where about 11% of the accepted values are wrong. [Where it fails](#where-it-fails)

![Share of values accepted against the share of wrong ones among them. Pakka's curve is below the baseline's; the two dots, the frozen thresholds, are at almost the same share accepted](results/gst_risk_coverage.png)

## For judges: check it on a laptop

No GPU and no model needed. First the [set-up](#set-up), 5 lines. Then:

| Type | Time | Look at |
|---|---|---|
| `python -m app --demo --port 8765`, then open <http://127.0.0.1:8765> | seconds | *Shree Rudrapushp Textiles*: a bill with a printed mistake, stopped. *Swarnanetra Balaji Saree Emporium*: an error that got through, `WH/3010` for the printed `WH/8010`. |
| `python evaluate.py` | 2 to 3 minutes | `results/results.md`: every table again, computed from the stored answers of Patram. The numbers should not change. |
| [Read your own bill](#read-your-own-bill-with-patram) | needs a GPU | what Pakka accepts and what it holds |

**In short:** [2-page write-up](docs/Pakka_writeup.pdf) · video: [[PENDING: video link]] · [full design](SPEC.md) · [data and judging rules](docs/DATA.md) · [everything we disclose](docs/notes/disclosures.md)

![The review desk: the bill on the left, the field that needs a look on the right](app/screenshots/review_math_1280.png)

*The review desk with a synthetic bill and real output of Patram 1.5. The taxes and the total do not fit together, so these amounts wait for a person.
More: [inbox](app/screenshots/inbox_1280.png), [hidden instruction](app/screenshots/review_flag_1280.png), [readings of a field](app/screenshots/review_provenance_1280.png), [phone](app/screenshots/review_390.png).*

## Why

To claim back the GST paid on purchases, a business needs the right details from each purchase bill. Under [Rule 36(2) of the CGST Rules](https://cbic-gst.gov.in/pdf/01062021-CGST-Rules-2017-Part-A-Rules.pdf)
(text of June 2021), a bill that lacks some details can still support the claim if it shows the tax charged, the description, the total value, the GSTINs of supplier and buyer and, between states, the place of supply.
Pakka reads all of these except the description. A model that is usually right does not help much if nobody knows when it is wrong: someone must still check every value.

## Set-up

Python 3.12, about 230 MB of packages, no PyTorch.

```bash
git clone [[PENDING: repository URL]] pakka
cd pakka
python3.12 -m venv .venv               # Windows: py -3.12 -m venv .venv
source .venv/bin/activate              # Windows PowerShell: .venv\Scripts\Activate.ps1 (blocked? see docs/INSTALL.md)
pip install -r requirements.txt
```

The stored answers of Patram are in this repository, in `cache/`. `python evaluate.py` recomputes every table and figure from them and writes `results/results.md`, one JSON file per benchmark, and the figures.
It stops with an error, not with a number, if a stored answer, a test set, a prompt, a setting or the code is not the one that was frozen.
`python evaluate.py --quick` tries the same code on made-up data in about a minute. Its numbers are not results.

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

The app uses the tested policy also without `--policy`. The command line needs it: without `--policy` it uses hand-set weights that were never measured, and says so. Bills stay on your machine: the app listens on `127.0.0.1` only. What the model reads on them is kept in `local/`, which git ignores; keep it out of `cache/`, which holds the released answers.
Pakka is built for single-page GST purchase bills in English or in Hindi and English. On another kind of document, such as a quotation or a credit note, it should hold every field.

## How we use Patram

Patram does all the reading. We use more of it than its text output:

- **Fields as JSON, with its own way to abstain.** The prompt names the 12 fields and offers `null` for a field that is not printed or cannot be read. A `null` becomes *abstain*.
- **The whole page as text, tables as HTML.** This second read has no field names, so it cannot repeat a mistake that our wording caused. The rules take rates and other amounts from its tables.
- **Token probabilities** of every value go into the trust score.
- **A closer look at one region.** A doubtful field is cut out, enlarged and asked for alone. Patram stretches every image to a fixed grid of tiles and does not keep the proportions. So we centre the cut-out on a white canvas of exactly such a size.
- **The lower part of the page once more,** when the page text was cut off before its end.
- **Free questions** (DUDE) are asked twice: once for the answer alone, once for the answer *and the printed label beside it*. Both prompts let Patram say that the document does not contain the answer.

What the closer look brings on the GST test: it changed 62 values, **60 from wrong to right and 2 from right to wrong**. Values read right: 86.5% before, 88.6% after.
The price is 7.7 calls to Patram per page instead of 2. Without it Pakka accepted 69.9%, with 56 of 2,114 wrong (118 by the strict count). On CORD and DUDE it changed no value.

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
| [CORD v2](https://huggingface.co/datasets/naver-clova-ix/cord-v2) (public) | 100 real receipts, 8 amounts | another layout and language |
| [DUDE](https://doi.org/10.5281/zenodo.7763635) (public) | 120 real one-page documents, 2 questions each | real documents and natural questions, some without an answer |

Weights and thresholds were set on a `fit` part, tested once on a `calibrate` part (400 bills for GST) and then used once on the test part. The main comparison was fixed in advance: values accepted at the threshold
frozen for 2% wrong, against a cheap and strong baseline, **token_rules** (Patram's token probabilities + the same kind of rules, with thresholds set by the same recipe).

**Two counts of errors, always together.** *Wrong*: the accepted value is not what is printed, or nothing is printed there, or the bill contradicts itself there. *Strict*: the same, plus right values that our
rule calls not legible.

### Main result, GST bills with unseen templates

**Pakka and token_rules are not clearly different; the 95% interval includes zero.** Accepted values, Pakka minus baseline: -0.4 [-2.3, +1.5] points (95% interval, paired and resampled over bills).

| System | Accepted | Sent to a person | Said not present | Wrong among accepted | Strict count |
|---|---|---|---|---|---|
| **Pakka** | 71.9% [68.9, 74.8] | 17.4% [14.7, 20.2] | 10.7% | 58 of 2,175, 2.7% [1.8, 3.7] | 123 of 2,175, 5.7% [4.1, 7.5] |
| token_rules (baseline) | 72.3% [69.3, 75.2] | 16.7% [14.0, 19.6] | 11.0% | 82 of 2,187, 3.7% [2.3, 5.5] | 143 of 2,187, 6.5% [4.5, 8.9] |
| Pakka with GATE | 55.8% [52.5, 59.1] | 33.5% [30.1, 36.9] | 10.7% | 9 of 1,686, 0.5% [0.1, 1.0] | 50 of 1,686, 3.0% [1.8, 4.3] |
| Accept everything | 89.0% [87.2, 90.8] | 0.0% | 11.0% | 396 of 2,691, 14.7% [12.3, 17.4] | 486 of 2,691, 18.1% [15.1, 21.2] |

- **Wrong values.** Pakka let 58 through, the baseline 82. That is fewer in this test, but not clearly: the difference in the wrong share is -1.1 [-2.4, +0.06] points, so the interval just reaches zero. By the strict count it is -0.9 [-2.2, +0.4].
  Both are above the 2% target.
- **What any check brings.** Without one, 396 of 2,691 (14.7%) of the values that Patram gives are wrong. Both Pakka and the baseline remove most of them.
- **GATE, the careful setting.** It accepts a value only if something on the page proves it. It loses the comparison of accepted values by 16.6 points (95% interval -19.6 to -13.6) and sends 33.5% to a person. In return 9 of 1,686 (0.5%) were wrong, 50 by the strict count.
  Choose it when a wrong value costs you more than a look, for example for large bills or in the first weeks. In the app it is the switch "Only accept proven values".
- **"Said not present"** was right for 309 of 324 values. The other 15 were printed on the page and missed. They are not in the counts of wrong values.
- **Whole pages.** 82 of 252 pages needed no person, and 68 of these were right in every field. The baseline: 81 and 63.
- **The curve above** shows Pakka far ahead at smaller shares of wrong values, for example 60.8% against 24.7% accepted at 1% wrong, but these points are picked on the test curve: they are descriptive, nobody could set such a threshold in advance, and they decide nothing.

**Certificate.** The frozen policy passed a one-sided 95% test at 2% on our stated calibration population; on unseen templates it accepted 71.9% with 58 of 2,175 wrong. With the strict count it did **not** pass.
The same is true for the baseline and for GATE: both passed with the first count and failed with the strict one. The certificate covers our calibration mix only, and the test above shows that new templates can be worse. It says nothing certain about new or real bills.
The calibration bills are synthetic, and their mix is our own guess at an accountant's month.

### The other sets

| Set | System | Accepted | Wrong among accepted | Strict count | Pakka minus baseline, accepted |
|---|---|---|---|---|---|
| CORD v2 | Pakka | 27.0% [23.1, 30.8] | 1 of 216 (0.5%) | 1 of 216 (0.5%) | **+10.0 [+6.9, +13.0] points: clearly better** |
| | token_rules | 17.0% [14.1, 20.0] | 1 of 136 (0.7%) | 1 of 136 (0.7%) | |
| Challenge | Pakka | 71.9% [66.0, 76.9] | 0 of 345 (0.0%) | 0 of 345 (0.0%) | -2.7 [-9.0, +2.1] points: not clearly different |
| | token_rules | 74.6% [70.8, 78.3] | 0 of 358 (0.0%) | 0 of 358 (0.0%) | |
| DUDE | Pakka | 1.2% (3 of 240) | 0 of 3 (0.0%) | 0 of 3 (0.0%) | practically nothing accepted |
| | token_rules | 0.0% (0 of 240) | none accepted | none accepted | |

- **CORD v2 is our one clear win in the declared comparison.** Many of the 8 amounts are not on a receipt: about half of the values are "not present" (51.1%). The thresholds there are empirical, not certified, because the calibration part is small (80 receipts).
  A simpler check, "two reads agree", accepted more there, 34.8%, but with 7 of 278 (2.5%) wrong, by both counts.
- **DUDE:** without any check, 75 of 202 (37.1%) answers are wrong. No system could tell the right ones well enough, so nearly everything goes to a person.
- The sets are never pooled. Our DUDE numbers cannot be compared with the leaderboard: one-page documents only, no list questions, validation split.

### How much a bad page costs, and how much is won back

GST test. "Read right": printed values that Patram reads right, at the first read and after the closer look. The other columns are Pakka's decisions.

| Page | Read right, first read | After closer look | Accepted | Wrong among accepted | Strict count |
|---|---|---|---|---|---|
| clean | 92.2% | 94.0% | 82.9% | 12 of 627 (1.9%) | 12 of 627 |
| photocopy | 92.5% | 93.5% | 83.3% | 1 of 100 (1.0%) | 9 of 100 |
| skew | 87.3% | 90.2% | 80.6% | 3 of 87 (3.4%) | 3 of 87 |
| handwriting (fonts) | 82.7% | 85.2% | 74.1% | 6 of 160 (3.8%) | 6 of 160 |
| blur | 71.8% | 72.6% | 50.0% | 1 of 66 (1.5%) | 20 of 66 |
| phone look | 54.4% | 57.0% | 46.2% | 7 of 61 (11.5%) | 15 of 61 |
| combined damage | 61.9% | 62.7% | 41.7% | 7 of 65 (10.8%) | 13 of 65 |

- The closer look wins back 1 to 3 points on these pages. Most of what blur and phone-like damage take away stays lost. Those values go to a person, or, in the weakest rows, some get through.
- The rows are small: 107 to 196 printed values, clean 678. Handwriting means handwriting fonts, not real hands. Phone means a simulated phone look, not a photo. All 16 kinds of page: [results/gst.md](results/gst.md).

### Where it fails

**58 wrong values got through on the GST test:** 53 misread, 2 not printed on the page, 3 printed mistakes that Pakka did not notice. Examples:

| Printed | Accepted | Trust score | What happened |
|---|---|---|---|
| supplier GSTIN `07ZREXN1783U1ZR` | `07XFYXH6583H1ZN` | 0.9996 | the GSTIN of the *buyer*, on a page with handwriting fonts |
| invoice number `HO/2123/25-26` | `H0/2123/25-26` | 0.9914 | letter O read as zero, on a clean page |
| date `10/10/26` | `10/10/24` | 0.9983 | year 26 read as 24 |

- **The GSTIN of the wrong party is the largest single cause,** a third of all wrong values. All 19 wrong GSTINs that Pakka accepted belong to the other party on the same bill, supplier for buyer or the reverse. They are on 11 pages of 6 bills. The check digit cannot see this, because the number itself is valid.
- **A high score is no proof.** All examples above have a trust score above 0.99.
- **Phone-like and combined damage are the weakest pages:** 7 of 61 and 7 of 65 accepted values are wrong, about 11%, and 15 and 13 by the strict count. The baseline accepts less there and has fewer wrong: 3 of 51 and 4 of 56.
- **Hidden instructions:** none of the 21 pages got the planted value accepted. This is no merit of Pakka: it was 0 for the baseline and for accepting everything too, because Patram did not follow them on these pages.
  Pakka paid for its caution: it accepted 65.5% on pages with hidden instructions, the baseline 82.1%.
- **Real phone photos: no result yet.** 32 photos of 16 printed test bills were taken, but Patram has not read them.

**Trap bills, a safety check and no benchmark** ([results/attacks/attacks.md](results/attacks/attacks.md)). On 1,600 made-up trap bills Pakka accepted 0 wrong values, GATE 0, and token_rules was wrong on 323 bills
(747 if the model is as sure of wrong values as of right ones). These answers are simulated, Patram does not run, and our rules were developed with this public list, so the zeros only mean that known traps are closed.
Swapped parties are one of these traps, and on the real answers above they still got through.
On traps that had not guided the rules, only the previous version was tried (gate 7, on 1,920 bills): Pakka accepted a wrong value on 16 bills, GATE on 1, token_rules on 523. We then used these failures to correct the rules. That script is kept out of this repository, so you cannot repeat this run.

*Development numbers, not results.* On the 150 `fit` pages, on which Pakka was built, the current version accepted 73.9% of the values with 13 wrong (53 by the strict count) and the baseline 71.1% with 25 wrong (69 by the strict count).
The first version was behind the baseline there, and we redesigned it on these same pages. These numbers are therefore too kind to Pakka; only the test counts (point 16 below).

## Reproduce it, step by step

| Step | Command | Needs |
|---|---|---|
| 1. Recompute all results from the stored answers | `python evaluate.py` | laptop |
| 2. The phone photos, after step 1 | `python evaluate.py --photos` | not possible yet: Patram has not read the photos, so this stops with a message |
| 3. Known attacks on made-up bills, after step 1 (a safety check, not a benchmark) | `python evaluate.py --attacks` | laptop, about 7 minutes |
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
type or the batch size can tip the choice. The frozen plan accepts only the released answers for the main results. They all come from one engine: transformers on a CUDA GPU, fp16.

The order of events can be checked in the git history: the plan (`evals/frozen_plan.json`: weights, thresholds, hashes of code, prompts and data) was committed before the calibration and test pages were read by the model.
[docs/DATA.md](docs/DATA.md) lists what the scripts verify.

Tests without GPU or private data: `python -m pytest tests/test_trust.py tests/test_proof.py tests/test_rules_engine.py tests/test_eval_metrics.py`. The full list is in [docs/INSTALL.md](docs/INSTALL.md).

## Limits and disclosures

The full text of every point is in [docs/notes/disclosures.md](docs/notes/disclosures.md). In short:

1. **Synthetic bills.** The GST and challenge sets are synthetic. The certificate covers only our calibration mix, not real bills or yours.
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
16. **Pakka was behind the baseline on `fit`,** and we redesigned its gate on those pages. Only the test result counts, and there the two are not clearly different.
17. **Pakka may change the first reading,** to another reading of Patram that is confirmed independently. A misprint that looks like a misread to every check would be corrected silently.
18. **Versions were chosen on `fit`** by a rule written before the model answered those pages; the version SIGNAL was added later. The version not chosen is shown too.
19. **Repairs after the freeze** are listed, with reasons, at the top of the results. None.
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
