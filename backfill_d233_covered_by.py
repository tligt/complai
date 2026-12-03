"""
backfill_d233_covered_by.py — mark the marketing items found before D-233
that report the same news as a regulatory item (3 Dec 2026).

The monitor sets marketing_updates.covered_by on new finds since D-233. This
does the same for the items already there: every one not rejected and not
yet marked, compared with the regulatory items (not rejected) found within
WINDOW_DAYS either side of it — the same question to Mistral as the
monitor's, and the same title match (dedup.covering_regulatory).

Dry run by default: prints what it would mark. --write saves it.
Run on the server, in the admin container:

    docker compose exec -T admin python - [--write] < backfill_d233_covered_by.py
"""

import json
import os
import re
import sys
from datetime import datetime, timedelta

import requests

from database import get_supabase_admin
from dedup import covering_regulatory
from mistral_text import message_text
from monitor_marketing import MISTRAL_API_BASE, _regulatory_list

WINDOW_DAYS = 21
WRITE = "--write" in sys.argv

SYSTEM = (
    "You compare news for RECOSA, an EU compliance service with two feeds: "
    "official regulatory news, and a marketing feed of press articles. Return ONLY "
    'valid JSON: {"covered_by": null}. covered_by: if the article reports the same '
    "event or decision as one of the numbered REGULATORY ITEMS (even under a "
    "different headline or from another outlet), that item's number; otherwise null. "
    "Same topic is not enough: it must be the same news."
)


def _ts(v: str) -> datetime:
    return datetime.fromisoformat(str(v).replace("Z", "+00:00"))


def ask(item: dict, regs: list[dict], api_key: str):
    resp = requests.post(
        f"{MISTRAL_API_BASE}/chat/completions",
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
        json={"model": "mistral-large-latest", "temperature": 0.1, "reasoning_effort": "low",
              "max_tokens": 400,
              "messages": [{"role": "system", "content": SYSTEM},
                           {"role": "user", "content":
                               f"TITLE: {item.get('title') or ''}\n"
                               f"SUMMARY: {item.get('summary') or ''}\n\n"
                               f"REGULATORY ITEMS:\n{_regulatory_list(regs)}"}]},
        timeout=180)
    resp.raise_for_status()
    raw = message_text(resp.json())
    m = re.search(r"\{[\s\S]*\}", re.sub(r"```json|```", "", raw))
    return json.loads(m.group(0)).get("covered_by") if m else None


def main() -> None:
    api_key = os.environ["MISTRAL_API_KEY"]
    db = get_supabase_admin()
    items = (db.table("marketing_updates")
             .select("id, title, summary, source, status, published_to_pulse, created_at")
             .neq("status", "rejected").is_("covered_by", "null")
             .order("created_at").execute().data or [])
    reg_all = (db.table("regulatory_updates")
               .select("id, title, source, status, published_to_pulse, detected_at")
               .neq("status", "rejected").execute().data or [])
    print(f"{len(items)} marketing items, {len(reg_all)} regulatory items"
          f"{'' if WRITE else ' — dry run'}")

    marked = 0
    for it in items:
        at = _ts(it["created_at"])
        regs = [r for r in reg_all if r.get("detected_at")
                and abs(_ts(r["detected_at"]) - at) <= timedelta(days=WINDOW_DAYS)]
        regs.sort(key=lambda r: r["detected_at"], reverse=True)
        if not regs:
            continue
        try:
            pick = ask(it, regs, api_key)
        except Exception as e:
            print(f"  ! could not check {it['title'][:60]}: {e}")
            continue
        hit = covering_regulatory(it.get("title"), pick, regs)
        if not hit:
            continue
        marked += 1
        pulse = " BOTH ON PULSE" if it.get("published_to_pulse") and hit.get("published_to_pulse") else ""
        print(f"- [{it['status']}] {it['title'][:70]} ({it.get('source')})\n"
              f"    = [{hit['status']}] {hit['title'][:70]} ({hit.get('source')}){pulse}")
        if WRITE:
            db.table("marketing_updates").update({"covered_by": hit["id"]}).eq("id", it["id"]).execute()

    print(f"{marked} {'marked' if WRITE else 'would be marked'}.")


main()
