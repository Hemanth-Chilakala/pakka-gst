"""Fetch the openly licensed fonts used by the generator, at a pinned commit.

    python bench/gst/get_fonts.py ~/data/fonts        # needs git and fonttools

Writes the font files and their licence texts to the target folder, and records family, licence,
copyright line and SHA-256 per file in bench/gst/fonts.json.
"""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

REPO = "https://github.com/google/fonts"
HERE = Path(__file__).parent
FAMILIES = """
arimo carlito roboto opensans lato poppins inter ibmplexsans barlow robotocondensed ptsansnarrow
archivonarrow sourcesans3 notosans worksans tinos ptserif merriweather crimsontext librebaskerville cinzel
playfairdisplay cousine courierprime ibmplexmono sharetechmono inconsolata robotomono vt323 cutivemono
anonymouspro spacemono doto dotgothic16 notosansdevanagari notoserifdevanagari mukta hind tirodevanagarihindi
yatraone baloo2 rozhaone kalam caveat patrickhand indieflower gochihand shadowsintolight reeniebeanie
homemadeapple mansalva justanotherhand coveredbyyourgrace nothingyoucoulddo handlee architectsdaughter dekko
zeyada swankyandmoomoo stardosstencil specialelite oswald blackopsone notosanssymbols2
""".split()


def git(*a, cwd):
    return subprocess.run(["git", *a], cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()


def main(out: Path):
    from fontTools.ttLib import TTFont

    out.mkdir(parents=True, exist_ok=True)
    rec_path = HERE / "fonts.json"
    commit = json.loads(rec_path.read_text())["commit"] if rec_path.exists() else "HEAD"
    if not (out / ".git").exists():
        git("init", "-q", cwd=out)
        git("remote", "add", "origin", REPO, cwd=out)
        git("config", "core.sparseCheckout", "true", cwd=out)
    git("sparse-checkout", "set", "--no-cone", *[f"/{lic}/{f}/" for f in FAMILIES for lic in ("ofl", "apache")], cwd=out)
    git("fetch", "-q", "--depth", "1", "--filter=blob:none", "origin", commit, cwd=out)
    git("checkout", "-q", "FETCH_HEAD", cwd=out)
    commit = git("rev-parse", "HEAD", cwd=out)
    files = []
    for fam in FAMILIES:
        d = next((out / lic / fam for lic in ("ofl", "apache") if (out / lic / fam).exists()), None)
        if d is None:
            sys.exit(f"font not found: {fam}")
        meta = re.search(r'^license: "(\w+)"', (d / "METADATA.pb").read_text(encoding="utf-8"), re.M).group(1)
        lic = {"OFL": "SIL OFL 1.1", "APACHE2": "Apache 2.0"}[meta]
        for p in sorted(d.glob("*.ttf")):
            t = TTFont(p, lazy=True)["name"]
            files.append({"file": p.relative_to(out).as_posix(), "family": t.getBestFamilyName(), "licence": lic,
                          "copyright": (t.getDebugName(0) or "").strip()[:160],
                          "sha256": hashlib.sha256(p.read_bytes()).hexdigest()})
    rec_path.write_text(json.dumps({"source": REPO, "commit": commit, "fonts": files}, indent=1, ensure_ascii=False) + "\n",
                        encoding="utf-8")
    print(len(files), "font files,", len(FAMILIES), "families, commit", commit)


if __name__ == "__main__":
    main(Path(sys.argv[1]).expanduser().resolve())
