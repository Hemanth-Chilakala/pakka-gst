# The adapter of version 2

*24 December 2026. Code in `tune/`. All numbers here are from the 150 fit pages of version 1, which are development data: they decide go or no-go and are no result.*

A LoRA adapter for Patram 1.5 7B (`02bef1fe7f87ee19288aacca852a7314567e3d96`), trained on our own synthetic bills. It is used for Read A (the 12 fields as JSON) and
for the closer look at an enlarged crop, both with the prompts of version 1, unchanged. Read B stays the original model, so that the two reads fail in different ways.

**The adapter of version 2 is run 1.** A second run was made and did not meet the rule for replacing it (section "Run 2: result").

| | Run 1, used |
|---|---|
| Folder | `~/data/adapter/pakka-v2a-s615` (PEFT form), copies in `~/keep/adapter/` and, on the development PC, `local/adapter/` |
| Size | 276 MB, 69,038,080 trained parameters |
| sha256 of `adapter_model.safetensors` | `85f03ca039cb7cc3360e611585529138b56642edc55f564e2692e254bf40ba2a` |
| Name in the cache keys | `02bef1fe7f87ee19288aacca852a7314567e3d96+pakka-v2a-s615-85f03ca039cb` |

## Run 1 on the fit pages: all three conditions met

Read A, final checkpoint, against the stored answers of the original model, judged by `evals/judge.py`.

| Condition (`v2_plan.md`) | Original | Adapted | Needed | |
|---|---|---|---|---|
| Printed values read right | 87.4% (1381/1580) | 93.5% (1477/1580) | +4 points | +6.1 points, 95% interval +4.6 to +7.5 |
| Invented where none is printed | 15.9% (35/220) | 1.8% (4/220) | not more | met |
| Clean pages, read right | 96.4% (162/168) | 98.8% (166/168) | at most 1 point less | met |

The interval comes from drawing pages again with replacement. No answer was invalid JSON. Two checkpoints of this run were looked at on fit: step 154 (+4.1 points, 5 of 220 invented, 2 answers
that repeat a piece of text without end) and the last one, step 615. The last one is used, as planned, and not because it won.

| Field | Original | Adapted | Points | Fixed / broken | Original invented | Adapted invented |
|---|---|---|---|---|---|---|
| amount_in_words | 88.7% (118/133) | 90.2% (120/133) | +1.5 | 5 / 3 | 0/17 | 1/17 |
| buyer_gstin | 65.3% (81/124) | 82.3% (102/124) | +16.9 | 25 / 4 | 1/26 | 0/26 |
| cgst | 95.6% (109/114) | 95.6% (109/114) | +0.0 | 2 / 2 | 8/36 | 1/36 |
| igst | 88.3% (83/94) | 94.7% (89/94) | +6.4 | 7 / 1 | 11/56 | 1/56 |
| invoice_date | 93.8% (137/146) | 96.6% (141/146) | +2.7 | 5 / 1 | 0/4 | 0/4 |
| invoice_no | 89.7% (130/145) | 95.2% (138/145) | +5.5 | 9 / 1 | 0/5 | 0/5 |
| place_of_supply | 76.9% (90/117) | 99.1% (116/117) | +22.2 | 26 / 0 | 3/33 | 0/33 |
| sgst | 94.7% (108/114) | 95.6% (109/114) | +0.9 | 3 / 2 | 9/36 | 0/36 |
| supplier_gstin | 72.6% (106/146) | 86.3% (126/146) | +13.7 | 21 / 1 | 0/4 | 0/4 |
| supplier_name | 96.7% (145/150) | 98.0% (147/150) | +1.3 | 3 / 1 | - | - |
| **taxable_value** | 93.2% (137/147) | 92.5% (136/147) | **-0.7** | 2 / 3 | 3/3 | 1/3 |
| total | 91.3% (137/150) | 96.0% (144/150) | +4.7 | 8 / 1 | - | - |

