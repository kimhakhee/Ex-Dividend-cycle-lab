#!/usr/bin/env python3
"""Sync public Google Sheet CSV tabs into data.js for GitHub Pages.

Zero external dependencies (Python 3 standard library only).
Reads tabs via Google Visualization CSV export endpoint:
  https://docs.google.com/spreadsheets/d/{SHEET_ID}/gviz/tq?tqx=out:csv&sheet={TAB}
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import io
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Dict, List, Optional, Tuple

SHEET_ID = "17n6Je1q_XR_PfhKAs_CaawG0Rwmvt3UfMpACo__bOY0"
SHEET_URL = f"https://docs.google.com/spreadsheets/d/{SHEET_ID}/edit"
SOURCE_NAME = "금융위원회 · KRX 전종목시세(FinanceData/marcap) · 잠정 시세"
SOURCE_URL = "https://www.data.go.kr/data/15094808/openapi.do"

STOCK_ORDER = ["000810", "138040", "039490"]
CODE_TO_NAME = {"138040": "메리츠금융지주", "039490": "키움증권", "000810": "삼성화재"}
CODE_TO_ORDER = {code: i for i, code in enumerate(STOCK_ORDER)}
TABS = ["일별주가", "배당이력"]


def fetch_tab_csv(sheet_name: str, csv_dir: Optional[str] = None) -> List[List[str]]:
    """Fetch a Google Sheet tab as a list of CSV rows (strings)."""
    if csv_dir:
        local_path = os.path.join(csv_dir, f"{sheet_name}.csv")
        if not os.path.isfile(local_path):
            raise FileNotFoundError(f"Local CSV not found: {local_path}")
        with open(local_path, "r", encoding="utf-8-sig", newline="") as f:
            return list(csv.reader(f))

    encoded = urllib.parse.quote(sheet_name, safe="")
    url = f"https://docs.google.com/spreadsheets/d/{SHEET_ID}/gviz/tq?tqx=out:csv&headers=0&sheet={encoded}"
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (compatible; DividendCycleSync/1.0)",
            "Accept": "text/csv,text/plain,*/*",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=45) as resp:
            raw = resp.read()
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"Failed to fetch tab '{sheet_name}' (HTTP {e.code}). Ensure Sheet sharing is 'Anyone with the link (Viewer)'.") from e
    except urllib.error.URLError as e:
        raise RuntimeError(f"Network error fetching tab '{sheet_name}': {e}") from e

    text = raw.decode("utf-8-sig", errors="replace")
    return list(csv.reader(io.StringIO(text)))


def clean_str(val: Any) -> str:
    if val is None:
        return ""
    return str(val).strip()


def normalize_code(val: Any) -> str:
    s = clean_str(val).replace("'", "")
    if re.fullmatch(r"\d{1,6}", s):
        return s.zfill(6)
    return s


def parse_date(val: Any) -> Optional[str]:
    s = clean_str(val)
    if not s:
        return None
    # Match YYYY-MM-DD, YYYY/MM/DD, YYYY.MM.DD or with trailing timestamp
    m = re.match(r"^(\d{4})[-./](\d{1,2})[-./](\d{1,2})", s)
    if m:
        return f"{int(m.group(1)):04d}-{int(m.group(2)):02d}-{int(m.group(3)):02d}"
    # Match Korean style like "2026. 12. 21."
    m = re.match(r"^(\d{4})\.\s*(\d{1,2})\.\s*(\d{1,2})", s)
    if m:
        return f"{int(m.group(1)):04d}-{int(m.group(2)):02d}-{int(m.group(3)):02d}"
    return s


def parse_float(val: Any) -> Optional[float]:
    s = clean_str(val)
    if not s or s in ("-", "N/A", "null", "None"):
        return None
    s = s.replace(",", "").replace("원", "").replace("주", "").replace("일", "").strip()
    is_pct = s.endswith("%")
    if is_pct:
        s = s[:-1].strip()
    try:
        return float(s)
    except ValueError:
        return None


def parse_int(val: Any) -> Optional[int]:
    f = parse_float(val)
    if f is None:
        return None
    return int(round(f))


def parse_pct_value(val: Any, assume_ratio_if_no_symbol: bool = True) -> Optional[float]:
    """Return percentage points rounded to 2 decimals (e.g., -4.5 for -4.50% or -0.045)."""
    s = clean_str(val)
    if not s or s in ("-", "N/A", "null", "None"):
        return None
    has_pct = "%" in s
    num = parse_float(s)
    if num is None:
        return None
    if not has_pct and assume_ratio_if_no_symbol and abs(num) <= 5.0:
        num *= 100.0
    return round(num, 2)


def row_get(row: List[str], idx: int) -> str:
    return clean_str(row[idx]) if idx < len(row) else ""


def parse_prices(rows: List[List[str]]) -> Dict[str, List[List[Any]]]:
    by_code: Dict[str, Dict[str, List[Any]]] = {c: {} for c in STOCK_ORDER}

    for row in rows:
        if not row or len(row) < 7:
            continue
        c0 = row_get(row, 0)
        if c0 == "거래일":
            continue
        date_str = parse_date(c0)
        if not date_str or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date_str):
            continue
        code = normalize_code(row_get(row, 1))
        if code not in by_code:
            continue

        o = parse_int(row_get(row, 3))
        h = parse_int(row_get(row, 4))
        l = parse_int(row_get(row, 5))
        c = parse_int(row_get(row, 6))
        v = parse_int(row_get(row, 7)) or 0
        chg = parse_pct_value(row_get(row, 8), assume_ratio_if_no_symbol=True)
        if any(x is None or x <= 0 for x in (o,h,l,c)):
            raise RuntimeError(f"Missing/invalid OHLC for {code} {date_str}")
        if h < max(o,c) or l > min(o,c):
            raise RuntimeError(f"Inconsistent OHLC for {code} {date_str}")
        if chg is None:
            chg = 0.0

        record = [date_str, o, h, l, c, v, chg]
        if date_str in by_code[code] and by_code[code][date_str] != record:
            raise RuntimeError(f"Conflicting duplicate price for {code} {date_str}")
        by_code[code][date_str] = record

    result: Dict[str, List[List[Any]]] = {}
    for code in STOCK_ORDER:
        dates = sorted(by_code[code].keys())
        result[code] = [by_code[code][d] for d in dates]
    return result


def parse_dividends(rows: List[List[str]]) -> List[Dict[str, Any]]:
    items: List[Dict[str, Any]] = []
    for row in rows:
        if not row or len(row) < 6:
            continue
        c0 = row_get(row, 0)
        if c0 == "종목코드" or not c0:
            continue
        code = normalize_code(c0)
        if code not in CODE_TO_NAME:
            continue
        ex_div = parse_date(row_get(row, 4))
        if not ex_div:
            print(
                f"[WARN] Skipped dividend row for {code} ({row_get(row, 1) or CODE_TO_NAME.get(code, '')}): "
                f"missing ex-dividend date (recordDate={row_get(row, 3)!r}, type={row_get(row, 2)!r})",
                file=sys.stderr,
            )
            continue

        raw_status = row_get(row, 8)
        confirm_status = raw_status or "미확인"

        raw_dps = row_get(row, 5)
        parsed_dps = parse_float(raw_dps)
        if parsed_dps is None:
            print(
                f"[WARN] Dividend row for {code} ({ex_div}) has blank/unparseable dps {raw_dps!r}; "
                "defaulting to 0.0",
                file=sys.stderr,
            )

        items.append({
            "code": code,
            "name": row_get(row, 1) or CODE_TO_NAME.get(code, ""),
            "type": row_get(row, 2) or "결산배당",
            "recordDate": parse_date(row_get(row, 3)),
            "exDivDate": ex_div,
            "dps": 0.0 if parsed_dps is None else parsed_dps,
            "announceDate": parse_date(row_get(row, 6)),
            "payDate": parse_date(row_get(row, 7)),
            "confirmStatus": confirm_status,
            "sourceUrl": row_get(row, 9),
            "checkedAt": row_get(row, 10),
            "note": row_get(row, 11),
        })

    items.sort(key=lambda d: (CODE_TO_ORDER.get(d["code"], 99), d["exDivDate"] or "", d["type"]))
    return items


def build_db_data(csv_dir: Optional[str] = None) -> Dict[str, Any]:
    prices = parse_prices(fetch_tab_csv("일별주가", csv_dir))
    dividends = parse_dividends(fetch_tab_csv("배당이력", csv_dir))
    return make_db(prices, dividends, dt.datetime.now(dt.timezone(dt.timedelta(hours=9))).strftime("%Y-%m-%d %H:%M KST"))


def make_db(prices, dividends, checked_at):
    prices = {code: prices.get(code, []) for code in STOCK_ORDER}
    dividends = [d for d in dividends if d["code"] in CODE_TO_NAME]
    for code in STOCK_ORDER:
        if not prices[code] or (code == "000810" and not any(d["code"] == code for d in dividends)):
            raise RuntimeError(f"Missing core data for {code}; sync blocked")
    earliest = min(rows[0][0] for rows in prices.values())
    latest = max(rows[-1][0] for rows in prices.values())
    return {"meta": {"title":"배당락사이클연구소 연구 데이터베이스", "sourceName":SOURCE_NAME,
        "sourceUrl":SOURCE_URL, "sheetUrl":SHEET_URL, "latestTradingDate":latest,
        "checkedAt":checked_at, "priceDateRange":f"{earliest} ~ {latest}",
        "totalPriceRows":sum(map(len, prices.values())), "tabs":TABS},
        "dividends":dividends, "prices":prices}


def write_data_js(data: Dict[str, Any], output_path: str) -> None:
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    content = (
        "// Auto-generated by scripts/sync_sheet.py from Google Sheet.\n"
        "// Do not edit manually; GitHub Actions updates this file daily at 21:54 KST.\n"
        f"window.DB_DATA = {payload};\n"
    )
    os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
    with open(output_path, "w", encoding="utf-8", newline="\n") as f:
        f.write(content)


def main() -> int:
    parser = argparse.ArgumentParser(description="Sync Google Sheet CSV tabs into data.js")
    parser.add_argument(
        "--output",
        default="data.js",
        help="Path to output data.js (default: data.js)",
    )
    parser.add_argument(
        "--csv-dir",
        default=None,
        help="Optional local directory containing <tab>.csv files for offline testing",
    )
    args = parser.parse_args()

    try:
        data = build_db_data(csv_dir=args.csv_dir)
        write_data_js(data, args.output)
        m = data["meta"]
        print(
            f"[OK] Synced {m['totalPriceRows']} price rows ({m['priceDateRange']}), "
            f"{len(data['dividends'])} dividends -> {args.output}"
        )
        return 0
    except Exception as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
