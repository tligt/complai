"""
RECOSA Marketing Monitor
Uses a persistent Mistral Agent with Premium Search (web_search_premium)
to find recent EU compliance news via the Conversations API.

Agent pre-created in Mistral Studio: ag_019efe92f08e71a78d70f0f8b9230d29
Set MISTRAL_AGENT_ID in Streamlit Cloud and GitHub Actions secrets.

Sources/queries loaded dynamically from monitoring_sources table
where monitor_type = 'marketing'.
"""

import os
import re
import json
import time
import requests
from datetime import datetime, timezone
from dotenv import load_dotenv

from mistral_text import message_text

# No-op in GitHub Actions (no .env file there, and real env vars are
# already set via secrets) — only fills in values for local runs.
load_dotenv()

from database import (
    save_marketing_update,
    log_token_usage,
    load_monitoring_sources,
    start_monitor_run,
    complete_monitor_run,
)
from url_validation import validate_items_urls
from dedup import covering_regulatory, same_item

SYSTEM_USER_ID = "00000000-0000-0000-0000-000000000000"
MISTRAL_API_BASE = "https://api.mistral.ai/v1"
DEFAULT_AGENT_ID = "ag_019efe92f08e71a78d70f0f8b9230d29"


# ── Mistral agent search ──────────────────────────────────────

def search_news_with_agent(query: str, api_key: str, agent_id: str) -> list[dict]:
    """
    Use the persistent RECOSA-NewsSearch Mistral agent with Premium Search
    to find recent news articles matching the query.
    """
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type":  "application/json",
    }

    prompt = (
        f"{query}\n\n"
        f"Search for the most recent news articles about this topic from the past 48 hours. "
        f"Focus on EU, Belgium, and France.\n\n"
        f"SOURCE QUALITY GUIDANCE:\n"
        f"- When possible, prefer articles from the original publishing outlet "
        f"(e.g. Le Monde, Le Soir, De Tijd, La Libre, national/EU official press "
        f"pages) over wire service syndication pages (e.g. AFP, Reuters "
        f"newsroom, AP newsroom), since wire service pages are often "
        f"unreadable, paywalled, or just the homepage even when the URL loads.\n"
        f"- Still include the story even if you can only find it via a wire "
        f"service or aren't fully confident in the exact URL — accuracy of "
        f"the title/summary/date matters more than having a perfect link. "
        f"In that case, set \"url\" to an empty string \"\" rather than "
        f"guessing at a URL or using a domain's homepage as a placeholder. "
        f"A missing URL is fine; a wrong or guessed URL is not.\n\n"
        f"For each article, provide your best information even if some fields "
        f"are uncertain — always return the article rather than skipping it.\n\n"
        f"Return results as a JSON array:\n"
        f'[{{"title":"...","url":"...","description":"...","published_date":"YYYY-MM-DD"}}]'
    )

    try:
        resp = requests.post(
            f"{MISTRAL_API_BASE}/conversations",
            headers=headers,
            json={
                "agent_id": agent_id,
                "inputs":   prompt,
            },
            timeout=90,
        )

        if not resp.ok:
            print(f"  Conversations API error {resp.status_code}: {resp.text[:300]}")
            return []

        data = resp.json()
        try:
            from database import log_mistral_usage
            log_mistral_usage(data, "marketing_search")
        except Exception:
            pass

        # Debug: print top-level keys to understand response structure
        print(f"  Response keys: {list(data.keys())}")

        # Extract text content — try all known response structures
        raw_text = _extract_text(data)

        if not raw_text:
            print(f"  No text extracted — full response:")
            print(f"  {json.dumps(data, indent=2)[:1000]}")
            return []

        print(f"  Raw response preview: {raw_text[:200]}")

        # Try JSON first, then markdown
        items = _parse_json_array(raw_text)
        if items:
            print(f"  Parsed {len(items)} items from JSON")
            return _normalise_items(items)

        items = _parse_markdown_response(raw_text)
        print(f"  Parsed {len(items)} items from markdown")
        return items

    except Exception as e:
        print(f"  Agent search error for '{query}': {e}")
        return []


