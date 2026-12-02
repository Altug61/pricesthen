"""Fetch consumer-price data from free public sources into data/cpi.json.

Sources
- World Bank WDI, indicator FP.CPI.TOTL (CPI, 2010 = 100), every country, 1960 onward.
- US Bureau of Labor Statistics CPI-U (FRED series CPIAUCNS), annual average, 1913 onward.
  That series replaces the World Bank series for the United States because it
  reaches back to 1913.

No API keys are needed. Run: python scripts/fetch_data.py
"""
import json
import pathlib
import time
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "cpi.json"
UA = {"User-Agent": "pricesthen-data-fetch/1.0"}


def get_json(url, body=None):
    data = json.dumps(body).encode() if body is not None else None
    headers = dict(UA)
    if data:
        headers["Content-Type"] = "application/json"
    for attempt in range(4):
        try:
            req = urllib.request.Request(url, data=data, headers=headers)
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.loads(r.read().decode())
        except Exception:  # network hiccup: back off and retry
            if attempt == 3:
                raise
            time.sleep(3 * (attempt + 1))


def world_bank():
    countries = {}
    meta = get_json("https://api.worldbank.org/v2/country?format=json&per_page=400")[1]
    for c in meta:
        if c["region"]["value"].strip() == "Aggregates":
            continue
        countries[c["id"]] = {
            "iso2": c["iso2Code"], "iso3": c["id"], "name": c["name"],
            "region": c["region"]["value"].strip(), "income": c["incomeLevel"]["value"].strip(),
            "source": "World Bank WDI (FP.CPI.TOTL)", "cpi": {},
        }
    page, pages = 1, 1
    while page <= pages:
        head, rows = get_json(
            "https://api.worldbank.org/v2/country/all/indicator/FP.CPI.TOTL"
            f"?format=json&per_page=20000&date=1960:2030&page={page}")
        pages = head["pages"]
        for r in rows or []:
            iso3 = r["countryiso3code"]
            if iso3 in countries and r["value"]:
                countries[iso3]["cpi"][r["date"]] = float(f"{float(r['value']):.8g}")
        page += 1
    return {k: v for k, v in countries.items() if len(v["cpi"]) >= 10}


def fred_us():
    """US CPI-U (not seasonally adjusted) monthly from FRED, averaged per complete year."""
    req = urllib.request.Request("https://fred.stlouisfed.org/graph/fredgraph.csv?id=CPIAUCNS", headers=UA)
    with urllib.request.urlopen(req, timeout=60) as r:
        lines = r.read().decode().splitlines()[1:]
    months, dec = {}, set()
    for line in lines:
        date, val = line.split(",")
        if val and val != ".":
            months.setdefault(date[:4], []).append(float(val))
            if date.endswith("-12-01"):
                dec.add(date)
    # A year counts once December is published. 2025 has 11 months: the October 2025
    # CPI was never collected because of the US federal government shutdown.
    return {y: round(sum(v) / len(v), 3) for y, v in months.items() if len(v) >= 11 and f"{y}-12-01" in dec}


def main():
    countries = world_bank()
    try:
        us = fred_us()
        if len(us) > 100:
            countries["USA"]["cpi"] = {k: us[k] for k in sorted(us)}
            countries["USA"]["source"] = "US Bureau of Labor Statistics CPI-U via FRED (CPIAUCNS, annual average)"
    except Exception as e:  # keep World Bank data for the US if BLS is down
        print("FRED fetch failed, using World Bank for USA:", e)
    for c in countries.values():
        c["cpi"] = dict(sorted(c["cpi"].items()))
    OUT.write_text(json.dumps({"fetched": time.strftime("%Y-%m-%d"), "countries": countries}, indent=0))
    print(f"{len(countries)} countries written to {OUT}")


if __name__ == "__main__":
    main()
