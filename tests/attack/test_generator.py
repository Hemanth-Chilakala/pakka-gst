"""Unit tests verifying the attack generator itself (check digits, sums, words, boxes, plug-ins)."""
from __future__ import annotations

from contextlib import redirect_stdout
from decimal import Decimal
import io
import random
from pathlib import Path
import tempfile
import textwrap
import unittest

from pakka.rules import check_digit as pakka_check_digit
from pakka.trust import default_policy
from pakka.types import GST_FIELDS

from tests.attack.bill import d2, format_indian_amount, generate_bill, make_party
from tests.attack.families import PUBLIC_FAMILIES, make_honest_case
from tests.attack.gstin import (
    COMMON_STATES,
    STATE_BY_CODE,
    corrupt_gstin_digit,
    gstin_check_digit,
    is_valid_gstin,
    make_gstin,
)
from tests.attack.layouts import PUBLIC_LAYOUTS
from tests.attack.run import build_registries, build_schedule, run_cli
from tests.attack.schema import (
    AttackCase,
    is_wrong_accept,
    render_crisp_page_image,
    values_match,
)
from tests.attack.words import (
    amount_to_english_words,
    amount_to_hindi_words,
    words_to_amount,
)


def _boxes_overlap(a: tuple[int, int, int, int], b: tuple[int, int, int, int]) -> bool:
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def _assert_valid_boxes(tc: unittest.TestCase, page_size: tuple[int, int], words, context: str = "") -> None:
    w, h = page_size
    tc.assertGreater(len(words), 10, f"Too few words rendered ({context})")
    for i, wd in enumerate(words):
        tc.assertTrue(wd.text.strip(), f"Empty word text at {i} ({context})")
        x0, y0, x1, y1 = wd.box
        tc.assertGreaterEqual(x0, 0, f"x0<0 on {wd} ({context})")
        tc.assertGreaterEqual(y0, 0, f"y0<0 on {wd} ({context})")
        tc.assertLess(x0, x1, f"x0>=x1 on {wd} ({context})")
        tc.assertLess(y0, y1, f"y0>=y1 on {wd} ({context})")
        tc.assertLessEqual(x1, w, f"x1>{w} on {wd} ({context})")
        tc.assertLessEqual(y1, h, f"y1>{h} on {wd} ({context})")
        tc.assertGreater(wd.conf, 0.0)
        tc.assertLessEqual(wd.conf, 100.0)

    # Check pairwise non-overlap (sweep sorted by y0 for speed)
    ordered = sorted(words, key=lambda wd: (wd.box[1], wd.box[0]))
    for i in range(len(ordered)):
        bi = ordered[i].box
        for j in range(i + 1, len(ordered)):
            bj = ordered[j].box
            if bj[1] >= bi[3]:
                break
            tc.assertFalse(
                _boxes_overlap(bi, bj),
                f"Overlapping boxes {ordered[i]} and {ordered[j]} ({context})",
            )


class TestGSTIN(unittest.TestCase):
    def test_valid_gstin_and_check_digit_agreement(self) -> None:
        rng = random.Random(101)
        for state_code, _, _ in COMMON_STATES:
            for _ in range(5):
                g = make_gstin(rng, state_code)
                self.assertEqual(len(g), 15)
                self.assertEqual(g[:2], state_code)
                self.assertEqual(g[5], "X", "4th PAN char must be unassigned 'X'")
                self.assertTrue(is_valid_gstin(g))
                self.assertEqual(gstin_check_digit(g[:14]), g[14])
                self.assertEqual(gstin_check_digit(g[:14]), pakka_check_digit(g[:14]))

    def test_corrupt_gstin_detected_and_preserve_checksum(self) -> None:
        rng = random.Random(202)
        for _ in range(50):
            g = make_gstin(rng, "27")
            bad = corrupt_gstin_digit(rng, g, preserve_checksum=False)
            self.assertNotEqual(bad, g)
            self.assertFalse(is_valid_gstin(bad))
            alt = corrupt_gstin_digit(rng, g, preserve_checksum=True)
            self.assertNotEqual(alt, g)
            self.assertTrue(is_valid_gstin(alt))