def _extract_text(data: dict) -> str:
    """
    Extract plain text from Mistral Conversations API response.
    Confirmed structure: outputs[] → type=message.output → content (string)
    """
    for output in data.get("outputs", []):
        if output.get("type") == "message.output":
            content = output.get("content", "")
            if isinstance(content, str) and content.strip():
                return content.strip()
            # Sometimes content is a list of chunks
            if isinstance(content, list):
                text = ""
                for chunk in content:
                    if isinstance(chunk, dict) and chunk.get("type") == "text":
                        text += chunk.get("text", "")
                if text.strip():
                    return text.strip()
    return ""


def _parse_json_array(text: str) -> list:
    try:
        clean = re.sub(r"```json|```", "", text).strip()
        match = re.search(r'\[[\s\S]*\]', clean)
        if match:
            return json.loads(match.group(0))
    except Exception:
        pass
    return []


def _parse_markdown_response(text: str) -> list[dict]:
    """Parse markdown-formatted news into structured items."""
    items    = []
    sections = re.split(r'\n(?=###\s|\*\*\d+\.|\d+\.\s+\*\*|\d+\.\s+\[)', text)

    for section in sections:
        if not section.strip() or len(section.strip()) < 30:
            continue

        # Title
        title_match = (
            re.search(r'###\s+\*?\*?(.+?)\*?\*?(?:\n|$)', section) or
            re.search(r'\*\*\d+\.\s+(.+?)\*\*', section) or
            re.search(r'^\d+\.\s+\*?\*?(.+?)\*?\*?(?:\n|$)', section, re.MULTILINE) or
            re.search(r'^\d+\.\s+\[(.+?)\]', section, re.MULTILINE)
        )
        if not title_match:
            continue

        title = re.sub(r'\*+', '', title_match.group(1)).strip()
        if len(title) < 10:
            continue

        # URL
        url_match = re.search(r'\[([^\]]+)\]\((https?://[^\)]+)\)', section)
        url = url_match.group(2).strip() if url_match else ""

        # Description
        clean = re.sub(r'###.+\n', '', section)
        clean = re.sub(r'\*\*[^*]+\*\*[:\s]*', '', clean)
        clean = re.sub(r'\[([^\]]+)\]\([^\)]+\)', r'\1', clean)
        clean = re.sub(r'\*+', '', clean)
        clean = re.sub(r'\s+', ' ', clean).strip()
        desc  = clean[:400]

        # Date
        date_match = re.search(
            r'(January|February|March|April|May|June|July|August|'
            r'September|October|November|December)\s+(\d{1,2}),?\s+(\d{4})',
            section
        )
        pub_date = ""
        if date_match:
            month_map = {
                "January":"01","February":"02","March":"03","April":"04",
                "May":"05","June":"06","July":"07","August":"08",
                "September":"09","October":"10","November":"11","December":"12"
            }
            pub_date = (
                f"{date_match.group(3)}-"
                f"{month_map[date_match.group(1)]}-"
                f"{date_match.group(2).zfill(2)}"
            )

        if title and desc:
            items.append({
                "title":         title,
                "url":           url,
                "description":   desc,
                "published_raw": pub_date,
            })

    return items


def _normalise_items(raw: list) -> list[dict]:
    results = []
    for a in raw:
        title = (a.get("title") or "").strip()
        url   = (a.get("url") or "").strip()
        desc  = (a.get("description") or "").strip()
        pub   = (a.get("published_date") or a.get("published_raw") or "").strip()
        if not title or len(title) < 10:
            continue
        if url in ("", "N/A", "unknown", "https://example.com"):
            url = ""
        # Reject anything that isn't an actual absolute link — e.g. an
        # internal citation token the search agent sometimes returns
        # instead of a real URL (observed: "news-afp-20260915-5e6feb42").
        # Saving that as-is renders as a same-origin relative link in the
        # BO, which just navigates back into the admin app itself.
        elif not url.startswith(("http://", "https://")):
            url = ""
        results.append({
            "title":         title,
            "url":           url,
            "description":   desc[:500],
            "published_raw": pub,
        })
    return results


