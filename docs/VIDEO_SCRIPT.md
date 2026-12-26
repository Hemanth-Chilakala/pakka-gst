# Video script

At most 3:00, target 2:45, 1920 x 1080, English captions. The whole video is made by one command:

```bash
python video/build.py
```

How it works, how to replace the voice and how to make the final version: [video/README.md](../video/README.md).
The text below is written by `python video/build.py --script` from `video/script.json`; change it there. The numbers of shot 7 come from `video/results.json`, which `python video/fill_results.py` copies from `results_v2/`.

<!-- script: made by python video/build.py --script -->
| Shot | On screen | Spoken |
|---|---|---|
| 1. A mistake, stopped | No title. The app is already open on the stopped bill. Zoom on the tax lines, which are marked, then on the reason in the review list. | This purchase bill has a mistake. The central tax is 982.14. The state tax says 582.14. They must be equal. That is easy to miss. Pakka stopped it, and says why. |
| 2. What Pakka does | Title, short. Then the inbox of the app with its 12 bills. | Pakka is for a small business, or its bookkeeper, that types in purchase bills. It reads each bill with Patram 1.5, the open model by BharatGen. Then it marks twelve fields: accept, review or abstain. You check only the doubtful ones. The bills are synthetic. The answers are real. |
| 3. One bill passes | Open the bill that passes, status Ready. Open the list of 12 accepted fields. | This bill passes. All twelve fields are accepted, so it is ready for export. |
| 4. We trained Patram on Indian bills | Slide with one development bill: the printed value large, below it the answer of original Patram, then the answer with our adapter. Then the two numbers, with the words 'development pages, not a test result' always on screen. | Patram misread many Indian bills. So we trained it, on 2,460 synthetic bill pages of our own. This bill prints 03-01-2026. Patram read 01-01-2026. After the training, it reads it right. On our development pages, values read right rose from 87.4% to 93.5%. |
| 5. How it decides | Slide, built up step by step, with the state tax of the stopped bill as the example. | How does Pakka decide? The trained Patram reads the fields. The original Patram reads the whole page as text. Rules check the sums and the check digits. Two OCR engines are witnesses. They never supply a value. Doubtful fields are read again, enlarged. A clear contradiction stops a value. The rest needs a trust score above a frozen threshold. |
| 6. Why a second test | Slide: version 1, 84 bills, 58 of 2,175 wrong (123 strict), target missed. Then: version 2, 84 new bills, sealed until the plan was fixed. | Our first version missed its target of at most 2% wrong. The new version got a new test: 84 synthetic bills with new layouts, sealed until everything was fixed. |
| 7. Results | Two cards side by side: accepted share, and wrong values by both counts, for Pakka and the baseline, then the outcome, the target and the certificate. Then the chart docs/tradeoff.svg with every system. | Pakka accepted 74.1% of the values. 15 were wrong, or 63 by our stricter count. The baseline, original Patram's confidence plus rules, accepted 70.4%, with 45 wrong, or 77. Pakka accepts clearly more. Its share of wrong values is clearly lower. On these bills Pakka meets the 2% target. This gain comes from the training: our adapter with simple rules accepts even more, 79.1%, with 19 wrong. Pakka adds a careful setting: 59.7% accepted, with 0 wrong in this test, or 28 by the stricter count. |
| 8. An error that got through, and the limits | The top of a test bill, with a green frame around the supplier and a red one around the buyer. Below: what is printed, what Pakka accepted, and the limits. | Some errors still get through. On this bill, Pakka took the buyer for the supplier. And all our bills are synthetic. We do not know the error rate on real ones. |
| 9. End card | The command python evaluate_v2.py is typed. Then the end card with the repository link. | One command recomputes every number. Try your own bills, and look at what Pakka accepts. |
<!-- end of script -->

**The outcome is not chosen by hand.** `script.json` holds a sentence for each possible outcome. "Clearly more" is said only if the whole 95% interval of the difference is above zero, "clearly less" only if it is below zero, and the same for the share of wrong values.
A loss would be said as clearly as a win. The stricter count of errors is given with the main one. That our adapter with simple rules accepts more than Pakka is said too.

**What must stay true.** The build checks that the bills behave as the text says, and stops if one does not.

| Shot | Bill | What is checked |
|---|---|---|
| 1, 5 | `ge941a83be20` | printed with 982.14 and 582.14, which should be equal; the state tax is held, with that reason |
| 3 | `gd7eec4f73a8` | 12 fields accepted, all right |
| 4 | `g8327d14bc81` | the date is legible, read wrong by original Patram, right with our adapter |
| 8 | `g26e06c8f13a` | in the error list of the scored run, `results_v2/adapted/gst.md` |

The first three are synthetic bills of the development part. None of the 12 development bills in the app has a wrong accepted value, so shot 8 shows a bill of the test, chosen after the scoring.
