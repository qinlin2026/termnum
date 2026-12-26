"""TermNum entry point."""

import sys

from parser import parse
from converter import convert
from formatter import format_result


USAGE = "usage: python3 main.py [--format text|json] [--json] <char|decimal|hex|binary|octal>"


def _parse_args(args: list[str]) -> tuple[str, list[str]]:
    fmt = "text"
    rest = []
    i = 0
    while i < len(args):
        a = args[i]
        if a == "--json":
            fmt = "json"
        elif a == "--format":
            if i + 1 >= len(args):
                raise ValueError("--format requires an argument")
            fmt = args[i + 1]
            if fmt not in ("text", "json"):
                raise ValueError(f"unknown format: {fmt!r}")
            i += 1
        else:
            rest.append(a)
        i += 1
    return fmt, rest


def main(argv: list[str]) -> int:
    try:
        fmt, args = _parse_args(argv[1:])
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        print(USAGE, file=sys.stderr)
        return 2

    if len(args) != 1:
        print(USAGE, file=sys.stderr)
        return 2

    raw = args[0]
    try:
        item = parse(raw)
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1

    result = convert(raw, item["kind"], item["value"])
    print(format_result(result, fmt))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
