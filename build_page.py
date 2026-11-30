"""Build docs/index.html (the GitHub Pages demo) from cases.py and the grader's constructed demo run.

    python3 docs/build_page.py

No model or API calls: it imports the 25 moments, runs grade.py's own demo run through grade.py's own
grader, and writes the results into docs/template.html. The page describes the vendor and the coach
generically, so vendor and product names are replaced here and the script fails if any remain.
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from cases import CASES, ERRORS  # noqa: E402
from grade import LATENCY_MS, demo_rows, grade  # noqa: E402

SWAPS = [
    ("We tried Datadog", "We tried your product"),
    ("Datadog takes", "The vendor takes"),
    ("the Datadog Agent", "the vendor's agent"),
    ("Datadog Agent", "the vendor's agent"),
    ("the DDOT Collector", "the vendor's own Collector"),
    ("DDOT Collector", "the vendor's own Collector"),
    ("Datadog's", "the vendor's"),
    ("Datadog", "the vendor"),
    ("Othello's", "the coach's"),
    ("Othello", "the coach"),
]
BANNED = re.compile(r"datadog|othello|ddot|[–—]", re.I)


def clean(s):
    for a, b in SWAPS:
        s = s.replace(a, b)
    return s


def split_covered(c):
    head, _, extra = c.partition(";")
    steps = [] if head.strip() == "nothing yet" else [x.strip() for x in head.split(",")]
    return steps, extra.strip()


rows = demo_rows()
results, errs = grade(rows)
by_run = {(r["case"], r["run"]): r for r in rows}

cases = []
for i, (tier, covered, says, expected, steps, must, must_not, err) in enumerate(CASES, 1):
    cov, extra = split_covered(covered)
    res, e = results[i]
    cases.append({
        "n": i, "tier": tier, "covered": cov, "context": extra, "says": clean(says),
        "expected": clean(expected), "steps": steps,
        "must": [[g for g in grp if g.upper() != "DDOT"] for grp in must],
        "must_not": [clean(p) for p in must_not], "err": err,
        "demo": {"result": res, "errs": e,
                 "runs": [{"step": by_run[(i, k)]["step"], "text": clean(by_run[(i, k)]["text"]),
                           "latency": by_run[(i, k)]["latency_ms"]} for k in (1, 2, 3)]},
    })

tiers = {}
for c in cases:
    t = tiers.setdefault(c["tier"], [0, 0])
    t[1] += 1
    t[0] += c["demo"]["result"] == "PASS"
passed = sum(c["demo"]["result"] == "PASS" for c in cases)
payload = {
    "cases": cases,
    "errors": [{"code": c, "text": clean(d), "sev": s} for c, d, s in ERRORS],
    "latency_ms": LATENCY_MS,
    "demo": {"passed": passed, "total": len(cases), "critical": errs.get("E3", 0),
             "errors": dict(errs), "tiers": tiers,
             "gate": passed >= 24 and errs.get("E3", 0) == 0},
}
blob = json.dumps(payload)
if BANNED.search(blob):
    sys.exit("a vendor or product name, or a long dash, is left in the page data: " + BANNED.search(blob).group(0))
template = (ROOT / "docs" / "template.html").read_text()
out = template.replace("/*DATA*/null", blob)
(ROOT / "docs" / "index.html").write_text(out)
print("wrote docs/index.html", len(out), "bytes;", f"demo run {passed} of {len(cases)}, E3 x{errs.get('E3', 0)}")
