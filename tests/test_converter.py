import unittest
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from converter import convert


class TestConverter(unittest.TestCase):
    def test_ascii_A(self):
        r = convert("A", "char", 65)
        self.assertEqual(r.hex, "0x41")
        self.assertEqual(r.binary, "0b01000001")
        self.assertEqual(r.utf8, "0x41")
        self.assertEqual(r.utf8_len, 1)
        self.assertEqual(r.category, "Lu")
        self.assertTrue(r.printable)

    def test_cjk(self):
        r = convert("中", "char", 20013)
        self.assertEqual(r.utf8, "0xE4 0xB8 0xAD")
        self.assertEqual(r.utf8_len, 3)
        self.assertEqual(r.category, "Lo")

    def test_negative(self):
        r = convert("-1", "int", -1)
        self.assertEqual(r.hex, "-0x1")
        self.assertEqual(r.binary, "-0b00000001")
        self.assertEqual(r.utf8, "(not a valid code point)")
        self.assertIsNone(r.utf8_len)
        self.assertEqual(r.category, "invalid")
        self.assertFalse(r.printable)
        self.assertTrue(any("outside" in n for n in r.notes))

    def test_too_large(self):
        r = convert("big", "int", 999999999999999999999)
        self.assertEqual(r.category, "invalid")
        self.assertFalse(r.printable)
        self.assertTrue(any("outside" in n for n in r.notes))

    def test_control_char(self):
        r = convert("\\n", "int", 10)
        self.assertEqual(r.category, "Cc")
        self.assertFalse(r.printable)
        self.assertTrue(any("not a printable" in n for n in r.notes))


if __name__ == "__main__":
    unittest.main()
