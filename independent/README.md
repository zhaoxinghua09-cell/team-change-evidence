# TCEP 0.1 clean-room implementation (`tcep_alt.py`)

Date: **2026-12-14**

## What this is

This directory contains an independent, clean-room implementation of the
TCEP 0.1 evaluator, written from:

- `spec/tcep-0.1.md`
- `schema/tcep-case-0.1.schema.json`
- the structure of `cases/valid/01-one-human-review.json` (the one case file
  the task allowed reading)

No reference implementation, builder, conformance runner, expected results,
other case files, roster files, or project documentation were read or
imported. In particular, this code does not import `tools/tcep.py` and does
not read `cases/expected.json` or `cases/change.json`.

**Independence statement.** This is an independent implementation written by
the **same model in a fresh context**, from the specification alone. It is
not an external human or third-party implementer and is not an organizational
second opinion. It is useful as a specification-clarity cross-check, not as
evidence of genuinely external independent reproduction.

## Files

- `tcep_alt.py` — the evaluator and CLI.
- `selftest_tcep_alt.py` — self-tests that generate fresh Ed25519 keys and
  synthetic cases/rosters inside `independent/`; it also uses the one allowed
  valid case and a v2 roster derived in memory from that case.
- `README.md` — this file.

Only `independent/` was written. No spec, case, tool, or other project file
was modified.

## Usage

From the `team-change-evidence/` directory:

```powershell
python independent/tcep_alt.py evaluate cases/valid/01-one-human-review.json
python independent/tcep_alt.py reassess CASE.json NEW_ROSTER.json
```

Both commands print one JSON object to stdout. Evaluation outcomes
(`ESTABLISHED` / `NOT_EVALUABLE`) and reassessment outcomes (`UNCHANGED` /
`CARRY_FORWARD` / `REVIEW_REQUIRED` / `NOT_EVALUABLE`) exit with status `0`;
bad CLI usage exits `2`. A missing/unreadable/malformed input file is reported
fail-closed in the result JSON (see limitations below), not as an uncaught
traceback.

Requires Python 3.13 and the already-installed `cryptography` package for
Ed25519 verification. `selftest_tcep_alt.py` additionally uses `cryptography`
to generate test keys.

### Result shape

`evaluate` result fields:

```json
{
  "verdict": "ESTABLISHED or NOT_EVALUABLE",
  "qualifyingReviewers": ["sorted", "principals"],
  "qualifyingReceipts": [
    {"receiptId": "...", "reviewer": "...", "keyId": "..."}
  ],
  "matchedReceiptIds": ["sorted unique receipt ids of qualifying receipts"],
  "dependencies": {
    "subjectDigest": "sha256:...",
    "configurationDigest": "sha256:...",
    "participantSetDigest": "sha256:..."
  },
  "verifier": {"name": "tcep_alt", "version": "0.1.0"},
  "reasons": ["sorted", "unique", "reason codes"]
}
```

`reassess` result additionally contains:

- `status`
- `stillQualifyingReviewers` (sorted principal names)
- `lostReviewers` (sorted list of `{"reviewer": "<principal>", "reasons": [...]}`)
- `reasons` (sorted unique loss reason codes; error codes for `NOT_EVALUABLE`)
- `oldParticipantSetDigest` / `newParticipantSetDigest`
- `rosterDiff` (informative; format below)
- `scope: "carry_forward_qualification"`
- `equivalentToEstablishedForNewSnapshot` (true only for `UNCHANGED`)
- `basisVerdict` / `basisReasons` for `BASIS_NOT_ESTABLISHED` diagnostics
- `verifier`

Reason codes are drawn from Appendix A of the spec. The implementation also
uses `QUORUM_NOT_MET` and `NO_QUALIFYING_REVIEW_RECEIPT` exactly in the
circumstances described under ambiguities below.

## Self-tests run

```powershell
python -m py_compile independent/tcep_alt.py independent/selftest_tcep_alt.py
python independent/selftest_tcep_alt.py
```

Observed result on 2026-12-14:

```text
tcep_alt selftest: 49 passed, 0 failed, 49 total
```

