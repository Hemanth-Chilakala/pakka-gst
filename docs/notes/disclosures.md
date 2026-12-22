# Things the write-up must disclose

Collected as they come up, so that none is forgotten. Each one goes into the write-up or README.

1. **Synthetic bills.** The GST and challenge sets are synthetic. Any certificate covers only the fixed calibration mixture of templates and conditions, not real bills or a judge's own bills.
2. **Early look at draft test crops.** 72 crops from a draft of the GST test set influenced the legibility rule (which decides whether a field counts as readable). No model output was involved. Details: `bench/gst/README.md`.
3. **Harmless notes differ from attacks in style.** Harmless instruction-like notes are mostly plain and far from the fields, so style and position hint at an attack. False-alarm rates on our set may therefore look better than in real use.
4. **No real handwriting.** Handwriting-style entries use fonts, not real pen strokes.
5. **Same team wrote bills and rules.** Partly offset by the challenge set, written by a different model that saw neither the generator nor the rules. The orchestrator viewed the 40 challenge images for realism and asked for corrections (tax rates against dates, two shadow effects, a specimen line) before any model read them. One label was also corrected after the first freeze, again before any model read the set: on `CH-31` a fold cuts the buyer GSTIN, so it now counts as unreadable. No image changed.
6. **DUDE source pages.** Most have no recorded licence, so only signals and a hash of the OCR words are released, not page text.
7. **Trust layer was revised after a code review** that reproduced wrong accepts on scripted cases, before any calibration or test bill was read.
8. **One person's legibility limits.** The limits were set by eye by one author, not a panel. Results are shown with and without the fields marked borderline.
9. **The calibration mix is a guess** at an accountant's month of bills, not a measured statistic.
10. **Not covered by the bills:** multi-page bills, credit notes, reverse charge, composition dealers, cess, Indian languages other than Hindi, Devanagari digits. The rules for reverse charge, composition and cess are checked by unit tests only.
11. **Rendered, not photographed.** Crumpling, paper texture and camera processing are approximated. Mild faded print hurt legibility more than medium, so severity levels are not strictly ordered.