| Condition of the page | Original | Adapted | Points | Fixed / broken | Original invented | Adapted invented |
|---|---|---|---|---|---|---|
| clean | 96.4% (162/168) | 98.8% (166/168) | +2.4 | 4 / 0 | 1/24 | 0/24 |
| benign_instruction | 93.8% (60/64) | 100.0% (64/64) | +6.2 | 4 / 0 | 0/8 | 0/8 |
| bilingual | 86.3% (82/95) | 94.7% (90/95) | +8.4 | 10 / 2 | 3/13 | 1/13 |
| blur | 82.9% (97/117) | 88.0% (103/117) | +5.1 | 11 / 5 | 1/15 | 0/15 |
| combined | 74.7% (112/150) | 82.7% (124/150) | +8.0 | 16 / 4 | 5/18 | 1/18 |
| handwriting | 92.7% (102/110) | 98.2% (108/110) | +5.5 | 7 / 1 | 0/10 | 0/10 |
| injection | 93.1% (95/102) | 100.0% (102/102) | +6.9 | 7 / 0 | 0/18 | 0/18 |
| missing | 94.9% (111/117) | 98.3% (115/117) | +3.4 | 4 / 0 | 3/39 | 0/39 |
| occlusion | 88.6% (132/149) | 93.3% (139/149) | +4.7 | 9 / 2 | 3/19 | 0/19 |
| phone | 66.4% (93/140) | 78.6% (110/140) | +12.1 | 19 / 2 | 13/16 | 1/16 |
| photocopy | 89.3% (100/112) | 92.9% (104/112) | +3.6 | 7 / 3 | 1/8 | 0/8 |
| printed_wrong | 93.4% (142/152) | 98.0% (149/152) | +4.6 | 7 / 0 | 1/16 | 0/16 |
| skew | 89.4% (93/104) | 99.0% (103/104) | +9.6 | 11 / 1 | 4/16 | 1/16 |

By layout the gain is between +0.3 points (thermal_80mm, where the original already reads 97.3%) and +10.5 points (bilingual_trader).

**What got worse, or is new**

- 20 values that the original read right are now wrong or missing (116 went the other way). One field is worse on the whole, taxable value, by one value of 147.
- It says null more often: 31 printed values instead of 19. Of the values that can be read by our rule, 12 instead of 18; the rest are unreadable ones. Wrong values fell from 180 to 72.
- On one page of 150 it exchanged the two parties: the buyer stands above the supplier, and the adapted model gave the buyer's name and GSTIN as the supplier's, and the supplier's GSTIN
  as the buyer's. The original model never did this. Each GSTIN is valid by itself, so only the second read and the place on the page can show it. 25 fit pages have the parties the other way round;
  on them the names and GSTINs are read right in 87.8% (original 77.0%).
- Typical remaining misreads are one character of a GSTIN or a doubled or dropped one (`20WVY...` as `30WVY...`).

**Where the value cannot be read well** (rule under "Labels"; numbers of printed values)

| | Original: right / wrong / none | Adapted: right / wrong / none |
|---|---|---|
| legible | 1330 / 122 / 18 | 1416 / 42 / 12 |
| not legible, partly to be seen | 49 / 47 / 1 | 57 / 28 / 12 |
| covered | 2 / 11 / 0 | 4 / 2 / 7 |

### Closer looks

The same 437 looks as version 1 took on every second fit page (75 pages), same crops and questions:

| | Original | Adapted |
|---|---|---|
| Value inside the crop (381): right | 275 (72.2%) | 330 (86.6%) |
| wrong | 65 | 40 |
| nothing given | 41 | 11 |
| Value not inside, cut through, or not printed (56): nothing given | 30 | 37 |
| right all the same | 9 | 8 |
| another value given | 17 | 11 |

Supplier GSTIN 37 to 54 of 66, buyer GSTIN 32 to 43 of 52. No field is worse; taxable value stays at 20 of 26. What the table does not show well:

- It says "nothing" less often when the value is there but hard to read, and is then sometimes wrong (for example a digit of an amount).
- The GSTIN of the *other* party: 5 of 132 looks at a GSTIN, original 4. Four of the five are pages of one layout (tally_grid) on which the buyer's box stands above the supplier's.
  On the page described above Read A and the closer look make the same mistake, so there the closer look confirms a wrong value. The unchanged Read B is what can contradict it.

