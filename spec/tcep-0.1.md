# Team-Change Evidence Profile (TCEP) 0.1

**An executable, claim-bound answer to the first test of the proposed W3C
Persistent Human–AI Teams on the Web Community Group.**

| | |
|---|---|
| Status | Individual pre-launch contribution draft, 2026-12-14 |
| Author | Xinghua Zhao — individual expert, no organisation represented |
| Profile identifier | `tcep/0.1` |
| This document | **not** a W3C Community Group Report, **not** a W3C Standard, not adopted or endorsed by W3C or any organisation |

> The group's first test is whether a publishing service can infer human
> review of a specific text from a meeting record of approval alone.
> TCEP 0.1 makes that question executable: **a meeting record alone is not
> enough → `NOT_EVALUABLE` with a named reason; a qualifying review receipt
> makes it `ESTABLISHED`.**
>
> It also makes the change question executable. A claim is scoped to the
> `participantSetDigest` it cites; a different snapshot is a new scope, never a
> silent amendment to earlier evidence. A separate **conservative
> carry-forward test** asks whether a quorum of the original qualifying
> reviewers still qualify in the new snapshot — so an unrelated added agent
> does not by itself destroy the old review, while a reviewer losing their
> role or key does trigger `REVIEW_REQUIRED`.

TCEP 0.1 is deliberately small: one claim type, one signature algorithm, one
canonical byte representation, one reference evaluator, and a published set of
positive, negative and team-change fixtures. It is a strawman for discussion,
not a finished standard.

## 1. Scope

### 1.1 In scope

TCEP 0.1 defines:

- the **`human_review` claim**: at least `quorum` distinct human reviewers,
  each holding the required role in the cited participant set, signed a review
  receipt for the exact subject digest under the cited configuration;
- digest-addressed **review configurations** and **participant sets**
  (team snapshots);
- an **Ed25519 review-receipt envelope**;
- a deterministic evaluator returning **`ESTABLISHED`** or **`NOT_EVALUABLE`**
  plus reason codes;
- the **scope rule** for a team change: a claim cites a participant-set digest;
  a different snapshot cannot be substituted for it; and
- the **conservative carry-forward test** (`assess_change` / CLI `reassess`):
  `UNCHANGED`, `CARRY_FORWARD`, `REVIEW_REQUIRED`, `NOT_EVALUABLE`.

### 1.2 Out of scope

TCEP 0.1 does not:

- prove that a signer actually read, understood or remembered a text. It
  records an attributable assertion of `reviewed`; a signature is not a
  measurement of cognition;
- decide whether the text is good, safe, lawful, correct or approved. The
  `decision` field is recorded but does not change the `human_review` verdict:
  a reviewing human may conclude "approved" or "rejected"; both show a review;
- authenticate the real-world identity behind a key, prove a key belongs to a
  person rather than an organisation, or distinguish a human from a very
  convincing agent. `kind: human` is a roster statement; access to the key is
  the testable part;
- provide trusted time, transparency, revocation or key-history infrastructure;
- prescribe a general delegation language, policy engine, or all team claims.
  It offers one claim and one change rule to test.

## 2. Conformance language

The key words MUST, MUST NOT, REQUIRED, SHOULD, SHOULD NOT and MAY are to be
interpreted as in RFC 2119 / RFC 8174. Because this is a private pre-standard
draft, "conforming implementation" here means a program that reproduces the
decisions in `cases/expected.json` and follows the algorithm in §4.

A conforming evaluator MUST be deterministic, offline, and fail closed: any
missing, malformed, mismatched or untrusted input produces `NOT_EVALUABLE`,
with at least one reason code. It MUST NOT return `ESTABLISHED` from an empty,
untrusted or mismatched input.

## 3. Data model

### 3.1 Digests and TCEP-JSON-1

- A **digest** is `sha256:` followed by 64 lowercase hexadecimal characters.
- A **digest of an object** is `sha256:` followed by the hex SHA-256 of the
  canonical bytes defined below.
- **TCEP-JSON-1 canonical bytes** of a JSON value are:
  UTF-8, object keys sorted by Unicode code point, no insignificant
  whitespace, non-ASCII characters literal (`ensure_ascii=False`), no NaN or
  Infinity, and no floating-point values. TCEP 0.1 objects contain strings,
  booleans, null, arrays, objects and small integers only.
