"""
test_review_queue_email.py — D-227. The owner's daily review-queue email.
Run: python test_review_queue_email.py
"""

import review_queue_email as R

failures = []


def check(name, ok):
    if not ok:
        failures.append(name)
        print(f"FAIL  {name}")


reg = {"pending": 24, "url_flagged": 2}
mkt = {"pending": 32, "url_flagged": 0}
check("subject", R.subject_for(reg, mkt) == "RECOSA: 26 regulatory and 32 marketing updates to approve")
check("one marketing: singular",
      R.subject_for(reg, {"pending": 1}) == "RECOSA: 26 regulatory and 1 marketing update to approve")
check("nothing", R.subject_for({"pending": 0}, {"pending": 0}) == "RECOSA: no monitoring updates to approve")
lines = R.body_lines(reg, mkt)
check("regulatory line, flagged noted",
      lines[0] == "Regulatory updates: 26 to approve (of which 2 with a link to check)")
check("marketing line", lines[1] == "Marketing updates: 32 to approve")
check("opportunities line, none closing", lines[2:] == ["Opportunities: 0 new to look at"])

# D-228: opportunities closing soon
soon = [{"name": "AI Boost call", "deadline": "2026-12-05"},
        {"name": "Apply AI Summit", "starts_on": "2026-12-09"}]
check("subject with two closing soon",
      R.subject_for(reg, mkt, soon) == "RECOSA: 26 regulatory and 32 marketing updates to approve · 2 opportunities closing soon")
check("subject with one closing soon, nothing to approve",
      R.subject_for({"pending": 0}, {"pending": 0}, soon[:1]) == "RECOSA: no monitoring updates to approve · 1 opportunity closing soon")
check("body lists them",
      R.body_lines(reg, mkt, 3, soon)[2:] == ["Opportunities: 3 new to look at", "Closing soon:",
                                              "- AI Boost call: 05 Dec", "- Apply AI Summit: 09 Dec"])

print("All review-queue email tests passed." if not failures else f"{len(failures)} failure(s).")
raise SystemExit(1 if failures else 0)