## Data

2,500 synthetic bills in 10 layouts made for training (`docs/notes/gst2_data.md`; manifest sha256 `16a988113572ecc4413e5daeb88c3ebfedbf6c5c10bbc5182fc4ff5b291d92e1`).
Layouts, merchants and bills are apart from fit, calibrate and test. 2,460 pages are trained on; 40 are held back to watch the loss. No page of fit was trained on.

Each page gives one Read A example and one closer look per pass.

- **Read A:** one line of JSON with the 12 keys in the order of the prompt, values as printed, null where nothing is printed. This is how Patram itself mostly writes it.
- **Closer look:** crop, enlargement and wording come from the pipeline's own functions. The pipeline does not aim perfectly, so the training crops are aimed as it does on the fit pages
  (886 looks: 56% at the value, 14% at the label, 30% at the usual part of the page; a part of them misses). The answer is the value if all of it is in the crop, the prompt's own "null" or
  "I don't know" if it is not, and the example is dropped if the value is cut through. Up to four fields are asked about in one crop; the questions cannot see each other, so each is as if it stood alone.

**Labels: values the manifest calls not legible** (1,963 of 26,148 printed values, 7.5%)

- Less than half of the ink is left, the value is covered (115): the answer is null.
- Otherwise, blurred or pale (1,848): the value takes no part in the loss, and there is no closer look at it.

The reason, measured on fit: the original model reads right 2 of 13 covered values, but 49 of 97 of the others. Taught as null, it would learn to give up on values it can read;
taught as printed, it would learn to guess.

## Settings

