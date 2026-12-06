"""Second probe: summary file, CMAP feed, Census metro export PDFs. Writes into out/."""
import json
import pathlib
import urllib.request

UA = {"User-Agent": "gi-probe/0.2 (+https://github.com/philipp-gandolfi)"}
OUT = pathlib.Path("out")
OUT.mkdir(exist_ok=True)


def get(url, n=300):
    req = urllib.request.Request(url, headers=UA)
    try:
        with urllib.request.urlopen(req, timeout=300) as r:
            body = r.read()
            print(f"== {r.status} {url} len={len(body)} type={r.headers.get('Content-Type')}")
            if n:
                print("   " + body[:n].decode("utf-8", "replace").replace("\n", "\n   "))
            return body
    except Exception as e:  # noqa: BLE001
        print(f"== ERR {url} {type(e).__name__}: {e}")
        return b""


for y in (2024, 2023):
    url = f"https://www2.census.gov/programs-surveys/acs/summary_file/{y}/table-based-SF/data/5YRData/acsdt5y{y}-b19001.dat"
    b = get(url, n=400)
    if b:
        lines = b.decode("utf-8", "replace").splitlines()
        keep = [lines[0]] + [x for x in lines[1:] if x.startswith("1400000US17031")]
        (OUT / f"b19001_cook_tracts_{y}.dat").write_text("\n".join(keep) + "\n")
        print(f"   kept {len(keep) - 1} Cook County tracts of {len(lines) - 1} rows")
feed = get("https://datahub.cmap.illinois.gov/api/feed/dcat-us/1.1.json", n=0)
try:
    for d in json.loads(feed).get("dataset", []):
        t = d.get("title", "")
        if "napshot" in t or "ommunity Area" in t:
            print("   DS", t, "|", d.get("modified"), "|", d.get("identifier"))
            for dist in d.get("distribution", []):
                print("      ", dist.get("format") or dist.get("mediaType"), dist.get("accessURL") or dist.get("downloadURL"))
except Exception as e:  # noqa: BLE001
    print("   feed parse", e)
for q in ("q42025", "q22026", "q12026"):
    b = get(f"https://www.census.gov/foreign-trade/statistics/state/metro{q}.pdf", n=0)
    if b:
        (OUT / f"metro{q}.pdf").write_bytes(b)
get("https://www.census.gov/foreign-trade/statistics/state/metro_notes.html", n=0)
