"""
RECOSA Opportunities Monitor — D-228, 1 Dec 2026.

Weekly. Looks for events, summits, awards, competitions, open calls and
support programmes in AI and compliance/RegTech that RECOSA could attend,
apply to or enter — the kind the Apply AI Summit and AI Boost were, both
missed in 2026.

Same machinery as monitor_marketing.py: the sources are the
monitoring_sources rows with monitor_type = 'opportunities' (back office →
Monitoring → Sources). A "search" source's query runs through the Mistral
search agent; a "scrape" source is a page read directly (its main text with
its links), from which Mistral Large lists the upcoming items — for the
Commission's own events pages, where the search agent often came back empty
(D-228, 1 Dec). Mistral Large then judges relevance per source (one call
per source). Every link is
checked (url_validation); a failing one is saved as url_flagged. Repeats are
skipped by link or by name (dedup.same_item), and anything already closed
is dropped.

Rows go to `opportunities`, reviewed on the back office Monitoring page, tab
"Opportunities". review_queue_email.py adds the ones closing soon to the
owner's daily email.

    python monitor_opportunities.py

Cron: Mondays 06:00 UTC (deploy/crontab), before the daily monitors.
"""

import os
import re
import json
import time
from datetime import date, datetime, timedelta, timezone

import requests
from dotenv import load_dotenv

load_dotenv()

SYSTEM_USER_ID = "00000000-0000-0000-0000-000000000000"
MISTRAL_API_BASE = "https://api.mistral.ai/v1"
DEFAULT_AGENT_ID = "ag_019efe92f08e71a78d70f0f8b9230d29"   # as monitor_marketing.py

KINDS = ("event", "award", "competition", "call", "programme")
OPEN_STATUSES = ("new", "interested", "url_flagged")   # still waiting on a decision
CLOSING_DAYS = 14


# ── Pure parts (test_monitor_opportunities.py) ─────────────────────────────

def parse_day(value) -> date | None:
    """A YYYY-MM-DD (or longer ISO) string → date; anything else → None."""
    if isinstance(value, date):
        return value
    m = re.match(r"\s*(\d{4})-(\d{2})-(\d{2})", str(value or ""))
    if not m:
        return None
    try:
        return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    except ValueError:
        return None


def last_day(item: dict) -> date | None:
    """The last day it is still of use: the deadline when there is one (an
    award's ceremony after its deadline is no use), else its end, else — for
    an event only — its start. A call or programme with only a start date is
    ongoing (AI Factories: "since 2024"), so it has none."""
    keys = ("deadline", "ends_on") + (("starts_on",) if item.get("kind", "event") == "event" else ())
    for k in keys:
        d = parse_day(item.get(k))
        if d:
            return d
    return None


def is_closed(item: dict, today: date) -> bool:
    d = last_day(item)
    return d is not None and d < today


def closing_soon(rows: list[dict], today: date, days: int = CLOSING_DAYS) -> list[dict]:
    """Rows still undecided or marked interested whose last day falls within
    `days` (today included), soonest first."""
    out = []
    for r in rows:
        if r.get("status") not in OPEN_STATUSES:
            continue
        d = last_day(r)
        if d is not None and today <= d <= today + timedelta(days=days):
            out.append(r)
    return sorted(out, key=lambda r: last_day(r))


def clean_url(url) -> str:
    url = (url or "").strip()
    if url in ("N/A", "unknown", "https://example.com") or not url.startswith(("http://", "https://")):
        return ""
    return url


def normalise(raw: list) -> list[dict]:
    """The search agent's items → our fields; unusable ones dropped."""
    out = []
    for a in raw or []:
        if not isinstance(a, dict):
            continue
        name = (a.get("name") or a.get("title") or "").strip()
        if len(name) < 6:
            continue
        kind = (a.get("kind") or "event").strip().lower()
        out.append({
            "name":        name[:500],
            "kind":        kind if kind in KINDS else "event",
            "organiser":   (a.get("organiser") or a.get("organizer") or "").strip()[:300] or None,
            "starts_on":   _iso(parse_day(a.get("starts_on") or a.get("start_date"))),
            "ends_on":     _iso(parse_day(a.get("ends_on") or a.get("end_date"))),
            "deadline":    _iso(parse_day(a.get("deadline"))),
            "location":    (a.get("location") or "").strip()[:200] or None,
            "cost":        (a.get("cost") or "").strip()[:200] or None,
            "url":         clean_url(a.get("url")),
            "description": (a.get("description") or "").strip()[:800],
        })
    return out


