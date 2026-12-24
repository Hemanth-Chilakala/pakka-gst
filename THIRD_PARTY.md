# Third-party material

What Pakka uses, under which licence, and what of it is in this repository. Each licence was looked up at the linked source on 23 December 2026.
Our own code and our synthetic bills are under [Apache-2.0](LICENSE).

## Model

| What | Licence | In this repository |
|---|---|---|
| [Patram 1.5 7B](https://huggingface.co/bharatgenai/Patram1.5-7B), BharatGen, revision `02bef1fe7f87` | Apache-2.0, as recorded in the [model's metadata](https://huggingface.co/api/models/bharatgenai/Patram1.5-7B) and on the [hackathon page](https://bharatgen.hackerearth.com/). The files are gated: you log in and accept the terms there. | no weights and no model code; only answers that the model gave |

## Data

| What | Licence | In this repository |
|---|---|---|
| [DUDE](https://doi.org/10.5281/zenodo.7763635), Van Landeghem et al., ICCV 2023: questions and answers | CC BY 4.0 (Zenodo record) | ids, questions, gold answers and hashes of our subset; short answers of Patram and numeric signals |
| DUDE: the source pages, from [DUDE_loader](https://huggingface.co/datasets/jordyvl/DUDE_loader) | The loader's card says CC BY 4.0. The authors' [list of source licences](https://huggingface.co/datasets/jordyvl/DUDE_loader/blob/b3662175d3b2482d711f18559b7acc2a5bccc600/licenses_metadata_datalineage.csv) records **no licence** for most of our pages (88% of the test documents). | **nothing:** no page, no page text, no OCR words, only a hash of the words |
| [CORD v2](https://huggingface.co/datasets/naver-clova-ix/cord-v2), Park et al., 2019 | CC BY 4.0 (dataset card and [project page](https://github.com/clovaai/cord)) | ids, gold amounts, hashes, answers and transcripts of Patram, signals; no image |
| GST stress set and challenge set | ours, Apache-2.0 | generator, truth, 12 sample pages, 40 challenge pages |

[SROIE](https://rrc.cvc.uab.es/?ch=13) is **not** used: we found no licence text on its official page.

**Attribution and changes.**
J. Van Landeghem et al., "Document Understanding Dataset and Evaluation (DUDE)", ICCV 2023, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). We use a subset of one-page documents and add model answers and signals.
S. Park et al., "CORD: A Consolidated Receipt Dataset for Post-OCR Parsing", 2019, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). We use eight amount fields and add model answers and signals.

## OCR engines

| What | Licence | In this repository |
|---|---|---|
| [Tesseract](https://github.com/tesseract-ocr/tesseract/blob/main/LICENSE) and its [language data](https://github.com/tesseract-ocr/tessdata/blob/main/LICENSE) | Apache-2.0 | no; you install them |
| [RapidOCR](https://github.com/RapidAI/RapidOCR/blob/main/LICENSE) | Apache-2.0 | no; installed by pip |
| Its four ONNX models: [collection](https://www.modelscope.cn/models/RapidAI/RapidOCR), converted from PaddleOCR (for example [PP-OCRv6](https://huggingface.co/PaddlePaddle/PP-OCRv6_small_det), [Devanagari](https://huggingface.co/PaddlePaddle/devanagari_PP-OCRv5_mobile_rec)) | Apache-2.0 | no; a script downloads them and checks their hashes |

## Fonts

No font file is in this repository. The fonts appear only as print in the images.

| Where | Fonts | Licence |
|---|---|---|
| GST stress set | 52 families of [Google Fonts](https://github.com/google/fonts) at a fixed commit | SIL Open Font License 1.1. [bench/gst/fonts.json](bench/gst/fonts.json) lists licence, copyright line and hash of each file. |
| Challenge set | Noto, [Liberation](https://github.com/liberationfonts/liberation-fonts/blob/main/LICENSE) | SIL Open Font License 1.1 |
| Challenge set | FreeSans, FreeMono (GNU FreeFont) | GPL-3.0 with font exception, as recorded in [bench/challenge](bench/challenge/README.md); not checked again at its source |
| Challenge set | Bitstream Charter, Courier 10 Pitch | permissive Bitstream licence, as recorded in the same place; not checked again at its source |

## Voice of the video

| What | Licence | In this repository |
|---|---|---|
| Voice "en-US-AndrewNeural" of Microsoft Edge's text-to-speech service, reached through the package [edge-tts](https://pypi.org/project/edge-tts/) | We did not check the terms of the service or of the package. | no sound file; the text that is spoken and the script that asks for it ([video/](video/README.md)) |

It is used only for the submission video. Pakka itself does not use it.

## Libraries

None is copied into this repository; pip installs them. Licences as stated on PyPI for the pinned versions.

| Libraries | Licence |
|---|---|
| [rapidocr](https://pypi.org/project/rapidocr/3.10.1/), [pytesseract](https://pypi.org/project/pytesseract/0.3.13/), [opencv-python-headless](https://pypi.org/project/opencv-python-headless/5.1.0.95/), [pyarrow](https://pypi.org/project/pyarrow/27.0.0/), [python-multipart](https://pypi.org/project/python-multipart/0.0.37/) | Apache-2.0 |
| [numpy](https://pypi.org/project/numpy/2.5.5/) | BSD-3-Clause, with parts under 0BSD, MIT, Zlib and CC0-1.0 |
| [pandas](https://pypi.org/project/pandas/3.1.2/), [uvicorn](https://pypi.org/project/uvicorn/0.58.0/), [httpx](https://pypi.org/project/httpx/0.29.0/) | BSD-3-Clause |
| [pypdfium2](https://pypi.org/project/pypdfium2/5.0.0/) | BSD-3-Clause, Apache-2.0 and the licences of its dependencies |
| [pillow](https://pypi.org/project/pillow/13.0.0/) | MIT-CMU |
| [onnxruntime](https://pypi.org/project/onnxruntime/1.32.0/), [fastapi](https://pypi.org/project/fastapi/0.168.4/), [pydantic](https://pypi.org/project/pydantic/2.14.4/), [pytest](https://pypi.org/project/pytest/9.2.0/) | MIT |
| [matplotlib](https://pypi.org/project/matplotlib/3.11.2/) | Matplotlib licence (PSF style) |
| GPU only: [torch](https://pypi.org/project/torch/2.10.0/), [torchvision](https://pypi.org/project/torchvision/0.25.0/) | BSD |
| GPU only: [transformers](https://pypi.org/project/transformers/4.57.6/), [accelerate](https://pypi.org/project/accelerate/1.16.0/), [safetensors](https://pypi.org/project/safetensors/0.8.0/), [huggingface-hub](https://pypi.org/project/huggingface-hub/0.36.2/), [vllm](https://pypi.org/project/vllm/0.30.0/) (optional) | Apache-2.0 |
| GPU only: [einops](https://pypi.org/project/einops/0.8.2/) | MIT |
| To make the bills: [playwright](https://pypi.org/project/playwright/1.66.1/) (Apache-2.0), [segno](https://pypi.org/project/segno/1.6.6/) (BSD), [fonttools](https://pypi.org/project/fonttools/4.69.1/) (MIT) | see left |
