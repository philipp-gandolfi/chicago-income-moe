"""Command line: chicago-income-moe demo | compute | fetch."""

from __future__ import annotations

import argparse
import csv
from collections import defaultdict
from importlib import resources
from pathlib import Path

from chicago_income_moe import __version__
from chicago_income_moe.cmap import fetch_cmap
from chicago_income_moe.geo import fetch_crosswalk
from chicago_income_moe.io import fetch_summary_file, read_crosswalk, read_tracts
from chicago_income_moe.method import Distribution, Median, aggregate, median


def compute(
    tracts: dict[str, Distribution],
    crosswalk: list[tuple[str, str, float]],
    design_factor: float,
) -> dict[str, tuple[float, Median]]:
    parts: dict[str, list[tuple[Distribution, float]]] = defaultdict(list)
    missing = [g for g, _, _ in crosswalk if g not in tracts]
    if missing:
        raise SystemExit(f"{len(missing)} tracts in the crosswalk have no data, e.g. {missing[0]}")
    for geoid, area, weight in crosswalk:
        parts[area].append((tracts[geoid], weight))
    out = {}
    for area, items in sorted(parts.items()):
        dist = aggregate(items)
        out[area] = (dist.total, median(dist, design_factor))
    return out


def show(results: dict[str, tuple[float, Median]]) -> str:
    lines = [f"{'Area':<28}{'Households':>12}{'Median':>12}{'90% MOE':>10}  Note"]
    for area, (total, m) in results.items():
        value = f"{m.value:,.0f}" if m.value is not None else "-"
        moe = f"{m.moe:,.0f}" if m.moe is not None else "-"
        lines.append(f"{area:<28}{total:>12,.0f}{value:>12}{moe:>10}  {m.note}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="chicago-income-moe")
    parser.add_argument("--version", action="version", version=f"chicago-income-moe {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("demo", help="run the method on bundled MODEL tracts")
    c = sub.add_parser("compute", help="medians for areas from tract CSV and crosswalk")
    c.add_argument("--tracts", type=Path, required=True)
    c.add_argument("--crosswalk", type=Path, required=True)
    c.add_argument(
        "--design-factor",
        type=float,
        required=True,
        help="household income design factor from the ACS PUMS Accuracy of the Data statement",
    )
    c.add_argument("--out", type=Path)
    f = sub.add_parser("fetch", help="Cook County tracts from the ACS Summary File (no key)")
    f.add_argument("--year", type=int, required=True, help="last year of the ACS 5-year release")
    f.add_argument("--destination", type=Path, default=Path("fetched"))
    x = sub.add_parser("crosswalk", help="assign tracts to community areas by internal point")
    x.add_argument("--year", type=int, required=True, help="Gazetteer year")
    x.add_argument("--destination", type=Path, default=Path("fetched"))
    cm = sub.add_parser("cmap", help="fetch CMAP community-area snapshot layer for comparison")
    cm.add_argument("--destination", type=Path, default=Path("fetched"))
    args = parser.parse_args(argv)

    if args.command == "fetch":
        print(f"Wrote {fetch_summary_file(args.year, args.destination)}")
        return 0
    if args.command == "crosswalk":
        print(f"Wrote {fetch_crosswalk(args.year, args.destination)}")
        return 0
    if args.command == "cmap":
        fetch_cmap(args.destination)
        return 0
    if args.command == "demo":
        base = resources.files("chicago_income_moe").joinpath("examples")
        with resources.as_file(base) as folder:
            tracts = read_tracts(folder / "model_tracts.csv")
            crosswalk = read_crosswalk(folder / "model_crosswalk.csv")
        print("MODEL data: two invented areas built from invented tracts; design factor 1.5.")
        print(show(compute(tracts, crosswalk, 1.5)))
        return 0
    results = compute(read_tracts(args.tracts), read_crosswalk(args.crosswalk), args.design_factor)
    print(show(results))
    if args.out:
        with args.out.open("w", newline="") as handle:
            w = csv.writer(handle)
            w.writerow(["area", "households", "median", "moe90", "note"])
            for area, (total, m) in results.items():
                w.writerow([area, round(total), m.value, m.moe, m.note])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
