"""
test_marketing_covered.py — a marketing find already in the regulatory feed (D-233)

Run: python test_marketing_covered.py

The case of 3 Dec 2026: "EU ban on sexualised AI deepfakes kicks in" (NOYB
search) and "EU ban on AI 'nudification' apps starts to apply" (EU AI Office)
both reached the Compliance Pulse. Different headlines, so the title match
misses it; the analysis model says which regulatory item it repeats. No
network: Mistral's reply is stubbed.
"""

import json
import sys

import dedup as D
import monitor_marketing as M

failures = []


def check(name, cond):
    if not cond:
        failures.append(name)


REG = [
    {"id": "r1", "title": "Consultation on the draft guidelines on prohibited practices for AI "
                          "systems generating non-consensual intimate material", "source": "EU AI Office"},
    {"id": "r2", "title": "EU ban on AI ‘nudification' apps starts to apply", "source": "EU AI Office"},
    {"id": "r3", "title": "EDPB adopts statement on age assurance", "source": "EDPB"},
]
DEEPFAKE = "EU ban on sexualised AI deepfakes kicks in"

# covering_regulatory: the model's number, else a near-identical title
check("model's pick is used", D.covering_regulatory(DEEPFAKE, 2, REG)["id"] == "r2")
check("a number as text works", D.covering_regulatory(DEEPFAKE, "2", REG)["id"] == "r2")
check("no pick, different headline: not covered", D.covering_regulatory(DEEPFAKE, None, REG) is None)
check("out of range is no pick", D.covering_regulatory(DEEPFAKE, 9, REG) is None)
check("zero is no pick", D.covering_regulatory(DEEPFAKE, 0, REG) is None)
check("true is not item 1", D.covering_regulatory(DEEPFAKE, True, REG) is None)
check("junk is no pick", D.covering_regulatory(DEEPFAKE, "same as above", REG) is None)
check("same headline, model silent: still covered",
      D.covering_regulatory("EDPB adopts statement on age assurance", None, REG)["id"] == "r3")
check("no regulatory items: never covered", D.covering_regulatory(DEEPFAKE, 1, []) is None)

# The numbered list the prompt carries
lst = M._regulatory_list(REG)
check("list numbered from 1 with source", lst.splitlines()[1] == "2. " + REG[1]["title"] + " [EU AI Office]")


# analyse_for_marketing end to end, Mistral stubbed
class _Resp:
    def __init__(self, body):
        self._body = body

    def raise_for_status(self):
        pass

    def json(self):
        return {"choices": [{"message": {"content": json.dumps(self._body)}}],
                "usage": {"prompt_tokens": 10, "completion_tokens": 5}}


sent = []


def _post(url, headers=None, json=None, timeout=None):
    sent.append(json)
    title = json["messages"][1]["content"]
    pick = 2 if DEEPFAKE in title else None
    return _Resp({"relevant": True, "relevance_reason": "r", "summary": "s",
                  "severity": "important", "language": "en", "covered_by": pick})


M.requests.post = _post
M.time.sleep = lambda s: None
src = {"name": "NOYB", "category": "Policy", "query": "GDPR"}
items = [{"title": DEEPFAKE, "url": "https://example.com/a"},
         {"title": "CNIL fines a retailer over cookies", "url": "https://example.com/b"}]

out, _, _ = M.analyse_for_marketing(items, src, "key", REG)
check("both kept", len(out) == 2)
check("deepfake find points at the regulatory item", out[0]["covered_by"] == "r2")
check("unrelated find is not covered", out[1]["covered_by"] is None)
check("still for review, not rejected", out[0]["status"] == "pending")
check("the prompt lists the regulatory items", "REGULATORY ITEMS:" in sent[0]["messages"][1]["content"]
      and REG[1]["title"] in sent[0]["messages"][1]["content"])
check("the instructions ask for covered_by", "covered_by" in sent[0]["messages"][0]["content"])

sent.clear()
out, _, _ = M.analyse_for_marketing(items[:1], src, "key")
check("without regulatory items: no list, nothing covered",
      "REGULATORY ITEMS" not in sent[0]["messages"][1]["content"] and out[0]["covered_by"] is None)

if failures:
    print(f"FAILED ({len(failures)}):")
    for f in failures:
        print(f"  - {f}")
    sys.exit(1)
print("test_marketing_covered: all passed")
