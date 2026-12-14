#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Cross-check the reference evaluator against the clean-room second implementation.

The second implementation lives in independent/tcep_alt.py and was written in a
fresh context from spec/tcep-0.1.md only. It is not an external third-party
implementation; this check is an internal cross-implementation consistency check.

Compares the load-bearing outputs: verdict, qualifyingReviewers, and for change
cases status + stillQualifyingReviewers. Reasons are compared only where both
sides present them (reported, not treated as the primary contract).
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ALT = ROOT / "independent" / "tcep_alt.py"
CASES = ROOT / "cases"
sys.path.insert(0, str(ROOT / "tools"))
import tcep  # noqa: E402


def alt_call(*args):
    p = subprocess.run([sys.executable, str(ALT)] + [str(a) for a in args],
                       cwd=str(ROOT), capture_output=True, text=True, encoding="utf-8", errors="replace")
    if p.returncode != 0:
        raise RuntimeError("alt rc=%s stderr=%s" % (p.returncode, (p.stderr or "")[-500:]))
    try:
        return json.loads(p.stdout)
    except Exception:
        raise RuntimeError("alt stdout not JSON: %r" % p.stdout[:500])


def main() -> int:
    expected = json.loads((CASES / "expected.json").read_text(encoding="utf-8"))
    files = sorted(p.relative_to(CASES).as_posix() for p in CASES.glob("*/*.json")
                   if p.parent.name in ("valid", "invalid"))
    failures = 0
    reason_mismatch = 0
    for rel in files:
        ref = tcep.evaluate(tcep.load_json(str(CASES / rel)))
        alt = alt_call("evaluate", CASES / rel)
        errs = []
        if alt.get("verdict") != ref.get("verdict"):
            errs.append("verdict alt=%s ref=%s" % (alt.get("verdict"), ref.get("verdict")))
        if alt.get("qualifyingReviewers") != ref.get("qualifyingReviewers"):
            errs.append("reviewers alt=%s ref=%s" % (alt.get("qualifyingReviewers"), ref.get("qualifyingReviewers")))
        if set(alt.get("reasons", [])) != set(ref.get("reasons", [])):
            reason_mismatch += 1
            detail = "reasons alt=%s ref=%s" % (sorted(set(alt.get("reasons", []))), sorted(set(ref.get("reasons", []))))
            print("NOTE-R %s %s" % (rel, detail))
        if errs:
            failures += 1
            print("FAIL %s: %s" % (rel, "; ".join(errs)))
    changes = json.loads((CASES / "change.json").read_text(encoding="utf-8"))
    for ch in changes:
        ref = tcep.assess_change(tcep.load_json(str(CASES / ch["base"])),
                                 tcep.load_json(str(CASES / ch["newRoster"])))
        alt = alt_call("reassess", CASES / ch["base"], CASES / ch["newRoster"])
        errs = []
        if alt.get("status") != ref.get("status"):
            errs.append("status alt=%s ref=%s" % (alt.get("status"), ref.get("status")))
        if alt.get("stillQualifyingReviewers") != ref.get("stillQualifyingReviewers"):
            errs.append("still alt=%s ref=%s" % (alt.get("stillQualifyingReviewers"), ref.get("stillQualifyingReviewers")))
        if errs:
            failures += 1
            print("FAIL %s: %s" % (ch["id"], "; ".join(errs)))
    print("-- %d claim + %d change cases; load-bearing mismatches=%d, reason-only notes=%d" %
          (len(files), len(changes), failures, reason_mismatch))
    print("RESULT:", "PASS" if failures == 0 else "FAIL")
    return 0 if failures == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