- Duplicate JSON member names are invalid. An evaluator MUST reject them.
- This is a deliberately restricted canonicalisation, not a claim to implement
  RFC 8785 (JCS). A future revision should adopt JCS if it adopts a general
  numeric or Unicode scope.

### 3.2 Case and claim

A **case file** is one JSON object:

```json
{
  "profile": "tcep/0.1",
  "id": "valid-01",
  "claim": {
    "kind": "human_review",
    "subjectDigest": "sha256:…",
    "configurationDigest": "sha256:…",
    "participantSetDigest": "sha256:…"
  },
  "evidence": {
    "configurations": [],
    "participantSets": [],
    "receipts": [],
    "meetingRecords": []
  },
  "trustedKeys": {"key-id": {"algorithm": "Ed25519", "publicKey": "…"}}
}
```

- `profile` MUST be `tcep/0.1`.
- The only `claim.kind` in this version is `human_review`. Other kinds are
  `UNSUPPORTED_CLAIM`.
- The three digests name the exact text, the review configuration and the
  participant set **to which the claim is scoped**. They are not free text.
- `id` is an informative case identifier.
- `trustedKeys` is an out-of-band trust input (e.g. pinned by the relying
  party): it is not evidence supplied by the reviewer. `algorithm` MUST be
  `Ed25519`; `publicKey` is the unpadded base64url encoding of a raw 32-byte
  Ed25519 public key.

### 3.3 Review configuration

A configuration is a digest-addressed JSON object:

```json
{
  "profile": "tcep.review-configuration/0.1",
  "id": "single-reviewer",
  "requiredRole": "reviewer",
  "requiredAction": "reviewed",
  "quorum": 1
}
```

- Its digest is computed over all fields shown. A configuration that is edited
  after a digest was cited no longer matches that digest.
- `quorum` is an integer ≥ 1: the number of **distinct reviewer principals**
  needed. Two receipts by the same reviewer count once.
- `requiredRole` is looked up in the reviewer's `roles` list.
- For `human_review`, `requiredAction` MUST be exactly `"reviewed"` and the
  receipt's `action` MUST equal it. Any other configured value is
  `INVALID_CONFIGURATION`. In particular, `"approved"` is not a synonym for
  `"reviewed"` even if the configuration tries to say it is.
- The evaluator does not prescribe *which* role name or quorum a deployment
  should use; it checks the configuration that was cited.

### 3.4 Participant set (team snapshot)

A participant set is a digest-addressed roster snapshot:

```json
{
  "profile": "tcep.participant-set/0.1",
  "team": "team-alpha",
  "version": "v1",
  "validFrom": "2026-12-01T00:00:00Z",
  "validUntil": "2026-12-10T23:59:59Z",
  "members": [
    {"principal": "alice", "kind": "human", "roles": ["reviewer"], "keys": ["alice-2026"]},
    {"principal": "reviewer-agent", "kind": "agent", "roles": ["reviewer"], "keys": ["reviewer-agent-2026"]}
  ]
}
```

- Its digest is computed over the whole snapshot object. Any change to a
  member's kind, roles, keys, the team id, the version or the validity interval
  changes the digest. That new digest is a **new scope**.
- `validFrom` / `validUntil` are RFC 3339 timestamps with an explicit offset.
  The interval is inclusive at both ends for `human_review`; a usable snapshot
  requires `validFrom < validUntil` (an equality or reversed bounds invalidates
  the snapshot).
- `member.kind` MUST be `human` or `agent`; another value invalidates the
  snapshot. Only `human` qualifies for `human_review`, even if an `agent`
  holds the required role.
- A principal named in a receipt is only a reviewer if the authorisation key
  that signed that receipt (`signature.keyId`) is in that same member's `keys`
  list. A signature alone does not make somebody a member of the roster.
- The snapshot is a claim about who was in the team for the stated interval.
  TCEP does not prove that the roster itself is authoritative; that comes from
  the issuer, governance process or relying party that trusts it.

### 3.5 Review receipt

A **review receipt payload** is:

```json
{
  "profile": "tcep.review-receipt/0.1",
  "receiptId": "rcpt-alice-001",
  "subjectDigest": "sha256:…",
  "configurationDigest": "sha256:…",
  "participantSetDigest": "sha256:…",
  "reviewer": "alice",
  "action": "reviewed",
  "decision": "approved",
  "reviewedAt": "2026-12-05T10:00:00Z"
}
```

The **envelope** adds a detached signature over the payload:

```json
{
  "payload": { "…": "…" },
  "signature": {"algorithm": "Ed25519", "keyId": "alice-2026", "value": "b64url…"}
}
```

- `signature.value` is the unpadded base64url encoding of the 64-byte Ed25519
  signature over:
  `b"tcep/0.1 review-receipt\n"` followed by the TCEP-JSON-1 canonical bytes
  of `payload` (the domain separator is ASCII and includes the newline).
- `signature.keyId` MUST be looked up in `trustedKeys`; a key present only in
  the receipt or in a roster is not trusted for that reason.
- `reviewer` is the principal making the assertion. It MUST be in the cited
  participant set and the signing `keyId` MUST be one of that member's `keys`.
- `reviewedAt` is the assertion's claimed review time; it MUST be an RFC 3339
  timestamp inside the cited participant set's validity interval. It is not an
  independent timestamp; TCEP does not provide trusted time.
- `decision` is informative and MAY be any string. `human_review` asks whether
  a human attested a review, not whether the reviewer approved.
- `action` MUST be `"reviewed"` (the configuration's `requiredAction` is forced
  to this value). A record that says only "approved" does not become a review
  receipt by relabelling the claim or by editing a configuration.

### 3.6 Meeting records

`evidence.meetingRecords` MAY contain narrative records such as minutes. TCEP
0.1 **does not treat any field of them as evidence of a review**. They can
contain context and they are useful as a pointer to receipts, but a record of
approval — even one that quotes a digest — is not a review receipt. This is a
deliberate default, not a verification gap the evaluator hides: when receipts
are absent the result includes `MEETING_RECORD_ALONE`.

## 4. Evaluation algorithm

Input: one case object. Output: a result object.

1. **Shape.** Check `profile` equals `tcep/0.1`; check claim kind is
   `human_review`; check the three claim digests are present. On any failure
   return `NOT_EVALUABLE` with the corresponding code.
2. **Resolve digests locally.** Compute the digest of every configuration and
   every participant set supplied in `evidence`. Look up the configuration and
   participant set whose computed digest equals the claim's digest. Never trust
   a self-declared digest field; if no object hashes to the claim digest,
   return `UNKNOWN_CONFIGURATION` / `UNKNOWN_PARTICIPANT_SET`.
3. **Validate configuration and snapshot.** Require a non-empty
   `requiredRole`, `requiredAction == "reviewed"`, an integer `quorum ≥ 1`;
   require a parsable `validFrom < validUntil` and a list of members. Failure
   is `INVALID_CONFIGURATION` / `INVALID_PARTICIPANT_SET`. Public-key material
   is checked for aliasing: if two distinct principals' listed key ids resolve
   to the same raw Ed25519 public key in `trustedKeys`, the snapshot is
   `INVALID_PARTICIPANT_SET`.
4. **For every receipt envelope**, in any order:
   1. verify the envelope structure and the Ed25519 signature with
      `trustedKeys`. Failure reason: `INVALID_SIGNATURE`, `UNTRUSTED_KEY`,
      `UNSUPPORTED_SIGNATURE_ALGORITHM`, `INVALID_PUBLIC_KEY`, etc.;
   2. require its `subjectDigest`, `configurationDigest` and
      `participantSetDigest` to equal the three claim digests. A mismatch is a
      reason (`SUBJECT_DIGEST_MISMATCH`, …); that receipt does not count toward
      this claim;
   3. look up `reviewer` in the participant set
      (`REVIEWER_NOT_IN_PARTICIPANT_SET`); require the signing key id to be in
      that member's `keys` (`REVIEWER_KEY_NOT_BOUND`); require
      `kind == "human"` (`REVIEWER_NOT_HUMAN`); require `requiredRole` in the
      member's `roles` (`REVIEWER_LACKS_ROLE`);
   4. require `reviewedAt` to parse with an explicit offset and fall inside the
      snapshot interval (`INVALID_TIMESTAMP`,
      `REVIEW_OUTSIDE_ROSTER_VALIDITY`);
   5. require `payload.action == requiredAction` (`ACTION_NOT_ACCEPTED`).
   Each receipt that passes all of these contributes its `reviewer` principal
   to a **set**; the same reviewer cannot satisfy quorum twice.
5. **Verdict.** If the set has at least `quorum` distinct principals, return
   `ESTABLISHED` with `qualifyingReviewers` sorted and no reasons. Otherwise
   return `NOT_EVALUABLE`: `QUORUM_NOT_MET` if at least one receipt qualified
   but the set is too small, or the applicable reason codes from the failed
   receipts; if there were no receipts at all, `NO_REVIEW_RECEIPT` (and
   `MEETING_RECORD_ALONE` if meeting records were supplied).

