"""Where the public benchmarks come from. Every file is pinned by revision and checked by hash."""
from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(os.environ.get("PAKKA_DATA", "~/data/public")).expanduser()

CORD = {
    "name": "CORD v2",
    "licence": "CC BY 4.0",
    "home": "https://huggingface.co/datasets/naver-clova-ix/cord-v2",
    "revision": "7f0115a4b758a71d6473b8d085751692da2fef98",
    "files": {  # path in the repository -> sha256
        "data/train-00000-of-00004-b4aaeceff1d90ecb.parquet":
            "da3994eee1bf9bd3c57f0d53a72c3a6812c8696c5ba26245987949ddf73483cc",
        "data/train-00001-of-00004-7dbbe248962764c5.parquet":
            "cce4def16a0d6a6c75f80be712f7494c56c318a8829b712f5c62650155c9e58e",
        "data/train-00002-of-00004-688fe1305a55e5cc.parquet":
            "591e2db8fe8b1d364b054f46e8c375b7f00e72578914ba46a573b6858162cab2",
        "data/train-00003-of-00004-2d0cd200555ed7fd.parquet":
            "1ffd9de8d6fbcee7630fd4cdfedff05b9b7fabc0fae4fc17557c5fe7cf178748",
        "data/validation-00000-of-00001-cc3c5779fe22e8ca.parquet":
            "0d0f6dac11fdcc549de2746aa9f53136a3bc22a2a1aff2b0b847f7622ad60c15",
        "data/test-00000-of-00001-9c204eb3f4e11791.parquet":
            "51c65f1788faff392abe2a0b55b023eb23e9be551c509138eaa3a832514224e7",
    },
}

DUDE = {
    "name": "DUDE",
    "licence": "CC BY 4.0",
    "home": "https://doi.org/10.5281/zenodo.7763635",
    "revision": "zenodo.7763635 (v1.0.8); binaries b3662175d3b2482d711f18559b7acc2a5bccc600",
    "annotations": "https://zenodo.org/records/7763635/files/2023-03-23_DUDE_gt_test_PUBLIC.json?download=1",
    "annotations_sha256": "4f883956ba02cb676022ec24878cdc415e759438e945c2d479bdae488873e2e8",
    # 21 GB, streamed: only PDFs are kept. A PDF's file name is the MD5 of its bytes, which is checked for each one.
    "binaries": "https://huggingface.co/datasets/jordyvl/DUDE_loader/resolve/"
                "b3662175d3b2482d711f18559b7acc2a5bccc600/data/DUDE_train-val-test_binaries.tar.gz",
    "source_licences": "https://huggingface.co/datasets/jordyvl/DUDE_loader/resolve/"
                       "b3662175d3b2482d711f18559b7acc2a5bccc600/licenses_metadata_datalineage.csv",
    "source_licences_sha256": "fbe2888343b3b7f137201b679355a54035b70cebddba19ed0d0374807b2299e9",
    # Left out by the official loader as well.
    "skip_docs": ("nan", "ef03364aa27a0987c9870472e312aceb", "5c5a5880e6a73b4be2315d506ab0b15b"),
}


def cord_url(path: str) -> str:
    return f"{CORD['home']}/resolve/{CORD['revision']}/{path}"
