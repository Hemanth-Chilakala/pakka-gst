# RapidOCR witness (`pakka/signals/witness_rapid.py`)

A second independent OCR witness built on RapidOCR and PP-OCR ONNX models, running on ONNX Runtime CPU with no PaddlePaddle install. It implements the same interface, `Word` type, integer page-pixel coordinates, and hash-keyed disk cache as `TesseractWitness` (`pakka/signals/witness.py`).

All measurements below were made on the **fit splits only** (150 GST fit pages and 60 CORD fit receipts). Neither calibrate, test, nor challenge pages were opened.

## Code and model licences

| Component | Version / file | Source | Licence | Size / SHA-256 |
|---|---|---|---|---|
| `rapidocr` | `3.10.1` | [RapidAI/RapidOCR](https://github.com/RapidAI/RapidOCR) (PyPI) | Apache-2.0 | runtime package |
| `onnxruntime` | `1.32.0` | [microsoft/onnxruntime](https://github.com/microsoft/onnxruntime) (PyPI) | MIT | CPU runtime |
| `PP-OCRv6_det_small.onnx` | RapidOCR `v3.10.0` | ModelScope `RapidAI/RapidOCR` (`onnx/PP-OCRv6/det/`) | Apache-2.0 | 9.93 MB, `090f04abcd9d…` |
| `PP-OCRv6_rec_small.onnx` | RapidOCR `v3.10.0` | ModelScope `RapidAI/RapidOCR` (`onnx/PP-OCRv6/rec/`) | Apache-2.0 | 21.23 MB, `6f327246b503…` |
| `devanagari_PP-OCRv5_rec_mobile.onnx` | RapidOCR `v3.10.0` | ModelScope `RapidAI/RapidOCR` (`onnx/PP-OCRv5/rec/`) | Apache-2.0 | 7.94 MB, `d6f0a906580e…` |
| `ch_PP-LCNet_x0_25_textline_ori_cls_mobile.onnx` | RapidOCR `v3.10.0` | ModelScope `RapidAI/RapidOCR` (`onnx/PP-OCRv5/cls/`) | Apache-2.0 | 1.02 MB, `54379ae5174d…` |

Full pinned URLs and 64-character SHA-256 digests live in `pakka/signals/download_rapid_models.py`. Total model size on disk is **40.1 MB**. Every recognition model embeds its character dictionary in ONNX metadata, so no separate dictionary file is needed.

### Devanagari support

A licensed Apache-2.0 Devanagari recognition model exists (`devanagari_PP-OCRv5_rec_mobile.onnx`, 568 characters covering ASCII, 128 Devanagari code points, and `₹`). Running it as the sole recogniser degrades English and digits (`₹` read as `र`, ASCII digits shifted to Devanagari digits, CORD fit dropping from `97.4%` to `93.3%`). `RapidWitness` therefore uses `PP-OCRv6_rec_small` as the primary recogniser and invokes `devanagari_PP-OCRv5_rec_mobile` only on lines where the primary output is empty, low-confidence (`< 0.80`), or contains non-ASCII/CJK characters, accepting the Devanagari reading only when it contains Devanagari script and beats the primary score. On GST fit this lifts Devanagari truth fields from `3/34` to `8/34` (`bilingual` condition `87.4%` to `91.6%`) with zero loss on English or CORD receipts. Tesseract's `eng+hin` LSTM still leads on long Devanagari lines (`21/34` on the 34 Devanagari truth fields).

## Setup and usage

Models are downloaded once by a standalone script and verified against their pinned SHA-256 hashes. `RapidWitness` never touches the network at run time; if the engine or any model file is missing, uncached calls return `None` while cached pages replay normally.

```bash
pip install rapidocr==3.10.1 onnxruntime==1.32.0 opencv-python-headless
python -m pakka.signals.download_rapid_models            # downloads 40.1 MB to $PAKKA_RAPID_MODELS or ~/models/rapidocr
python -m pakka.signals.download_rapid_models --check    # verify hashes without network access
python -m pakka.signals.witness_rapid IMAGES_FOLDER --cache cache/witness_rapid --procs 3
```

## How `RapidWitness` works

- **Word splitting from character positions.** RapidOCR is called with `return_word_box=True` and `return_single_char_box=True`, which derives per-character quads from CTC token column indices (`CalRecBoxes`). Contiguous non-whitespace character runs are grouped into `Word(text, (x0, y0, x1, y1), conf, line)` using the exact character-quad bounds rather than equal-width line slicing, and clamped strictly inside `(0, 0, width, height)`.
- **Page-level orientation detection (`0° / 90° / 180° / 270°`).** If at least `65%` of detected lines are vertical (`h > 1.5 w`), the page is treated as sideways (`90°` or `270°`), resolved with the 1 MB text-line orientation classifier on up to 16 wide lines, read upright, and every box is mapped back into the input image's pixel coordinates. For `180°` upside-down pages, the classifier votes on up to 16 wide lines (`~15 ms/page`); a `180°` re-read is accepted only if primary recognition confidence rises by more than `0.05`, giving zero false flips on all 150 upright GST fit pages and 60 CORD fit receipts.
- **Crop re-reads (`look`).** Runs detection and recognition directly on the crop (padding minimally to `36 px` only when a side is shorter than RapidOCR's `30 px` minimum), with a direct recognition fallback if detection returns no boxes on a tight single-line crop.

## Cheap improvements tested on fit

Each change was tested on fit against the `PP-OCRv6_det_small` + `PP-OCRv6_rec_small` (`limit_side_len=1280`) baseline and kept only if it helped on fit.

| Experiment | Scope on fit | Result vs baseline | Decision |
|---|---|---|---|
| Recogniser choice: `en_PP-OCRv5_rec_mobile` vs `PP-OCRv6_rec_small` | 150 GST + 60 CORD | GST `89.1%` vs `90.0%`, CORD `96.5%` vs `97.4%`, slower (`8.75` vs `5.61 s/pg` 1T) | Keep `PP-OCRv6_rec_small` |
| Two-stage Devanagari fallback (`devanagari_PP-OCRv5_rec_mobile`) | 150 GST + 60 CORD | GST `89.7% -> 90.0%` (`bilingual` `87.4% -> 91.6%`), CORD unchanged `97.4%` | **Keep** |
| Input size: `det limit_side_len = 960` | 150 GST + 60 CORD | GST `89.5%` (`-0.5 pp`), CORD `97.4%` | Drop |
| Input size: `det limit_side_len = 1600 / 1920` (no upscale) | 48 hard GST pages | `78.9%` / `79.8%` vs `80.0%` at `1280`, slower | Drop (keep `1280`) |
| Input size: bicubic upscale of small pages (`< 1300 px` to `1400/1600/1920`) | 17 small GST pages | `67.1%` / `63.2%` / `66.4%` vs `67.1%` baseline | Drop |
| Contrast: LAB CLAHE (`clipLimit=1.5`) | 48 hard GST pages | `79.3%` vs `80.0%` baseline | Drop |
| Contrast: percentile stretch + unsharp mask | 48 hard GST pages | `78.2%` vs `80.0%` baseline | Drop |
| Enlarging the line: `unclip_ratio = 1.8` | 48 hard GST pages | `78.9%` vs `80.0%` baseline (merges adjacent columns) | Drop (keep `1.5`) |
| Enlarging the line: crop upscaling/padding before rec | 48 hard GST pages | `71.3%` vs `80.0%` baseline | Drop |
| Enlarging the line in `look(crop)`: `2x` + 16 px border vs raw det+rec | 120 hard GST field crops | `76.7%` vs `78.3%` raw det+rec (`71.7%` rec-only) | Keep raw det+rec + `<36 px` pad & rec fallback |
| Per-line `use_cls=True` on every line | 48 hard GST pages | `78.9%` vs `80.0%` baseline (short numbers false-flipped) | Drop |
| Page-level `0° / 90° / 180° / 270°` angle detection | 150 upright GST + 12 pages × `{90,180,270}°` | `0` false flips on upright; `180°` `2.4% -> 64.0%`, `270°` `4.0% -> 76.0%`, `90°` `81.6%` (`12/12` detected) | **Keep** |

## Benchmark on fit splits

For every printed, legible field with a truth box, a field counts as a **hit** when the engine shows the whole value (after project normalisation in `bench/gst/text.py` and `bench/public/cord.py`, checked via `pakka.signals.evidence` on GST and truth-box word overlap on both sets) at the truth box. It counts as **wrong** when the engine prints text overlapping the truth box (`>= 0.4` word-area overlap) without containing the right normalised value. The remaining fields are misses (no words at the truth box).

### Speed (8-CPU VM, capped at 4 CPUs)

| Engine | GST 150 pages (4 workers × 1T wall / 1T CPU) | CORD 60 receipts (4 workers × 1T wall / 1T CPU) | Single-page warm (`threads=4`, 10-page mean) |
|---|---|---|---|
| Tesseract (`v2-eng+hin-psm3-2200`) | `0.68 s/pg` wall (`2.63 s/pg` 1T) | `0.33 s/pg` wall (`1.20 s/pg` 1T) | `2.63 s/pg` GST, `1.20 s/pg` CORD (1T) |
| Rapid (`v1-ppocrv6s-deva-ori-1280`) | `1.87 s/pg` wall (`7.31 s/pg` 1T) | `0.48 s/pg` wall (`1.75 s/pg` 1T) | `1.32 s/pg` GST, `0.47 s/pg` CORD |

### GST fit (150 pages, 1,470 printed and legible fields) — by condition

| Condition | n | Tesseract right | Tesseract wrong | Rapid right | Rapid wrong | Either right | Rapid − Tess |
|---|---:|---:|---:|---:|---:|---:|---:|
| **ALL** | **1,470** | **64.4%** | **23.3%** | **90.0%** | **9.4%** | **92.7%** | **+25.6 pp** |
| benign_instruction | 64 | 67.2% | 17.2% | 95.3% | 4.7% | 96.9% | +28.1 pp |
| bilingual | 95 | 83.2% | 13.7% | 91.6% | 8.4% | 96.8% | +8.4 pp |
| blur | 66 | 30.3% | 37.9% | 86.4% | 13.6% | 89.4% | +56.1 pp |
| clean | 168 | 86.3% | 13.1% | 98.8% | 1.2% | 98.8% | +12.5 pp |
| combined | 132 | 43.2% | 35.6% | 76.5% | 21.2% | 80.3% | +33.3 pp |
| handwriting | 110 | 57.3% | 35.5% | 87.3% | 12.7% | 90.0% | +30.0 pp |
| injection | 102 | 74.5% | 20.6% | 95.1% | 4.9% | 97.1% | +20.6 pp |
| missing | 117 | 76.1% | 12.8% | 94.9% | 5.1% | 97.4% | +18.8 pp |
| occlusion | 139 | 68.3% | 25.2% | 90.6% | 7.9% | 93.5% | +22.3 pp |
| phone | 117 | 23.1% | 30.8% | 76.1% | 22.2% | 76.1% | +53.0 pp |
| photocopy | 104 | 70.2% | 27.9% | 83.7% | 15.4% | 91.3% | +13.5 pp |
| printed_wrong | 152 | 80.9% | 13.8% | 95.4% | 3.9% | 98.7% | +14.5 pp |
| skew | 104 | 53.8% | 26.9% | 96.2% | 3.8% | 97.1% | +42.3 pp |

### GST fit (150 pages, 1,470 printed and legible fields) — by field

| Field | n | Tesseract right | Tesseract wrong | Rapid right | Rapid wrong | Either right | Rapid − Tess |
|---|---:|---:|---:|---:|---:|---:|---:|
| **ALL** | **1,470** | **64.4%** | **23.3%** | **90.0%** | **9.4%** | **92.7%** | **+25.6 pp** |
| amount_in_words | 121 | 65.3% | 28.1% | 72.7% | 24.8% | 81.8% | +7.4 pp |
| buyer_gstin | 115 | 49.6% | 38.3% | 88.7% | 11.3% | 88.7% | +39.1 pp |
| cgst | 107 | 61.7% | 21.5% | 91.6% | 7.5% | 93.5% | +29.9 pp |
| igst | 88 | 63.6% | 21.6% | 94.3% | 5.7% | 96.6% | +30.7 pp |
| invoice_date | 137 | 69.3% | 17.5% | 94.2% | 5.8% | 95.6% | +24.8 pp |
| invoice_no | 136 | 55.1% | 30.9% | 91.9% | 7.4% | 93.4% | +36.8 pp |
| place_of_supply | 108 | 79.6% | 9.3% | 83.3% | 13.9% | 92.6% | +3.7 pp |
| sgst | 107 | 59.8% | 24.3% | 93.5% | 6.5% | 93.5% | +33.6 pp |
| supplier_gstin | 126 | 68.3% | 26.2% | 97.6% | 2.4% | 97.6% | +29.4 pp |
| supplier_name | 145 | 86.9% | 7.6% | 96.6% | 3.4% | 98.6% | +9.7 pp |
| taxable_value | 137 | 57.7% | 29.2% | 91.2% | 8.0% | 92.7% | +33.6 pp |
| total | 143 | 53.8% | 25.2% | 83.9% | 16.1% | 87.4% | +30.1 pp |

Complement on GST fit: both right `907`, Rapid only `416`, Tesseract only `39` (14 Devanagari fields, plus photocopy `/-` read as `1-` and merged English spaces), neither `108`.

### CORD fit (60 receipts, 231 present fields) — by field

| Field | n | Tesseract right | Tesseract wrong | Rapid right | Rapid wrong | Either right | Rapid − Tess |
|---|---:|---:|---:|---:|---:|---:|---:|
| **ALL** | **231** | **34.6%** | **13.4%** | **97.4%** | **2.2%** | **97.8%** | **+62.8 pp** |
| card_paid | 7 | 14.3% | 0.0% | 100.0% | 0.0% | 100.0% | +85.7 pp |
| cash_paid | 44 | 40.9% | 11.4% | 100.0% | 0.0% | 100.0% | +59.1 pp |
| change | 47 | 38.3% | 10.6% | 95.7% | 2.1% | 97.9% | +57.4 pp |
| discount | 7 | 28.6% | 14.3% | 85.7% | 14.3% | 85.7% | +57.1 pp |
| service_charge | 6 | 33.3% | 33.3% | 100.0% | 0.0% | 100.0% | +66.7 pp |
| subtotal | 42 | 42.9% | 11.9% | 97.6% | 2.4% | 97.6% | +54.8 pp |
| tax | 20 | 35.0% | 10.0% | 100.0% | 0.0% | 100.0% | +65.0 pp |
| total | 58 | 24.1% | 19.0% | 96.6% | 3.4% | 96.6% | +72.4 pp |

Complement on CORD fit: both right `79`, Rapid only `146`, Tesseract only `1`, neither `5`.

## Recommendation

**Add `RapidWitness` to Tesseract** (run both witnesses together, rather than replacing Tesseract).

- **Why add it:** Rapid raises whole-value recall at the truth box by **+25.6 pp** on GST fit (`64.4% -> 90.0%`, with **+53.0 pp** on phone photos, **+56.1 pp** on blur, and **+42.3 pp** on skew) and **+62.8 pp** on CORD receipts (`34.6% -> 97.4%`), while cutting wrong values at the truth box by **2.5×** on GST (`23.3% -> 9.4%`) and **6×** on CORD (`13.4% -> 2.2%`).
- **Why keep Tesseract alongside it:** Keeping Tesseract adds another **+2.7 pp** on GST fit (`90.0% -> 92.7%`, 39 fields), concentrated in Devanagari (`bilingual` `91.6% -> 96.8%`, `place_of_supply` `83.3% -> 92.6%`, `amount_in_words` `72.7% -> 81.8%`) and photocopy slash/spacing errors (`photocopy` `83.7% -> 91.3%`). Two genuinely independent OCR architectures also provide stronger contradiction checks at the truth box at modest CPU cost (`~0.68 s/pg` Tesseract + `~1.87 s/pg` Rapid in 4-worker batch).
