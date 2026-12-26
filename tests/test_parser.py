import unittest
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from parser import parse


class TestParser(unittest.TestCase):
    def test_char(self):
        self.assertEqual(parse("A"), {"kind": "char", "value": 65})

    def test_decimal(self):
        self.assertEqual(parse("65"), {"kind": "int", "value": 65})

    def test_hex(self):
        self.assertEqual(parse("0x41"), {"kind": "int", "value": 65})

    def test_binary(self):
        self.assertEqual(parse("0b01000001"), {"kind": "int", "value": 65})

    def test_empty(self):
        with self.assertRaises(ValueError):
            parse("")

    def test_invalid_hex(self):
        with self.assertRaises(ValueError):
            parse("0xZZ")

    def test_too_long(self):
        with self.assertRaises(ValueError):
            parse("a" * 100)


if __name__ == "__main__":
    unittest.main()