def _iso(d: date | None) -> str | None:
    return d.isoformat() if d else None


def _no_years(name: str | None) -> str:
    """The name without its years: "EIC Accelerator 2027" and "EIC
    Accelerator" are the same opportunity (both saved, 1 Dec)."""
    return re.sub(r"\b(?:19|20)\d{2}\b", " ", name or "")


def is_repeat(item: dict, seen_names: list[str], seen_urls: set[str]) -> bool:
    from dedup import same_item
    url = (item.get("url") or "").lower()
    if url and url in seen_urls:
        return True
    name = _no_years(item.get("name"))
    return any(same_item(_no_years(n), name) for n in seen_names)


def _json_array(text: str) -> list:
    try:
        clean = re.sub(r"```json|```", "", text or "").strip()
        m = re.search(r"\[[\s\S]*\]", clean)
        return json.loads(m.group(0)) if m else []
    except Exception:
        return []


# ── Mistral ────────────────────────────────────────────────────────────────

def search(query: str, api_key: str, agent_id: str, today: date) -> list[dict]:
    """One query through the search agent → normalised items. The agent is
    not steady: the same query gave 0 items, then 4 (1 Dec), so an empty
    answer is asked once more."""
    items = _search_once(query, api_key, agent_id, today)
    if not items:
        print("  Nothing usable — asking once more.")
        items = _search_once(query, api_key, agent_id, today)
    return items


def _search_once(query: str, api_key: str, agent_id: str, today: date) -> list[dict]:
    prompt = (
        f"Today is {today.isoformat()}.\n\n{query}\n\n"
        "Find UPCOMING opportunities only: events taking place in the next 9 months, "
        "or awards, competitions, calls and programmes whose application or "
        "registration deadline has not passed. Skip anything already over. "
        "Focus on the EU, Belgium, France and Luxembourg (online events are fine).\n\n"
        "Use the official page of the event or call as the url (the organiser's "
        "site, not a news article about it). If you are not sure of the exact url, "
        "set it to \"\" — a missing url is fine, a guessed one is not.\n\n"
        "Return ONLY a JSON array:\n"
        '[{"name":"...","kind":"event|award|competition|call|programme",'
        '"organiser":"...","starts_on":"YYYY-MM-DD or empty","ends_on":"YYYY-MM-DD or empty",'
        '"deadline":"YYYY-MM-DD application/registration deadline or empty",'
        '"location":"city, country or Online","cost":"free / price / unknown",'
        '"url":"...","description":"2-3 sentences: what it is and who it is for"}]'
    )
    try:
        resp = requests.post(
            f"{MISTRAL_API_BASE}/conversations",
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            json={"agent_id": agent_id, "inputs": prompt},
            timeout=120,
        )
        if not resp.ok:
            print(f"  Conversations API error {resp.status_code}: {resp.text[:300]}")
            return []
        data = resp.json()
        try:
            from database import log_mistral_usage
            log_mistral_usage(data, "opportunities_search")
        except Exception:
            pass
        from monitor_marketing import _extract_text
        text = _extract_text(data)
        items = normalise(_json_array(text))
        if not items:
            print(f"  No items in the answer: {(text or '(empty)')[:300]!r}")
        return items
    except Exception as e:
        print(f"  Search error: {e}")
        return []


PAGE_CHARS = 15000      # a calendar page's main text is 2-6k; the cap guards odd pages
_ITEMS_FORMAT = (
    "Return ONLY a JSON array:\n"
    '[{"name":"...","kind":"event|award|competition|call|programme",'
    '"organiser":"...","starts_on":"YYYY-MM-DD or empty","ends_on":"YYYY-MM-DD or empty",'
    '"deadline":"YYYY-MM-DD application/registration deadline or empty",'
    '"location":"city, country or Online","cost":"free / price / unknown",'
    '"url":"...","description":"2-3 sentences: what it is and who it is for"}]'
)


