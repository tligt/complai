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

print("All review-queue email tests passed." if not failures else f"{len(failures)} failure(s).")
raise SystemExit(1 if failures else 0)
