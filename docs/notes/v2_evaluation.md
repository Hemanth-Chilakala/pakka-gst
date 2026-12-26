# Version 2: how it is evaluated

Rules and comparisons: `evals2/rules.json`. The code is version 1's (`evals/`), not a copy: `evals2/world.py` points it at new pages, new caches and, for bills, at a
second model. `python evaluate.py` and everything it reads stay as they were.

| What | Where |
|---|---|
| Pages | `bench/public2/`: receipts (`cord.py` says how they were chosen), bills (`gst/`, byte for byte the manifests of their author, hashes in `gst/sealed.json`) |
| Answers and evidence | `cache2/stock`, `cache2/adapted`. Read B exists once, in `stock` |
| Plan | `evals2/frozen_plan_stock.json` (part 1), `evals2/frozen_plan_adapted.json` (part 2) or `evals2/no_adapter.json` |
| Changes to part 1 | `evals2/amendments_stock.json`: what, when, why, old and new value (`python -m evals2.amend REASONS.json`). Possible only until part 2 |
| Training runs | `evals2/choice.json`: hashes and fit counts of both final checkpoints, and which one the rule picks |
| Answers of run 2 | `run2_answers/`, not in `cache2/`: they served only the choice. `python run2_answers/check.py` computes the choice again |
| Policies for use elsewhere | `evals2/policy.py`: "certified" only with the two readers of the plan, both files of the adapter included |
| Results | `results_v2/results.md`, full reports in `results_v2/stock` and `results_v2/adapted`, photos in `results_v2/photos` |

## The commands, in order

**Deadlines (IST):** the choice of the training run by 25 December, 14:00. Part 2 by the evening of 26 December, at the latest 27 December, 12:00; after that `--no-adapter`.
No program checks the clock.

`S` stands for `python -m evals2.steps`. Exit code 3 of `collect` means: answers are missing and wait in the queue `Q`. Use a queue for each split, and for each training run.
Hours are GPU session hours, estimated from the seconds that version 1 recorded. Commit what a step wrote before the next one, or the next one refuses.

**Needed on the machine:** version 1's `cache/`; `$PAKKA_DATA2` (default `~/data`) with `gst`, `gst2`, `gst2_test`; `$PAKKA_DATA` with CORD; the photos under `$PAKKA_PHOTO`; Tesseract and
RapidOCR; a Kaggle login; the folders of the training runs with `adapter_model.safetensors`, `adapter_config.json`, `training.json`.

**Loop A, original Patram** (`ROLES`, `SET` as in the table)

1. `S stock ocr --only SET --roles ROLES`
2. `S stock collect --only SET --roles ROLES --jobs Q`; exit code 0: go to 4
3. `python -m pakka.reader.batch Q --backend kaggle --engine local --cache cache2/stock`, then 2 again
4. `S stock check --only SET --roles ROLES`: all pages must come out the same

**Loop B, the adapter** (after `python evaluate_v2.py --adapter FOLDER`; the OCR words are those of loop A)

1. `S adapted collect --only SET --roles ROLES --jobs Q`; exit code 0: go to 5
2. `python -m tune.kaggle_run start --adapter FOLDER --jobs Q --have cache2/stock cache2/adapted --hours H` (without `--hours` a session ends after 1.2 h)
3. `python -m tune.kaggle_run fetch --home NEW`: a new folder for every session, and always before the next `start`, because the next one replaces its output
4. `S adapted fold NEW/out --jobs Q`: the queue must shrink. A missing or empty folder is refused. Then 1 again, also after a session that ended too early
5. `S adapted check --only SET --roles ROLES`

