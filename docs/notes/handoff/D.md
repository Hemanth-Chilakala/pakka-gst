# Handoff D: evaluation (paused 23 December 2026)

Nothing is frozen, calibrate and test are unopened, nothing is pushed. HEAD holds gate version 8 (B) and `8526005`: answers bound to the signals, photo rule, repair rule.

**Final checks on gate 8 (code of commit fd0875a, M tier, VM `~/work/D/final/`)**
- Passed: `tune` (matches B: Pakka SIGNAL, ADOPT 73.9%, 13 wrong; token_rules 71.1%, 25 wrong; +2.9 [+1.2, +4.7] points; CORD STRICT 39.6%), replay of fit (150 + 60 + 60 pages),
  strict counts, prompts of the calibrate queue (1,280 requests, all current).
- **Open: baseline guard.** The recorded-result tests passed (4). The test that reads the fit pages again failed with "Compressed file ended before the end-of-stream marker". Probable cause: it ran
  while `tune` was writing the signal files; the archives are whole now. The run alone was stopped by the pause, so this is not confirmed. Run it with nothing else writing to the release.
- Open (stopped in the middle): odds, `fit_errors.md`, four-set simulation from start to end. Not started on fd0875a: the 453 evaluation tests (they passed on `8526005` with gate 7).
- Open: disclosures 16 to 18 and `docs/notes/fit_errors.md` still show gate 7 numbers. In 16 tell the path of gates 5 to 8 (75.7%, 74.5%, 73.9%); in 17 add B's changed wording.

**Uncommitted and never run:** the attack table, `python evaluate.py --attacks` (`evals/attacks.py`, `tests/test_eval_attacks.py`, edits in `evaluate.py` and `evals/protocol.py`).
Seeds and generator hash go into the plan. It changes the code hash, so commit it before the last replay.

**Next, in this order**
1. Test and commit the attack table: `python -m pytest tests/test_eval_attacks.py` on the VM.
2. On that commit, in `~/work/D/repo_f`: `bash ~/work/D/scratch/chain2.sh`, but run the guard after `tune` and the replay, not beside them; then `bash ~/work/D/scratch/sim3.sh` in `repo_two`.
3. Update the documents, then send "ready to freeze" with the command list (accepted by the orchestrator; photo commands and GPU hours, 11.5 h, are in the last report).