# ── Mistral relevance + summary ───────────────────────────────

def _regulatory_list(regulatory: list[dict]) -> str:
    """The recent regulatory items, numbered from 1, for the analysis prompt."""
    return "\n".join(f"{i}. {r.get('title') or ''} [{r.get('source') or ''}]"
                     for i, r in enumerate(regulatory, 1))


def analyse_for_marketing(
    items: list[dict],
    source_config: dict,
    api_key: str,
    regulatory: list[dict] | None = None,
) -> tuple[list[dict], int, int]:
    """`regulatory`: recent regulatory items (id, title, source). A find that
    is the same story as one of them is saved with covered_by set (D-233),
    still for review, so it is not published to the Pulse a second time."""
    regulatory = regulatory or []
    if not items or not api_key:
        return [], 0, 0

    results      = []
    total_input  = 0
    total_output = 0

    for item in items:
        title = item["title"]
        desc  = item.get("description", "")

        system_prompt = (
            "You are a content strategist for RECOSA, an EU regulatory compliance SaaS "
            "helping SMEs in Belgium and France comply with GDPR, NIS2, and the EU AI Act.\n\n"
            "Return ONLY valid JSON:\n"
            "{\n"
            '  "relevant": true/false,\n'
            '  "relevance_reason": "one sentence",\n'
            '  "summary": "2-3 sentence summary for EU compliance professionals",\n'
            '  "severity": "info|important|urgent",\n'
            '  "content_angle": "enforcement|policy|guidance|market|tech|other",\n'
            '  "language": "en|fr|nl",\n'
            '  "covered_by": null\n'
            "}\n\n"
            "relevant: true if useful for understanding the EU compliance landscape, "
            "competitor intelligence, or LinkedIn content for SME compliance officers.\n"
            "relevant: false for generic tech, US-only news, sports, or entertainment.\n\n"
            "language: the language of the ORIGINAL source article/title/content you "
            "were given (not the language of your summary, which should always be "
            "written in English regardless). Use 'fr' for French, 'nl' for Dutch/Flemish, "
            "'de' for German, 'es' for Spanish, 'en' for English. If genuinely unclear, "
            "default to 'en'.\n\n"
            "covered_by: RECOSA's regulatory feed already publishes official news. "
            "If the article reports the same event or decision as one of the numbered "
            "REGULATORY ITEMS you are given (even under a different headline or from "
            "another outlet), give that item's number; otherwise null. Same topic is "
            "not enough: it must be the same news."
        )

        user_prompt = (
            f"SOURCE: {source_config['name']} ({source_config.get('category', '')})\n"
            f"QUERY: {source_config.get('query', '')}\n"
            f"TITLE: {title}\n"
            f"CONTENT: {desc}\n\n"
            + (f"REGULATORY ITEMS:\n{_regulatory_list(regulatory)}\n\n" if regulatory else "")
            + "Is this relevant for RECOSA?"
        )

        try:
            resp = requests.post(
                f"{MISTRAL_API_BASE}/chat/completions",
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type":  "application/json",
                },
                json={
                    "model":       "mistral-large-latest",
                    "temperature": 0.1,
                    "reasoning_effort": "low",   # D-174, same fix as monitor.py
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user",   "content": user_prompt},
                    ],
                    "max_tokens": 1200,
                },
                timeout=180,   # D-178: large reasons first (30-100 s); 60/45 s dropped items
            )
            resp.raise_for_status()
            _rdata   = resp.json()
            _usage   = _rdata.get("usage", {})
            total_input  += _usage.get("prompt_tokens", 0)
            total_output += _usage.get("completion_tokens", 0)

            raw = message_text(_rdata)
            raw = re.sub(r"```json|```", "", raw).strip()
            m   = re.search(r'\{[\s\S]*\}', raw)
            if m:
                raw = m.group(0)

            analysis = json.loads(raw)
            if not analysis.get("relevant", False):
                continue

            lang = analysis.get("language", "en")
            if lang not in ("en", "fr", "nl", "de", "es"):
                lang = "en"

            covering = covering_regulatory(title, analysis.get("covered_by"), regulatory)
            results.append({
                "covered_by":       covering["id"] if covering else None,
                "source":           source_config["name"],
                "category":         source_config.get("category", ""),
                "title":            title,
                "summary":          analysis.get("summary", desc[:300]),
                "url":              item.get("url", ""),
                "severity":         analysis.get("severity", "info"),
                "relevance_reason": analysis.get("relevance_reason", ""),
                "language":         lang,
                "published_at":     _parse_date(item.get("published_raw", "")),
                "status":           "pending",
            })

            time.sleep(0.3)

        except Exception as e:
            print(f"  Could not analyse '{title[:50]}': {e}")
            continue

    return results, total_input, total_output


