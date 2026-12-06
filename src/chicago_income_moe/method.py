"""Aggregate ACS B19001 brackets and approximate the median and its margin of error.

Method: U.S. Census Bureau, Understanding and Using ACS Data (2018), chapter 8, and the
design-factor approach for medians described in the ACS PUMS Accuracy of the Data
statements, as applied by the California State Data Center ("How to Recalculate a Median").
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Sequence
from dataclasses import dataclass

# B19001 household income brackets: (variable suffix, lower bound, upper bound or None).
BRACKETS: list[tuple[str, int, int | None]] = [
    ("002", 0, 10_000),
    ("003", 10_000, 15_000),
    ("004", 15_000, 20_000),
    ("005", 20_000, 25_000),
    ("006", 25_000, 30_000),
    ("007", 30_000, 35_000),
    ("008", 35_000, 40_000),
    ("009", 40_000, 45_000),
    ("010", 45_000, 50_000),
    ("011", 50_000, 60_000),
    ("012", 60_000, 75_000),
    ("013", 75_000, 100_000),
    ("014", 100_000, 125_000),
    ("015", 125_000, 150_000),
    ("016", 150_000, 200_000),
    ("017", 200_000, None),
]
Z90 = 1.645


@dataclass(frozen=True)
class Distribution:
    counts: list[float]
    moes: list[float]

    @property
    def total(self) -> float:
        return sum(self.counts)


@dataclass(frozen=True)
class Median:
    value: float | None
    moe: float | None
    note: str


def aggregate(parts: Iterable[tuple[Distribution, float]]) -> Distribution:
    """Sum weighted distributions. MOE of a sum: square root of the summed squared MOEs."""
    counts = [0.0] * len(BRACKETS)
    squares = [0.0] * len(BRACKETS)
    for dist, weight in parts:
        if not 0 <= weight <= 1:
            raise ValueError("weights must lie between 0 and 1")
        for i, (c, m) in enumerate(zip(dist.counts, dist.moes, strict=True)):
            counts[i] += weight * c
            squares[i] += (weight * m) ** 2
    return Distribution(counts, [math.sqrt(s) for s in squares])


def _cumulative_percent(counts: Sequence[float]) -> list[float]:
    total = sum(counts)
    running, out = 0.0, []
    for c in counts:
        running += c
        out.append(100 * running / total)
    return out


def value_at(counts: Sequence[float], percent: float) -> float | None:
    """Income at a cumulative percentage, by linear interpolation within the bracket.
    None if the percentage falls in the open top bracket."""
    if not 0 <= percent <= 100:
        raise ValueError("percent must lie between 0 and 100")
    cum = _cumulative_percent(counts)
    below = 0.0
    for (_, low, high), c in zip(BRACKETS, cum, strict=True):
        if percent <= c and c > below:
            if high is None:
                return None
            return low + (percent - below) / (c - below) * (high - low)
        below = c
    return None


def standard_error_50(total: float, design_factor: float, variance_factor: float = 99.0) -> float:
    """SE of a 50 percent proportion: DF x sqrt(variance_factor / B x 50^2)."""
    if total <= 0:
        raise ValueError("the base must be positive")
    return design_factor * math.sqrt(variance_factor / total * 50**2)


def median(dist: Distribution, design_factor: float, variance_factor: float = 99.0) -> Median:
    if dist.total <= 0:
        return Median(None, None, "no households")
    mid = value_at(dist.counts, 50)
    if mid is None:
        return Median(None, None, "median in the open top bracket ($200,000 or more)")
    se50 = standard_error_50(dist.total, design_factor, variance_factor)
    low = value_at(dist.counts, max(0.0, 50 - se50))
    high = value_at(dist.counts, min(100.0, 50 + se50))
    if low is None or high is None:
        return Median(round(mid), None, "upper bound in the open top bracket: no MOE")
    return Median(round(mid), round(Z90 * 0.5 * (high - low)), "")
