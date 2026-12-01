"""
test_monitor_opportunities.py — D-228. The opportunities monitor's pure parts.
Run: python test_monitor_opportunities.py
"""

from datetime import date

import monitor_opportunities as O

failures = []


def check(name, ok):
    if not ok:
        failures.append(name)
        print(f"FAIL  {name}")


today = date(2026, 12, 1)

# Dates
check("parse ISO", O.parse_day("2026-12-15") == date(2026, 12, 15))
check("parse datetime", O.parse_day("2026-12-15T09:00:00Z") == date(2026, 12, 15))
check("parse junk", O.parse_day("mid-December") is None and O.parse_day("") is None)
check("parse impossible", O.parse_day("2026-02-31") is None)

# Last useful day: deadline first, then end, then start
check("deadline wins", O.last_day({"deadline": "2026-12-10", "starts_on": "2027-03-01"}) == date(2026, 12, 10))
check("end before start", O.last_day({"starts_on": "2026-12-02", "ends_on": "2026-12-04"}) == date(2026, 12, 4))
check("no date", O.last_day({}) is None)

# Closed
check("award past its deadline is closed, ceremony later or not",
      O.is_closed({"deadline": "2026-11-30", "starts_on": "2027-02-01"}, today))
check("event today is open", not O.is_closed({"starts_on": "2026-12-01"}, today))
check("undated is kept", not O.is_closed({}, today))
check("ongoing programme, only a past start, is kept",
      not O.is_closed({"kind": "programme", "starts_on": "2024-01-01"}, today))
check("past event with only a start is closed",
      O.is_closed({"kind": "event", "starts_on": "2026-11-20"}, today))

# Closing soon
rows = [
    {"name": "A", "status": "new", "deadline": "2026-12-14"},
    {"name": "B", "status": "interested", "starts_on": "2026-12-03"},
    {"name": "C", "status": "applied", "deadline": "2026-12-05"},     # decided
    {"name": "D", "status": "dismissed", "deadline": "2026-12-05"},   # decided
    {"name": "E", "status": "new", "deadline": "2026-12-16"},         # 15 days
    {"name": "F", "status": "new", "deadline": "2026-11-30"},         # past
    {"name": "G", "status": "url_flagged", "deadline": "2026-12-01"}, # today
    {"name": "H", "status": "new"},                                    # undated
]
check("closing soon: open ones within 14 days, soonest first",
      [r["name"] for r in O.closing_soon(rows, today)] == ["G", "B", "A"])

# Normalising the search agent's output
raw = [
    {"name": "Apply AI Summit", "kind": "Event", "starts_on": "2027-02-10",
     "deadline": "", "url": "https://digital-strategy.ec.europa.eu/en/events/x",
     "organizer": "European Commission"},
    {"title": "AI Boost Large AI Grand Challenge", "kind": "grant", "url": "news-afp-123"},
    {"name": "Hi"},                       # too short
    "not a dict",
]
n = O.normalise(raw)
check("normalise: two kept", len(n) == 2)
check("normalise: kind lower-cased", n[0]["kind"] == "event")
check("normalise: organizer spelling", n[0]["organiser"] == "European Commission")
check("normalise: empty deadline is None", n[0]["deadline"] is None)
check("normalise: title fallback, unknown kind → event", n[1]["name"].startswith("AI Boost") and n[1]["kind"] == "event")
check("normalise: citation token is not a link", n[1]["url"] == "")

# Repeats: by link (any case) or by name
names = ["Apply AI Summit 2027 Brussels"]
urls = {"https://aiboost-project.eu/calls"}
check("repeat by url", O.is_repeat({"name": "Something else entirely here", "url": "https://AIBOOST-project.eu/calls"}, names, urls))
check("repeat by name, words reordered", O.is_repeat({"name": "Brussels Apply AI Summit 2027", "url": ""}, names, urls))
check("repeat: same name with a year", O.is_repeat({"name": "EIC Accelerator 2027", "url": ""}, ["EIC Accelerator"], set()))
check("not a repeat: another programme", not O.is_repeat({"name": "EIC Transition 2027", "url": ""}, ["EIC Accelerator"], set()))
check("new one", not O.is_repeat({"name": "RegTech Awards Luxembourg 2027", "url": ""}, names, urls))

# Reading a page: main text only, links absolute and kept with their label
_html = """<html><body><nav><a href="/en/menu">Menu</a></nav>
<main><h1>Calendar</h1><p>11 December 2026
<a href="/en/events/product-cybersecurity-making-cra-reality">Product Cybersecurity: Making CRA a Reality</a></p>
<a href="#top">Top</a><script>var x = 1;</script></main><footer>Contact</footer></body></html>"""
_t = O.page_text(_html, "https://digital-strategy.ec.europa.eu/en/events")
check("page: link made absolute, label kept",
      "Product Cybersecurity: Making CRA a Reality <https://digital-strategy.ec.europa.eu/en/events/product-cybersecurity-making-cra-reality>" in _t)
check("page: menu, footer and script left out", "Menu" not in _t and "Contact" not in _t and "var x" not in _t)
check("page: in-page anchor not turned into a link", "<https://digital-strategy.ec.europa.eu/en/events#top>" not in _t)

# Assessment: a failed call is tried once more; twice failed → not ok
_calls = []
_orig_once, _orig_sleep = O._assess_once, O.time.sleep
O.time.sleep = lambda s: None
O._assess_once = lambda *a: (_calls.append(1), (None, 0, 0))[1]
_items = [{"name": "Apply AI Summit 2027", "kind": "event", "description": "x"}]
check("assessment failed twice: nothing kept, not ok, two calls",
      O.assess(_items, {"name": "S"}, "k")[3] is False and len(_calls) == 2)
_seq = [None, [{"index": 0, "relevant": True, "kind": "event", "summary": "s",
                "relevance_reason": "r", "startup_eligible": True}]]
O._assess_once = lambda *a: (_seq.pop(0), 5, 7)
_k, _i, _o, _ok = O.assess(_items, {"name": "S"}, "k")
check("assessment second try: kept, tokens of both", _ok and len(_k) == 1 and (_i, _o) == (10, 14))
O._assess_once, O.time.sleep = _orig_once, _orig_sleep

print("All opportunities monitor tests passed." if not failures else f"{len(failures)} failure(s).")
raise SystemExit(1 if failures else 0)
