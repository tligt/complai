"""
review_queue_email.py — D-227, 30 Nov 2026. After the morning monitoring runs
(regulatory, then marketing), tells the owner by email how many items wait
for review on the back office Monitoring page:

    RECOSA: 26 regulatory and 32 marketing updates to approve

"To approve" is status pending, plus url_flagged (a link that failed its
check, also waiting on a decision), counted separately. Sent every run, a
zero included, so a missing email means the monitors did not run.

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


def subject_for(reg: dict, mkt: dict) -> str:
    r, m = sum(reg.values()), sum(mkt.values())
    if not (r or m):
        return "RECOSA: no monitoring updates to approve"
    return f"RECOSA: {r} regulatory and {_n(m, 'marketing update')} to approve"


def body_lines(reg: dict, mkt: dict) -> list[str]:
    def line(label, c):
        total = sum(c.values())
        flagged = c.get("url_flagged", 0)
        extra = f" (of which {flagged} with a link to check)" if flagged else ""
        return f"{label}: {total} to approve{extra}"
    return [line("Regulatory updates", reg), line("Marketing updates", mkt)]


# ── Reading and sending ────────────────────────────────────────────────────

def _counts(admin, table: str) -> dict:
    out = {}
    for status in WAITING:
        res = admin.table(table).select("id", count="exact").eq("status", status).limit(1).execute()
        out[status] = res.count or 0
    return out


def main(dry_run: bool = False) -> int:
    from dotenv import load_dotenv
    load_dotenv()
    import database as D
    import email_sender as E

    admin = D.get_supabase_admin()
    reg = _counts(admin, "regulatory_updates")
    mkt = _counts(admin, "marketing_updates")
    subject = subject_for(reg, mkt)
    lines = body_lines(reg, mkt)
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
