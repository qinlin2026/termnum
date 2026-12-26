"""Data model shared across TermNum modules."""

from dataclasses import dataclass, field
from typing import Optional


@dataclass
class Result:
    raw: str
    kind: str                 # "char" | "int"
    value: int                # code point / integer
    decimal: str = ""
    hex: str = ""
    octal: str = ""
    binary: str = ""
    utf8: str = ""
    utf8_len: Optional[int] = None
    category: str = ""
    printable: Optional[bool] = None
    notes: list[str] = field(default_factory=list)
