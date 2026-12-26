"""Parse raw CLI input into a typed value.

A value is a dict:
    {"kind": "char" | "int", "value": int}

Supported forms:
    "A"          single character (quoted or raw)
    'A'          single character with quotes
    65           decimal
    -1           negative decimal
    0x41         hex
    0b01000001   binary
    0o101        octal
"""

MAX_INPUT_LEN = 64


def _strip_quotes(s: str) -> str:
    if len(s) >= 2 and s[0] == s[-1] and s[0] in ("'", '"'):
        return s[1:-1]
    return s


def parse(raw: str) -> dict:
    if raw is None or raw == "":
        raise ValueError("empty input")

    if len(raw) > MAX_INPUT_LEN:
        raise ValueError(f"input too long (max {MAX_INPUT_LEN} chars)")

    s = raw.strip()
    if s == "":
        raise ValueError("empty input (only whitespace)")

    # hex: 0x41
    if s.lower().startswith("0x"):
        body = s[2:]
        if body == "":
            raise ValueError(f"invalid hex: {raw!r} (missing digits)")
        try:
            return {"kind": "int", "value": int(s, 16)}
        except ValueError:
            raise ValueError(f"invalid hex: {raw!r}")

    # binary: 0b01000001
    if s.lower().startswith("0b"):
        body = s[2:]
        if body == "":
            raise ValueError(f"invalid binary: {raw!r} (missing digits)")
        try:
            return {"kind": "int", "value": int(s, 2)}
        except ValueError:
            raise ValueError(f"invalid binary: {raw!r}")

    # octal: 0o101
    if s.lower().startswith("0o"):
        body = s[2:]
        if body == "":
            raise ValueError(f"invalid octal: {raw!r} (missing digits)")
        try:
            return {"kind": "int", "value": int(s, 8)}
        except ValueError:
            raise ValueError(f"invalid octal: {raw!r}")

    # decimal: 65 or -1
    if s.lstrip("+-").isdigit():
        try:
            return {"kind": "int", "value": int(s, 10)}
        except ValueError:
            raise ValueError(f"invalid decimal: {raw!r}")

    # quoted single character: 'A' or "A"
    unquoted = _strip_quotes(raw)
    if len(unquoted) == 1 and raw != unquoted:
        return {"kind": "char", "value": ord(unquoted)}

    # raw single character: "A" or "中"
    if len(raw) == 1:
        return {"kind": "char", "value": ord(raw)}

    raise ValueError(f"unsupported input: {raw!r}")
