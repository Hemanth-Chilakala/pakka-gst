# Reader

Every call to Patram 1.5 goes through a `Reader` (see `pakka/types.py`) and is cached under a hash of the model
revision, the exact RGB pixels, the prompt and the settings.

```python
from pakka.reader import ReplayReader, MissingGeneration

reader = ReplayReader("cache", jobs="jobs")          # no model needed
reader.prefetch([page], [PROMPT_A, PROMPT_B])        # optional: queue several prompts for one page at once
try:
    a = reader.generate([page], PROMPT_A, max_new_tokens=512)
except MissingGeneration:
    ...                                              # it is queued; go on with the next document
```

Then answer everything in the queue and run your code again, until nothing is missing:

    python -m pakka.reader.batch jobs --backend cpu --model <weights folder>

Interrupt it whenever you like and start it again: answers are saved one by one, and nothing is asked twice.

## Where the model runs

| Backend | Command | Notes |
|---|---|---|
| CPU | `python -m pakka.reader.batch jobs --backend cpu --model W` | bf16, the reference. One process, one thread per physical core. |
| One or more CUDA GPUs | `python -m pakka.reader.run --jobs jobs --model W --out answers [--engine vllm]` | Portable: needs only the code, a jobs folder and the weights. `--dtype fp16` on GPUs without bf16. |
| Kaggle, 2 x T4 | `python -m pakka.reader.batch jobs --backend kaggle` | Wrapper around the line above. Private datasets and kernel, no internet needed, stops at once if there is no GPU. Repeat the command to pick up a run that is still going. |
| A vLLM server | `HttpReader("http://localhost:8000", "W/tokenizer.json", "bf16")` | Server started with the model's own `vllm_patch/launch_vllm.sh`. |
| In your own process | `CachingReader(LocalReader(W), "cache")` | For the app: answers from the cache, asks the model otherwise. |

`--engine local` (default) is plain transformers weights with our own batching. `--engine vllm` needs vLLM 0.30.0; the
patch that ships with the weights is installed automatically.

## What to know when you use it

- `"".join(t.text for t in g.tokens) == g.text`, so character positions in a value map to tokens. A character that
  spans several tokens (₹, Devanagari) sits in the last of them; the others are `""`.
- The end-of-answer token is not in `tokens`. `g.truncated` means `max_new_tokens` cut the answer off.
- `g.text` is exactly what the model wrote, also when it is broken JSON.
- `topk` is best first and includes the chosen token. `<|im_end|>` as an alternative means "stop here".
- `max_new_tokens` and `topk` are part of the key: keep them the same between runs.
- Images are compared by pixels. Rendering or resizing must be deterministic, or every run misses.
- Each record names its backend and number type (`Cache.sources()`), and `merge` refuses to mix them unless told to.

- Patram stretches every image to a grid of tiles and ignores its proportions. A thin strip is distorted badly, and a
  page above about 1176 x 1708 pixels is shrunk. Put crops through `pakka.reader.views.letterbox` first.

Merge or verify shards: `python -m pakka.reader.merge OUT.jsonl.gz IN...` and `python -m pakka.reader.merge --check cache`.

Check a backend against the CPU: `python -m pakka.reader.validate queue JOBS --model W`, answer the queue on both, then
`python -m pakka.reader.validate compare CPU_CACHE OTHER_CACHE`. Prompt experiments: `python -m pakka.reader.probe`.

## Which GPU engine may answer a released set
`python -m pakka.reader.gate CPU_ANSWERS GPU_ANSWERS` applies the rule in `gate.py`. On Kaggle one session does it all:

    python -m pakka.reader.batch JOBS --backend kaggle --check CPU_ANSWERS --cache RELEASE    # validate, choose, answer the queue
    python -m pakka.reader.batch JOBS --backend kaggle --engine vllm --cache RELEASE          # later queues: the engine chosen above

Run the same command again after any interruption. It picks up the running session, or queues what is still open. Raw output
and logs stay next to the jobs folder in `kaggle-<run>/`. Kaggle keeps the answers of a session that fails, is killed or
times out (tried on 22 December 2026), and an engine that crashes inside a session is started again where it stopped.

## Endless answers
The portable engine stops an answer whose last 768 tokens are one short piece (up to 64 tokens) repeated without any change. The text is
kept, `truncated` is true and the record has `"why": "loop"` (`Cache.loops()` lists the keys). On the 1,360 answers stored on 22 December
2026 this ends the 28 endless ones and no finished one; the longest repetition in a finished answer had 367 tokens. The check looks at one
answer only. Stopping a row does change which rows are decoded together, and that can tip a near-tie elsewhere, as any change of the queue can.
