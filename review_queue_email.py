"""
review_queue_email.py — D-227, 30 Nov 2026. After the morning monitoring runs
(regulatory, then marketing), tells the owner by email how many items wait
for review on the back office Monitoring page:

    RECOSA: 26 regulatory and 32 marketing updates to approve

"To approve" is status pending, plus url_flagged (a link that failed its
check, also waiting on a decision), counted separately. Sent every run, a
zero included, so a missing email means the monitors did not run.

D-228: plus the opportunities (monitor_opportunities.py): how many are new,
and each one closing within 14 days that is not yet applied for or
dismissed, by name and date. In the subject only when something closes soon.

Run by cron right after monitor_marketing.py (deploy/crontab).

    python review_queue_email.py            # send
    python review_queue_email.py --dry-run  # print, send nothing

The recipient is OWNER_ALERT_EMAIL (as owner_alerts.py); without it the run
prints and stops.
"""

import os
import sys
from datetime import datetime, timezone

WAITING = ("pending", "url_flagged")


# ── Pure parts (test_review_queue_email.py) ────────────────────────────────

def _n(count: int, word: str) -> str:
    return f"{count} {word}{'' if count == 1 else 's'}"


def subject_for(reg: dict, mkt: dict, soon: list[dict] | None = None) -> str:
    r, m = sum(reg.values()), sum(mkt.values())
    n = len(soon or [])
    tail = f" · {n} {'opportunity' if n == 1 else 'opportunities'} closing soon" if n else ""
    if not (r or m):
        return "RECOSA: no monitoring updates to approve" + tail
    return f"RECOSA: {r} regulatory and {_n(m, 'marketing update')} to approve" + tail


def body_lines(reg: dict, mkt: dict, new_opps: int = 0,
               soon: list[dict] | None = None) -> list[str]:
    def line(label, c):
        total = sum(c.values())
        flagged = c.get("url_flagged", 0)
        extra = f" (of which {flagged} with a link to check)" if flagged else ""
        return f"{label}: {total} to approve{extra}"
    lines = [line("Regulatory updates", reg), line("Marketing updates", mkt),
             f"Opportunities: {new_opps} new to look at"]
    if soon:
        import monitor_opportunities as O
        lines.append("Closing soon:")
        lines += [f"- {r['name']}: {O.last_day(r):%d %b}" for r in soon]
    return lines


# ── Reading and sending ────────────────────────────────────────────────────

def _counts(admin, table: str) -> dict:
    out = {}
    for status in WAITING:
        res = admin.table(table).select("id", count="exact").eq("status", status).limit(1).execute()
        out[status] = res.count or 0
    return out


def _opportunities(admin) -> tuple[int, list[dict]]:
    """(new ones, the open ones closing within 14 days). Never stops the email."""
    try:
        import monitor_opportunities as O
        rows = (admin.table("opportunities")
                .select("name, status, deadline, starts_on, ends_on")
                .in_("status", list(O.OPEN_STATUSES)).execute().data) or []
        new = sum(1 for r in rows if r.get("status") in ("new", "url_flagged"))
        return new, O.closing_soon(rows, datetime.now(timezone.utc).date())
    except Exception as e:
        print(f"Opportunities not read: {e}")
        return 0, []


def main(dry_run: bool = False) -> int:
    from dotenv import load_dotenv
    load_dotenv()
    import database as D
    import email_sender as E

    admin = D.get_supabase_admin()
    reg = _counts(admin, "regulatory_updates")
    mkt = _counts(admin, "marketing_updates")
    new_opps, soon = _opportunities(admin)
    subject = subject_for(reg, mkt, soon)
    lines = body_lines(reg, mkt, new_opps, soon)
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    print(f"Review queue — {stamp}: {subject}")
    print("\n".join(lines))
    if dry_run:
        return 0
    to = (os.environ.get("OWNER_ALERT_EMAIL") or "").strip()
    cfg = E._notify_config()
    if not (to and cfg):
        print("Not sent: OWNER_ALERT_EMAIL or the email settings are missing.")
        return 1
    import html as _h
    link = f"{cfg[3].replace('://app.', '://admin.')}/monitoring"
    html_body = E._short_html([_h.escape(l) for l in lines], "Open Monitoring", link)
    if not E._post_short(cfg, to, subject, "\n".join(lines) + f"\n\n{link}\n", html_body,
                         "Review queue"):
        print("Not sent: Brevo refused or failed.")
        return 1
    print("Sent to the owner.")
    return 0


if __name__ == "__main__":
    sys.exit(main(dry_run="--dry-run" in sys.argv))