The evaluator's result object also carries `qualifyingReviewers`,
`qualifyingReceipts` (receiptId, reviewer and signing keyId of qualifying
receipts), `matchedReceiptIds`, `dependencies` (the three digests from §3.2),
the `verifier` name/version, and `reasons` (a sorted array of reason-code
strings).
`ESTABLISHED` means only: the supplied evidence satisfies this profile for the
claim as scoped by its three digests.

## 5. Team-change semantics: scope, then a conservative carry-forward test

Two operations must not be conflated.

### 5.1 Direct evaluation is snapshot-scoped

**Scope rule.** A receipt is evidence for the `participantSetDigest` it cites.
A claim is answered against the participant-set object whose computed digest
is its `participantSetDigest`. Those digests are opaque to humans, but they are
the comparison key.

- A historical claim scoped to snapshot `v1` **remains established** after the
  team moves to `v2`. It is still true that v1's named human reviewed the text
  at that time (assuming its other bindings check).
- Simply relabelling a claim as scoped to `v2` while presenting a `v1` receipt
  is **not** allowed: `evaluate` returns `NOT_EVALUABLE` with
  `PARTICIPANT_SET_MISMATCH`. Evidence is tied to its snapshot and cannot be
  promoted by changing the claim text.
- The snapshot is a description, not a verdict on capability. Claims about
  "the team can now do X" or "the team passed X%" need their own evidence;
  TCEP 0.1 only gives a scope rule for `human_review`.

### 5.2 Reassess: only dependency-relevant changes break carry-forward

A team change does **not** automatically invalidate every earlier review.
Adding an agent or changing an unrelated person's role must not by itself
erase the fact that Alice reviewed the text, nor make that same review
unusable for ever.

`assess_change(case, new_roster)` — CLI: `tcep.py reassess` — is a separate,
explicit carry-forward test for a case that `evaluate` already marks
`ESTABLISHED`:

1. If the new snapshot is invalid, or belongs to a different team, return
   `NOT_EVALUABLE` (`INVALID_NEW_PARTICIPANT_SET` / `DIFFERENT_TEAM`). If the
   original case is not established, return `NOT_EVALUABLE` with
   `BASIS_NOT_ESTABLISHED`.
2. If the new snapshot has the same digest as the original, return
   `UNCHANGED`.
3. Otherwise look at every receipt that contributed a qualifying reviewer in
   the original evaluation. That reviewer still qualifies under the new
   snapshot only if it still contains the same `principal`, with
   `kind == "human"`, the same `requiredRole`, and the receipt's signing
   `keyId` is still in that member's `keys` list.
4. If at least `quorum` distinct original qualifying reviewers still qualify,
   return **`CARRY_FORWARD`**.
5. Otherwise return **`REVIEW_REQUIRED`**, with `lostReviewers` entries and
   reason codes: `REVIEWER_REMOVED`, `REVIEWER_NOT_HUMAN`,
   `REVIEWER_LACKS_ROLE`, `REVIEWER_KEY_NOT_BOUND`. The result also carries
   `stillQualifyingReviewers`, the old/new digests, and an informative
   `rosterDiff`.

This is a **proposed default policy for TCEP 0.1**, not a universal rule: a
review can be carried forward without a new signature only if a quorum of the
reviewers who made it still qualify in the new snapshot. Additions and
unrelated changes are not grounds to invalidate. A group can choose a stricter
policy; the report supplies the facts it needs. `CARRY_FORWARD` is not a claim
that every member, or any newly added agent, reviewed the text: it is only
that the identified original human reviewers still pass the same role/key
test against the new snapshot.

**Time scope.** `CARRY_FORWARD` is a qualification-only conclusion, not a
re-evaluation of `human_review` against the new snapshot. The old
`reviewedAt` need not fall inside the new snapshot's validity interval — that
is the point of carrying an older review forward. For example, `alice`
reviewed on 2026-12-05 under v1; v2 starts on 2026-12-11. `evaluate` of a
claim explicitly scoped to v2 still returns `NOT_EVALUABLE` for that receipt
(`PARTICIPANT_SET_MISMATCH`), and a fresh v2 receipt inside v2's interval is
what makes a v2-scoped claim `ESTABLISHED` (see valid/05). `assess_change`
therefore emits `scope: "carry_forward_qualification"` and
`equivalentToEstablishedForNewSnapshot: false` (it is true only for
`UNCHANGED`, where the digest is the same snapshot). Do not report a
`CARRY_FORWARD` as "the new snapshot's `human_review` claim is established".

