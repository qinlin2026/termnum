import subprocess
import sys
import os
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAIN = os.path.join(ROOT, "main.py")


def run(*args):
    return subprocess.run(
        [sys.executable, MAIN, *args],
        capture_output=True,
        text=True,
    )


class TestCLI(unittest.TestCase):
    def test_plain_char(self):
        r = run("A")
        self.assertEqual(r.returncode, 0)
        self.assertIn("code point : 65", r.stdout)

    def test_json_flag(self):
        r = run("--json", "A")
        self.assertEqual(r.returncode, 0)
        self.assertIn('"value": 65', r.stdout)

    def test_format_json(self):
        r = run("--format", "json", "A")
        self.assertEqual(r.returncode, 0)
        self.assertIn('"value": 65', r.stdout)

    def test_bad_format(self):
        r = run("--format", "xml", "A")
        self.assertEqual(r.returncode, 2)

    def test_no_args(self):
        r = run()
        self.assertEqual(r.returncode, 2)

    def test_invalid_input(self):
        r = run("0xZZ")
        self.assertEqual(r.returncode, 1)
        self.assertIn("invalid hex", r.stderr)


if __name__ == "__main__":
    unittest.main()