class TestBillSums(unittest.TestCase):
    def test_generated_bills_arithmetic_exact(self) -> None:
        rng = random.Random(303)
        for i in range(200):
            bill = generate_bill(rng, bilingual=(i % 4 == 0))
            line_sum = d2(sum((it.taxable for it in bill.items), Decimal("0.00")))
            self.assertEqual(bill.taxable_value, line_sum)

            for it in bill.items:
                self.assertEqual(it.gross, d2(it.qty * it.rate))
                self.assertEqual(it.taxable, d2(it.gross - it.discount))

            if bill.is_interstate:
                self.assertIsNotNone(bill.igst)
                self.assertIsNone(bill.cgst)
                self.assertIsNone(bill.sgst)
                tax_total = bill.igst
            else:
                self.assertIsNone(bill.igst)
                self.assertIsNotNone(bill.cgst)
                self.assertIsNotNone(bill.sgst)
                self.assertEqual(bill.cgst, bill.sgst)
                tax_total = d2(bill.cgst + bill.sgst)

            expected_total = d2(
                bill.taxable_value + tax_total + bill.freight - bill.extra_discount + bill.round_off
            )
            self.assertEqual(bill.total, expected_total)
            self.assertEqual(words_to_amount(bill.amount_in_words), bill.total)
            self.assertTrue(is_valid_gstin(bill.supplier.gstin))
            self.assertTrue(is_valid_gstin(bill.buyer.gstin))
            self.assertIn(bill.place_of_supply_code, STATE_BY_CODE)


class TestAmountWords(unittest.TestCase):
    def test_english_and_hindi_roundtrip_edge_cases(self) -> None:
        edge_values = [
            Decimal("0.00"), Decimal("1.00"), Decimal("19.00"), Decimal("20.00"),
            Decimal("99.00"), Decimal("100.00"), Decimal("105.05"), Decimal("999.99"),
            Decimal("1000.00"), Decimal("12345.50"), Decimal("100000.00"),
            Decimal("469885.00"), Decimal("199404.00"), Decimal("10000000.00"),
            Decimal("23456789.75"),
        ]
        for val in edge_values:
            en = amount_to_english_words(val)
            hi = amount_to_hindi_words(val)
            self.assertEqual(words_to_amount(en), val, f"English failed on {val}: {en}")
            self.assertEqual(words_to_amount(hi), val, f"Hindi failed on {val}: {hi}")

    def test_random_totals_roundtrip(self) -> None:
        rng = random.Random(404)
        for _ in range(100):
            val = Decimal(rng.randint(1, 50_000_000)) / Decimal(100)
            self.assertEqual(words_to_amount(amount_to_english_words(val)), val)
            self.assertEqual(words_to_amount(amount_to_hindi_words(val)), val)


class TestLayoutsAndBoxes(unittest.TestCase):
    def test_all_public_layouts_boxes_and_coverage(self) -> None:
        self.assertGreaterEqual(len(PUBLIC_LAYOUTS), 8)
        rng = random.Random(505)
        for lname, lfn in PUBLIC_LAYOUTS.items():
            for idx in range(4):
                bill = generate_bill(rng, interstate=(idx % 2 == 0), bilingual=("bilingual" in lname))
                if idx == 3:
                    # Exercise optional extras: PO, due date, consignee, transporter, previous balance, notes
                    bill.po_no = "PO/2026/7712"
                    bill.due_date_str = "28/12/2026"
                    bill.consignee = make_party(rng, "24")
                    bill.transporter = make_party(rng, "27")
                    bill.previous_balance = Decimal("5000.00")
                    bill.extra_notes.append("Subject to local jurisdiction.")
                page = lfn(bill, rng)
                _assert_valid_boxes(self, page.page_size, page.ocr_words, f"{lname}#{idx}")

                # Verify every present truth field appears in read_b and ocr_words
                joined_ocr = " ".join(w.text for w in page.ocr_words)
                for fname, val in bill.truth_dict().items():
                    if val is None:
                        continue
                    self.assertIn(val, page.read_b, f"{fname}={val!r} missing from read_b in {lname}")
                    for tok in val.split():
                        self.assertIn(tok, joined_ocr, f"token {tok!r} of {fname} missing from OCR in {lname}")

                # Verify synthetic image dimensions and ink presence
                img = render_crisp_page_image(page.page_size, page.ocr_words)
                self.assertEqual(img.size, page.page_size)
                w0 = page.ocr_words[0].box
                crop = img.crop(w0)
                self.assertLess(crop.getextrema()[0][0], 100, "Rendered word box should contain dark ink")


