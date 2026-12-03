"""
test_url_validation.py — homepage links are flagged, article links are not (D-232)

Run: python test_url_validation.py

The case that reached the queue unflagged on 3 Dec 2026: a real story whose
link was https://www.politico.eu/ — the site's front page. It loads, so the
reachability check passed it. No network here: a homepage is flagged before
any request, and article links are only run through is_homepage_url.
"""

import sys

import url_validation as V

failures = []


def check(name, cond):
    if not cond:
        failures.append(name)


HOMEPAGES = [
    "https://www.politico.eu/",
    "https://www.politico.eu",
    "https://www.afp.com/fr",
    "https://www.afp.com/en/",
    "https://www.lesoir.be/fr-be",
    "https://example.com/index.html",
    "https://example.com/home",
    "https://example.com/#latest",
]
ARTICLES = [
    "https://www.politico.eu/article/france-germany-push-stricter-enforcement-eu-ai-act-compliance-concerns/",
    "https://apnews.com/article/france-plasma-blood-bank-cyberattack-temperature-fridge-12b80bcf93b8404264209e519c204919",
    "https://www.euronews.com/my-europe/2026/05/19/not-without-my-consent-how-europe-plans-to-ban-non-consensual-nudifier-apps",
    "https://heise.de/-11216984",
    "https://jimber.io/blog/nis2-supply-chain-security-obligations/",
    "https://example.com/?p=123",
    "https://example.com/news",
]

for u in HOMEPAGES:
    check(f"homepage flagged: {u}", V.is_homepage_url(u))
for u in ARTICLES:
    check(f"article not flagged: {u}", not V.is_homepage_url(u))

r = V.check_url_reachable("https://www.politico.eu/")
check("the Politico homepage fails with its own reason",
      r == {"ok": False, "status": None, "reason": "homepage_not_article"})

valid, flagged = V.validate_items_urls([{"title": "deepfake ban", "url": "https://www.politico.eu/"}])
check("a homepage item lands in flagged", valid == [] and len(flagged) == 1)
check("and carries the reason the admin page shows",
      flagged[0]["url_check_reason"] == "homepage_not_article")

if failures:
    print(f"FAILED ({len(failures)}):")
    for f in failures:
        print(f"  - {f}")
    sys.exit(1)
print("test_url_validation: all passed")