def _parse_date(date_str: str) -> str | None:
    if not date_str:
        return None
    formats = [
        "%Y-%m-%d", "%a, %d %b %Y %H:%M:%S %z",
        "%a, %d %b %Y %H:%M:%S GMT",
        "%Y-%m-%dT%H:%M:%SZ", "%Y-%m-%dT%H:%M:%S%z",
    ]
    for fmt in formats:
        try:
            d = datetime.strptime(date_str.strip(), fmt)
        except ValueError:
            continue
        # Never after discovery (30 Nov, as monitor.published_at_for): an
        # event's date is not a publication date.
        aware = d if d.tzinfo else d.replace(tzinfo=timezone.utc)
        later = aware.astimezone(timezone.utc).date() > datetime.now(timezone.utc).date()
        return None if later else d.isoformat()
    return None


# ── Main ──────────────────────────────────────────────────────

def run_marketing_monitoring(triggered_by: str = "cron") -> dict:
    api_key  = os.environ.get("MISTRAL_API_KEY", "")
    agent_id = os.environ.get("MISTRAL_AGENT_ID", DEFAULT_AGENT_ID)

    if not api_key:
        return {"error": "MISTRAL_API_KEY not set", "saved": 0, "skipped": 0}

    print(f"\nRECOSA Marketing Monitor — {datetime.now().strftime('%Y-%m-%d %H:%M')}")
    print(f"Agent: {agent_id}")
    print("=" * 60)

    run_id  = start_monitor_run("marketing", triggered_by=triggered_by)
    sources = load_monitoring_sources(monitor_type="marketing")

    if not sources:
        print("  No active marketing sources found.")
        if run_id:
            complete_monitor_run(run_id, 0, 0, 0, 0, [], {},
                                 status="completed",
                                 error_message="No active sources")
        return {"fetched": 0, "saved": 0, "skipped": 0, "errors": 0}

    print(f"Loaded {len(sources)} active marketing sources.")

    # Recent titles per source (any status), so a story the search finds
    # again, reworded, is skipped before it is analysed (9 Nov, dedup.py).
    recent_titles: dict[str, list[str]] = {}
    try:
        from datetime import timedelta as _td
        from database import get_supabase_admin as _adm
        _since = (datetime.now(timezone.utc) - _td(days=45)).isoformat()
        for r in _adm().table("marketing_updates").select("title, source")                 .gte("created_at", _since).execute().data or []:
            recent_titles.setdefault(r.get("source") or "", []).append(r.get("title") or "")
    except Exception as e:
        print(f"  Could not load recent marketing titles: {e}")

    # D-233: recent regulatory items, so a story already in that feed is
    # flagged (covered_by) rather than published to the Pulse twice.
    regulatory: list[dict] = []
    try:
        _since = (datetime.now(timezone.utc) - _td(days=21)).isoformat()
        regulatory = (_adm().table("regulatory_updates").select("id, title, source")
                      .gte("detected_at", _since).neq("status", "rejected")
                      .order("detected_at", desc=True).limit(150).execute().data or [])
        print(f"Compared with {len(regulatory)} recent regulatory items.")
    except Exception as e:
        print(f"  Could not load recent regulatory items: {e}")

    total_fetched = total_saved = total_skipped = total_errors = 0
    total_flagged = 0
    total_in = total_out = 0
    source_stats = []

    for source in sources:
        print(f"\n[{source.get('category','')}] {source['name']}...")
        stat = {"name": source["name"], "fetched": 0, "saved": 0, "skipped": 0,
                 "flagged": 0, "error": None}

        try:
            if source.get("fetch_type") != "search":
                print("  Non-search source skipped.")
                source_stats.append(stat)
                continue

            query = source.get("query", "")
            if not query:
                print("  No query — skipping.")
                source_stats.append(stat)
                continue

            raw_items = search_news_with_agent(query, api_key, agent_id)
            print(f"  {len(raw_items)} articles found")
            stat["fetched"]  = len(raw_items)
            total_fetched   += len(raw_items)

            seen = recent_titles.setdefault(source["name"], [])
            fresh = []
            for it in raw_items:
                if any(same_item(s, it.get("title")) for s in seen):
                    total_skipped += 1; stat["skipped"] += 1
                    print(f"  ⤷ Repeat skipped: {(it.get('title') or '')[:60]}")
                else:
                    fresh.append(it)
                    seen.append(it.get("title") or "")
            raw_items = fresh

            if not raw_items:
                source_stats.append(stat)
                continue

            enriched, inp, out = analyse_for_marketing(raw_items, source, api_key, regulatory)
            total_in  += inp
            total_out += out
            print(f"  {len(enriched)} relevant after analysis")

            # ── URL health check before saving ──────────────────
            # Splits into items with a working, non-blocklisted URL vs
            # items whose URL is broken, unreachable, or on the known
            # unreliable-domain list (e.g. AFP). Flagged items are still
            # saved — visible in the approval queue with a warning —
            # rather than silently dropped, so nothing found by the
            # monitor gets lost, but a broken/bad link never reaches a
            # live Pulse card or alert without a human decision first.
            valid_items, flagged_items = validate_items_urls(enriched)
            if flagged_items:
                print(f"  ⚠️ {len(flagged_items)} item(s) flagged for URL issues")

            for item in valid_items:
                result = save_marketing_update(item)
                if result:
                    total_saved += 1; stat["saved"] += 1
                    print(f"  ✅ {item['title'][:60]}"
                          + ("  (already in the regulatory feed)" if item.get("covered_by") else ""))
                else:
                    total_skipped += 1; stat["skipped"] += 1
                    print(f"  ⤷ Duplicate: {item['title'][:60]}")

            for item in flagged_items:
                item["status"] = "url_flagged"
                result = save_marketing_update(item)
                if result:
                    total_flagged += 1; stat["flagged"] += 1
                    print(f"  ⚠️ Saved with URL flag ({item['url_check_reason']}): "
                          f"{item['title'][:60]}")
                else:
                    total_skipped += 1; stat["skipped"] += 1
                    print(f"  ⤷ Duplicate (flagged): {item['title'][:60]}")

        except Exception as e:
            print(f"  ❌ Error: {e}")
            stat["error"] = str(e)
            total_errors += 1

        source_stats.append(stat)
        time.sleep(2)

    if total_in + total_out > 0:
        log_token_usage(
            user_id=SYSTEM_USER_ID,
            feature="marketing_monitor_analyse",
            input_tokens=total_in,
            output_tokens=total_out,
        )

    token_usage = {
        "input": total_in, "output": total_out,
        "cost_usd": round((total_in/1_000_000)*2.00 + (total_out/1_000_000)*6.00, 6),
    }

    print(f"\n{'='*60}")
    print(f"DONE — Fetched: {total_fetched} | New: {total_saved} | "
          f"Flagged: {total_flagged} | Duplicates: {total_skipped} | "
          f"Errors: {total_errors}")

    if run_id:
        complete_monitor_run(
            run_id, total_fetched, total_saved, total_skipped,
            total_errors, source_stats, token_usage, status="completed",
        )

    return {
        "fetched": total_fetched, "saved": total_saved,
        "flagged": total_flagged, "skipped": total_skipped,
        "errors": total_errors,
        "run_at": datetime.now(timezone.utc).isoformat(),
    }


if __name__ == "__main__":
    result = run_marketing_monitoring(triggered_by="cron")
    print(json.dumps(result, indent=2))