The self-tests cover canonicalisation and the two digest vectors printed in
spec Appendix B, strict JSON rejection, the allowed valid case, all main
receipt failure classes, quorum/distinct-reviewer behavior, shared-public-key
aliasing, invalid/unknown configuration and roster handling, timestamps at
the inclusive boundaries, all four reassess statuses, loss reasons, and the
two CLI subcommands. The CLI was also run directly on the allowed case:

```powershell
python independent/tcep_alt.py evaluate cases/valid/01-one-human-review.json
```

Observed: `verdict: ESTABLISHED`, `qualifyingReviewers: ["alice"]`,
`reasons: []`. A v2 roster derived from that case (adding `clerk-agent`,
promoting `carol`, new validity window) yielded CLI `reassess` status
`CARRY_FORWARD`, `stillQualifyingReviewers: ["alice"]`, `lostReviewers: []`.

These are self-tests only; the project conformance runner and
`cases/expected.json` were deliberately not consulted.

## Ambiguities and choices

The following points were not fully determined by the spec text. The choice
made in `tcep_alt.py` is given for each; all are candidates for spec
clarification.

1. **§3.1 / §4.1 — strict JSON and reason attribution.** Duplicate member
   names, floating-point numbers, `NaN`/`Infinity`, a leading BOM, invalid
   UTF-8, and malformed JSON are rejected at parse time. For `evaluate` the
   result is `NOT_EVALUABLE` with `MALFORMED_EVIDENCE`; for `reassess` an
   invalid new roster gives `INVALID_NEW_PARTICIPANT_SET`. Duplicate names
   inside a receipt payload therefore surface as `MALFORMED_EVIDENCE`, not
   `MALFORMED_RECEIPT`. A float in a configuration (for example
   `"quorum": 1.0`) is also `MALFORMED_EVIDENCE`, whereas `quorum: 0`,
   `quorum: -1`, booleans and non-integer strings give
   `INVALID_CONFIGURATION`.

2. **§4.1 — shape failures are accumulated.** Missing/wrong `profile` gives
   `UNSUPPORTED_PROFILE`; missing/non-object `claim` gives `MISSING_CLAIM`;
   missing or non-`human_review` `kind` gives `UNSUPPORTED_CLAIM`; an absent
   digest field gives the corresponding `MISSING_*`, while a present
   non-matching value (including `null` or wrong type) gives the
   corresponding `INVALID_*`. All shape failures found are returned together
   (sorted, deduplicated) before further evaluation. The spec does not say
   whether to stop at the first shape failure.

3. **§4.1 / §3.2 — missing/malformed `trustedKeys`.** A missing or non-object
   `trustedKeys` is treated as an empty trust store rather than immediately
   `MALFORMED_EVIDENCE`; each receipt that needs a key then fails with
   `UNTRUSTED_KEY` (or the claim ends with `NO_REVIEW_RECEIPT` if there are
   no receipts). This follows the fail-closed behavior in §4.4.1.

4. **§3.2 / §4.2 — evidence containers.** Missing or `null` `evidence` gives
   `MISSING_EVIDENCE`. An `evidence` value that is not an object, a missing
   or non-list `configurations`/`participantSets`/`receipts`, or a present
   non-list `meetingRecords` gives `MALFORMED_EVIDENCE` and early return.
   `meetingRecords` absent defaults to `[]`. Non-object entries inside the
   configuration/participant-set lists are ignored for digest resolution; if
   no usable object matches, the result is `UNKNOWN_CONFIGURATION` /
   `UNKNOWN_PARTICIPANT_SET` rather than `MALFORMED_EVIDENCE`.

5. **§4.2–§4.3 — resolution/validation is fatal and accumulated.** Both the
   cited configuration and cited participant set are resolved by computed
   canonical digest, then validated. `UNKNOWN_*` / `INVALID_*` reasons for
   both are accumulated (for example both `UNKNOWN_CONFIGURATION` and
   `UNKNOWN_PARTICIPANT_SET` if neither resolves), and the evaluator returns
   before examining receipts. The spec says to return on failure but does not
   state whether independent failures should be combined.

