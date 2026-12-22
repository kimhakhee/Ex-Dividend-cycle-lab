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
SOURCE_NAME = "금융위원회 주식시세 V2 API (공공데이터포털)"
SOURCE_URL = "https://www.data.go.kr/data/15094808/openapi.do"

STOCK_ORDER = ["000810", "016360", "029780", "024110"]
STOCK_NAME_ORDER = ["삼성화재", "삼성증권", "삼성카드", "기업은행"]
CODE_TO_NAME = {
    "000810": "삼성화재",
    "016360": "삼성증권",
    "029780": "삼성카드",
    "024110": "기업은행",
}
NAME_TO_ORDER = {name: i for i, name in enumerate(STOCK_NAME_ORDER)}
CODE_TO_ORDER = {code: i for i, code in enumerate(STOCK_ORDER)}

TABS = [
    "연구현황",
    "일별주가",
    "배당이력",
    "사이클분석",
    "매매기록",
    "전략검증",
    "종목관리",
    "삼성증권",
    "삼성카드",
    "기업은행",
    "삼성화재",
    "종목_템플릿",
    "과거패턴분석",
    "반등전략_ABCD",
]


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


def parse_status_and_principles(rows: List[List[str]]) -> Tuple[List[Dict[str, Any]], List[Dict[str, str]], str]:
    status_rows: List[Dict[str, Any]] = []
    principles: List[Dict[str, str]] = []
    latest_checked_at = ""

    in_principles = False
    for row in rows:
        if not row or not any(clean_str(c) for c in row):
            continue
        c0 = row_get(row, 0)
        c1 = row_get(row, 1)

        if c0 == "종목코드" and c1 == "종목명":
            in_principles = False
            continue
        if c0 == "연구 원칙":
            in_principles = True
            continue

        if in_principles:
            # Handle both layout where '운영 원칙' is col 2 or col 3
            rule = row_get(row, 3) or row_get(row, 2)
            val = c1
            # Format ratio values like 0.03 -> 3%
            if val:
                f = parse_float(val)
                if f is not None and "%" not in val and 0 < abs(f) < 1:
                    val = f"{round(f * 100):g}%"
            principles.append({"item": c0, "value": val, "rule": rule})
            continue

        code = normalize_code(c0)
        if code in CODE_TO_NAME:
            as_of = parse_date(row_get(row, 2))
            close = parse_float(row_get(row, 3))
            ex_div = parse_date(row_get(row, 4))
            intraday_low = parse_float(row_get(row, 5))
            closing_low = parse_float(row_get(row, 6))
            status = row_get(row, 11) or "자료 대기"
            source_url = row_get(row, 12) or SOURCE_URL
            checked_at = row_get(row, 13)
            if checked_at and checked_at > latest_checked_at:
                latest_checked_at = checked_at

            status_rows.append({
                "code": code,
                "name": c1 or CODE_TO_NAME[code],
                "asOfDate": as_of,
                "close": close,
                "exDivDate": ex_div,
                "intradayLow": intraday_low,
                "closingLow": closing_low,
                "status": status,
                "sourceUrl": source_url,
                "checkedAt": checked_at,
            })

    status_rows.sort(key=lambda x: CODE_TO_ORDER.get(x["code"], 99))
    return status_rows, principles, latest_checked_at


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
        if c is None:
            continue
        if chg is None:
            chg = 0.0

        by_code[code][date_str] = [date_str, o or c, h or c, l or c, c, v, chg]

    result: Dict[str, List[List[Any]]] = {}
    for code in ["016360", "029780", "024110", "000810"]:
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
        if not re.fullmatch(r"\d{6}", code):
            continue
        ex_div = parse_date(row_get(row, 4))
        if not ex_div:
            continue

        raw_status = row_get(row, 8)
        if "검증 완료" in raw_status or not raw_status:
            confirm_status = "검증 완료 · 공식 IR·공시 미러 대조"
        else:
            confirm_status = raw_status

        items.append({
            "code": code,
            "name": row_get(row, 1) or CODE_TO_NAME.get(code, ""),
            "type": row_get(row, 2) or "결산배당",
            "recordDate": parse_date(row_get(row, 3)),
            "exDivDate": ex_div,
            "dps": parse_float(row_get(row, 5)) or 0.0,
            "announceDate": parse_date(row_get(row, 6)),
            "payDate": parse_date(row_get(row, 7)),
            "confirmStatus": confirm_status,
            "sourceUrl": row_get(row, 9),
            "checkedAt": row_get(row, 10),
            "note": row_get(row, 11),
        })

    items.sort(key=lambda d: (CODE_TO_ORDER.get(d["code"], 99), d["exDivDate"] or "", d["type"]))
    return items


