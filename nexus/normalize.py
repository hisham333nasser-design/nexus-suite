"""Reference normalisation shared by the matching engines.

Odoo and the tax portal disagree about cosmetic details (case, separators,
leading zeros, invisible Arabic diacritics), so references are compared in a
normalised form while the original text is always kept for the audit trail.
"""

from __future__ import annotations

import re
import unicodedata

# Arabic diacritics + tatweel are invisible and have burned real
# reconciliations before: two invoices look identical but compare unequal.
_ARABIC_MARKS = re.compile(r"[\u0610-\u061a\u064b-\u065f\u0670\u06d6-\u06ed\u0640]")
_SEPARATORS = re.compile(r"[\s/_\\\-.]+")
_ZERO_SEGMENT = re.compile(r"(?<!\d)0+(?=\d)")


def strip_arabic_marks(text: str) -> str:
    return _ARABIC_MARKS.sub("", text)


def normalize_ref(text: str) -> str:
    """Upper-case, fold separators and drop leading zeros per segment.

    ``"bill/2026/000042"``, ``"BILL-2026-42"`` and ``"Bill 2026 0042"`` all
    normalise to ``"BILL202642"``.
    """
    if not text:
        return ""
    text = unicodedata.normalize("NFKC", strip_arabic_marks(str(text))).upper()
    text = _SEPARATORS.sub("/", text.strip())
    text = _ZERO_SEGMENT.sub("", text)
    return text.replace("/", "")


def normalize_tax_id(text: str) -> str:
    """Keep digits only: ``"600-123-456"`` and ``"600123456"`` match."""
    return re.sub(r"\D", "", text or "")


def money_equal(a: float, b: float, tolerance: float = 0.01) -> bool:
    """Compare in integer cents so float noise never flips a verdict."""
    cents = lambda x: int(round(float(x) * 100))  # noqa: E731
    return abs(cents(a) - cents(b)) <= int(round(tolerance * 100))
