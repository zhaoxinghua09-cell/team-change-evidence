#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Check MANIFEST.sha256 against the tree and report missing/extra files."""
from __future__ import annotations

import hashlib
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKIP_PARTS = {".git", "__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache"}


def iter_files():
    for p in sorted(ROOT.rglob("*")):
        if not p.is_file():
            continue
        if any(part in SKIP_PARTS for part in p.parts):
            continue
        yield p.relative_to(ROOT).as_posix(), p


def main() -> int:
    man = (ROOT / "MANIFEST.sha256").read_text(encoding="utf-8")
    rows = []
    for ln in man.splitlines():
        m = re.match(r"^([0-9a-f]{64})  (.+)$", ln)
        if not m:
            print("bad manifest line:", ln[:80])
            return 1
        rows.append((m.group(2), m.group(1)))
    expected = dict(rows)
    actual = {rel: hashlib.sha256(p.read_bytes()).hexdigest()
              for rel, p in iter_files() if rel != "MANIFEST.sha256"}
    missing = sorted(set(expected) - set(actual))
    extra = sorted(set(actual) - set(expected))
    bad = sorted(rel for rel in set(expected) & set(actual) if expected[rel] != actual[rel])
    for rel in missing:
        print("MISSING", rel)
    for rel in extra:
        print("EXTRA", rel)
    for rel in bad:
        print("CHANGED", rel)
    print("-- %d files in manifest, %d on disk, %d missing, %d extra, %d changed" %
          (len(expected), len(actual), len(missing), len(extra), len(bad)))
    print("RESULT:", "PASS" if not (missing or extra or bad) else "FAIL")
    return 0 if not (missing or extra or bad) else 1


if __name__ == "__main__":
    sys.exit(main())