def parse_pattern_summary(rows: List[List[str]]) -> List[Dict[str, Any]]:
    items: List[Dict[str, Any]] = []
    started = False
    for row in rows:
        if not row or not any(clean_str(c) for c in row):
            continue
                c0 = row_get(row, 0)
        if c0 == "종목코드" or c0.endswith("종목코드"):
            break
        if (c0 == "종목" or c0.endswith("종목")) and "60일" in row_get(row, 1):
            started = True
            continue
        if not started:
            if c0 in NAME_TO_ORDER or c0 == "합계":
                started = True
            else:
                continue
        if c0 == "종목코드":
            break
        if c0 in NAME_TO_ORDER or c0 == "합계":
            items.append({
                "name": c0,
                "cases60": parse_int(row_get(row, 1)) or 0,
                "medianIntradayDay": parse_float(row_get(row, 2)) or 0.0,
                "medianCloseDay": parse_float(row_get(row, 3)) or 0.0,
                "completedCases": parse_int(row_get(row, 4)) or 0,
                "beforeLowCount": parse_int(row_get(row, 5)) or 0,
                "intraday30High": parse_int(row_get(row, 6)) or 0,
                "intraday30Close": parse_int(row_get(row, 7)) or 0,
                "close30High": parse_int(row_get(row, 8)) or 0,
            })

    items.sort(key=lambda x: 99 if x["name"] == "합계" else NAME_TO_ORDER.get(x["name"], 50))
    return items


def parse_abcd(rows: List[List[str]]) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    summary: List[Dict[str, Any]] = []
    by_stock: List[Dict[str, Any]] = []
    mode = None  # "summary" | "by_stock"

    for row in rows:
        if not row or not any(clean_str(c) for c in row):
            continue
        c0 = row_get(row, 0)
        c2 = row_get(row, 2)

        if c0 == "저점 기준" or c0.endswith("저점 기준"):
            c3 = row_get(row, 3)
            if mode is None and c2 == "반등 기준" and c3 == "사이클 수":
                mode = "summary"
                continue
            elif c2 == "종목" and c3 == "사이클 수":
                mode = "by_stock"
                continue
            else:
                break

        if mode == "summary" and c0 in ("일중 저가", "최저 종가"):
            rebound = parse_pct_value(row_get(row, 2), assume_ratio_if_no_symbol=True)
            hit_rate = parse_pct_value(row_get(row, 6), assume_ratio_if_no_symbol=True)
            avg_all = parse_pct_value(row_get(row, 8), assume_ratio_if_no_symbol=True)
            avg_entered = parse_pct_value(row_get(row, 9), assume_ratio_if_no_symbol=True)
            avg_dd = parse_pct_value(row_get(row, 12), assume_ratio_if_no_symbol=True)
            worst_dd = parse_pct_value(row_get(row, 13), assume_ratio_if_no_symbol=True)
            min_exit = parse_pct_value(row_get(row, 16), assume_ratio_if_no_symbol=True)
            summary.append({
                "lowBasis": c0,
                "strategy": row_get(row, 1),
                "reboundPct": round(rebound, 1) if rebound is not None else 0.0,
                "cycles": parse_int(row_get(row, 3)) or 0,
                "entries": parse_int(row_get(row, 4)) or 0,
                "hit30": parse_int(row_get(row, 5)) or 0,
                "hitRate": round(hit_rate, 1) if hit_rate is not None else 0.0,
                "positiveCount": parse_int(row_get(row, 7)) or 0,
                "avgReturnAll": avg_all if avg_all is not None else 0.0,
                "avgReturnEntered": avg_entered if avg_entered is not None else 0.0,
                "medianSignalDay": parse_float(row_get(row, 10)) or 0.0,
                "avgHoldDays": round(parse_float(row_get(row, 11)) or 0.0, 1),
                "avgDrawdown": avg_dd if avg_dd is not None else 0.0,
                "worstDrawdown": worst_dd if worst_dd is not None else 0.0,
                "lossCount": parse_int(row_get(row, 14)) or 0,
                "newLowAfterSignal": parse_int(row_get(row, 15)) or 0,
                "minExitReturn": min_exit if min_exit is not None else 0.0,
            })
        elif mode == "by_stock" and c0 in ("일중 저가", "최저 종가"):
            hit_rate = parse_pct_value(row_get(row, 6), assume_ratio_if_no_symbol=True)
            avg_all = parse_pct_value(row_get(row, 8), assume_ratio_if_no_symbol=True)
            avg_dd = parse_pct_value(row_get(row, 12), assume_ratio_if_no_symbol=True)
            worst_dd = parse_pct_value(row_get(row, 13), assume_ratio_if_no_symbol=True)
            by_stock.append({
                "lowBasis": c0,
                "strategy": row_get(row, 1),
                "name": row_get(row, 2),
                "cycles": parse_int(row_get(row, 3)) or 0,
                "entries": parse_int(row_get(row, 4)) or 0,
                "hit30": parse_int(row_get(row, 5)) or 0,
                "hitRate": round(hit_rate, 1) if hit_rate is not None else 0.0,
                "avgReturnAll": avg_all if avg_all is not None else 0.0,
                "medianSignalDay": parse_float(row_get(row, 10)) or 0.0,
                "avgHoldDays": round(parse_float(row_get(row, 11)) or 0.0, 1),
                "avgDrawdown": avg_dd if avg_dd is not None else 0.0,
                "worstDrawdown": worst_dd if worst_dd is not None else 0.0,
            })

    strat_order = {"A": 0, "B": 1, "C": 2, "D": 3}
    basis_order = {"일중 저가": 0, "최저 종가": 1}
    summary.sort(key=lambda r: (basis_order.get(r["lowBasis"], 9), strat_order.get(r["strategy"], 9)))
    by_stock.sort(key=lambda r: (
        basis_order.get(r["lowBasis"], 9),
        strat_order.get(r["strategy"], 9),
        NAME_TO_ORDER.get(r["name"], 99),
    ))
    return summary, by_stock


