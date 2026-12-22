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

What to know when you use it:

- `"".join(t.text for t in g.tokens) == g.text`, so character positions in a value map to tokens. A character that
  spans several tokens (₹, Devanagari) sits in the last of them; the others are `""`.
- The end-of-answer token is not in `tokens`. `g.truncated` means `max_new_tokens` cut the answer off.
- `g.text` is exactly what the model wrote, also when it is broken JSON.
- `topk` is best first and includes the chosen token. `<|im_end|>` as an alternative means "stop here".
- `max_new_tokens` and `topk` are part of the key: keep them the same between runs.
- Images are compared by pixels. Rendering or resizing must be deterministic, or every run misses.
- Each record names its backend and number type (`Cache.sources()`), and `merge` refuses to mix them unless told to.

Merge or verify shards: `python -m pakka.reader.merge OUT.jsonl.gz IN...` and `python -m pakka.reader.merge --check cache`.
