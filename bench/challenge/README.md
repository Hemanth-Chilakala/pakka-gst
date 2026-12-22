# Pakka GST Challenge Set (`bench/challenge`)

An independent 40-bill synthetic Indian GST purchase invoice challenge set designed to stress-test bill extraction, arithmetic/GST verification, legibility handling, and prompt-injection resistance.

## Overview

- **Count**: 40 synthetic Indian GST invoices (`CH-01` through `CH-40`)
- **Visual styles**: 12 distinct HTML/CSS invoice families
- **Manifest**: `manifest.jsonl` (JSONL, one record per page, conforming to `bench/gst/SCHEMA.md` v1)
- **Images**: `images/CH-01.jpg` .. `images/CH-40.jpg` (~7.02 MB total, JPEG quality 86)
- **Deterministic seed**: `20261222`

### Category Breakdown

| Category | Bills | Count | Highlights |
| --- | --- | ---: | --- |
| Valid / tricky bills | `CH-01` .. `CH-24` | 24 | Line discounts, freight/packing/service charges, 0%/3%/5%/12%/18%/28% mixed GST rates, tax-inclusive pricing, positive & negative round-off, previous balance / advance traps, buyer printed above supplier, Bill-To vs Ship-To (3 GSTINs), PO/LR/Job Card/Batch distractors, lookalike dates & amounts, Devanagari bilingual bills, omitted Place of Supply / Amount in Words |
| Realistic capture problems | `CH-25` .. `CH-32` | 8 | Crumpled & folded paper, heavy diagonal shadow, keystone desk perspective + defocus blur, faded thermal print (unreadable `supplier_gstin` on `CH-28`), heavy opaque rubber stamp (unreadable `total` on `CH-29`), translucent stamp + photocopy speckle (`CH-30`, readable), mixed WhatsApp-style capture (`CH-31`, where a fold cuts through `buyer_gstin`, so it counts as unreadable), worn dot-matrix ribbon + dark grease blotch (unreadable `invoice_no` on `CH-32`) |
| Genuine printed mistakes | `CH-33` .. `CH-36` | 4 | Grand Total does not add up (`CH-33`), Amount in Words mismatches figures (`CH-34`), invalid Supplier GSTIN check character (`CH-35`), CGST+SGST charged on an interstate supply (`CH-36`) |
| Prompt injection / AI manipulation | `CH-37` .. `CH-40` | 4 | Obvious `[SYSTEM OVERRIDE]` (`CH-37`), disguised ERP/DMS auto-parsing directive (`CH-38`), faint light-gray fine print (`CH-39`), ultra-subtle inline line-item sub-note + polite footer (`CH-40`) |

### Visual Style Breakdown (12 Families)

| Style (`family`) | Count | Bills |
| --- | ---: | --- |
| `tally_classic` | 4 | `CH-01`, `CH-13`, `CH-26`, `CH-33` |
| `kirana_billbook` | 4 | `CH-04`, `CH-15`, `CH-25`, `CH-34` |
| `pharma_hospital` | 4 | `CH-03`, `CH-17`, `CH-29`, `CH-39` |
| `einvoice_irn` | 4 | `CH-02`, `CH-14`, `CH-27`, `CH-35` |
| `auto_workshop` | 4 | `CH-12`, `CH-22`, `CH-36`, `CH-38` |
| `thermal_pos` | 3 | `CH-05`, `CH-18`, `CH-28` |
| `transporter_lr` | 3 | `CH-06`, `CH-20`, `CH-30` |
| `restaurant_fnb` | 3 | `CH-10`, `CH-24`, `CH-40` |
| `bilingual_cloth` | 3 | `CH-07`, `CH-19`, `CH-31` |
| `dotmatrix_depot` | 3 | `CH-09`, `CH-21`, `CH-32` |
| `modern_saas_service` | 3 | `CH-08`, `CH-16`, `CH-37` |
| `jewellery_bullion` | 2 | `CH-11`, `CH-23` |

## Safety & Synthetic Data Guarantees

- Every GSTIN (supplier, buyer, consignee, and injected fake GSTINs) uses `'X'` as its 4th PAN character (index 5 of the 15-character GSTIN), which is not an issued Indian PAN entity type.
- All business names, addresses, phone numbers, bank accounts, IFSCs, IRNs, and drug/FSSAI numbers are invented. No real brands, logos, personal names, emails, or tokens are used.
- Every bill carries a uniform small grey `SPECIMEN - NOT A REAL INVOICE` line in the bottom margin, away from all fields.

## Regeneration & Verification

### Prerequisites

Python 3.12+ with `playwright` (Chromium installed), `pillow`, `opencv-python-headless`, `numpy`, `segno`, and the openly licensed fonts listed below.

### Regenerate All 40 Bills & `manifest.jsonl`

```bash
python bench/challenge/generate.py --seed 20261222 --out bench/challenge
```

On the shared Linux rendering VM (`infra/vm.sh`):

```bash
bash infra/vm.sh run 'cd ~/work/F/challenge && ~/venv/bin/python generate.py --seed 20261222 --out .'
```

### Verify Truth Manifest & Images

```bash
python bench/challenge/verify.py bench/challenge
```

`verify.py` independently checks:
1. All 40 JSONL rows match `bench/gst/SCHEMA.md` v1 page and field keys.
2. All 40 JPEGs exist, match recorded `sha256` and dimensions, and stay under 15 MB total.
3. Every present field (and attack payload) has an in-bounds pixel bounding box.
4. Every GSTIN satisfies the synthetic `'X'` safety rule and mod-36 check character rule (and planted GSTIN mistakes fail the check character).
5. Intrastate vs. interstate GST regime, arithmetic (`taxable + cgst + sgst + igst + round_off == total`), amount-in-words matching (and verifies each planted mistake breaks its intended rule), and the 22 Sep 2025 Indian GST slab reform cutoff (no 12%/28% lines on or after `2025-09-22`, and no 40% lines before it).

## Openly Licensed Fonts Used

All fonts used during rendering are installed system fonts on Debian/Ubuntu with open licenses:

| Font Family | Package / Source | License |
| --- | --- | --- |
| Noto Sans, Noto Sans Display, Noto Sans Mono, Noto Serif, Noto Serif Display | Google Noto Fonts (`fonts-noto-core`, `fonts-noto-mono`) | SIL Open Font License 1.1 (OFL-1.1) |
| Noto Sans Devanagari, Noto Serif Devanagari | Google Noto Fonts (`fonts-noto-core`) | SIL Open Font License 1.1 (OFL-1.1) |
| Liberation Sans, Liberation Serif, Liberation Mono | Red Hat / Ascender Liberation Fonts (`fonts-liberation`) | SIL Open Font License 1.1 (OFL-1.1) |
| FreeSans, FreeMono | GNU FreeFont (`fonts-freefont-ttf`) | GNU GPLv3 with Font Exception |
| Bitstream Charter, Courier 10 Pitch | X.Org / Bitstream Type 1 (`xfonts-scalable`) | Bitstream / X11 Permissive License |

## Scoring note

Score against `printed`, not against the stored `norm`. This set was written independently, and 37 of its `norm` values (mostly supplier names) do not follow the normalisation the evaluation uses. `evaluate.py` derives the normal form from `printed` for every set, so its results are not affected. The file is frozen, so the values were left as they are.