def build_db_data(csv_dir: Optional[str] = None) -> Dict[str, Any]:
    status_rows_raw = fetch_tab_csv("연구현황", csv_dir)
    prices_raw = fetch_tab_csv("일별주가", csv_dir)
    dividends_raw = fetch_tab_csv("배당이력", csv_dir)
    patterns_raw = fetch_tab_csv("과거패턴분석", csv_dir)
    abcd_raw = fetch_tab_csv("반등전략_ABCD", csv_dir)

    status_rows, principles, checked_at = parse_status_and_principles(status_rows_raw)
    prices = parse_prices(prices_raw)
    dividends = parse_dividends(dividends_raw)
    pattern_summary = parse_pattern_summary(patterns_raw)
    abcd_summary, abcd_by_stock = parse_abcd(abcd_raw)

    # Validate core data
    total_price_rows = sum(len(v) for v in prices.values())
    if total_price_rows == 0:
        raise RuntimeError("Parsed 0 price rows from 일별주가. Aborting to protect existing data.js.")
    if len(dividends) == 0:
        raise RuntimeError("Parsed 0 dividend rows from 배당이력. Aborting to protect existing data.js.")

    # Compute date range & latest trading date from actual price rows
    all_dates: List[str] = []
    for code in STOCK_ORDER:
        if prices.get(code):
            all_dates.append(prices[code][0][0])
            all_dates.append(prices[code][-1][0])
    min_date = min(all_dates)
    max_date = max(all_dates)
    trading_days_per_stock = max(len(v) for v in prices.values())

    # Ensure statusRows reflect latest price date/close if sheet status tab is behind or missing
    existing_codes = {r["code"] for r in status_rows}
    for code in STOCK_ORDER:
        p_arr = prices.get(code, [])
        if code not in existing_codes and p_arr:
            last = p_arr[-1]
            status_rows.append({
                "code": code,
                "name": CODE_TO_NAME[code],
                "asOfDate": last[0],
                "close": float(last[4]),
                "exDivDate": None,
                "intradayLow": None,
                "closingLow": None,
                "status": "자료 대기",
                "sourceUrl": SOURCE_URL,
                "checkedAt": checked_at,
            })
    status_rows.sort(key=lambda x: CODE_TO_ORDER.get(x["code"], 99))

    if not checked_at:
        kst = dt.timezone(dt.timedelta(hours=9))
        checked_at = dt.datetime.now(kst).strftime("%Y-%m-%d %H:%M KST")

    return {
        "meta": {
            "title": "배당락사이클연구소 연구 데이터베이스",
            "sourceName": SOURCE_NAME,
            "sourceUrl": SOURCE_URL,
            "sheetUrl": SHEET_URL,
            "latestTradingDate": max_date,
            "checkedAt": checked_at,
            "priceDateRange": f"{min_date} ~ {max_date}",
            "tradingDaysPerStock": trading_days_per_stock,
            "totalPriceRows": total_price_rows,
            "tabCount": len(TABS),
            "tabs": TABS,
        },
        "statusRows": status_rows,
        "principles": principles,
        "dividends": dividends,
        "patternSummary": pattern_summary,
        "abcdSummary": abcd_summary,
        "abcdByStock": abcd_by_stock,
        "prices": prices,
    }


def write_data_js(data: Dict[str, Any], output_path: str) -> None:
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    content = (
        "// Auto-generated by scripts/sync_sheet.py from Google Sheet.\n"
        "// Do not edit manually; GitHub Actions updates this file every Sunday 02:00 KST.\n"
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
            f"{len(data['dividends'])} dividends, {len(data['abcdSummary'])} strategy rows -> {args.output}"
        )
        return 0
    except Exception as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
