# The submission video

```bash
python video/build.py                 # draft: a red RESULT MISSING wherever a number is not there yet
python video/fill_results.py --repo-url https://...    # copies the numbers from results_v2/ into video/results.json
python video/build.py --final         # the version to submit; stops while anything is missing
```

Needs Python 3.12 or later, ffmpeg, Chrome or Edge, and for new sentences the internet. Packages, clips, frames and the video (`pakka_draft.mp4` or `pakka_final.mp4`, with an `.srt`) go to `local/video/`, which is not committed.
**After a change of the app, run the same command again:** the app is recorded as it is at that moment.

- `script.json`: the text. `text` is the caption, `say` the spelling that the voice pronounces correctly. `python video/build.py --script` copies it into `docs/VIDEO_SCRIPT.md`.
- `results.json`: every number of the video. `null` means missing.
- `bills.json`: which bills are shown. `python video/build.py --bills` lists the candidates; the build stops if a bill does not do what the text says.
- `shots.py`: what happens on the screen, tied to the sentences. `slides/slides.html`: the slides.
- `--only 3 7` makes some shots. `--results FILE` tries other numbers; that video is stamped as a trial.

**Your own voice.** Put `shot1.wav` ... `shot9.wav` into `video/voice/`. Each shot gets the length of its file, and pictures and captions follow the pauses in it. You can replace some shots and keep the rest.

**Voice: synthesised with Microsoft Edge neural text-to-speech (en-US-AndrewNeural) via the open-source edge-tts tool.**
The build sends the spoken sentences, and nothing else, to that service, each one once. The clips are kept in `local/video/cache/`. There is no music.