6. **§3.3 / §4.3 — configuration validity beyond the listed three checks.**
   In addition to non-empty `requiredRole`, `requiredAction == "reviewed"`,
   and integer `quorum >= 1` (JSON booleans are not integers here), the
   implementation requires `profile == "tcep.review-configuration/0.1"` and
   string `id`, following §3.3 and the schema. Any failure is
   `INVALID_CONFIGURATION`. Extra fields are allowed and included in the
   digest.

7. **§3.4 / §4.3 — participant-set validity details.** Required beyond the
   explicit list: profile constant, string `team`/`version`, RFC 3339
   `validFrom`/`validUntil` with strict `validFrom < validUntil`, `members`
   a list of objects with string `principal`, `kind` in `{human, agent}`,
   and `roles`/`keys` lists of strings. An empty `members` list is allowed
   (the schema has no `minItems`, and the spec only says "a list of
   members"). A duplicate `principal` entry is treated as ambiguous and
   rejects the snapshot with `INVALID_PARTICIPANT_SET`; the spec does not
   explicitly address duplicate principal entries. Extra fields are allowed
   and included in the digest.

8. **§3.4 / §4.3 — public-key aliasing.** The alias check uses every distinct
   principal in the snapshot, not only reviewers. It resolves only
   `trustedKeys` entries with `algorithm == "Ed25519"` and a canonical
   unpadded base64url public key decoding to exactly 32 raw bytes. Invalid or
   absent trusted-key entries do not by themselves resolve and do not alias;
   they fail only if a receipt actually uses them (`UNTRUSTED_KEY` /
   `INVALID_PUBLIC_KEY` / `UNSUPPORTED_SIGNATURE_ALGORITHM`). Two distinct
   principals listing the same key id count as an alias; two different key
   ids resolving to the same raw public key also count. Aliasing within one
   principal is not an alias under the spec's "two distinct principals"
   wording. Any detected alias invalidates the whole snapshot with
   `INVALID_PARTICIPANT_SET`.

9. **§4.4 — ordering and accumulation inside a receipt.** The gate order is:
   envelope shape → receipt profile → signature shape/algorithm → trusted
   key lookup and public-key decoding → signature decoding and Ed25519
   verification → the three claim digest bindings → roster membership, key
   binding, human-ness and role → timestamp → action. Evaluation stops at
   the first failing gate group; within a group multiple applicable codes are
   reported (all three digest mismatches, or all applicable roster/timestamp/
   action faults). Dependent checks are skipped when their prerequisite is
   missing (for example, if the reviewer is absent only
   `REVIEWER_NOT_IN_PARTICIPANT_SET` is reported for the roster checks).
   An invalid signature stops before binding/membership checks. The spec
   lists the steps but does not prescribe stop-vs-accumulate behavior for
   all of them.

10. **§3.5 / §4.4.1–4.4.2 — receipt structure and reason mapping.** All
    payload fields required by the schema (`profile`, `receiptId`, the three
    digests, `reviewer`, `action`, `decision`, `reviewedAt`) must be present
    and strings, and `signature` must have string `algorithm`/`keyId`/
    `value`; otherwise `MALFORMED_RECEIPT`. A wrong receipt `profile` string
    is `UNSUPPORTED_RECEIPT_PROFILE` and is checked before signature
    verification. Extra payload fields are allowed and are covered by the
    signature. A signed payload digest that is a string but not a valid
    digest is treated as a digest mismatch (`SUBJECT_DIGEST_MISMATCH`, etc.)
    rather than `MALFORMED_RECEIPT`, because §4.4.2 states the requirement as
    equality with the claim digest. A signature `algorithm` other than
    `Ed25519`, or a trusted-key entry whose algorithm is not `Ed25519`, gives
    `UNSUPPORTED_SIGNATURE_ALGORITHM`. Absent `trustedKeys` key id gives
    `UNTRUSTED_KEY`; a present but non-object trusted entry or bad public key
    gives `INVALID_PUBLIC_KEY`; bad signature encoding/length or failed
    verification gives `INVALID_SIGNATURE`. The spec says "etc." and does not
    fix every mapping.

11. **§3.1 / §3.2 — base64url strictness.** Public keys must be unpadded,
    canonical base64url of exactly 32 bytes; signatures must be unpadded,
    canonical base64url of exactly 64 bytes. Padding, non-URL-safe
    characters, impossible lengths, non-canonical trailing bits, and wrong
    decoded lengths are rejected (`INVALID_PUBLIC_KEY` or
    `INVALID_SIGNATURE`). The spec states the encodings but does not list the
    reason code for every malformed encoding.

12. **§3.4 / §3.5 / §4.4.4 — RFC 3339 strictness.** The regex requires a
    four-digit year, `T` or `t` separator, full time, optional fractional
    seconds with one or more digits, and an explicit `Z`/`z` or `±HH:MM`
    offset. Offset hour must be ≤ 23 and minute ≤ 59. Space separators,
    missing offsets, non-four-digit years, invalid calendar dates/times, and
    non-ASCII digits are rejected (`INVALID_TIMESTAMP` for `reviewedAt`;
    invalid roster bounds give `INVALID_PARTICIPANT_SET`). Comparisons use
    exact rational seconds, avoiding float/boundary rounding. Lower-case
    `t`/`z` are accepted. RFC 3339 leap second `:60` is **not supported** by
    this implementation's Python date arithmetic and is rejected as invalid;
    this is a known limitation. Both interval endpoints are inclusive, as
    specified.

13. **§4.5 / §3.6 — verdict reason combinations.** If `receipts` has no
    entries, reasons are `NO_REVIEW_RECEIPT`, plus `MEETING_RECORD_ALONE`
    when `meetingRecords` is non-empty. If receipt entries exist but none
    qualifies, the failed-receipt codes are reported together with
    `NO_QUALIFYING_REVIEW_RECEIPT` (an Appendix A code not explicitly
    mentioned in the §4.5 prose). If at least one receipt qualifies but the
    distinct-reviewer set is below quorum, the failed-receipt codes are
    reported together with `QUORUM_NOT_MET`. If quorum is met, the verdict is
    `ESTABLISHED` with no reasons even if other receipts failed or were
    malformed. `MEETING_RECORD_ALONE` is emitted only when the receipt list is
    actually empty, not when it contains only invalid receipts. The spec's
    "or" in §4.5 leaves whether `QUORUM_NOT_MET` accompanies failed-receipt
    codes ambiguous; this implementation reports both.

14. **§4 — result helper fields.** `qualifyingReceipts` is a sorted array of
    objects `{receiptId, reviewer, keyId}` for every receipt that passes all
    checks (not just one per reviewer). `matchedReceiptIds` is the sorted
    unique set of `receiptId`s of those qualifying receipts; an alternative
    reading is "receipts whose digests matched the claim before other checks"
    — the spec does not define the field. `dependencies` is a three-key
    object with `null` for unavailable values on shape failures. `verifier`
    is `{"name": "tcep_alt", "version": "0.1.0"}`. The spec names the fields
    but not their exact JSON shapes. Empty/unreadable input file is reported
    as `MALFORMED_EVIDENCE` with `NOT_EVALUABLE` and exit 0.

15. **§5.2 — reassess precedence when several defects exist.** The
    implementation checks: (a) new roster unreadable/invalid →
    `NOT_EVALUABLE` `INVALID_NEW_PARTICIPANT_SET`; (b) original case not
    established → `NOT_EVALUABLE` `BASIS_NOT_ESTABLISHED`; (c) different
    team → `NOT_EVALUABLE` `DIFFERENT_TEAM`; (d) same digest → `UNCHANGED`;
    else carry-forward. The spec lists new-invalid/different-team first and
    basis-not-established second but does not define precedence when two
    conditions hold at once. For `BASIS_NOT_ESTABLISHED`, top-level
    `reasons` is exactly that code; original evaluation reasons are placed
    in the extra diagnostic field `basisReasons`.

16. **§5.2 — `lostReviewers`/reason shape and CARRY_FORWARD with losses.**
    `lostReviewers` is a list of objects `{reviewer, reasons}` rather than a
    list of plain names. Top-level `reasons` is the sorted unique union of
    loss codes for every lost original qualifier, including when the status
    is `CARRY_FORWARD` because other original qualifiers still meet quorum.
    For `NOT_EVALUABLE` both lists are empty; for `UNCHANGED`,
    `stillQualifyingReviewers` is the original qualifying list and
    `lostReviewers`/`reasons` are empty. The spec mentions `lostReviewers`
    entries and reason codes but does not define their JSON shape or whether
    CARRY_FORWARD carries loss reasons.

17. **§5.2 — reviewer with several qualifying receipts/keys.** The original
    evaluation records every qualifying receipt key id for a reviewer. Under
    the new roster that reviewer still qualifies if they are present, have
    `kind == "human"`, retain the original configuration's `requiredRole`,
    and **at least one** of those original qualifying receipts' signing key
    ids is still in the new member's `keys`. The reviewer is lost only if
    none of those keys remains bound (in addition to the other conditions).
    The spec says "the receipt's signing keyId" in the singular and does not
    define this multi-receipt case.

18. **§5.2 — carry-forward scope and diff.** The original cited
    configuration's `quorum` and `requiredRole` are used. The new roster must
    pass the same validity and aliasing checks as a directly cited snapshot;
    its `team` must equal the old team string; `reviewedAt` is deliberately
    **not** required to fall in the new interval (§5.2 time-scope rule). The
    spec does not define a `rosterDiff` schema; this implementation emits
    team/version/validFrom/validUntil `{from,to}` pairs,
    `addedMembers`/`removedMembers` principal-name lists, and
    `changedMembers` entries `{principal, changes: {kind|roles|keys:
    {from,to}}}`. `rosterDiff` is `null` when no valid old/new comparison
    exists. `scope` is always `"carry_forward_qualification"` on reassess
    results, and `equivalentToEstablishedForNewSnapshot` is true only for
    `UNCHANGED`.

19. **§5.2 — unreadable/malformed original case in reassess.** If the new
    roster is valid but the original case file is unreadable or malformed,
    the basis evaluation is `NOT_EVALUABLE`, so the reassess result is
    `NOT_EVALUABLE` with `BASIS_NOT_ESTABLISHED`. If the new roster file is
    unreadable or malformed, precedence gives
    `INVALID_NEW_PARTICIPANT_SET`. The spec does not describe file I/O
    failures.

## Limitations

- This is a small profile implementation, not a general JSON Schema validator,
  identity system, timestamp authority, revocation system, or policy engine.
  It inherits TCEP's other stated limits (§1.2, §6): a signature records an
  attributable assertion, not proof of reading or comprehension; roster
  `kind: human` is an assertion; `reviewedAt` is signer-chosen; trusted keys
  and roster authority are out-of-band inputs.
- Canonicalisation is the restricted TCEP-JSON-1 of §3.1, not RFC 8785 JCS.
  Inputs containing floating-point numbers, NaN/Infinity, duplicate member
  names, BOMs, or non-UTF-8 bytes are rejected.
- Leap second `:60` is not supported in timestamps (see ambiguity 12).
- Duplicate principal entries in a roster are rejected by this
  implementation even though the spec does not explicitly declare them
  invalid (see ambiguity 7). Empty rosters are allowed.
- The JSON shapes of `qualifyingReceipts`, `matchedReceiptIds`,
  `lostReviewers`, `rosterDiff`, and `verifier` are choices made here; only
  `verdict`/`status`, `qualifyingReviewers`/`stillQualifyingReviewers`, and
  `reasons` are directly described in the task's required output summary.
- The implementation has been tested only against its own generated cases
  and the one allowed valid case. It has not been compared with
  `cases/expected.json`, other cases, `cases/change.json`, or the reference
  evaluator, by design. Any disagreement with the reference suite should be
  read as a specification-clarity finding to investigate, not as proof that
  this implementation is correct.
- Same-model fresh-context status (stated above) limits how much
  independence this exercise demonstrates.
