"""CMAP Community Data Snapshots: fetch the community-area layer for a comparison.

The Chicago Metropolitan Agency for Planning publishes its snapshots on its Data Hub as an
ArcGIS feature service. CMAP apportions tract or block-group data to community areas with
weights; this repository assigns whole tracts. Differences are expected and shown, not hidden.
"""

from __future__ import annotations

import json
import urllib.parse
import urllib.request
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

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
