"""Read tract distributions and a tract-to-area crosswalk; fetch tracts from the Census API."""

from __future__ import annotations

import csv
import json
import urllib.request
from pathlib import Path

from chicago_income_moe.method import BRACKETS, Distribution

API = "https://api.census.gov/data/{year}/acs/acs5?get=NAME,group(B19001)&for=tract:*&in=state:17%20county:031"


def rows_from_api(table: list[list[str]]) -> dict[str, Distribution]:
    """Census API JSON (header row first) to {tract GEOID: Distribution}."""
    header, *rows = table
    index = {name: i for i, name in enumerate(header)}
    out: dict[str, Distribution] = {}
    for row in rows:
        geoid = row[index["state"]] + row[index["county"]] + row[index["tract"]]
        counts = [float(row[index[f"B19001_{s}E"]]) for s, _, _ in BRACKETS]
        moes = [max(0.0, float(row[index[f"B19001_{s}M"]])) for s, _, _ in BRACKETS]
        out[geoid] = Distribution(counts, moes)
    return out


def fetch(year: int, destination: Path) -> Path:
    """Download all Cook County tracts for one ACS 5-year release. Needs network access."""
    with urllib.request.urlopen(API.format(year=year), timeout=60) as response:
        table = json.load(response)
    destination.mkdir(parents=True, exist_ok=True)
    path = destination / f"b19001_cook_tracts_{year}.csv"
    write_tracts(rows_from_api(table), path)
    return path


def write_tracts(tracts: dict[str, Distribution], path: Path) -> None:
    with path.open("w", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(
            ["geoid"] + [f"E{s}" for s, _, _ in BRACKETS] + [f"M{s}" for s, _, _ in BRACKETS]
        )
        for geoid, d in sorted(tracts.items()):
            writer.writerow([geoid, *d.counts, *d.moes])


def read_tracts(path: Path) -> dict[str, Distribution]:
    out: dict[str, Distribution] = {}
    with path.open(newline="") as handle:
        for row in csv.DictReader(handle):
            counts = [float(row[f"E{s}"]) for s, _, _ in BRACKETS]
            moes = [float(row[f"M{s}"]) for s, _, _ in BRACKETS]
            out[row["geoid"]] = Distribution(counts, moes)
    return out


def read_crosswalk(path: Path) -> list[tuple[str, str, float]]:
    """Rows of (tract GEOID, area name, weight). Weight is the tract's share in the area."""
    with path.open(newline="") as handle:
        return [
            (r["geoid"], r["area"], float(r.get("weight") or 1.0)) for r in csv.DictReader(handle)
        ]
