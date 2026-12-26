"""Save raw source files, untouched and checksummed. Standard library only.

    python ingest/download.py             # whatever is due (safe to run any time)
    python ingest/download.py --force     # everything, due or not
    python ingest/download.py --backfill  # history too (needed once)
    python ingest/download.py --live      # only the feeds that vanish within days

A changed file becomes a new timestamped copy; nothing is ever overwritten.
Every attempt, including failures, is a row in data/raw/manifest.csv.
"""
import csv
import gzip
import hashlib
import os
import re
import sys
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

RAW = Path(os.environ.get("RAW_DIR") or Path(__file__).resolve().parents[1] / "data" / "raw")
FIELDS = ["fetched_at_utc", "name", "result", "bytes", "sha256", "path", "url", "error"]
MAGIC = {"xls": b"\xd0\xcf\x11\xe0", "json": b"{"}  # csv: anything but an HTML error page

BCH = "https://www.bchydro.com"
BCH_PAGE = BCH + "/energy-in-bc/operations/transmission/transmission-system/balancing-authority-load-data"
BCH_DOCS = BCH + ("/content/dam/BCHydro/customer-portal/documents/corporate/suppliers/"
                  "transmission-system/balancing_authority_load_data/")
AESO = ("http://ets.aeso.ca/ets_web/ip/Market/Reports/HistoricalPoolPriceReportServlet"
        "?beginDate={:%m%d%Y}&endDate={:%m%d%Y}&contentType=csv")  # endDate is exclusive; https is refused
IESO = "https://reports-public.ieso.ca/public/"
HQ = "https://donnees.hydroquebec.com/api/explore/v2.1/catalog/datasets/{}/exports/csv"
HQ_JSON = "https://www.hydroquebec.com/data/documents-donnees/donnees-ouvertes/json/demande.json"
HFED = ("https://api.statcan.gc.ca/hfed-dehf/sdmx/rest/data/CCEI,DF_HFED_QC,1.0/all"
        "?dimensionAtObservation=AllDimensions&format=csvfilewithlabels&startPeriod={:%Y-%m-%d}&endPeriod={:%Y-%m-%d}")
# The API, not the bulk CSV: only the API gives UTC, and the "local standard time" of
# the BC and Alberta stations moved by an hour in 2026.
ECCC = ("https://api.weather.gc.ca/collections/climate-hourly/items?f=csv&limit=10000"
        "&CLIMATE_IDENTIFIER={}&datetime={:%Y-%m-%d}/{:%Y-%m-%d}")
STATIONS = {"bc_vancouver": "1108395", "bc_victoria": "1018621", "bc_abbotsford": "1100031",
            "bc_kelowna": "1123939", "ab_calgary": "3031092", "ab_edmonton": "3012216",
            "on_toronto": "6158731", "on_ottawa": "6106001", "on_hamilton": "6153193",
            "on_london": "6144473", "qc_montreal": "7025251", "qc_quebec": "7016293"}
# Same airports before ECCC renumbered them: old id, its last year, the current id's first year.
# From the climate-stations collection: same TC identifier (Kelowna's was QLW), 1.2 km apart or less.
OLD_STATIONS = {"bc_vancouver": ("1108447", 2013, 2013), "bc_victoria": ("1018620", 2013, 2013),
                "bc_abbotsford": ("1100030", 2012, 2012), "bc_kelowna": ("1123965", 2009, 2009),
                "ab_calgary": ("3031093", 2012, 2012), "ab_edmonton": ("3012205", 2012, 2012),
                "on_toronto": ("6158733", 2013, 2013), "on_ottawa": ("6106000", 2011, 2011),
                "on_hamilton": ("6153194", 2011, 2011), "on_london": ("6144475", 2012, 2012),
                "qc_montreal": ("7025250", 2013, 2013), "qc_quebec": ("7016294", 2013, 2013)}
WEATHER_FROM = 2007
# History is large, so ask only for the columns we use
ECCC_COLUMNS = "&properties=CLIMATE_IDENTIFIER,LOCAL_DATE,UTC_DATE,TEMP,TEMP_FLAG,DEW_POINT_TEMP,DEW_POINT_TEMP_FLAG"


def fetch(url, tries=3):
    for attempt in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (research-downloader)"})
            with urllib.request.urlopen(req, timeout=90) as r:
                body = r.read()
            # Hydro-Quebec gzips its exports whether or not we ask
            return gzip.decompress(body) if body[:2] == b"\x1f\x8b" else body
        except Exception:
            if attempt == tries - 1:
                raise
            time.sleep(3 * (attempt + 1))


def looks_right(ext, body):
    """Sites answer errors with 200 and a web page, so check the content too."""
    if len(body) < 200:
        return False
    return body.startswith(MAGIC[ext]) if ext in MAGIC else not body.lstrip()[:1] == b"<"


def month(d, n=0):
    y, m = divmod(d.year * 12 + d.month - 1 + n, 12)
    return d.replace(year=y, month=m + 1, day=1)


