"""Render a Result as readable terminal text or JSON."""

import json
from dataclasses import asdict

from model import Result


def format_text(r: Result) -> str:
    lines = [
        f"input      : {r.raw!r} ({r.kind})",
        f"code point : {r.value}",
        f"decimal    : {r.decimal}",
        f"hex        : {r.hex}",
        f"octal      : {r.octal}",
        f"binary     : {r.binary}",
        f"utf-8      : {r.utf8}",
        f"utf-8 len  : {r.utf8_len if r.utf8_len is not None else 'n/a'}",
        f"category   : {r.category}",
        f"printable  : {'yes' if r.printable else 'no'}",
    ]
    for note in r.notes:
        lines.append(f"note       : {note}")
    return "\n".join(lines)


def format_json(r: Result) -> str:
    return json.dumps(asdict(r), ensure_ascii=False, indent=2)


def format_result(r: Result, fmt: str = "text") -> str:
    if fmt == "json":
        return format_json(r)
    return format_text(r)
