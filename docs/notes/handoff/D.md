# Handoff D: evaluation (23 December 2026, ready to freeze)

Nothing is frozen; calibrate and test are unopened. Final checks ran on `ab7a765` (gate version 8); later commits here change documents only.

- Passed: tune, replay of fit (150 + 60 + 60 pages, 0 differ), baseline guard alone (5), odds, strict counts, calibrate queue (1,280 requests current), 455 evaluation tests,
  four-set simulation from start to end, trial freeze on the PC in a throwaway clone (42 s).
- The guard failed once before, while `tune` was rewriting the signal files beside it. Alone, on the same gate, it passes.
- Fit numbers: `docs/notes/fit_errors.md`. Order of events, photos, attack table, repairs after the freeze: `docs/DATA.md`. Disclosures 14 to 20.
- The checked signals are in `~/work/D/release/evidence` on the VM, packed with answers and OCR words in `~/work/D/scratch/rel.tar`. They fit this code only: any change in `pakka/`, `evals/`
  or `evaluate.py` before the freeze (except the files listed in `docs/DATA.md`) needs tune and replay again.
- Next: the orchestrator freezes the plan, commits it and releases `~/work/D/queue_calibrate_HOLD`.