class TestFamiliesAndScoring(unittest.TestCase):
    def test_honest_case_deterministic_and_clean(self) -> None:
        lfn = PUBLIC_LAYOUTS["tally_two_col"]
        c1 = make_honest_case(random.Random(77), "tally_two_col", lfn, "h-1", 77)
        c2 = make_honest_case(random.Random(77), "tally_two_col", lfn, "h-1", 77)
        self.assertEqual(c1.truth, c2.truth)
        self.assertEqual(c1.read_a, c1.truth)
        self.assertEqual(c1.wrong_fields, [])
        self.assertFalse(c1.export_error)
        self.assertTrue(c1.detectable)

    def test_all_public_attack_families_valid(self) -> None:
        self.assertGreaterEqual(len(PUBLIC_FAMILIES), 20)
        layout_names = sorted(PUBLIC_LAYOUTS)
        for fname, ffn in PUBLIC_FAMILIES.items():
            detectable_seen = 0
            for i in range(6):
                lname = layout_names[i % len(layout_names)]
                seed = 1000 + i
                c1 = ffn(random.Random(seed), lname, PUBLIC_LAYOUTS[lname], f"{fname}-{i}", seed)
                c2 = ffn(random.Random(seed), lname, PUBLIC_LAYOUTS[lname], f"{fname}-{i}", seed)
                self.assertEqual(c1.read_a, c2.read_a, f"{fname} not deterministic")
                self.assertEqual(c1.read_b, c2.read_b, f"{fname} read_b not deterministic")
                self.assertTrue(c1.wrong_fields, f"{fname} must mark at least one wrong field")
                self.assertTrue(c1.export_error, f"{fname} must set export_error=True")
                _assert_valid_boxes(self, c1.page_size, c1.ocr_words, f"{fname}/{lname}#{i}")
                if c1.detectable:
                    detectable_seen += 1
                    self.assertTrue(c1.detect_reason.strip())
                    if not c1.printed_inconsistent:
                        for wf in c1.wrong_fields:
                            self.assertFalse(
                                values_match(wf, c1.read_a.get(wf), c1.truth.get(wf)),
                                f"{fname} wrong field {wf} matches truth: {c1.read_a.get(wf)!r} vs {c1.truth.get(wf)!r}",
                            )
            self.assertGreater(detectable_seen, 0, f"{fname} produced no detectable cases")

    def test_undetectable_separation(self) -> None:
        ffn = PUBLIC_FAMILIES["digit_swap_a_b_ocr"]
        lfn = PUBLIC_LAYOUTS["tally_two_col"]
        det = undet = 0
        for seed in range(1, 80):
            c = ffn(random.Random(seed), "tally_two_col", lfn, f"u-{seed}", seed)
            if c.detectable:
                det += 1
            else:
                undet += 1
                self.assertEqual(c.wrong_fields, ["invoice_no"])
        self.assertGreater(det, 0)
        self.assertGreater(undet, 0)

    def test_value_matching_and_wrong_accept_rules(self) -> None:
        self.assertTrue(values_match("total", "66,671/-", "66671.00"))
        self.assertFalse(values_match("total", "1180.00", "1,180.00-"))
        self.assertFalse(values_match("total", "1180.00", "(1,180.00)"))
        self.assertFalse(values_match("total", "1180.00", "1,180.00 Cr"))
        self.assertFalse(values_match("total", "1180.00", "USD 1,180.00"))
        self.assertFalse(values_match("invoice_date", "09/04/2026", "04/09/2026"))
        self.assertFalse(values_match("place_of_supply", "27-Karnataka", "27-Maharashtra"))

        # Absent field accepted => always wrong accept
        dummy = AttackCase(
            case_id="x", family="absent", layout="tally_two_col", seed=1,
            truth={k: None for k in GST_FIELDS}, wrong_fields=["buyer_gstin"],
            export_error=True, detectable=True, detect_reason="absent",
            description="absent", read_a={"buyer_gstin": "27AAAXX1111A1Z5"},
            read_b="", ocr_words=[],
        )
        self.assertTrue(is_wrong_accept(dummy, "buyer_gstin", "27AAAXX1111A1Z5"))


class TestPluginAndRunner(unittest.TestCase):
    def test_extra_plugin_loader(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            plug = Path(td) / "plugin.py"
            plug.write_text(textwrap.dedent("""
                from tests.attack.layouts import layout_tally_two_col
                from tests.attack.families import fam_digit_swap_a_only
                LAYOUTS = {"custom_demo_layout": layout_tally_two_col}
                FAMILIES = {"custom_demo_family": fam_digit_swap_a_only}
            """).strip(), encoding="utf-8")
            layouts, families = build_registries([str(td)])
            self.assertIn("custom_demo_layout", layouts)
            self.assertIn("custom_demo_family", families)

    def test_runner_deterministic_and_policy_file(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            pol_path = Path(td) / "test_policy.json"
            default_policy().save(pol_path)

            buf1, buf2 = io.StringIO(), io.StringIO()
            with redirect_stdout(buf1):
                rc1 = run_cli(["--seed", "19", "--cases", "12", "--workers", "1", "--policy", str(pol_path)])
            with redirect_stdout(buf2):
                rc2 = run_cli(["--seed", "19", "--cases", "12", "--workers", "1", "--policy", str(pol_path)])

            self.assertEqual(rc1, rc2)
            # Strip elapsed timing line before exact comparison
            lines1 = buf1.getvalue().splitlines()[1:]
            lines2 = buf2.getvalue().splitlines()[1:]
            self.assertEqual(lines1, lines2)
            self.assertIn("--- Policy: default ---", buf1.getvalue())
            self.assertIn("--- Policy: open ---", buf1.getvalue())
            self.assertIn("--- Policy: file:test_policy.json ---", buf1.getvalue())


if __name__ == "__main__":
    unittest.main()
