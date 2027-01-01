#!/usr/bin/env python3
"""Fail closed when a scheduled sheet sync would remove historic price records.

This reads, but never modifies, the old and newly generated data.js. The previous
version remains in Git history even after a successful update.
"""
import datetime as dt
import json
import sys
from pathlib import Path

PREFIX = "window.DB_DATA = "
STALE_DIVIDEND_DAYS = 420
STOCK_NAMES = {"000810": "삼성화재", "138040": "메리츠금융지주", "039490": "키움증권"}

def warn_stale_dividends(new):
    """Non-fatal warnings: flag active stocks whose latest ex-dividend date is old.

    A large gap can mean a dividend row is missing from the Sheet, or that the
    company skipped/changed its dividend. Never block the sync for this.
    """
    prices = new.get("prices", {})
    latest_rows = [rows[-1][0] for rows in prices.values() if rows]
    if not latest_rows:
        return
    try:
        latest_price_date = dt.date.fromisoformat(max(latest_rows))
    except ValueError:
        return
    for code in sorted(STOCK_NAMES):
        name = STOCK_NAMES[code]
        ex_dates = []
        for d in new.get("dividends", []):
            if d.get("code") != code or not d.get("exDivDate"):
                continue
            try:
                ex_dates.append(dt.date.fromisoformat(d["exDivDate"]))
            except ValueError:
                continue
        if not ex_dates:
            print(f"[WARN] {code} {name}: no ex-dividend date recorded; latest price date is {latest_price_date} (non-fatal)", file=sys.stderr)
            continue
        latest_ex = max(ex_dates)
        gap = (latest_price_date - latest_ex).days
        # One skipped annual payout. Keep the usual 420-day check after
        # the skipped cycle, and never excuse a missing historical date.
        # https://dart.fss.or.kr/dsaf001/main.do?rcpNo=20260209801228
        if (code == "138040" and latest_ex == dt.date(2025, 2, 27)
                and STALE_DIVIDEND_DAYS < gap <= STALE_DIVIDEND_DAYS + 365):
            print(f"[INFO] {code} {name}: 2025사업연도 결산배당 미실시 "
                  f"(2026-02-09 공시). 마지막 배당락일 {latest_ex}, {gap}일 경과.")
            continue
        if gap > STALE_DIVIDEND_DAYS:
            print(
                f"[WARN] {code} {name}: latest ex-dividend date {latest_ex} is {gap} days before "
                f"latest price date {latest_price_date} (>{STALE_DIVIDEND_DAYS} days). Check whether a "
                "dividend row is missing in the Sheet or the company skipped/changed its dividend (non-fatal).",
                file=sys.stderr,
            )

def read_db(path):
    raw = Path(path).read_text(encoding="utf-8")
    pos = raw.find(PREFIX)
    if pos < 0:
        raise ValueError(f"{path}: DB_DATA assignment absent")
    return json.loads(raw[pos + len(PREFIX):].strip().rstrip(";"))

def validate(old, new):
    active = {"138040", "039490", "000810"}
    old_prices = {k:v for k,v in old.get("prices", {}).items() if k in active}
    new_prices = new.get("prices", {})
    errors = []
    if set(new_prices) != active or any(not new_prices.get(code) for code in active):
        errors.append("Active research universe must contain exactly the three nonempty stock histories")
    if any(d.get("code") not in active for d in new.get("dividends", [])):
        errors.append("Dividend outside the active research universe")
    for code, past in old_prices.items():
        now = new_prices.get(code, [])
        old_dates = {row[0] for row in past}
        new_dates = [row[0] for row in now]
        if len(new_dates) != len(set(new_dates)):
            errors.append(f"{code}: duplicate dates in new data")
        absent = sorted(old_dates - set(new_dates))
        if absent:
            errors.append(f"{code}: {len(absent)} historical dates removed; earliest {absent[0]}")
        if past and now and now[-1][0] < past[-1][0]:
            errors.append(f"{code}: latest trading date moved backwards")
        if len(now) < len(past):
            errors.append(f"{code}: price history shrank {len(past)} -> {len(now)}")
        # Stop an incomplete single-stock sync even when total rows still look fine.
        if past and not now:
            errors.append(f"{code}: all records missing")
    old_divs = {(d["code"], d["exDivDate"], d.get("type","")) for d in old.get("dividends", []) if d.get("exDivDate") and d.get("code") in active}
    new_divs = {(d["code"], d["exDivDate"], d.get("type","")) for d in new.get("dividends", []) if d.get("exDivDate") and d.get("code") in active}
    missing_divs = sorted(old_divs - new_divs)
    if missing_divs:
        errors.append(f"{len(missing_divs)} historical dividend records missing: {missing_divs[:3]}")
    if len(new_divs) != sum(1 for d in new.get("dividends", []) if d.get("exDivDate")):
        errors.append("duplicate dividend event keys in new data")
    warn_stale_dividends(new)
    if errors:
        raise ValueError("SYNC BLOCKED to protect history:\n" + "\n".join(errors))
    return sum(map(len, old_prices.values())), sum(map(len, new_prices.values()))

if __name__ == "__main__":
    try:
        previous, updated = validate(read_db(sys.argv[1]), read_db(sys.argv[2]))
        print(f"History preserved: {previous} -> {updated} daily price rows.")
    except (IndexError, OSError, ValueError, KeyError, json.JSONDecodeError) as ex:
        sys.exit(str(ex))