def page_text(html: str, base_url: str) -> str:
    """A page's main content as text, each link written "label <absolute
    url>" so the model can give an item's own page. Menus, header and footer
    left out."""
    from urllib.parse import urljoin
    from bs4 import BeautifulSoup
    soup = BeautifulSoup(html or "", "html.parser")
    for tag in soup(["script", "style", "nav", "header", "footer", "noscript", "form"]):
        tag.decompose()
    main = soup.find("main") or soup.body or soup
    for a in main.find_all("a"):
        href = (a.get("href") or "").strip()
        label = a.get_text(" ", strip=True)
        if href and not href.startswith(("#", "mailto:", "javascript:")):
            a.replace_with(f"{label} <{urljoin(base_url, href)}>")
    return re.sub(r"\s+", " ", main.get_text(" ", strip=True))[:PAGE_CHARS]


def read_page(source: dict, api_key: str, today: date) -> list[dict]:
    """A "scrape" source: fetch its page, have Mistral Large list the
    upcoming items on it. Tried once more when the answer is unreadable."""
    url = source.get("url") or ""
    try:
        r = requests.get(url, timeout=30,
                         headers={"User-Agent": "Mozilla/5.0 (compatible; RECOSA-monitor)"})
        r.raise_for_status()
    except Exception as e:
        print(f"  Page not read: {e}")
        return []
    text = page_text(r.text, url)
    if len(text) < 200:
        print(f"  Page nearly empty ({len(text)} characters)")
        return []
    from mistral_text import message_text
    prompt = (
        f"Today is {today.isoformat()}. Below is the text of {url}, links written "
        "as \"label <url>\".\n\n"
        "List every event, webinar, summit, award, competition, call or programme on it "
        "that is still UPCOMING or OPEN today — skip past ones. When a date has no "
        "year, work it out from today and the page (a date already passed this year "
        "without a year is next year only if the page says so; otherwise it is past). "
        "Use the item's own link from the page as url (not the page itself unless "
        "there is none). Do not invent anything that is not on the page; return [] "
        "if nothing is upcoming.\n\n"
        f"{_ITEMS_FORMAT}\n\nPAGE:\n{text}"
    )
    for attempt in (1, 2):
        try:
            resp = requests.post(
                f"{MISTRAL_API_BASE}/chat/completions",
                headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
                json={"model": "mistral-large-latest", "temperature": 0.1,
                      "reasoning_effort": "low",
                      "messages": [{"role": "user", "content": prompt}],
                      "max_tokens": 6000},
                timeout=180,
            )
            resp.raise_for_status()
            data = resp.json()
            try:
                from database import log_mistral_usage
                log_mistral_usage(data, "opportunities_page")
            except Exception:
                pass
            raw = message_text(data)
            clean = re.sub(r"```json|```", "", raw or "").strip()
            if re.search(r"\[[\s\S]*\]", clean):
                return normalise(_json_array(raw))
            print(f"  Page answer unreadable: {(raw or '(empty)')[:200]!r}")
        except Exception as e:
            print(f"  Page reading failed: {e}")
        if attempt == 1:
            time.sleep(5)
    return []


def assess(items: list[dict], source: dict, api_key: str) -> tuple[list[dict], int, int, bool]:
    """One Mistral Large call for a source's items: which are worth RECOSA's
    time, with a short summary and why. Returns (kept items, in, out, ok).
    A failed or unreadable call is tried once more (a 520 lost a source's six
    items on production's first run, 1 Dec); ok is False if both failed."""
    if not items:
        return [], 0, 0, True
    t_in = t_out = 0
    for attempt in (1, 2):
        verdicts, i, o = _assess_once(items, source, api_key)
        t_in += i; t_out += o
        if verdicts is not None:
            break
        if attempt == 1:
            print("  Trying the assessment once more.")
            time.sleep(5)
    else:
        return [], t_in, t_out, False
    kept = _apply_verdicts(items, verdicts)
    print(f"  Assessment: {len(kept)} of {len(items)} worth a look")
    return kept, t_in, t_out, True


