# STATUS

**As of 2026-12-14 (Asia/Shanghai).**

## The contribution

- **TCEP 0.1** — Team-Change Evidence Profile, an individual pre-launch
  contribution to the proposed W3C Persistent Human–AI Teams on the Web
  Community Group.
- **Author capacity:** Xinghua Zhao, individual expert, no organisation
  represented.
- **Status:** draft for public comment. **Not** a W3C Community Group Report,
  **not** a W3C Standard, **not** endorsed by W3C or any organisation.

Post-release strengthening (2026-12-14): added `docs/MAPPING.md` (reuse
VC/Data Integrity/PROV-O/C2PA/SCITT building blocks), a worked
`examples/publishing-service.md` scenario, and `docs/CLARIFICATIONS-0.2-DRAFT.md`
recording the 19 clean-room ambiguities. These are documentation additions;
the normative profile and all 35+7 fixtures are unchanged.

## W3C group state

- The group was still listed as a **Proposed Group** on 2026-12-14 with
  **3 sponsors** (Larry Lewis, XINGHUA ZHAO, Andreas Ehstand).
- The author is an **individual supporter** of the proposal, not a member,
  chair or editor. The group has not launched; it must be joined separately
  after launch.
- No submission to W3C or the group has been made. `docs/W3C-INPUT.md` is the
  draft one-page input for the group's public list after launch.

## Local verification (this checkout)

- Claim cases: **35** (8 valid, 27 invalid), **0 failures**.
- Change-impact cases: **7**, **0 failures**.
- Negative control on the harness: passes (wrong expectation rejected).
- Independent-context red-team review (`docs/REVIEW-20261214.md`) found three
  release blockers: a config could set `requiredAction="approved"`, a
  same-public-key alias could satisfy quorum twice, and `CARRY_FORWARD` was
  easy to misread as a new-snapshot verdict. All three were fixed and covered
  by new fixtures (`invalid/25`, `invalid/26`, and the `scope` fields in
  `assess_change`). The `validFrom < validUntil` wording and strict RFC 3339
  parsing were aligned as well. Earlier while building we also fixed
  duplicate-principal and one-key-to-two-principals rosters (`invalid/22`,
  `invalid/23`). Full suite: **35 claim + 7 change cases, 0 failures**.
- Manifest: `MANIFEST.sha256` covers every shipped file except itself (so it
  includes `MANIFEST.json`). `python tools/verify_manifest.py` checks the tree.
- **Clean-room cross-check:** a fresh-context implementation written from
  `spec/tcep-0.1.md` + schema only (`independent/tcep_alt.py`) passes its own
  49 selftests and matches the reference on all **35 claim + 7 change cases**
  (verdict/status, qualifying reviewers, reasons): 0 mismatches. This is the
  same model in a new context, not an external third-party implementer.

## Publication

- Public repository: <https://github.com/zhaoxinghua09-cell/team-change-evidence>
- License: Apache-2.0 (original text and code; third-party specs are cited, not
  redistributed).

## Next (when the group launches)

1. Join the Community Group as an individual participant (if still desired).
2. Post `docs/W3C-INPUT.md` to the group's public list after checking it still
   matches the group's procedures.
3. Ask the group whether to map the participant-set and review receipt to an
   existing vocabulary (VC/Data Integrity, SCITT, PROV-O, etc.).
4. Any further edit follows the public issue/PR route.
