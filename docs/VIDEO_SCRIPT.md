# Video script

At most 2:50. About 301 spoken words; numbers and pauses fill the rest. Record at 1920 x 1080, browser zoom 125%, large terminal font.

**Before recording**
- The app must show real answers of Patram (no "Sample data" banner). Open both bills first and check that they still behave as described. If not, choose two others and change shots 2 to 4.
- Fill the marked places from `results/`. Say the sentence that matches the result: A, B or C. A loss is said as clearly as a win.
- Run `python evaluate.py` once before. In shot 6, cut the waiting time and show "cut" on screen.
- Use only our synthetic bills. Show no e-mail, account name or folder path with a name.

| # | Time | On screen | Spoken |
|---|---|---|---|
| 1 | 0:00-0:20 | The sample bills of `bench/gst/smoke/images` side by side. Then one bill, zoomed on GSTIN, tax and total. | Imagine you keep the books for a small shop. Every purchase bill has to go in: the supplier's GSTIN, the tax, the total. Software can read the bill. But if it gets one digit wrong and does not tell you, you must check everything again. |
| 2 | 0:20-0:38 | Title "Pakka". Then the Inbox of the app: list of bills, "Ready" and "to check". | Pakka reads the bill with Patram, an open Indian model. Then it marks every field: accept, review, or abstain. You look only at what needs a look. |
| 3 | 0:38-1:08 | Open the bill of Ratnasagar Cargo Movers. The total is marked "Needs review". Zoom on the crop, then on the reason. Move the pointer over the four amounts. | Here is one value being stopped. Patram read the total correctly: two thousand five hundred and fifteen. But the amounts above it add up to two thousand five hundred and seventeen. The bill itself is wrong. Pakka does not repair it in silence. It holds the total and tells you why. You decide. |
| 4 | 1:08-1:24 | Open the bill of Suryakunj Sons Garments, status "Ready". Boxes on the page, then Export. | This bill passes. The sums close, the check digits are right, and each value stands beside its own label. It goes straight to the export. |
| 5 | 1:24-1:52 | Simple diagram: Read 1, Read 2, Rules, Two OCR witnesses, Closer look, Decision. | How does it decide? Patram reads the page twice, in two different ways. Rules check the arithmetic. Two small OCR engines act as witnesses, but they never supply a value. Doubtful fields are read again, enlarged. One contradiction is enough to stop a value. |
| 6 | 1:52-2:28 | Terminal: `python evaluate.py`. Cut to the headline in `results/results.md`, then to `results/gst_risk_coverage.png`. | One command recomputes our results. On bills with layouts it had never seen, Pakka accepted [[RESULT: share, gst.json stats.ours.coverage]] of the values. [[RESULT: Y of Z, gst.json stats.ours.wrong_rate]] of those were wrong, or [[RESULT: count, gst.json stats.ours.strict_rate]] by our stricter count. The baseline accepted [[RESULT: share, gst.json stats.token_rules.coverage]], with [[RESULT: count, gst.json stats.token_rules.wrong_rate]] wrong, or [[RESULT: count, gst.json stats.token_rules.strict_rate]]. [[RESULT: one sentence that fits primary.coverage. A: "So Pakka saves more checking." B: "That is no clear difference." C: "So here the simple baseline did better."]] [[RESULT: one sentence that fits policies.ours. Passed: "The frozen policy passed our test at two percent, on our own mix of bills." Not passed: "Nothing is certified."]] |
| 7 | 2:28-2:50 | The table of errors that got through, in `results/gst.md`. End card: "Pakka. Code, data and all results:" and the repository link. | And the limit. Our bills are synthetic, and some errors still get through. If every reader makes the same mistake, Pakka cannot see it. So try your own bills, and look at what it accepts. |

**The bills**
- Bill that is stopped: `g25011283013`, Ratnasagar Cargo Movers. It prints 2,133.00 + 191.97 + 191.97 + 0.06 round-off = 2,517.00, but its Grand Total says 2,515.00.
- Bill that passes: `g036cc3e5731`, Suryakunj Sons Garments, total 4,69,885.00.

**If there is no certificate,** say "Nothing is certified" in shot 6. Do not skip the line.
