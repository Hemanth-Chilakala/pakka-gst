# How long a bill takes: a calculated estimate

**This is a calculated estimate, not a measurement.** Nobody was timed and there was no user test. The times come from a published model of skilled keyboard work and from assumptions that we state and vary. Only the decisions of Pakka are real: they are those of the one scored run of version 2, recomputed from the stored answers and policies.

## Method

We use the keystroke-level model of Card, Moran and Newell (1980). A task is a list of small steps. Each step has a time: a keystroke (K), pointing with the mouse (P), moving the hand to the mouse (H), a mouse button (B), mental preparation (M) and waiting for the system (R). Steps that the model has no value for, such as finding a field on a paper bill, are our assumptions.

**By hand.** For each field printed on the bill: prepare (M), find it on the paper, type the characters really printed, and press Tab. For a field that is not printed: prepare, search the bill, press Tab. Open each bill with the mouse and save it with one key. The lengths are the real ones of the test bills: the base page of a bill has 10.8 printed fields with 192 keystrokes on average. A second case adds a second look at every typed value, as careful bookkeepers do: find it on the paper again and compare.

**With Pakka.** One key opens the next bill, and the first held field is already selected. Accepted fields and fields that Pakka reported as not printed are closed, as the app treats them, and cost nothing. Each held field costs preparation and a comparison of the value with the enlarged piece of the bill, then one key: C to confirm, X for "not on bill", or S to take Pakka's suggestion when it is right. For a held value that needs retyping, E selects it for replacement and Enter saves. An abstention is left blank. Without an enlarged piece, the person searches the page as on paper. We assume perfect decisions on held fields, including knowing when a suggestion is right. A second case adds only a fixed glance at each closed field. It leaves out opening collapsed lists and correcting any errors found.

Three ways of deciding, all on the same stored answers: Pakka version 2, its careful setting (the gate that was not chosen), and the adapter's own token probability with rules. Model time is not counted (see below).

## Result: seconds of a person's time per bill

Middle value, then the range from all constants low (a fast person) to all high (a slow one). Base pages: the first page of each of the 84 test bills (74 clean, 10 with two-language print). All pages: the 252 test pages, each counted as one bill, with simulated blur, photocopies and phone effects, missing fields, printed mistakes and planted instructions. The 32 real photos are not included.

| Way | Base pages (84) | Clean base pages (74) | All pages (252) |
|---|---|---|---|
| By hand: type every printed field | 105 (66 to 150) | 105 (67 to 150) | 104 (66 to 149) |
| By hand, with a second look at every value | 148 (88 to 225) | 148 (88 to 226) | 147 (87 to 224) |
| Pakka version 2 | 5 (4 to 8) | 6 (4 to 8) | 10 (6 to 15) |
| Pakka version 2, with a glance at every closed field | 17 (9 to 31) | 17 (9 to 31) | 20 (12 to 36) |
| Pakka version 2, careful setting (the other gate) | 11 (7 to 17) | 11 (7 to 17) | 16 (11 to 25) |
| Pakka version 2, careful setting (the other gate), with a glance at every closed field | 21 (12 to 36) | 21 (12 to 37) | 25 (15 to 43) |
| Patram + adapter, token probability + rules | 3 (2 to 5) | 3 (2 to 5) | 8 (5 to 12) |
| Patram + adapter, token probability + rules, with a glance at every closed field | 15 (8 to 29) | 15 (8 to 29) | 19 (11 to 34) |

Fields held for a person, per bill:

| | Base pages (84) | Clean base pages (74) | All pages (252) |
|---|---|---|---|
| Pakka version 2 | 0.65 | 0.70 | 1.52 |
| Pakka version 2, careful setting (the other gate) | 2.14 | 2.24 | 3.25 |
| Patram + adapter, token probability + rules | 0.19 | 0.20 | 0.92 |

## Wrong values that reach the export with Pakka, per bill

