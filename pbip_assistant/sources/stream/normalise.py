"""Pure cell normalisations shared by passes A, B and C (feature 017).

- ``trim_row``: the one leading/trailing whitespace trim every pass uses
  (``str.strip``, LD-D89); pass A measures on it, pass C writes it.
- ``canonical_ops`` / ``apply_key``: the ``key_normalise`` operations
  (LD-D56, LD-D61), always applied in the fixed order
  ``collapse -> upper|lower -> leadingZeros`` on the trimmed value.
- ``text_clean_kinds`` / ``clean_text``: the ``text_clean`` operations of
  LD-D62 and the three counted kinds of LD-FR74.
- ``rate_text``: a match rate as a plain decimal string.

Nothing here touches files, HTTP or the session.
"""
from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP
from operator import ne
import re
import unicodedata

from pbip_assistant.errors import InputError


KEY_OPS = ("collapse", "upper", "lower", "leadingZeros")
_DIGITS = re.compile(r"[0-9]+")
_SPACES = re.compile(" {2,}")


def trim_row(values: list) -> tuple[list, int]:
    """(trimmed cells, number of cells the trim changed)."""
    trimmed = [cell.strip() if isinstance(cell, str) else cell for cell in values]
    return trimmed, sum(map(ne, values, trimmed))


def canonical_ops(ops) -> list:
    """Validated ``key_normalise`` operations in their fixed order."""
    if (not isinstance(ops, list) or not ops
            or not all(isinstance(op, str) and op in KEY_OPS for op in ops)
            or len(set(ops)) != len(ops)
            or ("upper" in ops and "lower" in ops)):
        raise InputError("LD_RULE_INVALID", "large",
                         "ops must be a non-empty subset of collapse, upper|lower, leadingZeros")
    return [op for op in KEY_OPS if op in ops]


def strip_leading_zeros(value: str) -> str:
    """``00123`` -> ``123``, ``000`` -> ``0``; values not all ASCII digits stay."""
    return (value.lstrip("0") or "0") if _DIGITS.fullmatch(value) else value


def apply_key(value: str, ops: list) -> str:
    """One key cell after the canonical ``ops`` (empty stays empty)."""
    text = value.strip()
    if not text:
        return text
    if "collapse" in ops:
        text = " ".join(text.split())
    if "upper" in ops:
        text = text.upper()
    elif "lower" in ops:
        text = text.lower()
    if "leadingZeros" in ops:
        text = strip_leading_zeros(text)
    return text


def match_key(value: str) -> str:
    """Default "would match" form of LD-FR73: collapse whitespace, casefold."""
    return " ".join(value.split()).casefold()


def text_clean_kinds(value: str):
    """(innerSpace, specialSpace, control) for a trimmed cell, or None when
    ``clean_text`` would leave it unchanged."""
    if "  " not in value and value.isprintable():
        return None
    inner = "  " in value
    special = control = False
    for char in value:
        if char.isspace():
            special = special or char != " "
        elif char in "\u200b\ufeff" or unicodedata.category(char) == "Cc":
            control = True
    if not (inner or special or control):
        return None
    return inner, special, control


def clean_text(value: str) -> str:
    """LD-D62: other whitespace -> space, drop control characters, collapse
    spaces, re-trim the edges the removals exposed."""
    if text_clean_kinds(value) is None:
        return value
    out = "".join(" " if char.isspace() else char for char in value
                  if char.isspace() or (char not in "\u200b\ufeff" and unicodedata.category(char) != "Cc"))
    return _SPACES.sub(" ", out).strip(" ")


def rate_text(matched: int, total: int) -> str:
    """``matched / total`` to six decimals (ROUND_HALF_UP), trailing zeros dropped."""
    if total <= 0:
        return "0"
    value = (Decimal(matched) / Decimal(total)).quantize(
        Decimal("0.000001"), rounding=ROUND_HALF_UP)
    return format(value.normalize(), "f")
