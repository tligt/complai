"""
RECOSA Regulatory Monitor
Fetches RSS feeds and web pages from authoritative EU regulatory sources,
uses Mistral to summarise and categorise new items, and writes them to
Supabase as pending updates for admin review.

Sources are loaded dynamically from the monitoring_sources table —
no hardcoded URLs. Add/remove/toggle sources from the admin BO.

Run via GitHub Actions cron or manually from the admin BO.
"""

import os
import json
import time
import html as _html
import re
import requests
import xml.etree.ElementTree as ET

from mistral_text import message_text
from datetime import datetime, timezone
from dotenv import load_dotenv

# No-op in GitHub Actions (no .env file there, and real env vars are
# already set via secrets) — only fills in values for local runs.
load_dotenv()

from database import (
    save_regulatory_update,
    load_recent_regulatory_updates,
    log_token_usage,
    load_monitoring_sources,
    start_monitor_run,
    complete_monitor_run,
)
from url_validation import validate_items_urls
from dedup import same_item

# Sentinel UUID for system/monitoring processes (no authenticated user)
SYSTEM_USER_ID = "00000000-0000-0000-0000-000000000000"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; RECOSA-Monitor/1.0; +https://recosa.eu)"
}


# ── RSS parsing ───────────────────────────────────────────────

def parse_rss(url: str, source_config: dict) -> list[dict]:
    """Fetch and parse an RSS feed. Returns list of raw items."""
    try:
        response = requests.get(url, headers=HEADERS, timeout=20)
        response.raise_for_status()
        root = ET.fromstring(response.content)

        ns = {"atom": "http://www.w3.org/2005/Atom"}
        items = root.findall(".//item") or root.findall(".//atom:entry", ns)

        results = []
        filter_kw = [k.lower() for k in (source_config.get("filter_keywords") or [])]

        for item in items[:20]:
            title = (
                _get_text(item, "title") or
                _get_text(item, "atom:title", ns) or ""
            ).strip()

            link = (
                _get_text(item, "link") or
                _get_attr(item, "atom:link", "href", ns) or ""
            ).strip()

            description = (
                _get_text(item, "description") or
                _get_text(item, "summary") or
                _get_text(item, "atom:summary", ns) or ""
            ).strip()

            pub_date = (
                _get_text(item, "pubDate") or
                _get_text(item, "published") or
                _get_text(item, "atom:published", ns) or ""
            ).strip()

            if not title or not link:
                continue

            if filter_kw:
                combined = (title + " " + description).lower()
                if not any(kw in combined for kw in filter_kw):
                    continue

            results.append({
                "title": title,
                "url": link,
                "description": description[:500],
                "published_raw": pub_date,
            })

        return results

    except Exception as e:
        print(f"  Error fetching {url}: {e}")
        return []


# ── HTML scraping ─────────────────────────────────────────────

