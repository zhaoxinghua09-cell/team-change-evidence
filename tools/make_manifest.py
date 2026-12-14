#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Write MANIFEST.json and MANIFEST.sha256 for the TCEP contribution kit."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKIP_PARTS = {".git", "__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache"}
SELF = {"MANIFEST.sha256", "MANIFEST.json"}


def iter_files():
    for p in sorted(ROOT.rglob("*")):
        if not p.is_file():
            continue
        if any(part in SKIP_PARTS for part in p.parts):
            continue
        rel = p.relative_to(ROOT).as_posix()
        if rel in SELF:
            continue
        yield p, rel


def main():
    entries = []
    for p, rel in iter_files():
        data = p.read_bytes()
        entries.append({"path": rel, "sha256": hashlib.sha256(data).hexdigest(), "size": len(data)})

    manifest = {
        "profile": "tcep/0.1",
        "title": "Team-Change Evidence Profile contribution kit",
        "generatedOn": "2026-12-14",
        "note": "sha256 covers the exact file bytes. MANIFEST.sha256 covers every file except itself (so it includes this MANIFEST.json).",
        "files": entries,
    }
    (ROOT / "MANIFEST.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8", newline="\n",
    )

    lines = []
    for e in entries:
        lines.append("%s  %s" % (e["sha256"], e["path"]))
    # MANIFEST.sha256 covers MANIFEST.json too (the manifest above was written first).
    mj = ROOT / "MANIFEST.json"
    lines.append("%s  MANIFEST.json" % hashlib.sha256(mj.read_bytes()).hexdigest())
    lines.sort(key=lambda s: s.split("  ", 1)[1])
    (ROOT / "MANIFEST.sha256").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print("wrote %d file entries + MANIFEST.json" % len(entries))


if __name__ == "__main__":
    main()
