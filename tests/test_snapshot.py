"""The published Chicago results must be what the code computes from the checked-in data."""

import csv
from pathlib import Path

import pytest

from chicago_income_moe.cli import main
from chicago_income_moe.cmap import Row, compare, read_cmap, read_results, summary

ROOT = Path(__file__).parents[1]
DATA, RESULTS = ROOT / "data", ROOT / "results"
TRACTS = DATA / "b19001_cook_tracts_2024.csv"
CROSSWALK = DATA / "crosswalk_tracts_to_community_areas_2024.csv"
CMAP = DATA / "cmap_cds_2026_layer11.json"

needs_data = pytest.mark.skipif(not TRACTS.exists(), reason="snapshot data not present")


@needs_data
def test_results_file_is_reproduced(tmp_path: Path) -> None:
    out = tmp_path / "areas.csv"
    main(
        [
            "compute",
            "--tracts",
            str(TRACTS),
            "--crosswalk",
            str(CROSSWALK),
            "--design-factor",
            "1.5",
            "--out",
            str(out),
        ]
    )
    assert out.read_text() == (RESULTS / "community_areas_2024.csv").read_text()


@needs_data
def test_all_77_areas_and_the_cmap_comparison() -> None:
    rows = compare(read_results(RESULTS / "community_areas_2024.csv"), read_cmap(CMAP))
    assert len(rows) == 77 and [r.number for r in rows] == list(range(1, 78))
    text = "\n".join(summary(rows))
    assert text == (RESULTS / "compare_output.txt").read_text().strip()


@needs_data
def test_crosswalk_covers_every_area_once_per_tract() -> None:
    with CROSSWALK.open(newline="") as handle:
        rows = list(csv.DictReader(handle))
    assert len({r["geoid"] for r in rows}) == len(rows)
    assert {int(r["area_number"]) for r in rows} == set(range(1, 78))


def test_compare_logic() -> None:
    r = Row(1, "A", 100, 50_000, 5_000, 100, 52_000.0)
    assert r.difference == -2_000 and r.within_moe
    assert not Row(1, "A", 100, 50_000, 1_000, 100, 52_000.0).within_moe
    assert Row(1, "A", 100, None, None, 100, 52_000.0).difference is None
