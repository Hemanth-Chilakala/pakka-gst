# Pakka

*Pakka* (पक्का) means certain, confirmed.

**Pakka uses the open model Patram 1.5 7B to accept, flag for review or leave blank 12 fields of GST purchase bills, for bookkeepers.** On 84 synthetic test bills with new layouts, version 2 accepted 74.1% of 3,024 field requests. Of the 2,240 accepted values, 15 were wrong (0.7%, below our 2% target; the baseline, token probabilities plus rules, had 2.1%), 63 by the strict count (2.8%). Separately, it left 70 printed values blank, so a person must check the blanks too. On 32 phone photos of 16 synthetic bills, 8 of 217 accepted values were wrong (3.7%), above the target.
An accepted value goes straight to the export. A doubtful one goes to a person, with the reason and the piece of the page it came from. A blank is exported blank unless a person fills it. Nobody has been timed yet. A calculated [estimate with a keystroke model](docs/time_estimate.md) on the test bills gives about 10 seconds of a person's time per bill (6 to 15), or 20 (12 to 36) with a glance at every value Pakka settled, against 104 (66 to 149) to type the fields by hand. This models review work on pages already read. It leaves out scanning, about 40 seconds of model time per page, and fixing errors or omissions after review. The 10-second case skips all 402 blanks, including the 70 missed values.

Entry for the Patram Innovision Hackathon by BharatGen, Track 3 "Zero silent errors" (the name of the track, not a claim of ours).

## The result in short

**Version 2** reads the fields with Patram 1.5 and an adapter that we trained on 2,460 pages of our own synthetic bills. It was scored once, on 252 pages of 84 new synthetic bills. Their 8 layouts were written separately, without sight of our rules, our results or the training layouts.
Weights and candidate thresholds were set on development pages, one test on 400 new calibration bills chose the threshold, and the plan was committed before any model read a test page. Per requested field, with 95% intervals:

| The same 3,024 requests | Accepted | Sent to a person | Wrong among accepted | Strict count |
|---|---|---|---|---|
| **Pakka version 2** | 74.1% [71.2, 77.0] | 12.6% | 15 of 2,240, 0.7% [0.3, 1.2] | 63 (2.8%) |
| Baseline **token_rules**: token probability + rules, original Patram | 70.4% [67.7, 73.1] | 20.0% | 45 of 2,130, 2.1% [0.9, 3.5] | 77 (3.6%) |
| token_rules on the answers of our adapter | 79.1% [76.3, 81.7] | 7.6% | 19 of 2,391, 0.8% [0.3, 1.5] | 69 (2.9%) |
| Pakka version 1, as published | 73.1% [70.3, 75.9] | 17.6% | 42 of 2,211, 1.9% [1.1, 2.8] | 91 (4.1%) |
| Pakka version 2, careful setting (GATE) | 59.7% [55.9, 63.4] | 27.1% | 0 of 1,804, 0.0% [0.0, 5.7] | 28 (1.6%) |
| Original Patram, every value it gives is accepted | 90.5% [88.9, 92.1] | 0.0% | 377 of 2,736, 13.8% [11.5, 16.1] | 452 (16.5%) |

- **The comparison fixed in advance,** Pakka version 2 against token_rules on original Patram. Acceptance: clearly higher, +3.6 points [+1.5, +5.7]. Wrong among accepted: clearly lower, -1.4 points [-2.9, -0.3]. Strict count: not clearly different, -0.8 points [-2.4, +0.7].
- The 2% target on these pages, main count: Pakka version 2 met it (15 of 2,240 wrong, 0.7% [0.3, 1.2]); token_rules missed it (45 of 2,130 wrong, 2.1% [0.9, 3.5]).
- **Where the gain comes from.** With our adapter, plain token_rules accepts even more, 79.1%, at a similar wrong share, 0.8% (Pakka minus it: -0.1 points [-0.5, +0.2], not clearly different). So in this test the gain over the baseline comes from the adapter, not from our trust layer, which on the adapter's answers accepts clearly less (-5.0 points [-6.5, -3.5]).
  At the 1% target (empirical thresholds, not certified), Pakka accepts 74.1% against 80.6%, with 0.7% against 1.5% wrong. On the test curves, at the same 2,240 accepted values, token_rules with the adapter has 8 wrong against Pakka's 15 (descriptive, seen after the test, maybe on other fields). So on these pages the trust layer did not rank the adapter's answers better than token_rules. And the careful setting, GATE, accepted 59.7%, with 0 of 1,804 wrong in this test (95% upper bound 5.7%) and 28 by the strict count.