Fixtures `change-01`…`change-07` exercise exactly this:

| Fixture | New snapshot change | Result |
|---|---|---|
| change-01 | same snapshot | `UNCHANGED` |
| change-02 | `clerk-agent` added, `carol` promoted; `alice` unchanged | `CARRY_FORWARD` (quorum 1, alice remains qualified) |
| change-03 | alice loses `reviewer` role | `REVIEW_REQUIRED`, `REVIEWER_LACKS_ROLE` |
| change-04 | alice's signing key rotated away | `REVIEW_REQUIRED`, `REVIEWER_KEY_NOT_BOUND` |
| change-05 | quorum 2; bob removed, alice still qualifies | `REVIEW_REQUIRED`, `REVIEWER_REMOVED` |
| change-06 | quorum 1; unrelated bob removed | `CARRY_FORWARD` (alice remains) |
| change-07 | base evidence alone is not established | `NOT_EVALUABLE`, `BASIS_NOT_ESTABLISHED` |

`python tools/tcep.py diff old.json new.json` is an informative helper, not
part of verification. Its output in `cases/rosters/diff-v1-v2.json` shows the
fixture change: `clerk-agent` added and `carol` promoted from observer to
reviewer. It is not itself a verdict about a claim. The dependency-aware test
is `assess_change`, not "any digest difference means stale".

## 6. Security and honesty considerations

- **Trust anchor.** `trustedKeys` is an input. A key embedded in a record
  proves nothing about the issuer. This profile does not solve key
  distribution, identity proofing, key rotation, compromise or revocation;
  those need the surrounding ecosystem (e.g. transparency logs, status lists,
  issuer governance).
- **Human-ness is a roster assertion.** `kind: human` can be wrong or gamed.
  TCEP's verifiable part is that a named principal with that roster entry and
  key made the assertion. It does not measure cognition. This limit is
  intentional: claiming otherwise would make the receipt weaker, not stronger.
- **Time.** `reviewedAt` is signed but chosen by the signer; inclusion in an
  append-only log or a trusted timestamp would be separate evidence. The
  roster's validity interval is a scope bound, not a clock.
- **Quorum is distinct principals, not receipt count.** Sybil identities are
  only as good as the roster that admits them.
- **Silence is not refutation.** Missing evidence, absent trust and invalid
  signatures return `NOT_EVALUABLE`, never a false claim of wrongdoing. This
  version has no "REFUTED" verdict.
- **What `NOT_EVALUABLE` means.** It means "this supplied evidence bundle does
  not establish the claim". It is not a factual finding that no review
  happened. A per-receipt reason such as `REVIEWER_NOT_HUMAN` or
  `ACTION_NOT_ACCEPTED` describes why that receipt did not count; it is not a
  verdict about the person's status or intent.
- **Only a scoped claim is established.** `ESTABLISHED` is not "the team is
  approved", "the review was adequate", or "the text is correct".
- **Privacy.** A digest can be a commitment rather than a disclosure. Minimal
  evidence should avoid putting full text or unnecessary personal data in a
  receipt. TCEP does not define disclosure policies.

## 7. Conformance suite

`python tools/run_conformance.py` runs 35 claim cases (8 positive, 27
negative) and 7 change-impact cases. Every negative case returns
`NOT_EVALUABLE` and a named reason; `expected.json` also asserts the
qualifying reviewers for positives. The runner includes a negative control (a
deliberately wrong expectation must be rejected).

Cases cover: one and two reviewers; a rejected decision that still shows a
review; historical claim after v1→v2; a fresh review under v2; meeting record
alone; meeting record that quotes a digest but has no receipt; digest
mismatch; agent reviewer; role absent; reviewer not in roster; roster digest
mismatch; tampered signature; untrusted key; review outside validity; approval
that is not a review action; quorum not met; old-roster receipt for a
current-team claim; unknown configuration; key not bound to principal;
missing evidence; missing digest; unsupported claim; quorum needing distinct
reviewers; invalid configuration; configuration mismatch; duplicate principal
or shared key; malformed digest value; configured approval action; an alias
public key shared across principals; non-RFC-3339 timestamp.