def parse_scrape(url: str, source_config: dict) -> list[dict]:
    """
    Lightweight scrape of a news page.
    Extracts headlines + links only — Mistral filters for relevance.
    """
    try:
        response = requests.get(url, headers=HEADERS, timeout=20)
        response.raise_for_status()
        # requests falls back to ISO-8859-1 when the header names no charset;
        # the page itself is UTF-8 (APD/GBA's quotes came out garbled).
        if "charset" not in (response.headers.get("content-type") or "").lower():
            response.encoding = response.apparent_encoding or "utf-8"
        html = response.text

        results = []
        link_pattern = re.compile(
            r'<a\s+[^>]*href=["\']([^"\']+)["\'][^>]*>\s*([^<]{20,200})\s*</a>',
            re.IGNORECASE | re.DOTALL
        )

        seen_urls = set()
        base_url = "/".join(url.split("/")[:3])
        # 9 Nov: only links UNDER the listing page's own path are news items
        # (ENISA: /news/<slug>; APD/GBA: /professional/news/2026/…). Before,
        # the first 15 links on the page were taken, and on both sites those
        # are the navigation menu — "Product Security and Certification",
        # "Prior DPIA consultation" reached the review queue as news.
        listing_path = "/" + "/".join(url.split("?")[0].split("#")[0].split("/")[3:]).strip("/")

        for match in link_pattern.finditer(html):
            href = match.group(1).strip()
            title = _html.unescape(re.sub(r'\s+', ' ', match.group(2))).strip()
            if listing_path != "/":
                path = href.split("?")[0].split("#")[0]
                if path.startswith(base_url):
                    path = path[len(base_url):]
                if not path.startswith(listing_path.rstrip("/") + "/"):
                    continue

            if len(title) < 20:
                continue

            skip_patterns = [
                "javascript:", "mailto:", "#", "login", "logout",
                "search", "sitemap", "cookie", "privacy-policy",
                "terms", "contact", "about", "rss"
            ]
            if any(p in href.lower() for p in skip_patterns):
                continue

            if href.startswith("/"):
                href = base_url + href
            elif not href.startswith("http"):
                continue

            if href in seen_urls:
                continue
            seen_urls.add(href)

            if base_url not in href:
                continue

            # The date: a <time datetime="…"> just after the link (ENISA),
            # or one in the URL, /2026/04/22/ (APD/GBA). Without it the
            # freshness checks on the review page had nothing to go on.
            published = ""
            t_match = re.search(r'<time[^>]+datetime=["\'](\d{4}-\d{2}-\d{2})',
                                html[match.end():match.end() + 800])
            u_match = re.search(r'/(20\d{2})/(\d{2})/(\d{2})/', href)
            if t_match:
                published = t_match.group(1)
            elif u_match:
                published = "-".join(u_match.groups())

            results.append({
                "title": title,
                "url": href,
                "description": "",
                "published_raw": published,
            })

            if len(results) >= 15:
                break

        return results

    except Exception as e:
        print(f"  Error scraping {url}: {e}")
        return []


# ── XML helpers ───────────────────────────────────────────────

def _get_text(element, tag, ns=None) -> str:
    try:
        child = element.find(tag, ns) if ns else element.find(tag)
        return (child.text or "").strip() if child is not None else ""
    except Exception:
        return ""


def _get_attr(element, tag, attr, ns=None) -> str:
    try:
        child = element.find(tag, ns) if ns else element.find(tag)
        return child.get(attr, "") if child is not None else ""
    except Exception:
        return ""


MAX_ITEM_AGE_DAYS = 30   # D-225


def too_old(date_str: str, now: datetime | None = None,
            max_days: int = MAX_ITEM_AGE_DAYS) -> bool:
    """Published more than max_days ago. Unreadable or missing: not too old."""
    iso = parse_published_date(date_str)
    if not iso:
        return False
    try:
        d = datetime.fromisoformat(iso)
    except ValueError:
        return False
    if d.tzinfo is None:
        d = d.replace(tzinfo=timezone.utc)
    return ((now or datetime.now(timezone.utc)) - d).days > max_days


def parse_published_date(date_str: str) -> str | None:
    if not date_str:
        return None
    formats = [
        "%a, %d %b %Y %H:%M:%S %z",
        "%a, %d %b %Y %H:%M:%S GMT",
        "%Y-%m-%dT%H:%M:%SZ",
        "%Y-%m-%dT%H:%M:%S%z",
        "%Y-%m-%d",
    ]
    for fmt in formats:
        try:
            return datetime.strptime(date_str.strip(), fmt).isoformat()
        except ValueError:
            continue
    return None


def published_at_for(date_str: str, found: datetime | None = None) -> str | None:
    """The publication date to store: never after the item was found.

    30 Nov: the CNPD (LU) feed gives a workshop's event date as its pubDate,
    so an item found on 28 Nov read "published 15 Dec". A date after
    discovery is not a publication date: stored as unknown (None), and the
    review page falls back on the date found. Compared by day (UTC): CNIL
    stamps its items 12:00 on the day, often after a morning run found them."""
    iso = parse_published_date(date_str)
    if not iso:
        return None
    try:
        d = datetime.fromisoformat(iso)
    except ValueError:
        return None
    if d.tzinfo is None:
        d = d.replace(tzinfo=timezone.utc)
    found = found or datetime.now(timezone.utc)
    later = d.astimezone(timezone.utc).date() > found.astimezone(timezone.utc).date()
    return None if later else iso