- **Certificate.** Pakka, GATE and both token_rules baselines passed the one-sided 95% test for at most 2% wrong on 400 synthetic calibration bills, by the main count only; all four failed it by the strict count. It covers that synthetic mix alone, so a certified baseline could still miss 2% on new layouts. The risk on real bills is unknown.
- **Highest error shares** among conditions with at least 30 accepted values: combined damage (4 of 75, 5.3%) and bills printed with a mistake (3 of 105, 2.9%). [Where version 2 fails](#where-version-2-fails)
- **Version 1 was our first scored result** and stays published in full: on 84 other bills it accepted 71.9%, with 58 of 2,175 wrong (123 by the strict count). It missed the 2% target, and the share it accepted was not clearly different from the baseline's. On version 2's test pages it had 42 of 2,211 (1.9%) wrong: version 1 made fewer errors here than on its own test, so compare systems only on the same pages. [Results of version 1](#results-of-version-1)

![Values accepted against wrong among them, for each system on the same test pages of version 2](docs/tradeoff.svg)

*Each system on the same test pages: values accepted (x) and wrong among them (y). Dots: thresholds fixed before the test. Curves: the same systems when the threshold moves, descriptive only; GATE and version 1 have dots only. All trust signals on the answers of the adapter: [results_v2/adapted/gst_risk_coverage.png](results_v2/adapted/gst_risk_coverage.png).*

## For judges: check it on a laptop

**[Open the live demo](https://hemanth-chilakala.github.io/pakka-gst/)** in any browser, also on a phone: the review desk with 12 stored bills. Nothing to install; it does not read new bills, and your changes stay in your browser until you reload.

The rest needs no GPU and no model either. [Watch the video](https://drive.google.com/file/d/1XXEyjVQGU04N-b_obmQH1Fj_txA3vgBW/view?usp=sharing) or [read the two pages](docs/Pakka_writeup.pdf) while the [set-up](#set-up), 5 lines, installs. For the demo alone, `pip install -r app/requirements.txt` is enough and takes about a minute. Then:

| Type | Time | Look at |
|---|---|---|
| `python -m app --demo --port 8765`, then open <http://127.0.0.1:8765>, or the address it prints if that port is taken | seconds | *Shree Rudrapushp Textiles*: a bill with a printed mistake, stopped. *HIMNETRA TYRES & BATTERIES*: a date that original Patram misreads and the adapter reads right. None of these 12 development bills has a wrong accepted value; the errors of the test are under [Where version 2 fails](#where-version-2-fails). |
| `python evaluate_v2.py` | 3 to 6 minutes | `results_v2/results.md`: the tables of version 2 for bills and receipts, computed again from the stored answers. It ends with "Stored results unchanged" if every number is the same. Add `--photos` for the phone photos. |
| `python evaluate.py` | 2 to 3 minutes | `results/results.md`: the same for version 1 |
| [Read your own bill](#read-your-own-bill-with-patram) | needs a GPU | what Pakka accepts and what it holds |

Commit messages were tidied before publication, so `python evaluate.py` notes that the commit recorded in its frozen plan is "NOT in the history of this copy", and `python evaluate_v2.py` adds a remark on the order of commits; [docs/notes/commit_ids.csv](docs/notes/commit_ids.csv) maps each old commit id to its new one, and files and dates are unchanged.
After `python evaluate.py`, `git status` can list files in `results/` as changed: on another computer the last digits of long decimals and the bytes of the charts can differ. The numbers in the tables of `results/results.md` stay the same.

**In short:** [live demo](https://hemanth-chilakala.github.io/pakka-gst/) · [2-page write-up](docs/Pakka_writeup.pdf) · [video, 2:55](https://drive.google.com/file/d/1XXEyjVQGU04N-b_obmQH1Fj_txA3vgBW/view?usp=sharing) ([MP4 download](https://github.com/Hemanth-Chilakala/pakka-gst/raw/main/docs/Pakka_video.mp4)) · [full design](SPEC.md) · [data and judging rules](docs/DATA.md) · [everything we disclose](docs/notes/disclosures.md)

![The review desk: the bill on the left, the field that needs a look on the right](app/screenshots/review_math_1280.png)

*The review desk with a synthetic bill and real output of Patram 1.5. The taxes and the total do not fit together, so these amounts wait for a person.
More: [inbox](app/screenshots/inbox_1280.png), [hidden instruction](app/screenshots/review_flag_1280.png), [readings of a field](app/screenshots/review_provenance_1280.png), [phone](app/screenshots/review_390.png).*

## Why

To claim back the GST paid on purchases, a business needs the right details from each purchase bill. Under [Rule 36(2) of the CGST Rules](https://cbic-gst.gov.in/pdf/01062021-CGST-Rules-2017-Part-A-Rules.pdf)
(text of June 2021), a bill that lacks some details can still support the claim if it shows the tax charged, the description, the total value, the GSTINs of supplier and buyer and, between states, the place of supply.
Pakka reads all of these except the description. A model that is usually right does not help much if nobody knows when it is wrong: someone must still check every value.

## Set-up

Python 3.12, no PyTorch. In our test in a clean clone, `pip install -r requirements.txt` took 321 seconds and 592 MB.

```bash
git clone https://github.com/Hemanth-Chilakala/pakka-gst pakka
cd pakka
python3.12 -m venv .venv               # Windows: py -3.12 -m venv .venv
source .venv/bin/activate              # Windows PowerShell: .venv\Scripts\Activate.ps1 (blocked? see docs/INSTALL.md)
pip install -r requirements.txt
```

The stored answers of Patram are in this repository: `cache/` for version 1, `cache2/` for version 2. `python evaluate_v2.py` recomputes the tables and figures of version 2 for bills and receipts, `python evaluate_v2.py --photos` those of the phone photos, and `python evaluate.py` those of version 1.
A second run never replaces stored results of version 2; it compares every number with them.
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

Version 2 also needs the adapter, 276 MB: https://github.com/Hemanth-Chilakala/pakka-gst/releases/tag/adapter-v2a-s615. Put `adapter_model.safetensors` and `adapter_config.json` into a folder with the name `pakka-v2a-s615`; the app checks both files by hash.

In the browser (images and PDF), version 2:

```bash
python -m app --model weights --adapter pakka-v2a-s615 --device cuda --dtype fp16
```

Version 1, without the adapter:

```bash
python -m app --version 1 --model weights --device cuda --dtype fp16
```

On the command line (one image, result as JSON) there is version 1 only:

```bash
python -m pakka.pipeline my_bill.jpg --model weights --device cuda --policy results/policies/gst_ours.json --cache local/my_bills
```

The app uses the tested policy also without `--policy`. The command line needs it: without `--policy` it uses hand-set weights that were never measured, and says so. These commands bind the app to `127.0.0.1` by default; changing `--host` can expose the desk to the network. Version 1 with `--server` sends page images to that server. What the model reads on them is kept in `local/`, which git ignores; keep it out of `cache/`, which holds the released answers.
Pakka is built for single-page GST purchase bills in English or in Hindi and English. On another kind of document, such as a quotation or a credit note, it should hold every field.

## How we use Patram

Patram gives every value; the OCR engines only confirm or contradict. We use more of Patram than its text output:

- **Two readers.** The adapter reads the 12 fields and takes the closer looks. Original Patram reads the whole page as text, independently of the field prompt. If both had the same training, they could share the same mistake.
- **Trained on Indian bills.** The errors of original Patram on our development pages were mostly misread GSTINs, places of supply and values given for fields that are not there. So we trained a LoRA adapter, a small add-on of 276 MB, on 2,460 pages of our own synthetic bills in 10 layouts: one RTX 4090, 103 minutes, 1.54 dollars.
  On 150 *development* pages, whose layouts it had not seen, at the first read and on printed fields only, it read 1,477 of 1,580 correctly instead of 1,381 (93.5% instead of 87.4%). Values given for fields that are not printed fell from 35 to 4 of 220. These are development numbers, not a result.
  Run 2 trained on 2,460 new pages and 750 reused ones and gained 0.1 points; our rule, written before, asked for 1 point, so it is not used. Data, settings, cost and what got worse: [docs/notes/adapter.md](docs/notes/adapter.md).
- **Fields as JSON, with its own way to abstain.** The prompt names the 12 fields and offers `null` for a field that is not printed or cannot be read. A `null` becomes *abstain*.
- **The whole page as text, tables as HTML.** This second read does not see our field names. The rules take rates and other amounts from its tables.
- **Token probabilities** of every value go into the trust score.
- **A closer look at one region.** A doubtful field is cut out, enlarged and asked for alone. Patram stretches every image to a fixed grid of tiles and does not keep the proportions. So we centre the cut-out on a white canvas of exactly such a size.
- **The lower part of the page once more,** when the page text was cut off before its end.
- **Free questions** (DUDE, version 1 only) are asked twice: once for the answer alone, once for the answer *and the printed label beside it*. Both prompts let Patram say that the document does not contain the answer.

On the test of version 2, at the first read and on printed fields only, original Patram read 2,393 of 2,688 (89.0%) correctly, Patram with the adapter 2,514 of 2,688 (93.5%). Values given for fields that are not there: 65 of 336 and 4 of 336. Pakka version 2 averages 5.2 model calls per page.

In version 1 the closer look could also change a value:

What the closer look brings on the GST test: it changed 62 values, **60 from wrong to right and 2 from right to wrong**. Values read right: 86.5% before, 88.6% after.
The price is 7.7 calls to Patram per page instead of 2. Without it Pakka accepted 69.9%, with 56 of 2,114 wrong (118 by the strict count). On CORD and DUDE it changed no value.

## How a decision is made

Patram does all the reading. Everything else only decides whether to trust it.

1. **Read twice.** Patram reads the page as JSON with our field names, then again as plain page text. The two questions are different on purpose: in our prompt tests, similar prompts repeated the same misreading.
2. **Check with rules.** GSTIN check digit, state against type of tax, rate × taxable value = tax, parts = total, words = figures, a valid date.
3. **Ask two witnesses.** Two small OCR engines, Tesseract and RapidOCR, look for the value beside the right label. They confirm or contradict. They never supply a value.
4. **Look closer.** A doubtful field is cut out, enlarged and read again by Patram.
5. **Decide.** A contradiction always stops a value, whatever its score: a failed sum, another value at the label, instructions hidden in the page, a page that is no purchase bill. What is left gets a trust score. It is accepted
   only at or above a threshold that was frozen before the test.

| Status | Meaning |
|---|---|
| accept | nothing contradicts the value, and its score meets the frozen threshold |
| review | read, but contradicted or not certain enough; a person sees the crop and the reason |
| abstain | Patram returned no value: the field may be missing, unreadable or overlooked. It is exported blank unless a person fills it |

Both versions use the gate SIGNAL. In version 2 no other reading replaces the first one: a closer look can confirm or stop a value, and it can still confirm a mistake. In version 1 another reading of Patram could replace the first one under strict conditions (point 17 below). A bill that is *printed* wrong must go to a person as it is, not be corrected silently.
A stricter mode, GATE, accepts a value only with supporting evidence on the page; the app offers it as "Require supporting evidence".
Details: [SPEC.md, section 3](SPEC.md).

## Results of version 2

**Why a second test.** After version 1 was scored, we trained the adapter. No page of version 1's test or calibration parts guided the training or any choice for version 2; three unfiltered answers of version 1 were displayed by accident (point 28). Version 2 got new pages: 400 new bills to test the threshold and 84 new bills for the score.
The 8 test layouts were written separately, without sight of our rules, our results or the training layouts. The coordinator of the work looked at one clean bill of each layout; model evaluation waited for the committed plan. Plan and rules: [docs/notes/v2_plan.md](docs/notes/v2_plan.md), [evals2/rules.json](evals2/rules.json).

**All declared comparisons,** in percentage points with 95% intervals. Each bill appears three times; the systems are paired by bill, and the 84 bills are resampled 2,000 times. *Clearly* means that the interval leaves out 0.

| Comparison | Kind | Acceptance | Wrong among accepted | Strict count |
|---|---|---|---|---|
| Pakka version 2 minus token_rules, original Patram | **primary** | clearly higher, +3.6 points [+1.5, +5.7] | clearly lower, -1.4 points [-2.9, -0.3] | -0.8 points [-2.4, +0.7] |
| Pakka version 2 minus token_rules with the adapter | descriptive | clearly lower, -5.0 points [-6.5, -3.5] | not clearly different, -0.1 points [-0.5, +0.2] | -0.1 points [-0.6, +0.5] |
| Pakka version 2 minus Pakka version 1 | descriptive | not clearly different, +1.0 points [-0.1, +2.1] | clearly lower, -1.2 points [-2.1, -0.5] | -1.3 points [-2.4, -0.3] |
| Pakka version 1 recalibrated on the new pages minus Pakka version 1 | descriptive | not clearly different, 0.0 points [0.0, 0.0] | not clearly different, 0.0 points [0.0, 0.0] | 0.0 points [0.0, 0.0] |
| Pakka version 1 minus token_rules, original Patram | descriptive | clearly higher, +2.7 points [+0.4, +4.8] | not clearly different, -0.2 points [-1.1, +0.6] | +0.5 points [-0.6, +1.5] |
| Receipts: Pakka minus token_rules, original Patram | **primary** | clearly higher, +6.0 points [+3.9, +8.0] | not clearly different, -0.4 points [-1.0, 0.0] | -0.4 points [-1.0, 0.0] |

**Two counts of errors.** *Wrong*: not as printed, nothing printed there, or the bill contradicts itself there. *Strict* also counts correct but illegible entries. We chose the milder main count after version 1's development (point 15).

| Page | Printed fields read correctly: original Patram | With the adapter | Accepted, of all requests | Wrong among accepted | Strict count |
|---|---|---|---|---|---|
| clean | 94.3% | 97.6% | 83.8% | 3 of 744 (0.4%) | 3 |
| photocopy | 87.2% | 95.4% | 83.3% | 0 of 100 (0.0%) | 3 |
| skew | 94.0% | 99.0% | 84.3% | 1 of 91 (1.1%) | 1 |
| handwriting (fonts) | 85.9% | 93.6% | 66.7% | 0 of 56 (0.0%) | 0 |
| blur | 75.0% | 72.5% | 60.6% | 1 of 80 (1.2%) | 9 |
| phone look (simulated) | 58.6% | 62.9% | 45.5% | 0 of 60 (0.0%) | 12 |
| combined damage | 74.6% | 81.3% | 48.1% | 4 of 75 (5.3%) | 16 |

Seven of the kinds of page; all of them are in [results_v2/results.md](results_v2/results.md).

**At the 1% calibration target** (descriptive, a table added after a rehearsal on the development pages): Pakka version 2 accepted 74.1% with 15 of 2,240 (0.7%) wrong (63 strict), token_rules on original Patram 73.0% with 52 of 2,209 (2.4%) (92).

**Real receipts,** 254 of CORD v2 that no version had read, with original Patram, because the adapter was made for bills. Pakka against token_rules: Acceptance: clearly higher, +6.0 points [+3.9, +8.0]. Wrong among accepted: not clearly different, -0.4 points [-1.0, 0.0]. By the strict count the difference in wrong among accepted is -0.4 points [-1.0, 0.0]. Accepted: Pakka 26.3% [23.9, 28.6], token_rules 20.3% [18.2, 22.3]. Wrong among accepted: 2 of 534, 0.4% [0.0, 1.0] against 3 of 412, 0.7% [0.0, 1.6]; strict count 2 (0.4%) and 3 (0.7%). The 2% target on these pages, main count: Pakka met it (2 of 534 wrong, 0.4% [0.0, 1.0]); token_rules met it (3 of 412 wrong, 0.7% [0.0, 1.6]). Both missed 70 of 943 printed amounts.
As expected with 212 calibration receipts, both thresholds are empirical, not certified. The receipts come from the official training split, so Patram may have seen them.

**Real phone photos,** 32 photos of 16 printed synthetic bills from version 1's test, scored once, after the main results, secondary and descriptive. At the first read, printed fields only: 227 of 334 (68.0%) read correctly by original Patram, 258 of 334 (77.2%) with the adapter. The reads of original Patram are those of version 1. The adapter's first read came before the main scoring and its closer looks after it, because two reading jobs failed; nothing was changed in between.

| Photos | Accepted | Wrong among accepted | Strict count |
|---|---|---|---|
| Pakka version 2 | 56.5% [49.5, 63.8] | 8 of 217, 3.7% [0.9, 7.3] | 8 (3.7%) |
| Pakka version 1 | 52.9% [44.5, 61.2] | 4 of 203, 1.97% [0.5, 3.8] | 4 (2.0%) |
| token_rules, original Patram | 44.8% [37.8, 52.3] | 7 of 172, 4.1% [1.0, 7.9] | 7 (4.1%) |
| token_rules with our adapter | 60.4% [53.6, 67.4] | 12 of 232, 5.2% [0.9, 10.6] | 12 (5.2%) |
| Pakka version 2, careful (GATE) | 38.8% [32.8, 45.6] | 1 of 149, 0.7% [0.0, 2.3] | 1 (0.7%) |

**On real photos version 2 misses the 2% target.** It accepts clearly more than token_rules on original Patram (+11.7 points [+5.7, +17.7]), but its share of wrong values is not clearly different from that of token_rules (-0.4 [-3.8, +3.0]) or of version 1 (+1.7 [-1.3, +5.4]). Six of its 8 wrong values are on the 16 difficult photos (tilted, in shadow, folded or written on), 2 on the 16 ordinary ones. The careful setting had 1 wrong in 149 accepted on these photos, with a 95% interval up to 2.3%. For high-stakes use, check every value.

### Where version 2 fails

- **15 wrong values got through** (63 by the strict count): 11 misread, 1 not printed, 3 printed mistakes. Largest error counts: supplier name 6, amount in words 4, supplier GSTIN 2. Examples: the buyer's name, Somajeet Sons Paper Mart Pvt. Ltd., accepted as the supplier on a clean page; date 20th April 2026 for the printed 26th April 2026.
- **Missed values:** 70 printed values were left blank (of 402 blanks); on the same pages original Patram left 17. The adapter gives a value for an absent field far less often (4 of 336, original Patram 65), but misses more printed ones. Accepted errors plus printed values left blank: 85 of 2,642 requests not sent to a person (3.2%), against 62 of 2,418 (2.6%) for token_rules on original Patram (descriptive, not tested). Blanks must be checked before export.
- **Highest error shares** among conditions with at least 30 accepted values: combined damage (4 of 75, 5.3%) and bills printed with a mistake (3 of 105, 2.9%).
- **Hidden instructions:** a planted value was accepted on 0 of 22 attacked pages with version 2, and on 0 of 22 with original Patram and no check. The models differ, so this does not isolate the defence.

All tables: [results_v2/results.md](results_v2/results.md).

## Results of version 1

This was our first scored result. It is unchanged.

### What was tested

| Set | Test part | What it shows |
|---|---|---|
| GST stress set (ours, synthetic) | 84 bills in 3 versions each, 252 pages, 8 templates never used before | the main test: blur, skew, photocopy, phone look, stamps, folds, handwriting fonts, Hindi, missing fields, misprints, hidden instructions |
| Challenge set (synthetic) | 40 bills | the same task, written separately, without sight of our generator or our rules |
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
- **GATE, the careful setting.** It requires supporting evidence on the page, which can still point to the wrong party. It loses the comparison of accepted values by 16.6 points (95% interval -19.6 to -13.6) and sends 33.5% to a person. In return 9 of 1,686 (0.5%) were wrong, 50 by the strict count.
  Choose it when a wrong value costs you more than a look, for example for large bills or in the first weeks. In the app it is the switch "Require supporting evidence".
- **"Said not present"** was right for 309 of 324 values. The other 15 were printed on the page and missed. They are not in the counts of wrong values.
- **Whole pages.** 82 of 252 pages needed no person, and 68 of these were right in every field. The baseline: 81 and 63.
- **The [curve of version 1](results/gst_risk_coverage.png)** shows Pakka far ahead at smaller shares of wrong values, for example 60.8% against 24.7% accepted at 1% wrong, but these points are picked on the test curve: they are descriptive, nobody could set such a threshold in advance, and they decide nothing.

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
- The rows are small, with 102 to 196 printed values apart from clean (678). Handwriting means handwriting fonts, not real hands. Phone means a simulated phone look, not a photo. All 16 kinds of page: [results/gst.md](results/gst.md).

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
- **Real phone photos** were scored after the main results of version 2: see [Results of version 2](#results-of-version-2).

**Trap bills, a safety check and no benchmark** ([results/attacks/attacks.md](results/attacks/attacks.md)). On 1,600 made-up trap bills Pakka accepted 0 wrong values, GATE 0, and token_rules was wrong on 323 bills
(747 if the model is as sure of wrong values as of right ones). These answers are simulated, Patram does not run, and our rules were developed with this public list, so the zeros only mean that known traps are closed.
Swapped parties are one of these traps, and on the real answers above they still got through.
On traps that had not guided the rules, only the previous version was tried (gate 7, on 1,920 bills): Pakka accepted a wrong value on 16 bills, GATE on 1, token_rules on 523. We then used these failures to correct the rules. That script is kept out of this repository, so you cannot repeat this run.

*Development numbers, not results.* On the 150 `fit` pages, on which Pakka was built, the current version accepted 73.9% of the values with 13 wrong (53 by the strict count) and the baseline 71.1% with 25 wrong (69 by the strict count).
The first version was behind the baseline there, and we redesigned it on these same pages. These numbers are therefore too kind to Pakka; only the test counts (point 16 below).

## Reproduce it, step by step

| Step | Command | Needs |
|---|---|---|
| 1. Recompute the main tables from the stored answers | `python evaluate_v2.py` (version 2: bills and receipts) and `python evaluate.py` (version 1) | laptop |
| 2. The phone photos, both versions, after step 1 | `python evaluate_v2.py --photos` | laptop |
| 3. Known attacks on made-up bills, after step 1 (a safety check, not a benchmark) | `python evaluate.py --attacks` | laptop, about 7 minutes |
| 4. Make version 1's GST pages again with the original fonts; for version 2 see [GST data](docs/notes/gst2_data.md) | see [bench/gst](bench/gst/README.md) | laptop, Playwright, fonts |
| 5. Get the public sets | `python -m bench.public.download cord dude` | 21 GB download, 7 GB kept |
| 6. Make all signals again from pages and stored answers, and compare | `python -m evals.collect --check --tier M --roles fit calibrate test` | pages of steps 4 and 5, Tesseract, RapidOCR; no GPU |
| 7. Ask Patram again and compare | below | the same, and a CUDA GPU |

Steps 4 to 7 cover version 1; for version 2 see [the evaluation notes](docs/notes/v2_evaluation.md). Step 7 writes new answers to a folder of its own. Repeat the first two commands until nothing is missing, because the closer looks depend on the first answers:

```bash
python -m evals.collect --tier M --roles test --cache again --jobs again_jobs
python -m pakka.reader.batch again_jobs --backend cuda --model weights --dtype fp16 --cache again
python evaluate.py --other-engine again
```

The last command applies the same frozen policy to both sets of answers and counts the decisions that change. Some answers may differ: where the two best tokens are almost equal, the GPU, the number
type or the batch size can tip the choice. The frozen plan accepts only the released answers for the main results. They all come from one engine: transformers on a CUDA GPU, fp16.

The order of events can be checked in the git history: the plan (`evals/frozen_plan.json`: weights, thresholds, hashes of code, prompts and data) was committed before the calibration and test pages were read by the model.
Commit messages were tidied before publication, so commit ids differ from those quoted in frozen files; [docs/notes/commit_ids.csv](docs/notes/commit_ids.csv) maps them. Files and dates are unchanged.
[docs/DATA.md](docs/DATA.md) lists what the scripts verify.

Tests without GPU or private data: `python -m pytest tests/test_trust.py tests/test_proof.py tests/test_rules_engine.py tests/test_eval_metrics.py`. On Windows add `--basetemp=local/tmp/pytest`, as [docs/INSTALL.md](docs/INSTALL.md) does with its own folder. The full list is in [docs/INSTALL.md](docs/INSTALL.md).

## Limits and disclosures

The full text of every point is in [docs/notes/disclosures.md](docs/notes/disclosures.md). Points 1 to 21 were written for version 1; most hold for version 2 too. In short:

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
13. **Simulated runs used real test labels** to invent answers. While the evaluation code was checked, two true values of the challenge set were seen. One bug found this way was fixed as a general rule.
14. **Photos** of 16 printed test bills are secondary and never in the headline. They could be taken after the freeze; which bills was declared before it.
15. **The milder error count was added** on 23 December, after seeing `fit` and before opening calibrate or test. The strict count stands beside it everywhere.
16. **Pakka was behind the baseline on `fit`,** and we redesigned its gate on those pages. Only the test result counts, and there the two are not clearly different.
17. **Pakka may change the first reading,** to another reading of Patram that is confirmed independently. A misprint that looks like a misread to every check would be corrected silently.
18. **Versions were chosen on `fit`** by a rule written before the model answered those pages; the version SIGNAL was added later. The version not chosen is shown too.
19. **Repairs after the freeze** are listed, with reasons, at the top of the results. None.
20. **The attack table is made of known attacks.** The gate was built against the same kinds of attack, so that table is a safety check, not an error rate.
21. **Near-duplicate receipts.** 2 of version 1's 60 development receipts look almost the same as 2 of its 80 calibration receipts. No test receipt is involved.
22. **Why there is a second test.** We knew version 1's result before we built version 2. No page of version 1's test or calibration parts guided the training or any choice for version 2. Three unfiltered answers of version 1 were displayed by accident (point 28). The coordinator of the work had seen version 1's test errors and wrote no code of version 2. Version 2 was scored once, on new pages.
23. **The 150 development pages were used many times:** to decide on the adapter, to choose between two training runs, for the weights, the candidate thresholds and the version of the gate. Three checkpoints were looked at on them. The final threshold was chosen by one test on the 400 calibration bills. Figures on the development pages are too kind.
24. **Training and test bills come from one program.** Layouts, merchants and GSTINs are apart, but the way of drawing and the kinds of damage are the same. On real bills the gain of the adapter can be smaller.
25. **How the test layouts were made.** The 8 layouts were written separately, from the bill generator only, without sight of our rules, our results or the training layouts. The hash of their file and of the rendered pages was committed before the adapter was trained. The coordinator looked at one clean bill of each layout to check that it is usable. No model read a test page before the plan was committed.
26. **The second training run is not used.** Run 2 trained on 2,460 new pages and 750 reused ones. It gained 0.1 points on the development pages, and our rule asked for 1. All training attempts together cost 3.90 dollars, the run in use 1.54.
27. **Known faults of the adapter and its data.** On one development page it exchanged supplier and buyer, which original Patram did not do. On 6 of the 2,500 training pages the taxable value was wrongly marked as absent. The labels in Marathi and Gujarati were not checked by a native reader.
28. **An unplanned look.** While the training was prepared, three stored answers of original Patram were printed without a check of which part they came from. They may have been calibration or test pages of version 1. Neither the pages nor their truth were seen, and nothing was changed because of them.
29. **The plan was made in two parts and amended three times.** The first part fixed rules and comparisons before the adapter existed. The amendments came before the second part and before any number from calibration or test pages. One added the descriptive table at the 1% calibration target, after a rehearsal on the development pages. All are listed in `evals2/amendments_stock.json`.
30. **The gate is not quite the same as in version 1.** Both versions use SIGNAL, and the rule for choosing is the same. On the new development answers it chose the variant in which no other reading replaces the first one. A closer look can still confirm a mistake.
31. **Two calibration page texts differ by one token.** Of 33 page texts that two reading jobs asked for twice by mistake, two differed by one token each. We kept the answer stored first. A fresh reading on a GPU can differ in single tokens.
32. **Receipts.** The 254 test receipts are from the official training split of CORD, so Patram may have seen them. That holds for all systems alike. The adapter was not tried on receipts. With 212 calibration receipts we expected no certificate at development coverage.
33. **The phone photos show bills of version 1's test,** which was opened before. The reads of original Patram are those of version 1. The adapter read them in a separate copy of the repository. Its first read finished an hour before the main scoring. Its closer looks came two hours after it: two reading jobs had failed because the session looked for the images in the wrong folder, and they gave zero answers. Weights, thresholds, prompts and code did not change in between, and only counts of finished pages were shown. The photos were scored once.
34. **Not run again for version 2:** DUDE, the challenge bills, the table of known attacks, and the comparison with the injection defence switched off.
35. **A version 3 was tried after the scored run and dropped.** We asked whether the trust layer could accept more on the same stored answers, using the 150 development pages only. The rule was fixed first: at least 3 points more accepted than version 2, at most 3 more errors by the strict count, no more wrong values than token_rules with the adapter, acceptance at most 1 point below it, and no attack accepted that version 2 stops. Three variants gained 0.4, 0.8 and 3.6 points. The third accepted 21 wrong values against 3, and all three accepted planted values that version 2 stops, in the simulation where wrong answers are as sure as right ones. Nothing of it is used, and no new test page was read.
36. **The time estimate is a calculation.** `docs/time_estimate.py` was written after the results were known. Nobody was timed, and the times for finding and comparing a value are our assumptions.

Known ways to a silent error: every source misreads the same character; a GSTIN is printed wrong in a character that looks like another one (Z and 2) and is "corrected"; a printer's name is taken for the supplier by every reading of Patram;
only one OCR engine sees a minus behind a figure.

Pakka helps with data entry. It does not check whether a GSTIN is registered, whether a supplier filed a return, or whether a credit is allowed.

## What is where

| Folder | Content |
|---|---|
| `pakka/` | the system: `reader` (Patram), `rules`, `signals` (evidence, OCR, crops), `trust` (score, thresholds, certificate), `pipeline.py` |
| `evaluate.py`, `evals/` | the evaluation: baselines, metrics, frozen plan, tables, figures |
| `evaluate_v2.py`, `evals2/`, `results_v2/` | the evaluation of version 2: rules, plan in two parts, results |
| `tune/` | training and use of the adapter |
| `cache/`, `cache2/` | the stored answers of Patram, version 1 and version 2 |
| `bench/` | the GST generators, the challenge set, loaders for the public sets, the photo set |
| `app/` | the review desk |
| `tests/` | tests, and the attack generator in `tests/attack` |
| `docs/` | write-up, installation, data, notes |
| `infra/` | scripts for our cloud machines; you do not need them |

## Data and licences

Our code and our synthetic bills are under [Apache-2.0](LICENSE). For the adapter, see the adapter release for its terms; it works only together with Patram 1.5, whose own terms apply. Patram 1.5, the public sets, fonts and libraries keep their own licences: [THIRD_PARTY.md](THIRD_PARTY.md).

No real bill, GSTIN, PAN, bank account or person is in this repository. Our GSTINs pass the check digit but carry an unassigned letter, so none belongs to a real taxpayer.
