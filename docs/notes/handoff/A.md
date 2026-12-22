# Handoff A: reader, Kaggle runner, prompt probe (22 December 2026, about 10:05 UTC)

All code is committed (`pakka/reader/`, `infra/kaggle/`, `tests/test_reader*.py`). Usage: `pakka/reader/README.md`.
**The GPU/CPU agreement check is still open, and the first interim result is above the limit. The 658-call fit queue has not been started.**

## Pass rule
Field values may differ on at most about 1% of fields (`field_difference_rate` <= 0.01 in the command below). Above that, stop and tell the
orchestrator before any long run. One released result set = one backend and one dtype, never mixed.

## Agreement so far
| GPU engine | Compared with CPU bf16 | Result |
|---|---|---|
| Portable runner, fp16, 2x T4 | 27 of 40 calls | 20 of 27 texts identical; **4 of 108 fields differ (3.7%)**; prompt lengths all equal |
| vLLM fp16 | none | no answers yet; session 3 is its first real try |
| Portable runner, bf16, T4 | none | ran out of memory in session 2; retried in session 3 |
| Anything in bf16 on a newer GPU | none | never run |

The 4 fields: two places of supply (one is Haryana instead of Kochi), one buyer GSTIN with two characters swapped, one answer that differs only by
`<b>` tags. All 7 texts split where the CPU's top two tokens were within 0.14 in log-probability, so these look like near-ties tipped by
rounding. That is an inference. bf16 on a GPU may agree better because the CPU reference is bf16; that is untested.

## Left running on purpose; both end on their own
- **CPU job**, tmux `A-chain` on pakka-vm. First 37 paired calls into `~/work/A/paired_cache` (22 done, log `logs/paired.log`), then 471 smoke-bill
  calls into `~/work/A/smoke_cache` (log `logs/smokecpu.log`), probably some hours. Answers are saved one by one. If the VM stops, finish with
  `cd ~/work/A/snap2 && ~/venv/bin/python -m pakka.reader.batch ../smoke_jobs --backend cpu --model ~/models/Patram1.5-7B --cache ../smoke_cache --kv-gb 24`
  (the same with `paired_jobs` and `paired_cache`).
- **Kaggle session 3**, private kernel `<user>/pakka-reader`, run 7cc63b7dd0, pushed 09:48 UTC, still QUEUED at 10:00. 702 calls: vLLM fp16 up to
  0.55 h, then portable bf16 on 25 calls. The session is capped at 0.8 h.
- **Fetching it**: tmux `A-wait` on the VM downloads the output to `~/work/A/gpu3_out` and writes status and quota to `~/work/A/logs/wait3.log`.
  If that did not happen, run on the VM: `bash ~/work/A/wait_kernel.sh gpu3_out` (it replaces that folder). It reads the token and the user name
  from `~/.secrets`. Fetch before pushing the kernel again: a new push replaces the latest output.

## Resume the check (on the VM)
```
cd ~/work/A && cat logs/wait3.log && tail -1 logs/paired.log && find gpu3_out -name '*.jsonl' | xargs wc -l
rm -rf ref_all; mkdir ref_all; cp ref/*.gz ref_all/; cp paired_cache/*.jsonl* ref_all/
for f in smoke_cache/*.jsonl*; do cp "$f" ref_all/smoke-$(basename "$f"); done     # the CPU answers, all bf16
cd repo; P=~/venv/bin/python
$P -m pakka.reader.validate compare ../ref_all ../gpu2_out/out/local-fp16           # portable runner, fp16
$P -m pakka.reader.validate compare ../ref_all ../gpu3_out/out/vllm-fp16            # vLLM, fp16
$P -m pakka.reader.validate compare ../ref_all ../gpu3_out/out/local-bf16           # portable runner, bf16 (if it ran)
$P -m pakka.reader.probe report ../ref_all smoke                                    # prompt scores on the smoke bills
```
The first `compare` line was run and gave the table above. The two `gpu3_out` folder names are expected, not seen yet.

## The 658-call fit queue
**Ready**
- `~/work/D/queue_fit` still holds all 658 requests; nothing in `~/work/D/release` answers them.
- `~/data/gst/fit.FROZEN` exists and its hash is the expected 999d1e85..., so the GST calls may run too.
- Split copies: `~/work/A/fit_public` (358, DUDE and CORD, run first) and `~/work/A/fit_gst` (300).

