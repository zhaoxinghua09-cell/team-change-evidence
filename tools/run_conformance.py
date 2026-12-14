#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Run all TCEP 0.1 conformance cases and a small negative control on the harness."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import tcep

ROOT = Path(__file__).resolve().parents[1]
CASES = ROOT / "cases"


def check(got: dict, want: dict) -> list[str]:
    errs = []
    if got.get("verdict") != want.get("verdict"):
        errs.append("verdict got=%s want=%s" % (got.get("verdict"), want.get("verdict")))
    for code in want.get("reasons_incl", []):
        if code not in got.get("reasons", []):
            errs.append("missing reason %s (got %s)" % (code, got.get("reasons")))
    if "reviewers" in want and got.get("qualifyingReviewers") != want["reviewers"]:
        errs.append("reviewers got=%s want=%s" % (got.get("qualifyingReviewers"), want["reviewers"]))
    return errs


def main() -> int:
    expected = tcep.load_json(str(CASES / "expected.json"))
    files = sorted(
        p.relative_to(CASES).as_posix()
        for p in CASES.glob("*/*.json")
        if p.parent.name in ("valid", "invalid")
    )
    missing = [f for f in files if f not in expected]
    unused = [f for f in expected if f not in files]
    failures = 0
    for rel in files:
        got = tcep.evaluate(tcep.load_json(str(CASES / rel)))
        want = expected.get(rel)
        if want is None:
            print("FAIL %s: no expectation" % rel)
            failures += 1
            continue
        errs = check(got, want)
        if errs:
            failures += 1
            print("FAIL %s: %s | got=%s" % (rel, "; ".join(errs), json.dumps(got, ensure_ascii=False)))
        else:
            print("ok   %-58s %-13s %s" % (rel, got["verdict"], ",".join(got["reasons"])))
    if missing or unused:
        print("manifest mismatch: missing=%s unused=%s" % (missing, unused))
        failures += 1

    # structural team-change diff is itself a deliverable
    d = tcep.load_json(str(CASES / "rosters" / "diff-v1-v2.json"))
    errs = []
    if d.get("same") is not False:
        errs.append("expected a changed roster")
    if "clerk-agent" not in d.get("added", []):
        errs.append("expected added clerk-agent")
    if not any(c.get("principal") == "carol" for c in d.get("changed", [])):
        errs.append("expected changed carol")
    if errs:
        failures += 1
        print("FAIL roster diff: %s" % "; ".join(errs))
    else:
        print("ok   roster diff: v1 -> v2; added=%s changed=%s" %
              (d.get("added"), [c.get("principal") for c in d.get("changed", [])]))

    changes = tcep.load_json(str(CASES / "change.json"))
    for ch in changes:
        base = tcep.load_json(str(CASES / ch["base"]))
        nr = tcep.load_json(str(CASES / ch["newRoster"]))
        got = tcep.assess_change(base, nr)
        ex = ch["expect"]
        errs = []
        if got.get("status") != ex.get("status"):
            errs.append("status got=%s want=%s" % (got.get("status"), ex.get("status")))
        if "still" in ex and got.get("stillQualifyingReviewers") != ex["still"]:
            errs.append("still got=%s want=%s" % (got.get("stillQualifyingReviewers"), ex["still"]))
        for code in ex.get("lostReason", []) + ex.get("reasons_incl", []):
            if code not in got.get("reasons", []):
                errs.append("missing reason %s (got %s)" % (code, got.get("reasons")))
        if errs:
            failures += 1
            print("FAIL %s: %s" % (ch["id"], "; ".join(errs)))
        else:
            print("ok   %-48s %-15s still=%s" %
                  (ch["id"], got["status"], got.get("stillQualifyingReviewers")))

    # Negative control: the harness itself must reject a deliberately wrong
    # expectation on a valid case (if this passes, the positive results are
    # not trustworthy).
    got = tcep.evaluate(tcep.load_json(str(CASES / "valid" / "01-one-human-review.json")))
    if check(got, {"verdict": "NOT_EVALUABLE", "reviewers": ["alice"]}):
        print("ok   negative control: wrong expected verdict is detected")
    else:
        failures += 1
        print("FAIL negative control: harness accepted a wrong expectation")

    print("-- %d claim cases + %d change cases, %d failures" % (len(files), len(changes), failures))
    print("RESULT:", "PASS" if failures == 0 else "FAIL")
    return 0 if failures == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