def _assess_once(items: list[dict], source: dict, api_key: str) -> tuple[list | None, int, int]:
    """(verdicts, or None when the call failed or was unreadable; in; out)."""
    from mistral_text import message_text
    listing = "\n".join(
        f"{i}. {it['name']} ({it['kind']}) — organiser: {it.get('organiser') or '?'}; "
        f"dates: {it.get('starts_on') or '?'}–{it.get('ends_on') or '?'}; "
        f"deadline: {it.get('deadline') or '?'}; where: {it.get('location') or '?'}\n"
        f"   {it.get('description') or ''}"
        for i, it in enumerate(items)
    )
    system = (
        "You screen opportunities for RECOSA, a Belgian startup selling an EU regulatory "
        "compliance SaaS (GDPR, NIS2, EU AI Act) to SMEs in Belgium, France and Luxembourg, "
        "with AI features. Opportunities worth its time: AI or compliance/RegTech/privacy/"
        "cybersecurity events where it can learn, meet SME buyers, partners or investors, "
        "or exhibit; awards and competitions it could enter; calls, grants, compute access "
        "or programmes open to an early-stage startup or SME.\n"
        "Not worth it: events for large enterprises only, academic-only calls, calls for "
        "public bodies or consortia only, non-EU events without online access, generic "
        "tech events with no AI/compliance angle, training courses and certifications, "
        "academic or scientific conferences and symposia (calls for papers, IEEE, ACM, "
        "EAI, Springer proceedings), programmes for unrelated sectors (health, defence, "
        "agriculture), policy documents, strategies and consultations.\n\n"
        "Return ONLY a JSON array, one object per item, same order:\n"
        '[{"index":0,"relevant":true,"kind":"event|award|competition|call|programme",'
        '"summary":"2 sentences in English: what, when, for whom",'
        '"relevance_reason":"one sentence: why RECOSA should care",'
        '"startup_eligible":true|false|null}]'
    )
    try:
        resp = requests.post(
            f"{MISTRAL_API_BASE}/chat/completions",
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            json={
                "model": "mistral-large-latest",
                "temperature": 0.1,
                "reasoning_effort": "low",        # D-174
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": f"SOURCE: {source['name']}\n\n{listing}"},
                ],
                "max_tokens": 6000,
            },
            timeout=180,                          # D-178
        )
        resp.raise_for_status()
        data = resp.json()
        usage = data.get("usage", {})
        i, o = usage.get("prompt_tokens", 0), usage.get("completion_tokens", 0)
        text = message_text(data)
        verdicts = _json_array(text)
        if not verdicts:
            print(f"  Assessment unreadable: {(text or '(empty)')[:300]!r}")
            return None, i, o
        return verdicts, i, o
    except Exception as e:
        print(f"  Assessment failed: {e}")
        return None, 0, 0


def _apply_verdicts(items: list[dict], verdicts: list) -> list[dict]:
    kept = []
    for v in verdicts:
        if not isinstance(v, dict) or not v.get("relevant"):
            continue
        try:
            it = dict(items[int(v.get("index"))])
        except (TypeError, ValueError, IndexError):
            continue
        kind = (v.get("kind") or it["kind"]).lower()
        elig = v.get("startup_eligible")
        it.update({
            "kind":             kind if kind in KINDS else it["kind"],
            "summary":          (v.get("summary") or it.get("description") or "")[:1000],
            "relevance_reason": (v.get("relevance_reason") or "")[:500],
            "startup_eligible": elig if isinstance(elig, bool) else None,
        })
        kept.append(it)
    return kept


# ── Saving ─────────────────────────────────────────────────────────────────

ROW_FIELDS = ("name", "kind", "organiser", "starts_on", "ends_on", "deadline", "location",
              "cost", "url", "summary", "relevance_reason", "startup_eligible", "source",
              "status", "url_check_reason")


def save(admin, item: dict) -> bool:
    row = {k: item.get(k) for k in ROW_FIELDS}
    row["url"] = row["url"] or None
    try:
        admin.table("opportunities").insert(row).execute()
        return True
    except Exception as e:
        if "duplicate" in str(e).lower() or "unique" in str(e).lower():
            return False
        print(f"  Could not save '{item['name'][:60]}': {e}")
        return False


# ── Main ───────────────────────────────────────────────────────────────────

