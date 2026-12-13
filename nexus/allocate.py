"""Exact allocation of money amounts across weighted lines.

Allocations must add back to the original total to the cent: accountants
cannot accept a rounding residue. The largest-remainder method distributes
the leftover cents deterministically (ties broken by line order).
"""

from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP


def allocate_amounts(total: float, weights: list[float], decimals: int = 2) -> list[float]:
    """Split ``total`` proportionally to ``weights`` with an exact sum.

    >>> allocate_amounts(100.0, [1, 1, 1])
    [33.34, 33.33, 33.33]
    """
    if not weights:
        return []
    quantum = Decimal(1).scaleb(-decimals)
    t = Decimal(str(total)).quantize(quantum, rounding=ROUND_HALF_UP)
    w = [Decimal(str(x)) for x in weights]
    if any(x < 0 for x in w):
        raise ValueError("weights must be non-negative")
    total_weight = sum(w)
    if total_weight == 0:
        w = [Decimal(1)] * len(weights)
        total_weight = Decimal(len(weights))

    exact = [t * x / total_weight for x in w]
    floored = [x.quantize(quantum, rounding="ROUND_FLOOR") for x in exact]
    remainder = t - sum(floored)
    steps = int((remainder / quantum).to_integral_value(rounding=ROUND_HALF_UP))
    order = sorted(range(len(w)), key=lambda i: (-(exact[i] - floored[i]), i))
    out = floored[:]
    for i in order[:steps]:
        out[i] += quantum
    return [float(x) for x in out]


def allocate_charges(charges: dict[str, float], weights: list[float], decimals: int = 2) -> list[dict[str, float]]:
    """Allocate each named charge separately; returns one dict per line."""
    per_line: list[dict[str, float]] = [{} for _ in weights]
    for label, amount in charges.items():
        parts = allocate_amounts(amount, weights, decimals)
        for i, part in enumerate(parts):
            per_line[i][label] = part
    return per_line
