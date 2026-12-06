"""One-off probe of public data sources; prints status and the first bytes of each answer."""
import json
import urllib.request

UA = {"User-Agent": "gi-probe/0.1 (+https://github.com/philipp-gandolfi)"}


def get(url, data=None, headers=None, n=600):
    h = dict(UA)
    h.update(headers or {})
    req = urllib.request.Request(url, data=data, headers=h)
    try:
        with urllib.request.urlopen(req, timeout=90) as r:
            body = r.read()
            print(f"== {r.status} {url}\n   len={len(body)} type={r.headers.get('Content-Type')}")
            print("   " + body[:n].decode("utf-8", "replace").replace("\n", "\n   "))
            return body
    except Exception as e:  # noqa: BLE001
        print(f"== ERR {url}\n   {type(e).__name__}: {e}")
        try:
            print("   " + e.read()[:n].decode("utf-8", "replace"))  # type: ignore[attr-defined]
        except Exception:  # noqa: BLE001
            pass
        return b""


get("https://api.census.gov/data/2024/acs/acs5?get=NAME,group(B19001)&for=tract:*&in=state:17&in=county:031", n=300)
get("https://api.census.gov/data/2023/acs/acs5?get=NAME,B19001_001E&for=tract:*&in=state:17&in=county:031", n=200)
for y in (2024, 2025):
    get(f"https://www2.census.gov/geo/docs/maps-data/data/gazetteer/{y}_Gazetteer/{y}_gaz_tracts_17.txt", n=250)
b = get("https://data.cityofchicago.org/api/views/igwz-8jzy/rows.csv?accessType=DOWNLOAD", n=200)
get("https://data.cityofchicago.org/resource/igwz-8jzy.json?$limit=1&$select=:*,*", n=300)
get("https://www.arcgis.com/sharing/rest/content/items/e22e50bf9e7547d3aa257edc4c466330?f=json", n=900)
s = get("https://www.arcgis.com/sharing/rest/search?q=owner%3ACMAPGIS%20snapshots&f=json&num=40&sortField=modified&sortOrder=desc", n=0)
try:
    for it in json.loads(s)["results"]:
        print("   ITEM", it["id"], it["type"], it["modified"], it["title"], it.get("url"))
except Exception as e:  # noqa: BLE001
    print("   search parse", e)
get("https://api.census.gov/data/timeseries/intltrade/exports/porths/variables.json", n=1200)
get("https://api.census.gov/data/timeseries/intltrade/exports/porths?get=PORT,PORT_NAME,ALL_VAL_YR&time=2025-12&PORT=3901", n=300)
get("https://api.census.gov/data/timeseries/intltrade/exports/porths?get=PORT,PORT_NAME,ALL_VAL_YR&time=2025-12&PORT=39*", n=300)
get("https://data.cityofchicago.org/resource/ydr8-5enu.json?$limit=1", n=1500)
get("https://data.cityofchicago.org/resource/ydr8-5enu.json?$select=min(application_start_date),max(issue_date),count(*)", n=300)
get("https://data.cityofchicago.org/resource/4ijn-s7e5.json?$limit=1", n=900)
body = json.dumps({"group": "fiscal_year", "filters": {"program_numbers": ["11.611"], "time_period": [{"start_date": "2017-10-01", "end_date": "2025-09-30"}]}}).encode()
get("https://api.usaspending.gov/api/v2/search/spending_over_time/", data=body, headers={"Content-Type": "application/json"}, n=1500)
get("https://www.eia.gov/electricity/gridmonitor/sixMonthFiles/EIA930_BALANCE_2021_Jan_Jun.csv", n=400)
get("https://opensupplyhub.org/api/facilities/?countries=US&q=Chicago&pageSize=1", n=300)
get("https://www.trade.gov/sites/default/files/2024-07/metro-export-series.xlsx", n=100)
