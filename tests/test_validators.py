import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout, redirect_stderr

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from govid_validators import (  # noqa: E402
    detect, npi_check_digit, validate, validate_cage, validate_npi, validate_uei, validate_usdot,
)
from govid_validators.cli import main  # noqa: E402


class NPITests(unittest.TestCase):
    def test_cms_example_number(self):
        # 1234567893 is the worked example in the CMS check digit document.
        self.assertTrue(validate_npi("1234567893").valid)

    def test_check_digit_of_cms_example(self):
        self.assertEqual(npi_check_digit("123456789"), 3)

    def test_other_valid_numbers(self):
        for n in ("1245319599", "1003000126", "2000000002"):
            with self.subTest(n=n):
                self.assertTrue(validate_npi(n).valid, validate_npi(n).errors)

    def test_wrong_check_digit(self):
        r = validate_npi("1234567890")
        self.assertFalse(r.valid)
        self.assertIn("expected 3", r.errors[0])

    def test_single_typo_is_caught(self):
        self.assertFalse(validate_npi("1245319589").valid)

    def test_transposed_digits_are_caught(self):
        self.assertFalse(validate_npi("1254319599").valid)

    def test_wrong_length(self):
        self.assertIn("10 digits", validate_npi("123456789").errors[0])

    def test_letters_rejected(self):
        self.assertFalse(validate_npi("12345678A3").valid)

    def test_first_digit_must_be_1_or_2(self):
        n = "3" + "00000000"
        n += str(npi_check_digit(n))
        self.assertFalse(validate_npi(n).valid)

    def test_spaces_dashes_and_card_prefix(self):
        self.assertTrue(validate_npi(" 1234-567-893 ").valid)
        self.assertTrue(validate_npi("808401234567893").valid)

    def test_empty_and_none(self):
        self.assertFalse(validate_npi("").valid)
        self.assertFalse(validate_npi(None).valid)


class CAGETests(unittest.TestCase):
    def test_us_cage(self):
        r = validate_cage("81205")
        self.assertTrue(r.valid)
        self.assertEqual(r.info["type"], "US CAGE")

    def test_us_cage_with_letters_inside(self):
        self.assertTrue(validate_cage("1abc2").valid)
        self.assertEqual(validate_cage("1abc2").value, "1ABC2")

    def test_ncage(self):
        r = validate_cage("K1234")
        self.assertTrue(r.valid)
        self.assertTrue(r.info["type"].startswith("NCAGE"))

    def test_i_and_o_rejected(self):
        self.assertFalse(validate_cage("1IO02").valid)
        self.assertFalse(validate_cage("O1234").valid)

    def test_us_cage_must_end_with_digit(self):
        self.assertFalse(validate_cage("1ABCD").valid)

    def test_length_and_symbols(self):
        self.assertFalse(validate_cage("8120").valid)
        self.assertFalse(validate_cage("812055").valid)
        self.assertFalse(validate_cage("81_05").valid)


class UEITests(unittest.TestCase):
    def test_valid_shape(self):
        self.assertTrue(validate_uei("J7M9HPTGJ1S9").valid)
        self.assertTrue(validate_uei("zqgggc8ahks5").valid)

    def test_wrong_length(self):
        self.assertFalse(validate_uei("J7M9HPTGJ1S").valid)

    def test_leading_zero(self):
        self.assertIn("starts with 0", validate_uei("0A2B3C4D5E6F").errors[0])

    def test_i_or_o(self):
        self.assertFalse(validate_uei("J7M9HPTGJ1SO").valid)

    def test_nine_digit_run(self):
        self.assertIn("9 digits", validate_uei("A123456789BC").errors[0])

    def test_old_duns_is_not_uei(self):
        self.assertFalse(validate_uei("080037478").valid)


class USDOTTests(unittest.TestCase):
    def test_plain_numbers(self):
        for n in ("1", "80321", "1234567", "12345678"):
            with self.subTest(n=n):
                self.assertTrue(validate_usdot(n).valid)

    def test_prefixes_and_leading_zeros(self):
        for raw in ("USDOT 1234567", "DOT# 1234567", "usdot no. 1234567", "001234567"):
            with self.subTest(raw=raw):
                r = validate_usdot(raw)
                self.assertTrue(r.valid, r.errors)
                self.assertEqual(r.value, "1234567")

    def test_too_long_zero_and_letters(self):
        self.assertFalse(validate_usdot("123456789").valid)
        self.assertFalse(validate_usdot("0").valid)
        self.assertFalse(validate_usdot("12A45").valid)

    def test_max_value(self):
        self.assertFalse(validate_usdot("9000000", max_value=5000000).valid)
        self.assertTrue(validate_usdot("4000000", max_value=5000000).valid)


class DispatchTests(unittest.TestCase):
    def test_validate_by_name(self):
        self.assertTrue(validate("NPI", "1234567893").valid)
        self.assertTrue(validate("dot", "123").valid)
        with self.assertRaises(ValueError):
            validate("ssn", "123")

    def test_detect(self):
        self.assertEqual([r.kind for r in detect("1234567893")], ["npi"])
        self.assertEqual([r.kind for r in detect("J7M9HPTGJ1S9")], ["uei"])
        kinds = [r.kind for r in detect("81205")]
        self.assertIn("cage", kinds)
        self.assertIn("usdot", kinds)

    def test_result_is_truthy(self):
        self.assertTrue(bool(validate_npi("1234567893")))
        self.assertFalse(bool(validate_npi("1234567890")))


class CLITests(unittest.TestCase):
    def run_cli(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main(list(args))
        return code, out.getvalue(), err.getvalue()

    def test_ok_exit_code(self):
        code, out, err = self.run_cli("npi", "1234567893")
        self.assertEqual(code, 0)
        self.assertIn("1 checked, 0 invalid", err)

    def test_bad_exit_code_json(self):
        code, out, _ = self.run_cli("npi", "1234567890", "--json")
        self.assertEqual(code, 1)
        self.assertFalse(json.loads(out.strip())["valid"])

    def test_csv_column(self):
        with tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False, newline="") as fh:
            fh.write("name,npi\nA,1234567893\nB,1234567890\nC,1245319599\n")
            path = fh.name
        try:
            code, out, err = self.run_cli("npi", "--csv", path, "--invalid-only")
        finally:
            os.unlink(path)
        self.assertEqual(code, 1)
        self.assertEqual(len(out.strip().splitlines()), 1)
        self.assertIn("3 checked, 1 invalid", err)

    def test_auto(self):
        code, out, _ = self.run_cli("auto", "1245319599", "J7M9HPTGJ1S9", "hello")
        self.assertEqual(code, 1)
        self.assertIn("npi", out)
        self.assertIn("uei", out)
        self.assertIn("unknown", out)


if __name__ == "__main__":
    unittest.main()
