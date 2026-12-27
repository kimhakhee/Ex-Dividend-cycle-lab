#!/usr/bin/env python3
"""Fail closed when a scheduled sheet sync would remove historic price records.

This reads, but never modifies, the old and newly generated data.js. The previous
version remains in Git history even after a successful update.
"""
import json
import sys
from pathlib import Path

PREFIX = "window.DB_DATA = "

def read_db(path):
    raw = Path(path).read_text(encoding="utf-8")
    pos = raw.find(PREFIX)
    if pos < 0:
        raise ValueError(f"{path}: DB_DATA assignment absent")
    return json.loads(raw[pos + len(PREFIX):].strip().rstrip(";"))

def validate(old, new):
    active = {"016360", "029780", "000810"}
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
    if errors:
        raise ValueError("SYNC BLOCKED to protect history:\n" + "\n".join(errors))
    return sum(map(len, old_prices.values())), sum(map(len, new_prices.values()))

if __name__ == "__main__":
    try:
        previous, updated = validate(read_db(sys.argv[1]), read_db(sys.argv[2]))
        print(f"History preserved: {previous} -> {updated} daily price rows.")
    except (IndexError, OSError, ValueError, KeyError, json.JSONDecodeError) as ex:
        sys.exit(str(ex))