| Step | Command | Hours |
|---|---|---:|
| 1. Fit, original Patram (done) | `python -m evals2.seed --cache cache`; loop A with `gst cord`, `fit` | 0.4 |
| 2. **Part 1** (done, not made again) | `python evaluate_v2.py --freeze-plan stock`; `python evaluate_v2.py --freeze cord` | 0 |
| 3. Receipts | loop A with `cord`, `calibrate test` | 1.4 |
| 4. Calibrate bills, original Patram | loop A with `gst`, `calibrate` | 4.5 |
| 5. Run 1 on fit | `python evaluate_v2.py --adapter RUN1`; loop B with `gst`, `fit` | 0.9 |
| 6. Run 2 on fit, first read | both hashes into `tune/adapters.json`; `python evaluate_v2.py --register RUN2`; `--adapter RUN2`; steps 1 to 4 of loop B once, with a queue of its own | 0.3 |
| 7. **Which run** | `python evaluate_v2.py --choose`. If run 2 did not end in time: `--choose --only-run "WHY"`. Commit `evals2/choice.json`, `evals2/adapter.json`, `evals2/runs.json`, `tune/adapters.json` | 0 |
| 8. The chosen run on fit, complete | loop B with `gst`, `fit` to its end, `check` included, also if it was complete before the other run was read: both write the same evidence file | 0 to 0.6 |
| 9. **Part 2** | `python evaluate_v2.py --freeze-plan adapted` (go or no-go is computed here); commit. After this no amendment is possible | 0 |
| 10. Open the test bills | `python -m bench.public2.seal test ~/data/gst2_test/manifests/test2.jsonl ~/data/gst2_test/test2.FROZEN`; `python evaluate_v2.py --freeze gst`; commit `bench/public2/gst/test.jsonl` and `evals2/frozen.json` | 0 |
| 11. Test bills, original Patram | loop A with `gst`, `test` | 2.8 |
| 12. Adapter on calibrate and test | loop B with `gst`, `calibrate test` | 4.0 |
| 13. **Score, once** | `python evaluate_v2.py`; commit `results_v2/` | 0 |
| 14. Photos | `python -m evals2.seed --cache cache --photos`; loop A from 2 with `photo`, `test`; loop B with the same; `python evaluate_v2.py --photos` | 0.2 |

**Without an adapter** (no-go in step 9, or too late): `python evaluate_v2.py --no-adapter "WHY"` and commit `evals2/no_adapter.json`. Then 10, 11, 13 and 14 without loop B; every
`adapted` command is refused. If part 2 is written but not committed, delete `evals2/frozen_plan_adapted.json` first: both decisions together stop everything.

`fold` takes the answers together with `adapters.json`, which the session wrote from the files it had loaded, and takes answered requests out of the queue.
`python evaluate_v2.py` writes all reports or none. A second run never replaces the stored files. It compares every table, policy and record with
them, up to line ends and the rounding of floats, and ends with "Stored results unchanged"; another number or word stops it and is named. Figures may have other bytes on
another system, and git may know less about the order of commits in another copy (a ZIP, a new repository); both are only remarked. `--out FOLDER` writes the files elsewhere, which is possible only after the official results exist.

What stops a run: calibrate or test without the committed plan; test bills before part 2; another hash of code, prompts, settings, splits, answers, or of the adapter's weights or configuration; a test set whose freeze is not committed; an answer from
the wrong model; evidence that was not made again with the same result. `tests/test_evals2.py` tests these, and `tests/eval2_simulation.py` runs all steps on made-up answers.

## Note, 24 December: two page texts read twice

Before any test bill was read, the two reading jobs of the calibration pages ran side by side and both asked original Patram for the same 33 page texts.
31 came back identical, 2 differed by one token each (one letter in a name on the signature line; a line break inside the amount in words). At both places the model was almost undecided between two tokens, and the batches were put together differently.
The reading script stopped, as it should. The existing rule of `pakka/reader/merge.py` was applied: the answer stored first stays (keys `3f8073fb9bb3…` and `ebf680088f86…`). The true values were not looked at for this.
The test bills are read one job after the other, so no page is asked twice there. It also means that a fresh reading on a GPU can differ in single tokens from the stored answers; the scoring uses the stored ones.

## Note, 26 December: the photos are read in a workspace of their own

The adapter read the 32 phone photos while the last test bills were still being read, to save time. This was done in a separate copy of the repository and of the answers, and only counts of finished pages were
printed. In that copy the answers of original Patram from version 1 were taken over without the check of `evals2.seed` that the main results exist. In the official workspace this check stays: nothing about the photos
goes in before the main results are stored.

What happened: the adapter's first read of the photos finished at 03:21 UTC, the main results were stored at 04:24 UTC, and the closer looks finished at 06:42 UTC. Two reading jobs for the closer looks had failed in
between, because the session looked for the images in the wrong folder; both gave zero answers. Only the way the images are sent was changed. The photos were scored once, at 06:46 UTC, into `results_v2/photos`.