| | Base pages (84) | Clean base pages (74) | All pages (252) |
|---|---|---|---|
| Pakka version 2: accepted and wrong | 0.036 | 0.041 | 0.060 |
| Pakka version 2, careful setting (the other gate): accepted and wrong | 0.000 | 0.000 | 0.000 |
| Patram + adapter, token probability + rules: accepted and wrong | 0.083 | 0.095 | 0.075 |
| All three: a printed value reported as not printed, exported empty with no person in between | 0.060 | 0.068 | 0.278 |
| Printed mistakes on the bill (a typist copies them; Pakka holds some and accepts others) | 0.000 | 0.000 | 0.155 |

Pakka's counts are those of the scored run (2240 values accepted by version 2 on all pages). Its wrong values include printed mistakes that it accepted; a person typing by hand would copy those too. People also make typing slips, by hand and when they correct a value in Pakka. We do not estimate them: we know of no published rate for bookkeepers copying codes from a bill.

## Which assumption could change the conclusion

Pakka version 2 against typing by hand, all pages, every other constant in the middle. The value at which both take the same time:

- compare: never, between 0 and 30 s (middle 2.0 s)
- find: never, between 0 and 30 s (middle 2.0 s)
- k_code: never, between 0 and 30 s (middle 0.5 s)
- k_number: never, between 0 and 30 s (middle 0.28 s)
- k_text: never, between 0 and 30 s (middle 0.2 s)
- m: never, between 0 and 30 s (middle 1.35 s)
- with a glance at every closed field, glance: 9.0 s (middle 1.0 s)
- with a glance at every closed field, compare: never, between 0 and 30 s (middle 2.0 s)
- with a glance at every closed field, find: never, between 0 and 30 s (middle 2.0 s)

The least favourable mix for Pakka: the fastest typist (all constants low) against a slow checker (all high). Base pages: 66 s by hand against 8 s with Pakka; all pages: 66 s against 15 s. Across all pages the model leaves about 94 s per bill at middle values, or 51 s in this fast-typist, slow-checker mix, for all additional work together. Scanning, waiting, checking blanks and fixing errors must fit in that margin. We did not measure those costs. With a glance at every closed field and the careful setting, the margin in that mix is 23 s.

## Model time, not counted above

Patram and the closer looks took 38 s per base page and 40 s per page on all pages, as recorded with the stored answers (first read, second read and closer looks, on the GPU that collected them). The person does not wait for it when bills are read before review, in a batch.

## Constants

| Constant | Low | Middle | High | Source |
|---|---|---|---|---|
| k_text | 0.12 | 0.2 | 0.28 | CMN 1980: good typist, average skilled, average non-secretary |
| k_number | 0.2 | 0.28 | 0.5 | our assumption, within CMN values |
| k_code | 0.28 | 0.5 | 0.75 | CMN 1980: average non-secretary, random letters, complex codes |
| m | 1.2 | 1.35 | 1.35 | Kieras 2001; CMN 1980 |
| h | 0.4 | 0.4 | 0.4 | CMN 1980 |
| p | 1.1 | 1.1 | 1.1 | CMN 1980 |
| b | 0.1 | 0.1 | 0.1 | Kieras 2001 |
| r | 0.5 | 1.0 | 2.0 | our assumption |
| find | 1.0 | 2.0 | 3.0 | our assumption |
| absent | 1.5 | 3.0 | 5.0 | our assumption |
| compare | 1.0 | 2.0 | 4.0 | our assumption |
| glance | 0.5 | 1.0 | 2.0 | our assumption |

## Left out

Scanning or photographing the paper bill for Pakka, and handling the paper in both ways. Interruptions, fatigue and learning. Real paper and a real screen: the test bills are made-up pages. Values that are printed but not legible (they cost the same here as legible ones). Editing a few characters instead of retyping a wrong value. Errors that a glance or a second look would catch. Time to fix wrong values later, which is where most of the cost of an error lies.

## Sources

- Card, S. K., Moran, T. P. and Newell, A. (1980). The keystroke-level model for user performance time with interactive systems. Communications of the ACM 23(7), 396-410. doi:10.1145/358886.358895
- Card, S. K., Moran, T. P. and Newell, A. (1983). The Psychology of Human-Computer Interaction. Erlbaum, p. 264.
- Kieras, D. (2001). Using the keystroke-level model to estimate execution times. University of Michigan, p. 2.

Made by `docs/time_estimate.py` from the stored answers and `results_v2/`.
