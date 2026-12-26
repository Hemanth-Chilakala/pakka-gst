# Answers of the second training run

Version 2 was allowed two training runs. The second one (`pakka-v2b-s802`) could replace the first only by a rule that was written down before it ended (`evals2/rules.json`,
"second_run"): at least 1 point more printed values read right on the same 150 fit pages. It read 0.13 points more, so the first run (`pakka-v2a-s615`) is the adapter of version 2.

`pakka-v2b-s802-fp16.jsonl.gz` holds its first reads of these 150 fit pages. They served this choice and nothing else: no result, policy or demo uses them. That is why they are here and
not in `cache2/`, where only answers of the two models of version 2 belong.

To check the choice (no model, no GPU, a few seconds):

    python run2_answers/check.py

It counts both runs again from their stored answers, applies the rule, and compares the outcome with `evals2/choice.json`. Exit code 0: the same.
