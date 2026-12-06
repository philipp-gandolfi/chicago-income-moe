"""CMAP Community Data Snapshots: fetch the community-area layer for a comparison.

The Chicago Metropolitan Agency for Planning publishes its snapshots on its Data Hub as an
ArcGIS feature service. CMAP apportions tract or block-group data to community areas with
weights; this repository assigns whole tracts. Differences are expected and shown, not hidden.
"""

from __future__ import annotations

import csv
import json
import statistics
import urllib.parse
import urllib.request
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

KEEP = [
    "GEOID",
    "GEOG",
    "TOT_HH",
    "MEDINC",
    "INC_LT_25K",
    "INC_25_50K",
    "INC_50_75K",
    "INC_75_100K",
    "INC_100_150K",
    "INC_GT_150",
]


@dataclass(frozen=True)
class Row:
    number: int
    area: str
    households: int
    median: int | None
    moe: int | None
    cmap_households: int | None
    cmap_median: float | None

    @property
    def difference(self) -> float | None:
        if self.median is None or self.cmap_median is None:
            return None
        return self.median - self.cmap_median

    @property
    def within_moe(self) -> bool | None:
        d = self.difference
        return None if d is None or self.moe is None else abs(d) <= self.moe


def read_cmap(path: Path) -> dict[int, dict[str, Any]]:
    data = json.loads(path.read_text())
    return {int(a["GEOID"]): a for a in data["attributes"]}


def read_results(path: Path) -> list[dict[str, str]]:
    with path.open(newline="") as handle:
        return list(csv.DictReader(handle))


def compare(results: list[dict[str, str]], cmap: dict[int, dict[str, Any]]) -> list[Row]:
    rows = []
    for r in results:
        n = int(r["area_number"])
        c = cmap.get(n, {})
        rows.append(
            Row(
                number=n,
                area=r["area"],
                households=int(r["households"]),
                median=int(r["median"]) if r["median"] else None,
                moe=int(r["moe90_approx"]) if r["moe90_approx"] else None,
                cmap_households=int(c["TOT_HH"]) if c.get("TOT_HH") is not None else None,
                cmap_median=float(c["MEDINC"]) if c.get("MEDINC") is not None else None,
            )
        )
    return sorted(rows, key=lambda x: x.number)


def summary(rows: list[Row]) -> list[str]:
    both = [r for r in rows if r.difference is not None]
    within = [r for r in both if r.within_moe]
    diffs = [abs(r.difference or 0.0) for r in both]
    ours = sum(r.households for r in rows)
    theirs = sum(r.cmap_households or 0 for r in rows)
    lines = [
        f"{len(both)} of {len(rows)} community areas have a median here and at CMAP.",
        f"CMAP's median lies within this repository's approximate 90% MOE in "
        f"{len(within)} of {len(both)}.",
        f"Absolute difference: median ${statistics.median(diffs):,.0f}, "
        f"largest ${max(diffs):,.0f}.",
        f"Households: {ours:,} here (whole tracts) against {theirs:,} at CMAP (apportioned).",
        "Largest differences:",
    ]
    for r in sorted(both, key=lambda x: -abs(x.difference or 0.0))[:5]:
        lines.append(
            f"  {r.area:<24} here ${r.median:,} (MOE ${r.moe:,}), CMAP ${r.cmap_median:,.0f}, "
            f"difference ${r.difference:+,.0f}"
        )
    return lines


def write_comparison(rows: list[Row], path: Path) -> None:
    with path.open("w", newline="") as handle:
        w = csv.writer(handle)
        w.writerow(
            [
                "area_number",
                "area",
                "households",
                "cmap_households",
                "median",
                "moe90_approx",
                "cmap_median",
                "difference",
                "cmap_within_moe",
            ]
        )
        for r in rows:
            w.writerow(
                [
                    r.number,
                    r.area,
                    r.households,
                    r.cmap_households,
                    r.median,
                    r.moe,
                    None if r.cmap_median is None else round(r.cmap_median),
                    None if r.difference is None else round(r.difference),
                    r.within_moe,
                ]
            )


SERVICE = (
    "https://services5.arcgis.com/LcMXE3TFhi1BSaCY/arcgis/rest/services/"
    "Community_Data_Snapshots_2026/FeatureServer"
)
UA = {"User-Agent": "chicago-income-moe (+https://github.com/philipp-gandolfi/chicago-income-moe)"}


def is_community_area_layer(name: str) -> bool:
    low = name.lower()
    return "community area" in low or "cca" in low.replace("_", " ").split() or low.endswith("cca")


def _json(url: str) -> dict[str, Any]:  # pragma: no cover - network
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=300) as r:
        data: dict[str, Any] = json.load(r)
    return data


def fetch_cmap(destination: Path) -> list[Path]:  # pragma: no cover - network
    info = _json(SERVICE + "?f=json")
    layers = info.get("layers", []) + info.get("tables", [])
    written = []
    destination.mkdir(parents=True, exist_ok=True)
    for layer in layers:
        meta = _json(f"{SERVICE}/{layer['id']}?f=json")
        fields = [f["name"] for f in meta.get("fields", [])]
        print(f"layer {layer['id']}: {layer['name']} ({len(fields)} fields)")
        print(
            "  income-like fields:",
            [f for f in fields if "INC" in f.upper() or "MED" in f.upper()][:40],
        )
        if not is_community_area_layer(str(layer["name"])):
            continue
        features: list[dict[str, Any]] = []
        while True:
            q = urllib.parse.urlencode(
                {
                    "where": "1=1",
                    "outFields": "*",
                    "returnGeometry": "false",
                    "f": "json",
                    "resultOffset": str(len(features)),
                }
            )
            page = _json(f"{SERVICE}/{layer['id']}/query?{q}")
            features += page.get("features", [])
            if not page.get("exceededTransferLimit"):
                break
        path = destination / f"cmap_cds_2026_layer{layer['id']}.json"
        stamp = datetime.now(UTC).strftime("%Y-%m-%d")
        path.write_text(
            json.dumps(
                {
                    "source": f"{SERVICE}/{layer['id']}",
                    "retrieved": stamp,
                    "layer": layer["name"],
                    "attributes": [f.get("attributes", {}) for f in features],
                },
                indent=0,
            )
        )
        print(f"  wrote {len(features)} records to {path}")
        written.append(path)
    return written