# ── Mistral summarisation ─────────────────────────────────────

def summarise_and_categorise(
    items: list[dict],
    source_config: dict,
    api_key: str,
) -> tuple[list[dict], int, int]:
    """
    Use Mistral to summarise and assess relevance of fetched items.
    Returns (enriched_items, input_tokens_total, output_tokens_total).
    """
    if not items or not api_key:
        return [], 0, 0

    results = []
    total_input = 0
    total_output = 0

    for item in items:
        title = item["title"]
        description = item.get("description", "")

        system_prompt = """You are an EU regulatory compliance expert.
Analyse this regulatory news item and return ONLY valid JSON:
{
  "relevant": true/false,
  "title_en": "the title translated into English (the title as given if it is already in English)",
  "summary": "2-3 sentence plain English summary of what this means for EU SMEs",
  "severity": "info|important|urgent",
  "regulations": ["GDPR"|"NIS2"|"EU_AI_ACT"|"EPRIVACY"|"EAA"|"CONSUMER_RIGHTS"],
  "action_required": true/false,
  "action_description": "what SMEs need to do (empty if no action required)",
  "language": "en|fr|nl|de|es|it"
}
relevant: false if this is general news unrelated to compliance obligations.
severity: urgent=immediate action needed, important=awareness required, info=general update.
language: the language of the ORIGINAL source item (title/description you were given),
not the language of your summary, which should always be written in English regardless.
Use 'fr' for French, 'nl' for Dutch/Flemish, 'de' for German, 'es' for Spanish,
'it' for Italian, 'en' for English. If genuinely unclear,
default to 'en'."""

        user_prompt = f"""SOURCE: {source_config['name']}
TITLE: {title}
CONTENT: {description}

Is this relevant to EU SME compliance? Summarise and categorise."""

        try:
            response = requests.post(
                "https://api.mistral.ai/v1/chat/completions",
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": "mistral-large-latest",
                    "temperature": 0.1,
                    # D-174, 13 Nov: mistral-large-latest now reasons before
                    "reasoning_effort": "low",
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                    # answering; it burned the whole 400-token budget on
                    # reasoning for some items (every CCB Advisories item,
                    # every run) and never reached an answer, silently
                    # dropped by this function's own except below. 1200
                    # leaves room for both, confirmed against the two
                    # titles that were failing.
                    "max_tokens": 2000,
                },
                timeout=180,   # D-178: large reasons first (30-100 s); 60/45 s dropped items
            )
            response.raise_for_status()
            _rdata = response.json()
            _usage = _rdata.get("usage", {})
            _input  = _usage.get("prompt_tokens", 0)
            _output = _usage.get("completion_tokens", 0)
            total_input  += _input
            total_output += _output

            raw = message_text(_rdata)
            raw = re.sub(r"```json|```", "", raw).strip()
            match = re.search(r'\{[\s\S]*\}', raw)
            if match:
                raw = match.group(0)

            analysis = json.loads(raw)

            if not analysis.get("relevant", False):
                continue

            regs = list(set(
                (source_config.get("regulations") or []) +
                analysis.get("regulations", [])
            ))

            lang = analysis.get("language", "en")
            # "it": the Garante (IT) as a source, 27 Nov.
            if lang not in ("en", "fr", "nl", "de", "es", "it"):
                lang = "en"

            results.append({
                "source":             source_config["name"],
                "title":              title,
                # D-208: English title for non-English sources (email, app,
                # LinkedIn, Pulse); the original stays in "title".
                "title_en":           ((analysis.get("title_en") or "").strip() or None)
                                      if lang != "en" else None,
                "summary":            analysis.get("summary", description[:300]),
                "url":                item["url"],
                "regulations":        regs,
                "countries":          source_config.get("countries") or ["EU"],
                "severity":           analysis.get("severity", "info"),
                "action_required":    analysis.get("action_required", False),
                "action_description": analysis.get("action_description", ""),
                "language":           lang,
                "published_at":       published_at_for(item.get("published_raw", "")),
                "status":             "pending",
            })

            time.sleep(0.5)

        except Exception as e:
            print(f"  Could not analyse item '{title[:50]}': {e}")
            continue

    return results, total_input, total_output