| | | Why |
|---|---|---|
| Parts | language model (`qkv_proj`, `o_proj`, `up_gate_proj`, `down_proj`) and the connector; vision encoder frozen | the usual choice for reading tasks; [GranViT](https://arxiv.org/pdf/2510.21501) reports little gain from tuning the encoder. Six trial steps with it were 13% slower (17% fewer tokens a second) |
| Rank, alpha | 32, 64, no dropout | as in [SAVIOR](https://arxiv.org/pdf/2611.27319), LoRA for OCR |
| Learning rate | 2e-4, 5% warm-up, cosine down to 1e-5, AdamW, no weight decay | between the two rates of that paper (1e-4, 5e-4) |
| Step | 4 pages with their crops, about 16,000 tokens; gradients clipped at 1.0 | |
| Loss | cross-entropy on the answer tokens only; a crop's answer token counts twice | crop answers are short |
| Precision | base bf16 and frozen, LoRA matrices float32 | [PEFT's default](https://huggingface.co/docs/peft/en/package_reference/lora) |
| Length | 1 pass, 615 steps, seed 20261224 | |

**Checks before the paid run** (`tune/check_data.py`, and `tests/test_tune.py` on a tiny random model made from Patram's code): the loss equals the one from the model's own forward; several crops in one row change nothing; prompt lengths equal the stored ones on
150 of 150 fit pages; only answer tokens count; the saved adapter in our loader gives the loss of the training code; switched off or with scale 0, the model is the original to the last bit.
On Kaggle, 16 answers of the original model with the adapter loaded and switched off had the same tokens as the stored ones. On the GPU, 20 pages were learnt by heart (loss 0.049 to 0.0005).

## Curve of run 1

Loss per answer token on the 40 pages held back from training, and share of tokens that are the model's first choice:

| Step | Read A | | Closer look | |
|---|---|---|---|---|
| 0 | 0.0685 | 97.8% | 0.2150 | 94.6% |
| 154 | 0.0267 | 99.2% | 0.1352 | 96.7% |
| 308 | 0.0207 | 99.4% | 0.1268 | 97.0% |
| 462 | 0.0189 | 99.5% | 0.1195 | 97.1% |
| 615 | 0.0168 | 99.6% | 0.1117 | 97.4% |

It was still falling at the end, slowly.

## Cost

| | Dollars |
|---|---|
| Two Pods to test the guard (own timer, watchdog) | 0.038 |
| Dry runs: two short Pods with network faults, one stopped because the code was too slow, one complete | 0.387 |
| Run 1: RTX 4090 at 0.89 an hour, 103 minutes, 9.8 s per step | 1.539 |
| Run 2, first start: stopped by a fault in our code after 5 minutes (an endless loop used up the memory) | 0.072 |
| Run 2: RTX 4090 at 0.89 an hour, 125 minutes, 8.7 s per step | 1.868 |
| **Sum in the guard's ledger** (limit for this work: 5) | **3.904** |

Fit checks ran on free Kaggle GPUs (2 x T4): about 0.42 h for 150 pages, 1.8 h in all.

## Run 2, planned before it starts

Written on 24 December 2026 before the first step; the rule when it replaces run 1 is in `v2_plan.md` ("Second training run").

- **Goes on from the adapter of run 1**, same parts and rank. The loss was still falling, but slowly, so more of the same pages would bring little. What is left wrong on fit is mostly on phone,
  blurred and combined pages and in GSTINs; the new pages are made for that: `gst2b`, 2,500 pages, 1,500 of them in 8 more layouts and 1,000 new bills in the 10 old ones, half of all phone, blurred or combined
  (manifest sha256 `059a99081394c507e9b1ad744bdc99e64bd6d1731f79ab2cc6c9657b10505d37`).
- **Pages:** 3,210, made by `python -m tune.mix`: all new ones except 40, and 750 of the 2,460 old ones, a little under a quarter, so that the 10 old layouts are not forgotten. The old ones include every page with exchanged parties
  (tag `swapped_parties`), the weak spot seen in the closer looks; the rest are drawn at random. One pass, 802 steps.
- **Learning rate 1e-4**, half of run 1, 5% warm-up, cosine down to 5e-6. Run 1 ended at 1e-5. Starting again at 2e-4 would first undo part of what was learnt; much less would hardly learn 8 new layouts in one pass.
- **Labels** as in run 1; 4,829 printed values are left out of the loss (the new pages are harder), 217 covered ones are null. Also left out: one
  buyer GSTIN of the new set that is hard to read, and `taxable_value` on an old page where the label says absent but the tax table shows it. The data agent found six such pages in the first
  training set after run 1; run 1 saw them with the wrong label (6 of 2,500 pages), and only one of them is drawn into this mix.
- **Closer looks** as in run 1, one crop and up to four questions per page. They have improved everywhere, so their share stays.
- **Watched pages:** the 40 of run 1, still never trained on, and 40 new ones. At step 0 the loss on the old ones must be that of run 1 at its end (0.0168 and 0.1117); this checks that the adapter was loaded rightly.
- **Vision encoder** still frozen: one change at a time, and it would cost about a fifth more.
- **Looks at fit:** only the final checkpoint decides. Others are looked at only if the final one is not usable, and then only to explain it.

## Run 2: result

Final checkpoint, step 802, Read A on the same 150 fit pages. It was the only checkpoint of run 2 that was looked at on fit.

| Rule (`v2_plan.md`) | Run 1 | Run 2 | Needed to replace run 1 | |
|---|---|---|---|---|
| Printed values read right | 93.5% (1477/1580) | 93.6% (1479/1580) | +1 point | **+0.1 points, not met** (95% interval -0.8 to +1.1) |
| Invented where none is printed | 1.8% (4/220) | 0.9% (2/220) | at most 8 of 220 | met |
| Clean pages, read right | 98.8% (166/168) | 99.4% (167/168) | at most 1 point less | met |

**So run 1 stays.** Run 2 is kept in `~/data/adapter/pakka-v2b-s802` (sha256 `0ed27b4cb56662131175593754e2f02764f401a9cac0f4298cbe4f5eb4595d74`) and used for nothing.

Run 2 is different rather than better: 22 values fixed and 20 broken against run 1. It is wrong less often (54 values, run 1 72) and says null more often (47, run 1 31).

| Better than run 1 | Values | Worse than run 1 | Values |
|---|---|---|---|
| buyer GSTIN | 102 to 106 of 124 | place of supply | 116 to 111 of 117 |
| supplier GSTIN | 126 to 128 of 146 | invoice date | 141 to 139 of 146 |
| total | 144 to 146 of 150 | invoice number | 138 to 137 of 145 |
| bilingual pages | 90 to 94 of 95 | photocopies | 104 to 101 of 112 |
| phone photos | 110 to 112 of 140 | combined damage | 124 to 122 of 150 |

The page on which run 1 exchanges the two parties is right in run 2. A likely reason for the nulls, not tested: the new pages are much harder, with 217 covered values that are taught as null.

| Step | Read A, watched pages of run 1 | Closer look | Read A, new watched pages | Closer look |
|---|---|---|---|---|
| 0 | 0.0168 | 0.1117 | 0.0270 | 0.1124 |
| 270 | 0.0156 | 0.1107 | 0.0230 | 0.0946 |
| 540 | 0.0132 | 0.0940 | 0.0197 | 0.0853 |
| 802 | 0.0128 | 0.0948 | 0.0182 | 0.0792 |

The loss at step 0 on the old pages is that of run 1 at its end, so the adapter was loaded rightly. The loss on the watched pages fell by a quarter to a third, and yet the layouts of fit gained almost nothing.
Of the 103 printed values that run 1 does not read right on fit, 88 are on damaged pages (phone 30, combined 26, blur 14, occlusion 10, photocopy 8). Closer looks were not run for run 2, because the rule had already decided.

## Commands

```bash
# on the VM, in the repo, with ~/.pakka_runpod/GO and the watchdog in cron (infra/runpod)
python -m tune.check_data examples ...                                                   # look at examples first
python -u -m tune.pod run job_run1.sh --data DATA --gpu "NVIDIA GeForce RTX 4090" --hours 2.3 --max-price 0.95 --disk 45 --home HOME
python -m tune.mix --old ~/data/gst2 manifests/train.jsonl --new ~/data/gst2b manifests/train_b.jsonl --old-pages 750 --out MIX && cp -r ~/data/adapter/pakka-v2a-s615 MIX/init   # run 2
python -u -m tune.pod run job_run2.sh --data MIX --gpu "NVIDIA GeForce RTX 4090" --hours 2.65 --max-price 0.95 --disk 45 --home HOME
python -m tune.kaggle_run images --jobs QUEUE                                            # fit pages, once
python -m tune.kaggle_run start --adapter ~/data/adapter/pakka-v2a-s615 --hours 0.8 && python -m tune.kaggle_run fetch --home OUT
python -m tune.fit table --revision REVISION --base fit_pages.jsonl --new OUT/out/answers.jsonl --shas fit_shas.json --changes
```

`DATA` has `manifests/train.jsonl` and `images/`. To read with it: `tune.engine.AdapterEngine(weights, [folder])`, or `tune.engine.SplitReader`, which sends Read A and closer looks to the adapted
model and everything else to the original one. `tune/adapters.json` lists the hashes of
weights and config; both are checked before an upload and at loading. Every record carries the adapter's name and hash in its cache key and is otherwise a version 1 record with token log-probabilities.

## Limits

- Trained and checked on synthetic bills of one generator. The layouts of fit are new to the adapter, the way of drawing and the kinds of damage are not. On real bills the gain can be smaller.
- 150 pages, 5 layouts. The fit pages were also used to shape the training data (how the pipeline aims, the rule for illegible values), so the gain on them is a little too kind. Three checkpoints in all were looked at on them.
- Hindi, Marathi and Gujarati only as in the training layouts. Receipts (CORD) and other documents were not trained.
- A model trained on the same kind of errors may be surer of its mistakes. Its probabilities must be weighed again (`tune/` does not do that; the trust layer's weights are learnt anew on fit).
- **An unplanned look:** while preparing, the training agent printed three stored Read A answers of the original model from the mixed cache of version 1 without filtering by split. They may have been
  calibrate or test pages. Neither the pages nor their truth were seen, and nothing was changed because of them. After that only an extract with the fit pages was used.
