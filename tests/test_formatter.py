import unittest
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from converter import convert
from formatter import format_result


class TestFormatter(unittest.TestCase):
    def test_contains_key_lines(self):
        r = convert("A", "char", 65)
        out = format_result(r)
        for key in ("code point", "decimal", "hex", "binary", "utf-8", "category", "printable"):
            self.assertIn(key, out)

    def test_notes_rendered(self):
        r = convert("-1", "int", -1)
        out = format_result(r)
        self.assertIn("note", out)
        self.assertIn("outside", out)


if __name__ == "__main__":
    unittest.main()
