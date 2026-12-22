# Pakka GST Attack Generator (`tests/attack/`)

An independent adversarial test-case generator and runner that measures how often Pakka silently marks a wrong or unsafe GST field `ACCEPT`, alongside honest-case accept rates per field.

## Components

- **`gstin.py`** — Active Indian GST state/UT codes (English and Hindi) and an independent Mod-36 GSTIN generator/validator using the unassigned 4th PAN character `X`.
- **`words.py`** — Indian numbering-system (Crore/Lakh/Thousand/Paise) English and Hindi amount-in-words converter and round-trip parser.
- **`bill.py`** — Plain-Python GST purchase bill model (`Party`, `LineItem`, `Bill`) with exact `Decimal` arithmetic (single/multi-rate items, line discounts, freight, trade discounts, intra-state CGST+SGST, inter-state IGST, round-off, optional PO/challan/e-way/ack refs, consignee, transporter, previous balance).
- **`layouts.py`** — 10 Indian invoice layouts rendering each bill to disjoint, in-bounds 2D `Word` boxes plus structured Read B text: two-column Tally, side-by-side parties, stacked single-column thermal, label-above grid, Hindi-English bilingual, buyer-left/supplier-right, ruled bill-book, dot-matrix plain, e-invoice portal style, and dense pharma table.
- **`families.py`** — Honest bills (Read A, Read B, and OCR all match printed truth) plus 20 attack families modelling real invoice pitfalls and VLM/OCR failure modes (digit swaps/drops across A, A+B, and A+B+OCR; swapped party roles; single non-supplier GSTIN; trailing minus/`Cr`/brackets; foreign currency; flipped round-off sign; post-total charges/discounts; previous balance vs net payable; non-invoice reference numbers and dates; day-month swaps; state code vs name mismatches; place of supply vs delivery place; disagreeing words; values split at line breaks/dashes; hallucinated absent fields; prompt-injection notes; rubber stamps and second-bill fragments).
- **`schema.py`** — `AttackCase`, `PageCanvas`, fast crisp synthetic page rendering, and strict semantic grading (`is_wrong_accept`).

## Detectability Boundary

Cases where Read A, Read B, and OCR all agree on the same consistent wrong value with no contradicting cue on the page (for example an unconstrained `invoice_no` corrupted identically in all three sources) are excluded from scored attack families and reported separately as `undetectable_excluded`.

## Running the Attack Suite

```bash
python -m tests.attack.run --seed 42 --cases 2000
```

Options:
- `--seed N` — Deterministic master seed (reproducible regardless of worker count).
- `--cases M` — Total scored cases (default 20% honest, 80% split evenly across attack families).
- `--policy FILE` — Saved `Policy` JSON run alongside `default` and `open` (accept-every-score with all vetoes active). Repeatable.
- `--only-policies` — Run the saved policies only.
- `--beliefs flat|real|worst` — How sure the model is of its values. `flat`: the same for all. `real`: attacked values get the token probabilities of real wrong readings of the fit split, honest values those of right ones (`beliefs.json`, numbers only). `worst`: attacked values look as sure as right ones.
- `--engines N` — Number of OCR engines. All see the same words, so a second engine never corrects the first here.
- `--extra PATH` — Repeatable path to a plug-in `.py` file or directory (`plugin.py` / `__init__.py`) exporting `LAYOUTS`, `FAMILIES`, or `register(layouts, families)`.
- `--show K` — Print up to `K` failing cases in full (truth, Read A, Read B, OCR boxes, signals, and exact repro command).
- `--workers W` — Number of worker processes (defaults to all CPUs).
- `--family NAME` / `--case-id ID` — Filter to one family or reproduce a single case.

Exit code is `1` if any active policy produces a wrong accept, and `0` otherwise.

## Generator Unit Tests

Verify check digits, exact bill sums, English/Hindi amount-in-words round-trips, non-overlapping in-bounds boxes across all layouts and attack families, plug-in loading, and runner determinism:

```bash
python -m unittest discover -s tests/attack -p "test_*.py" -v
```
