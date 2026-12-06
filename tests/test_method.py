import math

import pytest
from hypothesis import given
from hypothesis import strategies as st

from chicago_income_moe.io import rows_from_api
from chicago_income_moe.method import (
    BRACKETS,
    Distribution,
    aggregate,
    median,
    standard_error_50,
    value_at,
)


def flat(counts: list[float]) -> Distribution:
    return Distribution(counts, [0.0] * len(counts))


def test_sixteen_brackets_contiguous() -> None:
    assert len(BRACKETS) == 16
    for (_, _, high), (_, low, _) in zip(BRACKETS, BRACKETS[1:], strict=False):
        assert high == low


def test_standard_error_matches_published_example() -> None:
    # California State Data Center example: B = 2,068 households, DF = 1.5 -> 16.4
    assert standard_error_50(2068, 1.5) == pytest.approx(16.4, abs=0.05)


def test_median_interpolates_inside_bracket() -> None:
    counts = [0.0] * 16
    counts[9] = 100.0  # all households in $50,000-$59,999 (B19001_011)
    assert value_at(counts, 50) == pytest.approx(55_000)


def test_median_in_top_bracket_is_reported_as_open() -> None:
    counts = [0.0] * 16
    counts[15] = 10.0
    m = median(flat(counts), 1.5)
    assert m.value is None and "open top bracket" in m.note


def test_aggregate_sums_counts_and_moes_in_quadrature() -> None:
    a = Distribution([10.0] * 16, [3.0] * 16)
    b = Distribution([20.0] * 16, [4.0] * 16)
    agg = aggregate([(a, 1.0), (b, 1.0)])
    assert agg.counts[0] == 30.0
    assert agg.moes[0] == pytest.approx(5.0)


def test_weight_scales_count_and_moe() -> None:
    a = Distribution([10.0] * 16, [4.0] * 16)
    agg = aggregate([(a, 0.5)])
    assert agg.counts[0] == 5.0 and agg.moes[0] == 2.0


def test_weight_out_of_range_rejected() -> None:
    with pytest.raises(ValueError):
        aggregate([(flat([1.0] * 16), 1.5)])


@given(st.lists(st.integers(min_value=0, max_value=500), min_size=16, max_size=16))
def test_median_lies_inside_its_moe_band(counts: list[int]) -> None:
    dist = flat([float(c) for c in counts])
    m = median(dist, 1.5)
    if m.value is not None and m.moe is not None:
        assert m.moe >= 0
        assert 0 <= m.value <= 200_000
        assert math.isfinite(m.moe)


def test_api_rows_parse() -> None:
    header = ["NAME"]
    for s, _, _ in BRACKETS:
        header += [f"B19001_{s}E", f"B19001_{s}M"]
    header += ["state", "county", "tract"]
    row = ["MODEL tract"]
    for _ in BRACKETS:
        row += ["10", "-555555555"]
    row += ["17", "031", "010100"]
    parsed = rows_from_api([header, row])
    assert list(parsed) == ["17031010100"]
    assert parsed["17031010100"].moes[0] == 0.0  # Census annotation values are clamped
