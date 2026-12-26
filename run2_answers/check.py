"""Compute the choice between the two training runs again and compare it with the committed one. Changes nothing.   python run2_answers/check.py"""
import json
import shutil
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.stdout.reconfigure(encoding="utf-8")

from evals2 import plan, world  # noqa: E402

was = json.loads((world.HERE / plan.CHOICE).read_text(encoding="utf-8"))
real = world.cache_folder
with tempfile.TemporaryDirectory() as tmp:                   # run 2's answers stay out of cache2/
    for source in (real("adapted") / "pakka-v2a-s615-fp16.jsonl.gz", HERE / "pakka-v2b-s802-fp16.jsonl.gz"):
        shutil.copy(source, tmp)
    world.cache_folder = lambda which: Path(tmp) if which == "adapted" else real(which)
    now = plan.choose(was.get("only_run", ""))
for r in now["runs"]:
    print(f"{r['name']}: " + ", ".join(f"{k} {a} of {b}" for k, (a, b) in r["fit"].items()))
print(f"chosen: {now['chosen']}. " + ("The same as evals2/choice.json" if now == was else "NOT the same as evals2/choice.json"))
sys.exit(now != was)