**Not ready**
- The agreement check has not passed for any GPU engine.
- The pipeline's own prompts have not been scored on the smoke bills. If one is clearly worse than an alternative, tell the orchestrator first.
- `batch --backend kaggle` has never been run end to end. `batch --backend cuda` uses the portable runner, not vLLM; for vLLM use the command below.

**After the run** report: calls done, truncated and malformed counts, pages per hour, GPU hours. Keep truncated and malformed answers.

## Kaggle hours
0.64 h used (0.41 + 0.23), 29.36 h left before session 3, which can take up to about 0.8 h more. `logs/wait3.log` ends with the new quota.
Unused hours are lost on 26 December, 00:00 UTC. Queue waits have been 15-20 minutes.

## RunPod: what is known (nothing has been run there)
- **Dtype**: bf16, on a GPU with native bf16 (Ampere or newer). fp16 was only for the T4. It needs its own agreement check first.
- **Memory**: weights 15.5 GB plus 0.5 MB per token of key/values, about 1.5 GB for a full page (2,837 tokens). Estimate: one 24 GB card works
  with a few pages at a time, 48 GB leaves room for a full batch. 16 GB is too small.
- **Disk**: about 40 GB (estimate: weights 15.5 GB plus vLLM and its libraries).
- **vLLM**: exactly 0.30.0; the runner installs the model authors' patch from the weights folder. Settings are in `pakka/reader/vllm_engine.py`:
  `max_num_batched_tokens=3712` (one image can take 3,680 tokens; 3,072 crashed), `enforce_eager`, `gpu_memory_utilization=0.97`,
  `trust_remote_code`. With several GPUs use tensor parallel only. Pipeline parallel gives wrong image attention without an error.
- **Weights**: gated on Hugging Face, revision 02bef1fe7f87ee19288aacca852a7314567e3d96; also in `~/models/Patram1.5-7B` on the VM.
- **Commands** (copy the repo and the jobs folder to the pod). Agreement check first, with the same calls the CPU has answered:
```
python -m pakka.reader.run --engine vllm --dtype bf16 --batch 32 --jobs gpu2_jobs --model WEIGHTS --out out/check --hours 0.5
python -m pakka.reader.run --engine vllm --dtype bf16 --batch 32 --jobs queue_fit --model WEIGHTS --out out/fit --hours 1     # only after a pass
```
  `gpu2_jobs` is `~/work/A/gpu2_jobs` on the VM (702 calls). `--hours` stops new work but does not stop the pod, so the budget guard must do that.
  Fallback without vLLM: `--engine local`. Answers are saved one by one, and the same command resumes.
- **Bring answers home** (on the VM, from the repo; this also removes answered calls from the queue and deletes the part files, so keep a copy):
```
python - <<'P'
from pathlib import Path
from pakka.reader import JobQueue
from pakka.reader.batch import settle
W = Path.home() / "work"
print(settle(W/"D/release", "vllm-cuda-bf16", JobQueue(W/"D/queue_fit"), sorted((W/"A/runpod_fit").glob("*.jsonl"))))
P
```
- Speed on RunPod is unknown. The only GPU figure is the portable runner on two T4s: about 25 tokens/s with 2 rows.

- `infra/runpod/` (API client and budget guard, no runner) is WIP: never run, never tested, no Pod started. Stopped on 22 December because Kaggle
  is the main engine.

## Prompt probe (six rendered bills, CPU bf16)
- The three JSON prompts tried: valid JSON with the right keys every time; 54 to 56 of 57 printed values right.
- All three misread one total the same way (28,699.86 as 28,069.86), so agreement between similar prompts is weak evidence.
- Second read: full OCR shows 57 of 57 values (about 350 tokens), a labels-and-values prompt 50 of 57 (about 110 tokens).
- On the bill without a supplier GSTIN, one JSON prompt and both direct questions gave the buyer's GSTIN with high confidence.
- Crops: `views.letterbox` raised correct answers from 10 to 12 of 16 (plain question), and from 13 to 15 of 16 for the other two prompts.
- Raw outputs: `~/work/A/probe_cache` on the VM; print with `python -m pakka.reader.probe report ../probe_cache`.

## Left, in order
1. Finish the check above and report it with the GPU hours. 2. Score the prompts on the smoke bills. 3. Fit queue. 4. D's crop re-reads, then
calibrate when released; no test split until the policy is frozen. 5. Write `docs/notes/prompts.md` with raw outputs. 6. Final report.
