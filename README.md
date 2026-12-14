# team-change-evidence

**TCEP 0.1 — a claim-bound, executable answer to two questions:**

1. Can a publishing service infer that a human reviewed a specific text from a
   meeting record of approval alone?
2. Which earlier claims still apply after the team changes?

Pre-launch individual contribution to the proposed **W3C Persistent Human–AI
Teams on the Web Community Group**  
Author: Xinghua Zhao · 2026-12-14 · **individual expert, no organisation represented**  
**Not** a W3C Standard, Community Group Report, or W3C-endorsed statement.

## Short answer

**A meeting record alone is `NOT_EVALUABLE`.** It records that something was
approved; it does not, by itself, bind the exact text, the human who actually
reviewed it, who was authorised then, or the configuration used. TCEP makes
that answer machine-checkable: `NOT_EVALUABLE` plus a named reason.

A `human_review` claim is `ESTABLISHED` only when a signed **review receipt**
is bound to three digests — the **text**, the **review configuration**, and the
**participant set (team snapshot)** — and the signer is a `human` principal in
that snapshot, with the required role and a roster-bound key, inside the
snapshot's validity interval.

**Team change is a new scope, not an amendment.** A receipt scoped to
participant-set digest `v1` remains true about v1 after the team moves to
`v2`. Relabelling the claim as v2 while presenting the old receipt gives
`NOT_EVALUABLE` (`PARTICIPANT_SET_MISMATCH`).

But not every change kills an old review. `reassess` is a separate,
conservative carry-forward test: if at least `quorum` of the original
qualifying reviewers are still human members with the required role and bound
signing key in the new snapshot, the result is **`CARRY_FORWARD`**; otherwise
**`REVIEW_REQUIRED`** with the lost reviewer and reason. Unrelated additions or
removals do not themselves invalidate. Seven change fixtures cover unchanged,
unrelated-change, role loss, key rotation, quorum loss and not-established
basis.

`CARRY_FORWARD` is **qualification-only**: the old `reviewedAt` may predate the
new snapshot's validity interval. It is not a v2-scoped `ESTABLISHED` claim;
the result sets `scope: "carry_forward_qualification"` and
`equivalentToEstablishedForNewSnapshot: false` (true only for `UNCHANGED`). A
receipt newly made inside v2's interval is still what establishes a v2-scoped
claim (see `valid/05-fresh-review-after-change.json` and spec §5.2).

## Quick start

```powershell
pip install -r requirements.txt   # cryptography (Ed25519 verification)
python tools/run_conformance.py                    # 35 claim cases + 7 change cases
python tools/tcep.py evaluate cases/valid/01-one-human-review.json
python tools/tcep.py evaluate cases/invalid/01-meeting-record-alone.json
python tools/tcep.py reassess cases/valid/01-one-human-review.json cases/rosters/roster-v2.json
python tools/tcep.py diff cases/rosters/roster-v1.json cases/rosters/roster-v2.json
python tools/tcep.py digest-text samples/draft-text.txt
python -B independent/selftest_tcep_alt.py         # 49 selftests
python tools/cross_implementation_check.py         # ref vs clean-room: 35+7, 0 mismatch
```

Expected results (actual captured output is in `RUNS.md`):

- `valid/01` → `ESTABLISHED`, `qualifyingReviewers: ["alice"]`
- `invalid/01` → `NOT_EVALUABLE`, reasons include `MEETING_RECORD_ALONE`
- `invalid/13` (v1 receipt used for v2 claim) → `NOT_EVALUABLE`,
  reasons include `PARTICIPANT_SET_MISMATCH`
- `valid/04` (v1 receipt, claim scoped to v1, after v2 exists) → `ESTABLISHED`
- `reassess valid/01 ... roster-v2.json` → `CARRY_FORWARD`,
  `stillQualifyingReviewers: ["alice"]` (clerk-agent added and carol promoted,
  but alice still qualifies)
- `reassess valid/01 ... roster-v1-role-lost.json` → `REVIEW_REQUIRED`,
  lost alice: `REVIEWER_LACKS_ROLE`
- clean-room second implementation (same model, fresh context, spec-only) agrees
  with the reference on all 35 verdicts + 7 change statuses and their reasons;
  its own selftest is 49/49. This is a spec-clarity check, not an external
  independent implementer.

## What is here

