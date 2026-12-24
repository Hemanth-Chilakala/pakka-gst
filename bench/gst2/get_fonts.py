"""Fetch the extra open fonts of the training layouts, from the same pinned commit as version 1.

    python -m bench.gst2.get_fonts ~/data/fonts_gst2        # needs git and fonttools

Records family, licence, copyright line and SHA-256 of each file in bench/gst2/fonts.json.
(It does not import bench/gst/get_fonts.py: that frozen file has a broken string and does not run.)
"""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).parent
REPO = "https://github.com/google/fonts"
FAMILIES = ("hindvadodara muktavaani notosansgujarati firasans nunitosans bitter dmsans dmmono overpassmono sairacondensed asapcondensed martel "
            "comingsoon gloriahallelujah justanotherhand nothingyoucoulddo reeniebeanie cedarvillecursive").split()


def git(*a, cwd):
    return subprocess.run(["git", *a], cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()


def main(out: Path):
    from fontTools.ttLib import TTFont

    commit = json.loads((HERE.parent / "gst/fonts.json").read_text(encoding="utf-8"))["commit"]
    out.mkdir(parents=True, exist_ok=True)
    if not (out / ".git").exists():
        git("init", "-q", cwd=out)
        git("remote", "add", "origin", REPO, cwd=out)
    git("sparse-checkout", "set", "--no-cone", *[f"/{lic}/{f}/" for f in FAMILIES for lic in ("ofl", "apache")], cwd=out)
    git("fetch", "-q", "--depth", "1", "--filter=blob:none", "origin", commit, cwd=out)
    git("checkout", "-q", "FETCH_HEAD", cwd=out)
    files = []
    for fam in FAMILIES:
        d = next((out / lic / fam for lic in ("ofl", "apache") if (out / lic / fam).exists()), None)
        if d is None:
            sys.exit(f"font not found: {fam}")
        lic = {"OFL": "SIL OFL 1.1", "APACHE2": "Apache 2.0"}[re.search(r'^license: "(\w+)"', (d / "METADATA.pb").read_text(encoding="utf-8"), re.M).group(1)]
        for p in sorted(d.glob("*.ttf")):
            t = TTFont(p, lazy=True)["name"]
            files.append({"file": p.relative_to(out).as_posix(), "family": t.getBestFamilyName(), "licence": lic, "copyright": (t.getDebugName(0) or "").strip()[:160],
                          "sha256": hashlib.sha256(p.read_bytes()).hexdigest()})
    (HERE / "fonts.json").write_text(json.dumps({"source": REPO, "commit": commit, "fonts": files}, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(len(files), "font files,", len(FAMILIES), "families, commit", commit)


if __name__ == "__main__":
    main(Path(sys.argv[1]).expanduser().resolve())