def run_opportunities_monitoring(triggered_by: str = "cron") -> dict:
    from database import (get_supabase_admin, load_monitoring_sources, log_token_usage,
                          start_monitor_run, complete_monitor_run)
    from url_validation import validate_items_urls

    api_key = os.environ.get("MISTRAL_API_KEY", "")
    agent_id = os.environ.get("MISTRAL_AGENT_ID", DEFAULT_AGENT_ID)
    if not api_key:
        return {"error": "MISTRAL_API_KEY not set", "saved": 0, "skipped": 0}

    today = datetime.now(timezone.utc).date()
    print(f"\nRECOSA Opportunities Monitor — {datetime.now().strftime('%Y-%m-%d %H:%M')}")
    print("=" * 60)

    admin = get_supabase_admin()
    run_id = start_monitor_run("opportunities", triggered_by=triggered_by)
    sources = [s for s in load_monitoring_sources(monitor_type="opportunities")
               if (s.get("fetch_type") == "search" and s.get("query"))
               or (s.get("fetch_type") == "scrape" and s.get("url"))]
    if not sources:
        print("  No active opportunities sources.")
        if run_id:
            complete_monitor_run(run_id, 0, 0, 0, 0, [], {}, status="completed",
                                 error_message="No active sources")
        return {"fetched": 0, "saved": 0, "skipped": 0, "errors": 0}

    # Everything already known (any status, dismissed included), so a
    # dismissed event never comes back.
    seen_names, seen_urls = [], set()
    try:
        for r in admin.table("opportunities").select("name, url").execute().data or []:
            seen_names.append(r.get("name") or "")
            if r.get("url"):
                seen_urls.add(r["url"].lower())
    except Exception as e:
        print(f"  Could not load known opportunities: {e}")

    fetched = saved = skipped = errors = flagged_total = 0
    t_in = t_out = 0
    stats = []
    for source in sources:
        print(f"\n[{source.get('category', '')}] {source['name']}...")
        stat = {"name": source["name"], "fetched": 0, "saved": 0, "skipped": 0,
                "flagged": 0, "error": None}
        try:
            if source.get("fetch_type") == "scrape":
                items = read_page(source, api_key, today)
            else:
                items = search(source["query"], api_key, agent_id, today)
            stat["fetched"] = len(items); fetched += len(items)
            print(f"  {len(items)} found")
            fresh = []
            for it in items:
                if is_closed(it, today):
                    print(f"  ⤷ Closed: {it['name'][:60]}")
                    continue                       # counted as not relevant
                fresh_names = [f["name"] for f in fresh]
                fresh_urls = {f["url"].lower() for f in fresh if f["url"]}
                if is_repeat(it, seen_names + fresh_names, seen_urls | fresh_urls):
                    stat["skipped"] += 1; skipped += 1
                    print(f"  ⤷ Known: {it['name'][:60]}")
                    continue
                fresh.append(it)
            kept, i, o, ok = assess(fresh, source, api_key)
            t_in += i; t_out += o
            if ok:
                # Only once judged: a source whose assessment failed must not
                # block the same items found by a later source (1 Dec).
                for it in fresh:
                    seen_names.append(it["name"])
                    if it["url"]:
                        seen_urls.add(it["url"].lower())
            else:
                stat["error"] = "assessment failed twice"; errors += 1
            for it in kept:
                it["source"] = source["name"]
            valid, flagged = validate_items_urls(kept) if kept else ([], [])
            for it in valid:
                it["status"] = "new"
            for it in flagged:
                it["status"] = "url_flagged"
            for it in valid + flagged:
                if save(admin, it):
                    if it["status"] == "url_flagged":
                        stat["flagged"] += 1; flagged_total += 1
                        print(f"  ⚠️ Saved, link to check: {it['name'][:60]}")
                    else:
                        stat["saved"] += 1; saved += 1
                        print(f"  ✅ {it['name'][:60]}")
                else:
                    stat["skipped"] += 1; skipped += 1
        except Exception as e:
            print(f"  ❌ Error: {e}")
            stat["error"] = str(e); errors += 1
        stats.append(stat)
        time.sleep(2)

    if t_in + t_out:
        log_token_usage(user_id=SYSTEM_USER_ID, feature="opportunities_monitor_assess",
                        input_tokens=t_in, output_tokens=t_out)
    usage = {"input": t_in, "output": t_out,
             "cost_usd": round(t_in / 1e6 * 2.00 + t_out / 1e6 * 6.00, 6)}
    print(f"\n{'=' * 60}\nDONE — Fetched: {fetched} | New: {saved} | Flagged: {flagged_total} "
          f"| Known: {skipped} | Errors: {errors}")
    if run_id:
        complete_monitor_run(run_id, fetched, saved, skipped, errors, stats, usage,
                             status="completed")
    return {"fetched": fetched, "saved": saved, "flagged": flagged_total,
            "skipped": skipped, "errors": errors}


if __name__ == "__main__":
    print(json.dumps(run_opportunities_monitoring(triggered_by="cron"), indent=2))