# ── Cross-source duplicate detection ──────────────────────────
#
# For sources flagged skip_if_covered (e.g. CCB advisories, title-only
# and behind a bot wall): an item is skipped if another source already
# covers it, since the other source's copy has the full text. One-way on
# purpose: a full-text source is never dropped in favour of a title-only one.

_CVE_RE = re.compile(r"CVE-\d{4}-\d{4,7}", re.IGNORECASE)

# Words that describe *any* vulnerability rather than *which* product.
_GENERIC_WORDS = {
    "a", "an", "the", "and", "or", "of", "in", "on", "to", "for", "with", "by",
    "via", "from", "its", "is", "are", "can", "could", "may", "be",
    "warning", "alert", "advisory", "critical", "high", "severe", "new",
    "vulnerability", "vulnerabilities", "flaw", "flaws", "issue", "issues",
    "patch", "patches", "immediately", "update", "updates", "security",
    "fix", "fixes", "released", "published", "multiple", "several",
    "actively", "exploited", "exploit", "exploitation", "exploits",
    "zero-day", "0-day", "remote", "code", "execution", "rce", "arbitrary",
    "unauthenticated", "authenticated", "authentication", "bypass",
    "unauthorized", "unauthorised", "privilege", "escalation", "attacker",
    "attackers", "allowing", "allows", "allow", "enables", "enable",
    "affects", "affecting", "affected", "lead", "leads", "leading",
    "potentially", "full", "compromise", "disclosure", "data", "script",
    "injection", "sql", "xss", "ssrf", "denial-of-service", "dos",
    "buffer", "overflow", "heap-based", "input", "validation", "improper",
    "cvss", "cve", "products", "product", "versions", "version",
    "servers", "server", "platform", "databases", "database", "website",
    "users", "systems", "system", "software",
}


def _dedup_tokens(title: str) -> set[str]:
    """Distinctive words of a title: product and vendor names, mostly."""
    words = re.findall(r"[a-z0-9][a-z0-9\-]*", _CVE_RE.sub(" ", title.lower()))
    return {w.strip("-") for w in words
            if w not in _GENERIC_WORDS and re.search(r"[a-z]", w) and len(w) > 1}


def _published_ts(row: dict) -> datetime | None:
    raw = row.get("published_at") or row.get("detected_at")
    if not raw:
        return None
    try:
        ts = datetime.fromisoformat(str(raw).replace("Z", "+00:00"))
        return ts if ts.tzinfo else ts.replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def find_covering_update(item: dict, source_name: str, recent: list[dict],
                         window_days: int = 14) -> dict | None:
    """Return the existing update that already covers `item`, or None.

    item: a raw feed item (title, description, published_raw).
    recent: recent regulatory_updates rows plus items accepted earlier in
    this run, each with title, summary, source, published_at/detected_at.
    """
    title = item.get("title", "")
    norm_title = " ".join(title.lower().split())
    cves = {c.upper() for c in _CVE_RE.findall(title + " " + item.get("description", ""))}
    tokens = _dedup_tokens(title)
    item_ts = _published_ts({"published_at": parse_published_date(item.get("published_raw", ""))})

    for row in recent:
        # Same source: a repeat is the same title, words in any order
        # (dedup.same_item — the EDPB feed re-lists items reworded).
        if row.get("source") == source_name:
            if same_item(row.get("title"), title):
                return row
            continue

        row_ts = _published_ts(row)
        if item_ts and row_ts and abs((item_ts - row_ts).days) > window_days:
            continue

        row_text = (row.get("title") or "") + " " + (row.get("summary") or "")
        if cves and cves & {c.upper() for c in _CVE_RE.findall(row_text)}:
            return row

        row_tokens = _dedup_tokens(row.get("title") or "")
        shared = tokens & row_tokens
        smaller = min(len(tokens), len(row_tokens))
        if len(shared) >= 2 and smaller and len(shared) >= 0.6 * smaller:
            return row

    return None