def sources(today, backfill=False):
    """(name, ext, url, minimum hours between fetches). Names are stable; URLs may not be."""
    prev, end = month(today, -1), today + timedelta(days=1)
    years = range(2001, today.year + 1) if backfill else sorted({prev.year, today.year})
    yield "hq_live_15min", "csv", HQ.format("demande-electricite-quebec"), 5
    yield "hq_live_official", "json", HQ_JSON, 5
    yield "bch_current_hourly", "xls", BCH_DOCS + "CurrentHourlyBALoad.xls", 5
    yield "aeso_recent", "csv", AESO.format(prev, end), 20
    for y in years:
        if y >= 2002:  # first year published
            yield f"ieso_demand_{y}", "csv", f"{IESO}Demand/PUB_Demand_{y}.csv", 20
        if y >= 2003:
            yield f"ieso_zonal_{y}", "csv", f"{IESO}DemandZonal/PUB_DemandZonal_{y}.csv", 20
        if backfill:
            yield f"aeso_{y}", "csv", AESO.format(datetime(y, 1, 1), datetime(y + 1, 1, 1)), 20
    first = datetime(2026, 1, 1) if backfill else prev
    while first <= today:
        # HFED stops at 23:00 on the day before endPeriod, so ask for a day too many or lose 45 minutes
        yield f"hfed_qc_{first:%Y_%m}", "csv", HFED.format(first, month(first, 1) + timedelta(days=1)), 20
        first = month(first, 1)
    for place, cid in STATIONS.items():
        yield f"eccc_{place}", "csv", ECCC.format(cid, prev, end), 20
        if backfill:
            old, old_last, first_year = OLD_STATIONS[place]
            for sid, a, b in ((old, WEATHER_FROM, old_last), (cid, first_year, today.year)):
                for y in range(a, b + 1):
                    url = ECCC.format(sid, datetime(y, 1, 1), datetime(y + 1, 1, 1)) + ECCC_COLUMNS
                    yield f"eccc_{place}_{sid}_{y}", "csv", url, 24 * 30
    if backfill:
        yield "hq_history", "csv", HQ.format("historique-demande-electricite-quebec"), 20


def bch_yearly(years):
    """Yearly BC files change folder each January, so read their links off the page."""
    html = fetch(BCH_PAGE + "/historical-transmission-data.html").decode("utf-8", "replace")
    for href in sorted(set(re.findall(r'href="([^"]*(?:AuthorityLoad|controlareaload)[^"/]*\.xls)"', html, re.I))):
        year = re.search(r"(20\d\d)", href.rsplit("/", 1)[1])
        if year and int(year[1]) in years:
            yield f"bch_{year[1]}", "xls", BCH + urllib.parse.quote(urllib.parse.unquote(href)), 20


def save(raw, name, ext, body, now, last_sha):
    sha = hashlib.sha256(body).hexdigest()
    if sha == last_sha:
        return "unchanged", sha, ""
    path = raw / name / f"{now:%Y%m%dT%H%M%SZ}_{sha[:12]}.{ext}"
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".part")
    tmp.write_bytes(body)
    tmp.replace(path)
    return "new", sha, path.relative_to(raw).as_posix()


def main(force=False, backfill=False, live=False):
    RAW.mkdir(parents=True, exist_ok=True)
    manifest, now = RAW / "manifest.csv", datetime.now(timezone.utc)
    last = {}  # name -> last good row
    if manifest.exists():
        with manifest.open(newline="", encoding="utf-8") as f:
            last = {r["name"]: r for r in csv.DictReader(f) if r["result"] != "failed"}
    today, broken = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0), []
    jobs = list(sources(today, backfill))
    try:
        if live:
            jobs = [j for j in jobs if j[3] < 20]
        else:
            jobs += bch_yearly(range(2001, today.year + 1) if backfill else {month(today, -1).year, today.year})
    except Exception as e:
        broken.append(dict(name="bch_yearly_index", result="failed", url=BCH_PAGE, error=repr(e)))

    def due(name, hours):
        return force or name not in last or \
            now - datetime.fromisoformat(last[name]["fetched_at_utc"]) >= timedelta(hours=hours)

    def run(job):
        name, ext, url, _ = job
        row = dict(name=name, url=url)
        try:
            body = fetch(url)
            row["bytes"] = len(body)
            if not looks_right(ext, body):
                raise ValueError(f"not a real {ext}: {body[:60]!r}")
            before = last.get(name, {}).get("sha256")
            row["result"], row["sha256"], row["path"] = save(RAW, name, ext, body, now, before)
        except Exception as e:
            row.update(result="failed", error=repr(e))
        return row

    with ThreadPoolExecutor(4) as pool:
        rows = broken + list(pool.map(run, [j for j in jobs if due(j[0], j[3])]))
    fresh = not manifest.exists()
    with manifest.open("a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, FIELDS)
        if fresh:
            w.writeheader()
        for r in rows:
            w.writerow({"fetched_at_utc": now.isoformat(timespec="seconds"), **r})
    for r in rows:
        print(f"{r['result']:9} {r['name']:24} {r.get('bytes', '')} {r.get('error', '')}")
    return 1 if any(r["result"] == "failed" for r in rows) else 0


if __name__ == "__main__":
    sys.exit(main("--force" in sys.argv, "--backfill" in sys.argv, "--live" in sys.argv))
