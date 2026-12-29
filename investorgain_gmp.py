#!/usr/bin/env python3
"""Fetch IPO Grey Market Premium (GMP) from InvestorGain. Needs: pip install requests

Usage:
  python investorgain_gmp.py                  # print table
  python investorgain_gmp.py -s tata          # filter by name
  python investorgain_gmp.py --csv gmp.csv    # save to CSV
  python investorgain_gmp.py --debug          # show raw fields of first row
"""
import argparse
import csv
import html
import json
import re
import sys
from datetime import datetime, timedelta, timezone

import requests

API = ("https://webnodejs.investorgain.com/cloud/v2/report/data-read/"
       "331/1/{month}/{year}/{fy}/0/all")
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
    "Referer": "https://www.investorgain.com/",
    "Accept": "application/json",
}


def build_url():
    now = datetime.now(timezone(timedelta(hours=5, minutes=30)))  # IST
    start = now.year if now.month >= 4 else now.year - 1          # Indian FY
    return API.format(month=now.month, year=now.year,
                      fy=f"{start}-{(start + 1) % 100:02d}")


def clean(value):
    """Strip HTML tags and entities."""
    text = re.sub(r"<[^>]+>", " ", str(value if value is not None else ""))
    return " ".join(html.unescape(text).split())


def number(value):
    m = re.search(r"-?\d+(?:\.\d+)?", clean(value).replace(",", ""))
    return float(m.group()) if m else None


def pick(row, *words):
    """First value whose key contains one of the words (case-insensitive)."""
    for word in words:
        for key, value in row.items():
            if word.lower() in key.lower() and value not in (None, ""):
                return value
    return None


def find_rows(data):
    """Find the largest list of dicts anywhere in the response."""
    best = []
    if isinstance(data, list) and data and all(isinstance(x, dict) for x in data):
        best = data
    children = data.values() if isinstance(data, dict) else data if isinstance(data, list) else []
    for child in children:
        found = find_rows(child)
        if len(found) > len(best):
            best = found
    return best


def parse(row):
    price = number(pick(row, "price"))
    percent = number(pick(row, "gmp_percent"))
    gmp_raw = next((v for k, v in row.items() if k.lower() in ("gmp", "~gmp")), None)
    gmp = number(gmp_raw)

    # Newer layout may give only a percentage: derive the rupee value
    if gmp is None and percent is not None and price:
        gmp = round(price * percent / 100 * 2) / 2
    if percent is None and gmp is not None and price:
        percent = round(gmp / price * 100, 2)

    return {
        "name": clean(pick(row, "~ipo_name", "name", "ipo")),
        "price": price,
        "gmp": gmp,
        "gmp_percent": percent,
        "est_listing": price + gmp if price and gmp is not None else None,
        "open": clean(pick(row, "open")),
        "close": clean(pick(row, "close")),
        "listing": clean(pick(row, "listing")),
    }


def main():
    ap = argparse.ArgumentParser(description="IPO GMP from InvestorGain")
    ap.add_argument("-s", "--search", help="filter by IPO name")
    ap.add_argument("--csv", help="save results to this CSV file")
    ap.add_argument("--debug", action="store_true", help="print first raw row")
    args = ap.parse_args()

    try:
        resp = requests.get(build_url(), headers=HEADERS, timeout=20)
        resp.raise_for_status()
        raw = find_rows(resp.json())
    except (requests.RequestException, ValueError) as e:
        sys.exit(f"Failed to fetch data: {e}")

    if not raw:
        sys.exit("No rows found. InvestorGain may have changed its API.")
    if args.debug:
        print(json.dumps(raw[0], indent=2, ensure_ascii=False))
        return

    rows = [parse(r) for r in raw]
    if args.search:
        rows = [r for r in rows if args.search.lower() in r["name"].lower()]
    if not rows:
        sys.exit("No matching IPOs.")
    if all(r["gmp"] is None for r in rows):
        print("Warning: no GMP values found. Run with --debug to check field names.",
              file=sys.stderr)

    print(f"{'IPO':<45}{'Price':>8}{'GMP':>8}{'GMP %':>8}{'Est.':>8}")
    for r in rows:
        cells = ["-" if r[k] is None else f"{r[k]:g}"
                 for k in ("price", "gmp", "gmp_percent", "est_listing")]
        print(f"{r['name'][:44]:<45}" + "".join(f"{c:>8}" for c in cells))

    if args.csv:
        with open(args.csv, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=rows[0].keys())
            writer.writeheader()
            writer.writerows(rows)
        print(f"\nSaved {len(rows)} rows to {args.csv}")


if __name__ == "__main__":
    main()
