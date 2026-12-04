"""test_lifecycle_view.py — D-216: stages and next planned email for the
back office's Lifecycle page. No database.

    python test_lifecycle_view.py
"""

from datetime import datetime, timedelta, timezone

import lifecycle_view as LV

failures = []


def check(name, ok):
    if not ok:
        failures.append(name)
        print(f"FAIL  {name}")


NOW = datetime(2026, 12, 1, 12, tzinfo=timezone.utc)
iso = lambda d: d.isoformat()

check("no account: registered", LV.stage_of(None, NOW) == ("registered", None))
check("registered", LV.stage_of({"status": "registered"}, NOW) == ("registered", None))
check("trial day 0", LV.stage_of({"status": "trial", "trial_ends_at": iso(NOW + timedelta(days=14))}, NOW) == ("trial", 0))
check("trial day 10", LV.stage_of({"status": "trial", "trial_ends_at": iso(NOW + timedelta(days=4))}, NOW) == ("trial", 10))
check("trial past its end: drop-out (job not run yet)",
      LV.stage_of({"status": "trial", "trial_ends_at": iso(NOW - timedelta(days=2))}, NOW) == ("dropout", 2))
check("expired day 7", LV.stage_of({"status": "expired", "trial_ends_at": iso(NOW - timedelta(days=7))}, NOW) == ("dropout", 7))
check("customer since", LV.stage_of({"status": "active"}, NOW, NOW - timedelta(days=40)) == ("customer", 40))
check("blocked since", LV.stage_of({"status": "blocked"}, NOW, NOW - timedelta(days=3)) == ("blocked", 3))
check("churned since", LV.stage_of({"status": "cancelled"}, NOW, NOW - timedelta(days=5)) == ("churned", 5))

check("next on trial day 3", LV.next_planned("trial", 3, {"welcome", "personal", "step_a"}) == (4, "step_b"))
check("stuck fills step_b's slot (D-236)", LV.next_planned("trial", 4, {"welcome", "personal", "step_a", "stuck"}) == (6, "step_c"))
check("replied: trial skips to trial ending (D-236)", LV.next_planned("trial", 3, {"welcome", "personal"}, True) == (10, "four_days"))
check("replied: drop-out skips missing and why", LV.next_planned("dropout", 3, {"ended"}, True)[1] == "access_closing")
check("next on trial day 9: trial ending", LV.next_planned("trial", 9, {"welcome", "personal", "step_a", "step_b", "step_c", "wrapup"}) == (10, "four_days"))
check("next drop-out day 22: the access notice (D-222)",
      LV.next_planned("dropout", 22, {"ended", "missing", "why"}) == (38, "access_closing"))
check("next drop-out day 1", LV.next_planned("dropout", 1, {"ended"}) == (7, "missing"))
check("drop-out day 2, nothing sent: ended is due now", LV.next_planned("dropout", 2, set()) == (0, "ended"))
check("trial day 7, late start: the welcome first, as the job does",
      LV.next_planned("trial", 7, set()) == (0, "welcome"))
check("trial day 7, welcome sent: the latest due (step_c)",
      LV.next_planned("trial", 7, {"welcome"}) == (6, "step_c"))
check("churned: nothing built", LV.next_planned("churned", 10, set()) is None)
check("unknown day", LV.next_planned("trial", None, set()) is None)

check("trial lane holds both flows", {f for _, _, f, _ in LV.LANES["trial"][1]} == {"onboarding", "trial_ending"})
check("notices and the deletion shown as live (D-222)",
      [live for _, k, _, live in LV.LANES["dropout"][1]
       if k in ("access_closing", "access_closed", "deleted")] == [True] * 3)
check("no day-55 reminder", "last_warning" not in [k for _, k, _, _ in LV.LANES["dropout"][1]])


# D-236: every reply mark is logged, and the account keeps the latest
class _Q:
    def __init__(self, db, table):
        self.db, self.table, self.op, self.row, self.filters = db, table, None, None, {}

    def insert(self, row):
        self.op, self.row = "insert", row
        return self

    def update(self, row):
        self.op, self.row = "update", row
        return self

    def select(self, *_):
        self.op = "select"
        return self

    def eq(self, k, v):
        self.filters[k] = v
        return self

    def order(self, k):
        self.sort = k
        return self

    def execute(self):
        rows = self.db.setdefault(self.table, [])
        if self.op == "insert":
            rows.append(dict(self.row))
        elif self.op == "update":
            for r in rows:
                if all(r.get(k) == v for k, v in self.filters.items()):
                    r.update(self.row)
        out = [r for r in rows if all(r.get(k) == v for k, v in self.filters.items())]
        return type("R", (), {"data": sorted(out, key=lambda r: r.get(getattr(self, "sort", "id"), ""))})


class _SB:
    def __init__(self):
        self.db = {"accounts": [{"id": "a1"}]}

    def table(self, t):
        return _Q(self.db, t)


sb = _SB()
LV.mark_reply(sb, "a1", "replied")
LV.mark_reply(sb, "a1", "resumed")
LV.mark_reply(sb, "a1", "replied", "u1")
log = sb.db["lifecycle_replies"]
check("every mark logged", [m["kind"] for m in log] == ["replied", "resumed", "replied"])
acc = sb.db["accounts"][0]
check("account keeps the latest", acc["replied_at"] == log[2]["at"] and acc["resumed_at"] == log[1]["at"])
check("who clicked kept", log[2]["by_user_id"] == "u1")
hist = [w for _, w in LV.history(sb, {"account": acc})]
check("history lists every mark", hist.count(LV.REPLY_LABELS["replied"]) == 2
      and hist.count(LV.REPLY_LABELS["resumed"]) == 1)
try:
    LV.mark_reply(sb, "a1", "nonsense")
    check("unknown kind refused", False)
except ValueError:
    pass

print("All lifecycle view tests passed." if not failures else f"{len(failures)} failure(s).")
raise SystemExit(1 if failures else 0)
