"""Compute representations and explanations for a value."""

import unicodedata

from model import Result

MIN_CODEPOINT = 0
MAX_CODEPOINT = 0x10FFFF


def _is_valid_codepoint(value: int) -> bool:
    return MIN_CODEPOINT <= value <= MAX_CODEPOINT


def _to_hex(value: int) -> str:
    if value < 0:
        return f"-0x{-value:X}"
    return "0x{:X}".format(value)


def _to_octal(value: int) -> str:
    if value < 0:
        return f"-0o{-value:o}"
    return "0o{:o}".format(value)


def _to_binary(value: int) -> str:
    if value < 0:
        return f"-0b{-value:08b}"
    width = max(8, value.bit_length())
    return "0b{:0{width}b}".format(value, width=width)


def _utf8_bytes(value: int) -> list[int]:
    if not _is_valid_codepoint(value):
        return []
    try:
        ch = chr(value)
    except ValueError:
        return []
    return list(ch.encode("utf-8"))


def _category(value: int) -> str:
    if not _is_valid_codepoint(value):
        return "invalid"
    return unicodedata.category(chr(value))


def _printable(value: int) -> bool:
    if not _is_valid_codepoint(value):
        return False
    return chr(value).isprintable()


def convert(raw: str, kind: str, value: int) -> Result:
    r = Result(raw=raw, kind=kind, value=value)
    r.decimal = str(value)
    r.hex = _to_hex(value)
    r.octal = _to_octal(value)
    r.binary = _to_binary(value)

    data = _utf8_bytes(value)
    if data:
        r.utf8 = " ".join("0x{:02X}".format(b) for b in data)
        r.utf8_len = len(data)
    else:
        r.utf8 = "(not a valid code point)"
        r.utf8_len = None

    r.category = _category(value)
    r.printable = _printable(value)

    if value < MIN_CODEPOINT or value > MAX_CODEPOINT:
        r.notes.append("outside Unicode code point range")
    elif not r.printable:
        r.notes.append("not a printable character")

    return r