`python tools/tcep.py evaluate <case.json>` prints one result JSON object.
`python tools/tcep.py reassess <case.json> <new-roster.json>` prints the
conservative carry-forward test; `cases/change.json` lists its seven fixtures.

## 8. Open questions for the group

1. Is `human_review` the right name and granularity for the first test, or
   should the profile separate *review occurred* from *review approved*?
2. Does an acceptable participant-set object belong in existing delegation /
   provenance / verifiable-credential vocabularies rather than here? TCEP
   only supplies the scope rule and test fixtures.
3. What minimum evidence would a publishing service accept in practice: one
   reviewer, a quorum, a named role? The configuration carries the choice.
4. How should key compromise and retrospective invalidation be represented
   without rewriting the historical claim?
5. Which existing vocabularies should this be mapped to first? This is a
   strawman; comparison with existing work is in `docs/LANDSCAPE.md`.

## Appendix A — Reason codes emitted by the reference evaluator

`UNSUPPORTED_PROFILE`, `MISSING_CLAIM`, `UNSUPPORTED_CLAIM`,
`MISSING_SUBJECT_DIGEST`, `MISSING_CONFIGURATION_DIGEST`,
`MISSING_PARTICIPANT_SET_DIGEST`, `INVALID_SUBJECT_DIGEST`,
`INVALID_CONFIGURATION_DIGEST`, `INVALID_PARTICIPANT_SET_DIGEST`,
`MISSING_EVIDENCE`, `UNKNOWN_CONFIGURATION`,
`UNKNOWN_PARTICIPANT_SET`, `INVALID_CONFIGURATION`, `INVALID_PARTICIPANT_SET`,
`MALFORMED_EVIDENCE`, `MALFORMED_RECEIPT`, `UNSUPPORTED_RECEIPT_PROFILE`,
`UNSUPPORTED_SIGNATURE_ALGORITHM`, `UNTRUSTED_KEY`, `INVALID_PUBLIC_KEY`,
`INVALID_SIGNATURE`, `SUBJECT_DIGEST_MISMATCH`,
`CONFIGURATION_DIGEST_MISMATCH`, `PARTICIPANT_SET_MISMATCH`,
`REVIEWER_NOT_IN_PARTICIPANT_SET`, `REVIEWER_KEY_NOT_BOUND`,
`REVIEWER_NOT_HUMAN`, `REVIEWER_LACKS_ROLE`, `INVALID_TIMESTAMP`,
`REVIEW_OUTSIDE_ROSTER_VALIDITY`, `ACTION_NOT_ACCEPTED`, `QUORUM_NOT_MET`,
`NO_QUALIFYING_REVIEW_RECEIPT`, `NO_REVIEW_RECEIPT`, `MEETING_RECORD_ALONE`.

## Appendix B — Worked example

`valid/01-one-human-review.json`:

- `subjectDigest` = the sha256 of `samples/draft-text.txt` bytes, exactly:
  `sha256:1061a756a85522a07902f2344749da619f22863b7e576c657523b8ec61da6f49`
- configuration `single-reviewer`: required role `reviewer`, action
  `reviewed`, quorum 1 → digest
  `sha256:99995ce49ef83be2c9efec9e7a8255c8f7b38cf994a0b10a7f2e0e4bd3fc509d`
- roster `v1` → digest
  `sha256:b42bfdbd420f3bad6e1c364456588ab436466962ec7f008d2717638ef47b0a86`
- `receipt` by `alice` with `alice-2026`, Ed25519-signature over the canonical
  payload, `reviewedAt 2026-12-05T10:00:00Z`.

Result: `{"verdict": "ESTABLISHED", "qualifyingReviewers": ["alice"], …}`.

Changing only the roster (v1 → v2) and keeping the same receipt:

- claim scoped to v1 → `ESTABLISHED` (the historical fact survives);
- claim scoped to v2 → `NOT_EVALUABLE`, reasons include
  `PARTICIPANT_SET_MISMATCH`.

`reassess valid/01-one-human-review.json cases/rosters/roster-v2.json` returns
`CARRY_FORWARD` with `stillQualifyingReviewers: ["alice"]`: the v2 snapshot
added `clerk-agent` and promoted `carol`, but the quorum-1 reviewer `alice`
still holds the reviewer role and key. Removing alice's role or rotating her
signing key returns `REVIEW_REQUIRED`. This pair is the smallest reproducible
demonstration of the group's first test and of the team-change rule.
