"""Assign Cook County tracts to Chicago's 77 community areas by each tract's internal point.

Tracts do not nest in community areas. This module puts a whole tract into the community
area that contains the tract's internal point (INTPTLAT, INTPTLONG in the Census Gazetteer).
That is an approximation, stated as such in the README; CMAP apportions with weights instead.
"""

from __future__ import annotations

import csv
import io
import urllib.request
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

GAZETTEER = (
    "https://www2.census.gov/geo/docs/maps-data/data/gazetteer/"
    "{year}_Gazetteer/{year}_gaz_tracts_17.txt"
)
COMMUNITY_AREAS = "https://data.cityofchicago.org/api/views/igwz-8jzy/rows.csv?accessType=DOWNLOAD"
UA = {"User-Agent": "chicago-income-moe (+https://github.com/philipp-gandolfi/chicago-income-moe)"}

NAME_FIXES = {"Ohare": "O'Hare", "Mckinley Park": "McKinley Park"}  # title() of the city's capitals
Ring = list[tuple[float, float]]
Polygon = list[Ring]


@dataclass(frozen=True)
class Area:
    number: int
    name: str
    polygons: list[Polygon]


def parse_multipolygon(wkt: str) -> list[Polygon]:
    """Parse a WKT MULTIPOLYGON or POLYGON into polygons of rings of (x, y)."""
    text = wkt.strip()
    multi = text.upper().startswith("MULTIPOLYGON")
    body = text[text.index("(") :]
    base = 1 if multi else 0  # depth at which a polygon starts
    polygons: list[Polygon] = []
    poly: Polygon = []
    ring: Ring = []
    number = ""
    depth = 0
    for ch in body:
        if ch == "(":
            depth += 1
            if depth == base + 1:
                poly = []
            elif depth == base + 2:
                ring, number = [], ""
        elif ch == ")":
            if depth == base + 2:
                if number.strip():
                    ring.append(_point(number))
                number = ""
                poly.append(ring)
            elif depth == base + 1:
                polygons.append(poly)
            depth -= 1
        elif depth == base + 2:
            if ch == ",":
                ring.append(_point(number))
                number = ""
            else:
                number += ch
    return polygons


def _point(text: str) -> tuple[float, float]:
    x, y = text.split()[:2]
    return float(x), float(y)


def contains(polygons: list[Polygon], x: float, y: float) -> bool:
    """Even-odd rule over all rings of each polygon, so holes are respected."""
    for poly in polygons:
        inside = False
        for ring in poly:
            n = len(ring)
            for i in range(n):
                x1, y1 = ring[i]
                x2, y2 = ring[(i + 1) % n]
                if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
                    inside = not inside
        if inside:
            return True
    return False


def read_areas(text: str) -> list[Area]:
    """Community areas from the city's CSV export (WKT geometry in the_geom)."""
    csv.field_size_limit(1 << 30)
    out = []
    for row in csv.DictReader(io.StringIO(text)):
        r = {k.strip().lower(): v for k, v in row.items() if k}
        out.append(
            Area(
                int(float(r["area_numbe"])),
                r["community"].strip().title(),
                parse_multipolygon(r["the_geom"]),
            )
        )
    return sorted(out, key=lambda a: a.number)


def read_gazetteer(text: str, county: str = "17031") -> dict[str, tuple[float, float]]:
    """{tract GEOID: (longitude, latitude)} of internal points; tab- or pipe-delimited files."""
    lines = [line for line in text.splitlines() if line.strip()]
    sep = "|" if "|" in lines[0] else "\t"
    header = [h.strip() for h in lines[0].split(sep)]
    gi, la, lo = header.index("GEOID"), header.index("INTPTLAT"), header.index("INTPTLONG")
    out = {}
    for line in lines[1:]:
        cells = [c.strip() for c in line.split(sep)]
        if cells[gi].startswith(county):
            out[cells[gi]] = (float(cells[lo]), float(cells[la]))
    return out


def assign(points: dict[str, tuple[float, float]], areas: list[Area]) -> dict[str, Area]:
    out = {}
    for geoid, (x, y) in sorted(points.items()):
        for a in areas:
            if contains(a.polygons, x, y):
                out[geoid] = a
                break
    return out


def write_crosswalk(assigned: dict[str, Area], path: Path) -> None:
    with path.open("w", newline="") as handle:
        w = csv.writer(handle)
        w.writerow(["geoid", "area_number", "area", "weight"])
        for geoid, a in sorted(assigned.items()):
            w.writerow([geoid, a.number, a.name, 1.0])


def _get(url: str) -> str:
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=300) as r:
        data: bytes = r.read()
    return data.decode("utf-8-sig")


def fetch_crosswalk(year: int, destination: Path) -> Path:  # pragma: no cover - network
    destination.mkdir(parents=True, exist_ok=True)
    points = read_gazetteer(_get(GAZETTEER.format(year=year)))
    areas = read_areas(_get(COMMUNITY_AREAS))
    assigned = assign(points, areas)
    path = destination / f"crosswalk_tracts_to_community_areas_{year}.csv"
    write_crosswalk(assigned, path)
    stamp = datetime.now(UTC).strftime("%Y-%m-%d")
    (destination / f"crosswalk_{year}_SOURCE.txt").write_text(
        f"Retrieved {stamp} (UTC).\nTract internal points: {GAZETTEER.format(year=year)}\n"
        f"Community areas: {COMMUNITY_AREAS}\n"
        f"Method: whole tract to the community area containing its internal point.\n"
        f"{len(points)} Cook County tracts, {len(assigned)} assigned to {len(areas)} areas.\n"
    )
    print(
        f"{len(assigned)} of {len(points)} Cook County tracts fall in {len(areas)} community areas"
    )
    return path
