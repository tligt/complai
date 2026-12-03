"""
deploy/streamlit_umami.py — the Umami tag in Streamlit's own static
index.html (D-175), now with the address cleaned before anything is sent
(D-235, 3 Dec 2026). Run once at image build.

Why the cleaning: the free check keeps its state in its own address
(?step=…&scope=…&site=kompas-it.be&g=…&ws=…&v=…), and Umami records the
address of every page view and event. So the visitor's website, size,
sector, answers, score and visit id reached Umami — against analytics.py's
rule (never an email, a company name or an answer). The app's address can
carry a stop-emails token or an invitation code (with a tester's name).

Umami calls `data-before-send` with each payload before sending it.
recosaUmamiClean keeps only the parameters that say where a visit came from
or which step it is on (ALLOWED and every utm_*), drops the rest and any
#fragment, from the page address and the referrer alike. Our own events'
data is left as it is: analytics.track already sends only the step, the
check and the source.

All three apps share this image. data-domains is Umami's hostname
allowlist: admin.recosa.eu is left off, so the script loads there but sends
nothing.

Idempotent: running it twice changes nothing.
"""

import os

import streamlit

WEBSITE_ID = "de0d5db7-3b2c-4dae-b5e5-9522a7dbfde5"
DOMAINS = "recosa.eu,www.recosa.eu,app.recosa.eu,check.recosa.eu"
ALLOWED = ("src", "ref", "check", "step", "signup", "login")

CLEAN_JS = """<script>
window.recosaUmamiClean = function (type, payload) {
  var ALLOWED = %s;
  function clean(u) {
    if (!u || typeof u !== "string") return u;
    try {
      var rel = u.charAt(0) === "/";
      var x = new URL(u, location.origin), keep = new URLSearchParams();
      x.searchParams.forEach(function (v, k) {
        if (ALLOWED.indexOf(k) >= 0 || k.indexOf("utm_") === 0) keep.append(k, v);
      });
      var q = keep.toString();
      return (rel ? "" : x.origin) + x.pathname + (q ? "?" + q : "");
    } catch (e) {
      return u.split(/[?#]/)[0];
    }
  }
  if (payload && payload.url) payload.url = clean(payload.url);
  if (payload && payload.referrer) payload.referrer = clean(payload.referrer);
  return payload;
};
</script>
""" % ("[" + ",".join(f'"{k}"' for k in ALLOWED) + "]")

TAG = (f'<script defer src="https://cloud.umami.is/script.js" data-website-id="{WEBSITE_ID}" '
       f'data-domains="{DOMAINS}" data-before-send="recosaUmamiClean"></script>\n')


def patch(s: str) -> str:
    if "recosaUmamiClean" in s:
        return s
    return s.replace("</head>", CLEAN_JS + TAG + "</head>", 1)


if __name__ == "__main__":
    path = os.path.join(os.path.dirname(streamlit.__file__), "static", "index.html")
    s = open(path, encoding="utf-8").read()
    s2 = patch(s)
    if s2 != s:
        open(path, "w", encoding="utf-8").write(s2)
    assert s2.count("cloud.umami.is/script.js") == 1, "Umami tag missing or doubled"
    assert s2.index("window.recosaUmamiClean") < s2.index("cloud.umami.is/script.js")
    print("index.html: Umami tag in place, addresses cleaned before sending")
