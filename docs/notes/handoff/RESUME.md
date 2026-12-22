# Resume here (paused 22 December 2026)

SPEC.md is the authority for the design and the evaluation. Per-part notes: [A.md](A.md) (runtime), [B.md](B.md) (trust layer). D (evaluation) is
described below. C (GST bills) and the challenge set are finished and frozen.

## State
- No real Patram result has been scored yet. The fit queue (658 calls) has not run. Calibrate and test are untouched.
- Main is WIP: B's proof gate is in, with 10 tests failing (listed in B.md). The eval, reader and app tests were not run on that code.
- The review app (Neon agent) is finished and on main (`78e8d66`): `app/`, `tests/test_app_*.py`. Its agent reports 10 of 10 app tests passing on
  pakka-vm. Nobody else has reviewed it yet, and it has not run on real Patram answers. It builds `Config(today=...)` itself; B asks for
  `Config.live()`. The branch `backup/app-wip` is an older snapshot and can go.
- First GPU/CPU check, 27 of 40 calls: 4 of 108 fields differ (3.7%), above the limit of about 1%. See A.md.

## Frozen sets
| Set | Size | Hash |
|---|---|---|
| GST fit | 150 pages | 999d1e85 (content hash) |
| GST calibrate | 400 pages | d4169b31 (content hash) |
| GST test | 84 bills, 252 pages | e1180bbf (content hash) |
| Challenge | 40 bills | 37ff36be (SHA-256 of the manifest) |

## D, evaluation: state at commit c8630b4
- Its 156 tests passed on a clean copy; a simulated run over the four sets exits 0.
- On pakka-vm: `~/work/D/queue_fit` (658 calls, 270 pages: GST 300, DUDE 238, CORD 120), cache `~/work/D/release`, and
  `~/work/D/queue_calibrate_HOLD` (1,280 calls, not released). There is no test queue yet.
- Left for D: a check that the proof gate is active, `field_matches` counting top-level keys only (see B.md), the writer and report wording from
  the second review, the witness files that `look()` adds, then the tests, the simulated run and the queue key check again.

## Order of work
1. RunPod key, then a budget guard tested before any machine starts. Hard cap for this project: 10 dollars, including storage.
2. A: finish the GPU/CPU agreement check. Stop if more than about 1% of field values differ. Then run the fit queue.
3. B: B.md, "Left, in order". D: the list above.
4. Fit crop re-reads. Tune on fit only; choose crop adoption and the CORD/DUDE proof version on fit.
5. Short third review by the reviewer. Every wrong accept it reported must be closed.
6. `python evaluate.py --freeze-plan`, commit. No history rewriting after this.
7. Release calibrate, certify, build the test queue, one scored run.
8. App with real results, README, write-up (2 pages), video (3 minutes), disclosures from `docs/notes/disclosures.md`.
9. Make the repo public for the submission, if the user agrees. Stop pakka-vm.

Deadline: 28 December 2026, 23:59 IST. Kaggle GPU hours reset on 26 December, 00:00 UTC.
