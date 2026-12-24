# Version 2: how it is evaluated

Rules and comparisons: `evals2/rules.json`. The code is version 1's (`evals/`), not a copy: `evals2/world.py` points it at new pages, new caches and, for bills, at a
second model. `python evaluate.py` and everything it reads stay as they were.

| What | Where |
|---|---|
| Pages | `bench/public2/`: receipts (`cord.py` says how they were chosen), bills (`gst/`, byte for byte the manifests of their author, hashes in `gst/sealed.json`) |
| Answers and evidence | `cache2/stock`, `cache2/adapted`. Read B exists once, in `stock` |
| Plan | `evals2/frozen_plan_stock.json` (part 1), `evals2/frozen_plan_adapted.json` (part 2) or `evals2/no_adapter.json` |
| Results | `results_v2/results.md`, full reports in `results_v2/stock` and `results_v2/adapted`, photos in `results_v2/photos` |

## The commands, in order

`S` stands for `python -m evals2.steps`. "Answer" means: run the queue on Kaggle, then `collect` again, until it says that nothing waits (3 rounds as a rule), then `check`.
Hours are GPU session hours, estimated from the seconds that version 1 recorded.

| Step | Command | Hours |
|---|---|---:|
| 1. Fit, original Patram | `python -m evals2.seed --cache cache`; `S stock ocr --only gst cord`; `S stock collect --only gst cord`; answer | 0.4 |
| 2. **Part 1** | `python evaluate_v2.py --freeze-plan stock`; commit; `python evaluate_v2.py --freeze cord`; commit | 0 |
| 3. Receipts | the same with `--only cord --roles calibrate test`; answer | 1.4 |
| 4. Calibrate bills, original Patram | the same with `--only gst --roles calibrate`; answer | 4.5 |
| 5. Adapter on fit | `python evaluate_v2.py --adapter FOLDER`; commit; `S adapted collect --only gst`; answer with `tune.kaggle_run`; `S adapted fold ANSWERS` | 0.6 |
| 6. **Part 2** | `python evaluate_v2.py --freeze-plan adapted` (go or no-go is computed here); commit | 0 |
| 7. Open the test bills | `python -m bench.public2.seal test MANIFEST MARK`; `python evaluate_v2.py --freeze gst`; commit | 0 |
| 8. Test bills, original Patram | `S stock ... --only gst --roles test`; answer | 2.8 |
| 9. Adapter on calibrate and test | `S adapted ... --only gst --roles calibrate test`; answer; fold | 2.3 |
| 10. **Score, once** | `python evaluate_v2.py` | 0 |
| 11. Photos | `python -m evals2.seed --cache cache --photos`; `S stock collect --only photo --roles test`; the same for `adapted`; answer; `python evaluate_v2.py --photos` | 0.2 |

Without an adapter: `python evaluate_v2.py --no-adapter "WHY"` replaces 5, 6 and 9.

What stops a run: calibrate or test without the committed plan; test bills before part 2; another hash of code, prompts, settings, splits, answers or adapter; an answer from
the wrong model; evidence that was not made again with the same result. `tests/test_evals2.py` tests these, and `tests/eval2_simulation.py` runs all steps on made-up answers.
