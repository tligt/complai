"""
test_streamlit_umami.py — the Umami tag the image build puts in Streamlit's
index.html (D-235).

Run: python test_streamlit_umami.py

The cleaning function itself is JavaScript; it was checked in a browser on
3 Dec against real addresses from Umami (answers, site, visit id, invitation
code, stop token dropped; step, src, ref, utm_* kept). Here: the tag is
added once, after the function it names, with the parameters allowed.
"""

import sys

sys.path.insert(0, "deploy")
import streamlit_umami as U  # noqa: E402

failures = []


def check(name, cond):
    if not cond:
        failures.append(name)


PAGE = "<html><head><title>RECOSA</title></head><body></body></html>"
once = U.patch(PAGE)
twice = U.patch(once)

check("tag added", once.count("cloud.umami.is/script.js") == 1)
check("idempotent", twice == once)
check("function defined before the tag that names it",
      once.index("window.recosaUmamiClean") < once.index("cloud.umami.is/script.js"))
check("tag names the function", 'data-before-send="recosaUmamiClean"' in once)
check("still inside <head>", once.index("cloud.umami.is") < once.index("</head>"))
check("admin left off the domains", "admin.recosa.eu" not in U.DOMAINS)
for k in ("src", "ref", "check", "step"):
    check(f"{k} kept", f'"{k}"' in U.CLEAN_JS)
for k in ("site", "scope", "ws", "code", "stop_emails", '"v"', '"g"', '"q"'):
    check(f"{k} not allowed", f'"{k.strip(chr(34))}"' not in U.CLEAN_JS.split("ALLOWED = ")[1].split(";")[0])

if failures:
    print(f"FAILED ({len(failures)}):")
    for f in failures:
        print(f"  - {f}")
    sys.exit(1)
print("test_streamlit_umami: all passed")
