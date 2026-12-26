import unittest
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from parser import parse


class TestParserExtra(unittest.TestCase):
    def test_octal(self):
        self.assertEqual(parse("0o101"), {"kind": "int", "value": 65})

    def test_quoted_char(self):
        self.assertEqual(parse("'A'"), {"kind": "char", "value": 65})

    def test_double_quoted_char(self):
        self.assertEqual(parse('"A"'), {"kind": "char", "value": 65})

    def test_invalid_octal(self):
        with self.assertRaises(ValueError):
            parse("0o8")

    def test_octal_missing_digits(self):
        with self.assertRaises(ValueError):
            parse("0o")


if __name__ == "__main__":
    unittest.main()
