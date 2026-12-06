"""Read tract distributions and a tract-to-area crosswalk; fetch tracts from the ACS Summary File.

The Census API now asks for a key. The table-based ACS Summary File on www2.census.gov does
not, and carries the same estimates and margins of error, so `fetch` uses it.
"""

from __future__ import annotations

import csv
import json
import urllib.parse
import urllib.request
from datetime import UTC, datetime
from pathlib import Path

from chicago_income_moe.method import BRACKETS, Distribution

API = "https://api.census.gov/data/{year}/acs/acs5?get=NAME,group(B19001)&for=tract:*&in=state:17%20county:031"
SUMMARY_FILE = (
    "https://www2.census.gov/programs-surveys/acs/summary_file/{year}/table-based-SF/"
    "data/5YRData/acsdt5y{year}-b19001.dat"
)
COOK_TRACTS = "1400000US17031"
UA = {"User-Agent": "chicago-income-moe (+https://github.com/philipp-gandolfi/chicago-income-moe)"}


def rows_from_summary_file(lines: list[str]) -> tuple[dict[str, Distribution], int]:
    """Cook County tracts from the pipe-delimited table file; also counts clamped MOE codes.

    Negative MOE values are Census annotation codes, not margins; they are set to zero and
    counted so the README can report how many there were.
    """
    header = lines[0].strip().split("|")
    index = {name: i for i, name in enumerate(header)}
    out: dict[str, Distribution] = {}
    clamped = 0
    for line in lines[1:]:
        if not line.startswith(COOK_TRACTS):
            continue
        cells = line.strip().split("|")
        counts = [float(cells[index[f"B19001_E{s}"]] or 0) for s, _, _ in BRACKETS]
        moes = []
        for s, _, _ in BRACKETS:
            m = float(cells[index[f"B19001_M{s}"]] or 0)
            if m < 0:
                clamped += 1
                m = 0.0
            moes.append(m)
        out[cells[0][len("1400000US") :]] = Distribution(counts, moes)
    return out, clamped


def fetch_summary_file(year: int, destination: Path) -> Path:  # pragma: no cover - network
    """Download B19001 for all geographies, keep Cook County tracts, write a CSV and a note."""
    url = SUMMARY_FILE.format(year=year)
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=600) as r:
        lines = r.read().decode("utf-8-sig").splitlines()
    tracts, clamped = rows_from_summary_file(lines)
    destination.mkdir(parents=True, exist_ok=True)
    path = destination / f"b19001_cook_tracts_{year}.csv"
    write_tracts(tracts, path)
    stamp = datetime.now(UTC).strftime("%Y-%m-%d")
    (destination / f"b19001_{year}_SOURCE.txt").write_text(
        f"Retrieved {stamp} (UTC) from {url}\n"
        f"ACS {year - 4}-{year} 5-year estimates, table B19001, {len(tracts)} Cook County tracts.\n"
        f"{clamped} negative MOE annotation codes were set to zero.\n"
    )
    return path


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


def fetch_api(year: int, destination: Path) -> Path:  # pragma: no cover - network
    """The same table from the Census API. The key comes only from the CENSUS_API_KEY variable."""
    import os

    key = os.environ.get("CENSUS_API_KEY")
    if not key:
        raise SystemExit("set CENSUS_API_KEY, or use the Summary File source, which needs no key")
    url = API.format(year=year) + "&key=" + urllib.parse.quote(key)
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120) as response:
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


def read_area_numbers(path: Path) -> dict[str, int]:
    """{area name: community area number} when the crosswalk has an area_number column."""
    with path.open(newline="") as handle:
        return {
            r["area"]: int(r["area_number"]) for r in csv.DictReader(handle) if r.get("area_number")
        }


def read_crosswalk(path: Path) -> list[tuple[str, str, float]]:
    """Rows of (tract GEOID, area name, weight). Weight is the tract's share in the area."""
    with path.open(newline="") as handle:
        return [
            (r["geoid"], r["area"], float(r.get("weight") or 1.0)) for r in csv.DictReader(handle)
        ]
