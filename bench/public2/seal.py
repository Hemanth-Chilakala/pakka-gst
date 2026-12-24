"""Take over the manifests of the bills, byte for byte, and write down their hashes.

    python -m bench.public2.seal calibrate ~/data/gst2/manifests/calibrate2.jsonl ~/data/gst2/calibrate2.FROZEN      copy it, once its author has marked it as final
    python -m bench.public2.seal test ~/data/gst2_test/manifests/test2.jsonl ~/data/gst2_test/test2.FROZEN --hash-only   before the plan: only the hashes, nothing is copied
    python -m bench.public2.seal test (the same paths)                                                              after part 2: copy it. It must have that hash.
                                                                                                                    Refused as long as the plan is not complete and committed

Nothing in a file is shown. sealed.json is part of the plan (evals2/plan.py).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path

from bench.gst.generate import set_hash

HERE = Path(__file__).parent / "gst"


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("role", choices=["fit", "calibrate", "test"])
    ap.add_argument("manifest", type=Path)
    ap.add_argument("mark", type=Path, help="the FROZEN file of the author, which holds the hash")
    ap.add_argument("--hash-only", action="store_true")
    a = ap.parse_args(argv)
    if a.role == "test" and not a.hash_only:             # before the file is even opened
        from evals import truth
        from evals2 import plan

        try:
            plan.decided()
        except truth.IntegrityError as e:
            raise SystemExit(f"the test bills stay closed until the plan is complete and committed: {e}") from e
    data, path = a.manifest.read_bytes().replace(b"\r\n", b"\n"), HERE / "sealed.json"
    marked = set_hash([json.loads(x) for x in data.decode("utf-8").splitlines() if x.strip()])          # the authors mark this hash, or the one of the file
    sha, known = hashlib.sha256(data).hexdigest(), json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    if not {sha, marked} & set(re.findall(r"\b[0-9a-f]{64}\b", a.mark.read_text(encoding="utf-8"))):
        raise SystemExit(f"{a.manifest.name} is not the file that {a.mark.name} marks as final (sha256 {sha}, set {marked})")
    if known.get(a.role, {}).get("sha256", sha) != sha:
        raise SystemExit(f"{a.role}: another file was sealed before. If that is intended, delete its entry yourself, before the plan.")
    if a.role == "test" and not a.hash_only and "test" not in known:
        raise SystemExit("seal the test bills with --hash-only first, before the plan")
    known[a.role] = {"sha256": sha, "set_hash": marked, "file": a.manifest.name, "bytes": len(data)}
    path.write_text(json.dumps(known, indent=1, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    if not a.hash_only:
        (HERE / f"{a.role}.jsonl").write_bytes(data)
    print(a.role, sha, "hash only" if a.hash_only else "copied")


if __name__ == "__main__":
    main()
