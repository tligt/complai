"""
test_monitor_published.py — D-226. A monitored item's publication date is
never after the day it was found (the CNPD feed gives a workshop's event
date as its pubDate). Run: python test_monitor_published.py
"""

from datetime import datetime, timezone

import monitor
import monitor_marketing

failures = []


def check(name, ok):
    if not ok:
        failures.append(name)
        print(f"FAIL  {name}")


FOUND = datetime(2026, 11, 28, 6, 15, tzinfo=timezone.utc)
f = lambda s: monitor.published_at_for(s, FOUND)

check("the CNPD workshop (15 Dec): unknown", f("Tue, 15 Dec 2026 08:33:00 +0100") is None)
check("the next day: unknown", f("2026-11-29") is None)
check("a week before: kept", f("Fri, 20 Nov 2026 10:00:00 +0100") is not None)
check("same day, later hour (CNIL's 12:00): kept",
      f("2026-11-28T12:00:00Z") is not None)
check("same day, ISO date: kept", f("2026-11-28") == "2026-11-28T00:00:00")
check("no date: unknown", f("") is None)
check("unreadable: unknown", f("sometime") is None)
check("default found is now: a far future date is unknown",
      monitor.published_at_for("2099-01-01") is None)
check("default found is now: a past date is kept",
      monitor.published_at_for("2020-01-01") is not None)

check("marketing: a future date is unknown", monitor_marketing._parse_date("2099-01-01") is None)
check("marketing: a past date is kept", monitor_marketing._parse_date("2020-01-01") == "2020-01-01T00:00:00")

print("All published-date tests passed." if not failures else f"{len(failures)} failure(s).")
raise SystemExit(1 if failures else 0)
