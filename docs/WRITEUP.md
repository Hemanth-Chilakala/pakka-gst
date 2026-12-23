# Pakka: which answers of Patram 1.5 to trust

The Pakka team · Patram Innovision Hackathon, Track 3 · Code: [[PENDING: repository URL]]

## Problem

A small business claims back the GST it paid on purchases. For this, someone types each purchase bill into the books. Under [Rule 36(2) of the CGST Rules](https://cbic-gst.gov.in/pdf/01062021-CGST-Rules-2017-Part-A-Rules.pdf) (text of June 2021), a bill that lacks some details can still support the claim if it shows the tax charged, the description, the total value, the GSTINs of supplier and buyer and, between states, the place of supply. Pakka reads all of these except the description. A model that reads them well but not always leaves two choices: check every value, or let wrong ones pass unseen. Pakka marks each of 12 fields **accept**, **review** or **abstain**, so that a person checks only the doubtful ones.

## Approach

**Patram does all the reading.** Everything else only decides whether to trust it.

1. **Two reads.** Patram reads the page as JSON fields, then as page text. We keep the probability of every token.
2. **Rules.** GSTIN check digit, state against tax type, rate × value = tax, parts = total, words = figures, date.
3. **Two witnesses.** Tesseract and RapidOCR look for the value beside the right label. They never supply a value.
4. **Closer look.** Patram reads doubtful fields again from an enlarged crop. Another reading replaces the first only if it is confirmed independently.
5. **Decision.** Any contradiction stops a value: a failed sum, another value at the label, an instruction hidden in the page. The rest gets a trust score and is accepted only above a frozen threshold.

**What we learned about Patram** on trial and development bills. Similar prompts repeat each other's misreadings, so the second read asks for something else. Asked for a field that is not printed, Patram sometimes invents one, and does so less when the prompt offers "null". It stretches every image to a fixed grid, so we pad crops to keep their proportions. When a page transcript never ends, we read the lower part of the page once more.

**Evaluation.** We trained the score on 150 bills, froze everything in a committed plan, tested the threshold once on 400 other bills, and scored once on 84 bills (252 pages) with 8 templates never used before. The bills are synthetic, with blur, folds, stamps, handwriting fonts, Hindi, misprints and hidden instructions. A different AI model, which saw neither our generator nor our rules, wrote 40 challenge bills. DUDE and CORD v2 are the public benchmarks. The comparison was fixed in advance: values accepted at the threshold for 2% wrong, against *token_rules* (Patram's token probabilities plus rules, same recipe).

## Results

**[[RESULT: the sentence after "Result:" in the headline of results/gst.md]]** Difference in accepted values: [[RESULT: Pakka minus baseline, accepted, gst.json primary.coverage]] (95% interval). [[RESULT: certificate sentence, headline count, gst.json policies.ours]] With the strict count: [[RESULT: passed or not, strict count, gst.json policies.ours.strict]] None of this guarantees an error rate on new or real bills.

| Test set | Pakka: accepted | wrong (strict count) | token_rules: accepted | wrong (strict count) |
|---|---|---|---|---|
| GST, new templates | [[RESULT: accepted, 95% interval, gst.json stats.ours.coverage]] | [[RESULT: wrong and strict, gst.json stats.ours.wrong_rate, strict_rate]] | [[RESULT: accepted, 95% interval, gst.json stats.token_rules.coverage]] | [[RESULT: wrong and strict, gst.json stats.token_rules.wrong_rate, strict_rate]] |
| Challenge | [[RESULT: accepted, 95% interval, challenge.json stats.ours.coverage]] | [[RESULT: wrong and strict, challenge.json stats.ours.wrong_rate, strict_rate]] | [[RESULT: accepted, 95% interval, challenge.json stats.token_rules.coverage]] | [[RESULT: wrong and strict, challenge.json stats.token_rules.wrong_rate, strict_rate]] |
| CORD v2 receipts | [[RESULT: accepted, 95% interval, cord.json stats.ours.coverage]] | [[RESULT: wrong and strict, cord.json stats.ours.wrong_rate, strict_rate]] | [[RESULT: accepted, 95% interval, cord.json stats.token_rules.coverage]] | [[RESULT: wrong and strict, cord.json stats.token_rules.wrong_rate, strict_rate]] |
| DUDE questions | [[RESULT: accepted, 95% interval, dude.json stats.ours.coverage]] | [[RESULT: wrong and strict, dude.json stats.ours.wrong_rate, strict_rate]] | [[RESULT: accepted, 95% interval, dude.json stats.token_rules.coverage]] | [[RESULT: wrong and strict, dude.json stats.token_rules.wrong_rate, strict_rate]] |

**Without any check,** the values that Patram gave at the first read were wrong in [[RESULT: wrong and strict, gst.json stats.accept_all.wrong_rate, strict_rate]] cases. **Cost:** [[RESULT: calls to Patram per page, Pakka and baseline, gst.json stats.*.calls_per_page]]

**Two counts.** *Wrong*: not as printed, nothing printed there, or the bill contradicts itself there. *Strict*: also right values that our rule calls not legible. We added the milder count after seeing development pages and before opening the calibration and test pages.

[[RESULT: figure results/gst_risk_coverage.png, accuracy on accepted values against the share sent to a person]]

**Accuracy on accepted values against the share sent to a person.** Further right: fewer values for a person. Lower: fewer wrong ones among the accepted. The dots are the thresholds frozen before the test. On the GST test Pakka sent [[RESULT: sent to a person, gst.json stats.ours.review_share]] of the values to a person, and [[RESULT: said not present, gst.json stats.ours.abstain_share]] ended as "not present".

## Failures

- **On the test:** [[RESULT: number and main kinds of wrong accepts, gst.json stats.ours.misread / not_printed / printed_mistake, with examples from "Errors that got through" in gst.md]] Weakest pages: [[RESULT: condition with the most wrong accepts, both counts, gst.json conditions]] Hidden instructions that got a wrong value accepted: [[RESULT: Pakka and baseline, both counts, gst.json injection.systems.*.attack_success and attack_success_strict]]
- **Our first design was behind the baseline** on the development pages, because it accepted only proven values. We redesigned it on those same pages, so development numbers are too kind to Pakka and are not shown here.
- **Free questions.** On the DUDE development pages no system, ours included, accepted anything at 2% wrong.
- **Patram** may give the buyer's GSTIN when the supplier's is missing, and may repeat empty table rows without end on bill books.
- **Still silent:** every source misreads a character alike; a misprinted GSTIN looks like a misread and is "corrected"; a printer's name is taken for the supplier.

**What the numbers do not show.** Our bills are synthetic, without real handwriting, and the calibration mix is our guess. The same team wrote bills and rules. An early look at 72 draft test crops shaped the rule for "legible". Multi-page bills, credit notes, reverse charge and cess are not covered. All disclosures: [docs/notes/disclosures.md](notes/disclosures.md).

## Next steps

Measure on real bills, with permission, from several accountants, and calibrate on their mix. Have several people judge legibility. Add multi-page bills, credit notes and more Indian languages. Find a second kind of evidence for free questions. Measure the time a person saves.
