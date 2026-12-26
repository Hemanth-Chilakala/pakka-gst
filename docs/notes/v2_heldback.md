# Held-back test layouts of version 2

Eight layouts, written separately on 24 December 2026, from the bill generator only, without sight of our results, our rules or the training layouts.
The file stayed out of this repository until version 2 was scored; it is now [bench/gst2/families_test.py](../../bench/gst2/families_test.py). Its SHA-256 (LF line ends), recorded before the adapter was trained:

`5696a79383bed9f71686dff225aa933c94693b6f0797d2829af1db01041fe1e9`

**Rendered 24 December 2026, before the adapter was trained:** `test2`, 84 bills, 252 pages, seed 20261226, 0 page problems, no bill, merchant or GSTIN shared with any other split.
Manifest hash `c30ab4a7a301769a62c53ed2426023e3881285d0dcf8be872bb8c909d3baafc4`.
The coordinator of the work saw one clean bill of each layout to check that they are usable. The coordinator has seen version 1's test errors, but writes no code of version 2.

**Overlap audit, 24 December 2026, by the coordinator, before the second training run.** Compared by layout name, supplier and buyer GSTIN, base bill and image hash, and by the check of
`bench/gst2/check.py` (merchants, coined names):

| Set | Pages | Layouts | GSTINs | Shared with any other set |
|---|---|---|---|---|
| train (run 1) | 2,500 | 10 | 4,614 | its 10 layouts with train_b, on purpose; no GSTIN, bill or image |
| train_b (run 2) | 2,500 | 18 | 4,734 | the same 10 layouts; no GSTIN, bill or image |
| fit | 150 | 5 | 270 | nothing |
| calibrate2 | 400 | 7 | 785 | nothing |
| test2 | 252 | 8 | 166 | nothing |