| Path | What |
|---|---|
| [`spec/tcep-0.1.md`](spec/tcep-0.1.md) | The profile: terms, data model, evaluation algorithm, team-change rule, limits |
| [`docs/LANDSCAPE.md`](docs/LANDSCAPE.md) | Related standards, deployed practice and the specific gap this strawman targets (with primary URLs) |
| [`docs/COMPETITIVE-ASSESSMENT.md`](docs/COMPETITIVE-ASSESSMENT.md) | 2026-12-15 competitor scan: LPA, chant review/quorum, what is best, where TCEP is ahead and behind |
| [`docs/MAPPING.md`](docs/MAPPING.md) | How the TCEP fields map to/reuse VC, Data Integrity, PROV-O, C2PA, SCITT and in-toto instead of replacing them |
| [`docs/CLARIFICATIONS-0.2-DRAFT.md`](docs/CLARIFICATIONS-0.2-DRAFT.md) | The 19 ambiguities exposed by the clean-room implementation, proposed 0.2 decisions (not yet normative) |
| [`docs/THREAT-MODEL.md`](docs/THREAT-MODEL.md) | Attacks the evaluator catches, and the limits it honestly does not cover |
| [`docs/REVIEW-20261214.md`](docs/REVIEW-20261214.md) | Fresh-context adversarial review and citation spot-check; findings, fixes and residual limits |
| [`docs/W3C-INPUT.md`](docs/W3C-INPUT.md) | One-page contribution note prepared for the group's public list after launch |
| [`examples/publishing-service.md`](examples/publishing-service.md) | Worked publishing-service story: meeting record alone → signed review receipt → team change → carry-forward/review-required |
| [`schema/tcep-case-0.1.schema.json`](schema/tcep-case-0.1.schema.json) | JSON Schema companion (structure only; the evaluator is the contract) |
| [`tools/tcep.py`](tools/tcep.py) | Reference evaluator: evaluate, reassess, roster diff, text digest |
| [`tools/run_conformance.py`](tools/run_conformance.py) | 35 claim + 7 change cases + negative control on the harness |
| [`independent/`](independent/) | Clean-room second implementation (`tcep_alt.py`), 49 selftests; asserts independence limits and lists ambiguities found |
| [`tools/cross_implementation_check.py`](tools/cross_implementation_check.py) | Cross-checks reference vs clean-room on all 35+7 cases (verdict, reviewers, status, reasons) |
| [`cases/valid/`](cases/valid/) · [`cases/invalid/`](cases/invalid/) | Signed test vectors, including the team-change pair |
| [`cases/rosters/`](cases/rosters/) | Participant-set snapshots (v1/v2 + role-loss, key-rotation, bob-removed variants) |
| [`cases/expected.json`](cases/expected.json) | Expected verdicts, included reasons and qualifying reviewers |
| [`cases/change.json`](cases/change.json) | The seven change-impact inputs and their expected carry-forward status |
| [`RUNS.md`](RUNS.md) · [`STATUS.md`](STATUS.md) | Captured run output and current status |

## The model in one page

- **Claim** — only `human_review` in v0.1, scoped to `subjectDigest`,
  `configurationDigest`, `participantSetDigest`.
- **Text** — `sha256` of the exact bytes. No normalisation is performed; use
  `digest-text` on the file.
- **Review configuration** — `requiredRole`, `requiredAction`, `quorum`. A
  plain "approval" action is not `reviewed`.
- **Participant set (team snapshot)** — team, version, validity interval,
  members (principal, kind `human`/`agent`, roles, keys). Its digest is computed
  over the whole snapshot.
- **Review receipt** — signed payload with the three digests, reviewer,
  action `reviewed`, decision, time. Ed25519 signature under a trusted key in
  `trustedKeys`; the signing key must be in the reviewer's roster entry.
- **Result** — `ESTABLISHED` or `NOT_EVALUABLE`, reason codes, qualifying
  reviewers, dependencies and verifier version. Absence is not refutation:
  there is no `REFUTED` verdict in v0.1.
- **Change impact** — `reassess` returns `UNCHANGED`, `CARRY_FORWARD`,
  `REVIEW_REQUIRED` or `NOT_EVALUABLE`; only a lost qualifying reviewer
  (removed, no longer human, role lost, signing key no longer bound) counts
  against carry-forward. It never silently promotes a v1 review into a
  v2-scoped receipt.

## What it does NOT prove

- that a signer actually read, understood or remembered the text;
- that the review was good, safe, lawful or approved (a `rejected` decision is
  still a review that happened);
- that `kind: human` is true beyond the roster's own assertion; or that the
  roster issuer is authoritative;
- trusted time, key revocation or key history;
- a W3C standard, nor that any standards body has endorsed this.

See [`docs/THREAT-MODEL.md`](docs/THREAT-MODEL.md) for the full list.

## Status and provenance

- **Group status (checked 2026-12-14):** proposed, **3 sponsors**, group not yet
  launched. The author is one of the 3 supporters of the proposal creation;
  that is a supporter, not a member, chair or editor. There is no formal role
  or authority to claim from this.
- The proposal: <https://www.w3.org/community/blog/2026/12/14/proposed-group-persistent-human-ai-teams-on-the-web-community-group/>
- One-page input intended for the group's public list after launch:
  [`docs/W3C-INPUT.md`](docs/W3C-INPUT.md).

## Verification and provenance

- `MANIFEST.sha256` lists sha256 of every shipped file except itself;
  `MANIFEST.json` holds per-file sha256/size and the generated date.
  `python tools/verify_manifest.py` checks the tree.
- `tools/build_cases.py` is the deterministic generator for the signed test
  vectors: test keys are derived from public fixed strings and are **test
  only**. Regenerating should reproduce the fixtures byte-for-byte.
- CI: `.github/workflows/verify.yml` runs the conformance suite, the
  clean-room selftests and cross-check, the deterministic fixture regeneration
  check, and the manifest check on a clean checkout.

## License

Apache-2.0 for the code and text in this repository. This is a personal
pre-launch contribution, not an official W3C submission. If the material is
later contributed to the Community Group under its process, that contribution
is governed by the group's CLA.

## Comment

Please open a GitHub issue. The most useful criticism is a concrete fixture
that the evaluator gets wrong: add a case, give the expected verdict and a
reason, and state what existing vocabulary would have answered it better.