# ── Main monitoring run ───────────────────────────────────────

def run_monitoring(triggered_by: str = "cron") -> dict:
    """
    Main entry point. Loads sources from DB, fetches, summarises,
    deduplicates, saves to Supabase. Logs run to monitor_runs.
    Returns summary stats.
    """
    api_key = os.environ.get("MISTRAL_API_KEY", "")
    if not api_key:
        return {"error": "MISTRAL_API_KEY not set", "saved": 0, "skipped": 0}

    print(f"\nRECOSA Regulatory Monitor — {datetime.now().strftime('%Y-%m-%d %H:%M')}")
    print("=" * 60)

    # Start run log
    run_id = start_monitor_run("regulatory", triggered_by=triggered_by)

    # Load sources dynamically from DB
    sources = load_monitoring_sources(monitor_type="regulatory")
    if not sources:
        print("  No active regulatory sources found in DB.")
        if run_id:
            complete_monitor_run(
                run_id, 0, 0, 0, 0, [], {},
                status="completed",
                error_message="No active sources"
            )
        return {"fetched": 0, "saved": 0, "skipped": 0, "errors": []}

    print(f"Loaded {len(sources)} active regulatory sources from DB.")

    # skip_if_covered sources last, so they are checked against everything
    # the full-text sources saved in this same run (stable sort keeps
    # the name order within each group).
    sources.sort(key=lambda s: bool(s.get("skip_if_covered")))

    # Every source is checked against its own recent items (9 Nov: the EDPB
    # feed re-lists items reworded, and both copies reached the queue);
    # skip_if_covered sources are also checked against the other sources.
    recent_updates = load_recent_regulatory_updates(days=45)

    total_fetched  = 0
    total_saved    = 0
    total_skipped  = 0
    total_flagged  = 0
    total_errors   = 0
    total_input_tokens  = 0
    total_output_tokens = 0
    source_stats   = []
    kept_this_run  = []   # skip_if_covered items accepted so far this run

    for source in sources:
        print(f"\nFetching {source['name']}...")
        source_stat = {
            "name":    source["name"],
            "fetched": 0,
            "saved":   0,
            "skipped": 0,
            "flagged": 0,
            "error":   None,
        }

        try:
            # Dispatch to RSS or scraper
            if source.get("fetch_type") == "scrape":
                raw_items = parse_scrape(source["url"], source)
            else:
                raw_items = parse_rss(source["url"], source)

            print(f"  {len(raw_items)} items fetched")
            source_stat["fetched"] = len(raw_items)
            total_fetched += len(raw_items)

            # D-225: older than MAX_ITEM_AGE_DAYS is not news. Before
            # summarising, so it costs no Mistral tokens. CERT-FR's alerts
            # feed lists alerts from 2015 (an update keeps its first date).
            # An item without a readable date is kept, as before.
            fresh = []
            for item in raw_items:
                if too_old(item.get("published_raw", "")):
                    total_skipped += 1
                    source_stat["skipped"] += 1
                    print(f"  ⤷ Too old, skipped: {item['title'][:60]}")
                else:
                    fresh.append(item)
            raw_items = fresh

            # A repeat of this source's own recent items, before summarising
            # so it costs no Mistral tokens.
            if not source.get("skip_if_covered"):
                own = [r for r in recent_updates if r.get("source") == source["name"]]
                kept = []
                for item in raw_items:
                    if any(same_item(r.get("title"), item.get("title")) for r in own + kept):
                        total_skipped += 1
                        source_stat["skipped"] += 1
                        print(f"  ⤷ Repeat skipped: {item['title'][:60]}")
                    else:
                        kept.append(item)
                raw_items = kept

            # Before summarising, so covered items cost no Mistral tokens.
            if source.get("skip_if_covered"):
                kept = []
                for item in raw_items:
                    covering = find_covering_update(
                        item, source["name"], recent_updates + kept_this_run)
                    if covering:
                        total_skipped += 1
                        source_stat["skipped"] += 1
                        print(f"  ⤷ Covered by [{covering.get('source')}] "
                              f"{(covering.get('title') or '')[:50]}: skipped {item['title'][:50]}")
                    else:
                        kept.append(item)
                        kept_this_run.append({
                            "title": item["title"], "summary": "", "source": source["name"],
                            "published_at": published_at_for(item.get("published_raw", "")),
                        })
                raw_items = kept

            if not raw_items:
                source_stats.append(source_stat)
                continue

            enriched, inp, out = summarise_and_categorise(raw_items, source, api_key)
            total_input_tokens  += inp
            total_output_tokens += out
            print(f"  {len(enriched)} relevant items after analysis")

            # ── URL health check before saving ──────────────────
            # Lower risk here than the marketing monitor (links come
            # straight from official RSS <link> tags or direct scraped
            # hrefs, not LLM-reported URLs), but still worth catching
            # malformed relative paths, dead links, or feed errors
            # before they reach the Pulse feed or an email alert.
            valid_items, flagged_items = validate_items_urls(enriched)
            if flagged_items:
                print(f"  ⚠️ {len(flagged_items)} item(s) flagged for URL issues")

            for item in valid_items:
                result = save_regulatory_update(item)
                if result:
                    total_saved += 1
                    source_stat["saved"] += 1
                    # Visible to skip_if_covered sources later in this run
                    recent_updates.append(item)
                    print(f"  ✅ Saved: {item['title'][:60]}")
                else:
                    total_skipped += 1
                    source_stat["skipped"] += 1
                    print(f"  ⤷ Duplicate skipped: {item['title'][:60]}")

            for item in flagged_items:
                item["status"] = "url_flagged"
                result = save_regulatory_update(item)
                if result:
                    total_flagged += 1
                    source_stat["flagged"] += 1
                    print(f"  ⚠️ Saved with URL flag ({item['url_check_reason']}): "
                          f"{item['title'][:60]}")
                else:
                    total_skipped += 1
                    source_stat["skipped"] += 1
                    print(f"  ⤷ Duplicate (flagged): {item['title'][:60]}")

        except Exception as e:
            err_msg = str(e)
            print(f"  ❌ Error processing {source['name']}: {err_msg}")
            source_stat["error"] = err_msg
            total_errors += 1

        source_stats.append(source_stat)

    # Log token usage with sentinel UUID
    if total_input_tokens + total_output_tokens > 0:
        log_token_usage(
            user_id=SYSTEM_USER_ID,
            feature="monitoring_summarise",
            input_tokens=total_input_tokens,
            output_tokens=total_output_tokens,
        )

    token_usage = {
        "input":    total_input_tokens,
        "output":   total_output_tokens,
        "cost_usd": round(
            (total_input_tokens / 1_000_000) * 2.00 +
            (total_output_tokens / 1_000_000) * 6.00,
            6
        ),
    }

    print(f"\n{'='*60}")
    print("MONITORING COMPLETE")
    print(f"Fetched: {total_fetched} | Relevant: {total_saved + total_flagged + total_skipped} | "
          f"New: {total_saved} | Flagged: {total_flagged} | "
          f"Duplicates: {total_skipped} | Errors: {total_errors}")
    print(f"Tokens: {total_input_tokens} in / {total_output_tokens} out — "
          f"${token_usage['cost_usd']:.4f}")

    result = {
        "fetched":  total_fetched,
        "saved":    total_saved,
        "flagged":  total_flagged,
        "skipped":  total_skipped,
        "errors":   total_errors,
        "run_at":   datetime.now(timezone.utc).isoformat(),
    }

    # Complete run log
    if run_id:
        complete_monitor_run(
            run_id,
            total_fetched=total_fetched,
            total_saved=total_saved,
            total_skipped=total_skipped,
            total_errors=total_errors,
            source_stats=source_stats,
            token_usage=token_usage,
            status="completed" if total_errors == 0 else "completed",
        )

    return result


if __name__ == "__main__":
    result = run_monitoring(triggered_by="cron")
    print(json.dumps(result, indent=2))
