"""Download the public benchmarks from their sources and check every hash.

    python -m bench.public.download cord dude      # to $PAKKA_DATA, default ~/data/public

About 2.3 GB for CORD. DUDE streams a 21 GB archive and keeps only the train and validation PDFs.
Safe to run again: files that are already there and pass their check are not fetched twice.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import tarfile
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .sources import CORD, DUDE, ROOT, cord_url


class ChecksumError(RuntimeError):
    pass


def file_hash(path: Path, algo: str = "sha256") -> str:
    with open(path, "rb") as f:
        return hashlib.file_digest(f, algo).hexdigest()


def fetch(url: str, target: Path, sha256: str) -> Path:
    if not (target.exists() and file_hash(target) == sha256):
        target.parent.mkdir(parents=True, exist_ok=True)
        tmp = target.with_name(target.name + ".part")
        with urllib.request.urlopen(url, timeout=120) as r, open(tmp, "wb") as f:
            shutil.copyfileobj(r, f, 1 << 20)
        got = file_hash(tmp)
        if got != sha256:
            raise ChecksumError(f"{url}\n  expected {sha256}\n  got      {got}")
        os.replace(tmp, target)
    return target


def cord(root: Path = ROOT) -> list[Path]:
    with ThreadPoolExecutor(3) as pool:
        return list(pool.map(lambda kv: fetch(cord_url(kv[0]), root / "cord" / Path(kv[0]).name, kv[1]),
                             CORD["files"].items()))


def dude_annotations(root: Path = ROOT) -> list[dict]:
    path = fetch(DUDE["annotations"], root / "dude" / "gt.json", DUDE["annotations_sha256"])
    return json.loads(path.read_text(encoding="utf-8"))["data"]


def dude(root: Path = ROOT, only: set[str] | None = None) -> int:
    """Stream the archive and keep the wanted train and validation PDFs. Stops as soon as none is missing."""
    want = {a["docId"]: a["data_split"] for a in dude_annotations(root)
            if a["data_split"] in ("train", "val") and a["docId"] not in DUDE["skip_docs"]}
    if only is not None:
        want = {d: s for d, s in want.items() if d in only}
    path = lambda d, s: root / "dude" / "pdf" / s / f"{d}.pdf"
    missing = {d for d, s in want.items() if not (path(d, s).exists() and file_hash(path(d, s), "md5") == d)}
    if missing:
        with urllib.request.urlopen(DUDE["binaries"], timeout=120) as r, \
                tarfile.open(fileobj=r, mode="r|gz", bufsize=1 << 20) as tar:
            for m in tar:
                doc = Path(m.name).stem
                if not (m.isfile() and m.name.endswith(".pdf") and doc in missing):
                    continue
                data = tar.extractfile(m).read()
                if hashlib.md5(data).hexdigest() != doc:
                    raise ChecksumError(f"DUDE {doc}.pdf does not match its own MD5 name")
                out = path(doc, want[doc])
                out.parent.mkdir(parents=True, exist_ok=True)
                out.write_bytes(data)
                missing.discard(doc)
                if not missing:
                    break
    if missing:
        raise ChecksumError(f"{len(missing)} DUDE PDFs are not in the archive, e.g. {sorted(missing)[:3]}")
    return len(want)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("sets", nargs="+", choices=["cord", "dude"])
    for name in ap.parse_args().sets:
        print(name, len(cord()) if name == "cord" else dude(), "files ok in", ROOT / name)
