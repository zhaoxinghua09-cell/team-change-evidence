# Threat model and honest limits for TCEP 0.1

This note says what an attacker (or a careless team) can try against the
profile, what the reference evaluator catches, and what it cannot catch.

## 1. The question being answered

A **`human_review` claim** says:

> At least `quorum` distinct human principals, holding `requiredRole` in the
> cited participant set, signed a review receipt for this exact text digest,
> under the cited review configuration, at a time inside that snapshot's
> validity interval.

It does **not** say the review was good, honest, thorough or approved.

## 2. Attacks the reference evaluator catches

| Attack | Example fixture | Outcome |
|---|---|---|
| Use only a meeting record | `invalid/01` | `NOT_EVALUABLE` + `MEETING_RECORD_ALONE` |
| Copy a text digest into minutes, still no receipt | `invalid/02` | `NOT_EVALUABLE` + `MEETING_RECORD_ALONE` |
| Receipt for a different text | `invalid/03` | `SUBJECT_DIGEST_MISMATCH` |
| Swap in an agent as reviewer | `invalid/04` | `REVIEWER_NOT_HUMAN` |
| Use a human with the wrong role | `invalid/05` | `REVIEWER_LACKS_ROLE` |
| Use a signer outside the roster | `invalid/06` | `REVIEWER_NOT_IN_PARTICIPANT_SET` |
| Edit the roster after the digest was cited | `invalid/07` | `UNKNOWN_PARTICIPANT_SET` |
| Edit a signed field after signing | `invalid/08` | `INVALID_SIGNATURE` |
| Sign with a key the relying party does not trust | `invalid/09` | `UNTRUSTED_KEY` |
| Claim a review outside the snapshot validity | `invalid/10` | `REVIEW_OUTSIDE_ROSTER_VALIDITY` |
| Relabel "approved" as "reviewed" | `invalid/11` | `ACTION_NOT_ACCEPTED` |
| Count one reviewer twice for quorum 2 | `invalid/19` | `QUORUM_NOT_MET` |
| Use a quorum-2 configuration with one reviewer | `invalid/12` | `QUORUM_NOT_MET` |
| Use a v1 receipt for a v2-scoped claim | `invalid/13` | `PARTICIPANT_SET_MISMATCH` |
| Use a configuration that is not the cited digest | `invalid/14` / `invalid/21` | `UNKNOWN_CONFIGURATION` / `CONFIGURATION_DIGEST_MISMATCH` |
| Have alice claim bob's key | `invalid/15` | `REVIEWER_KEY_NOT_BOUND` |
| Supply no evidence | `invalid/16` | `NO_REVIEW_RECEIPT` |
| Omit a digest / use another claim kind | `invalid/17` / `invalid/18` | `MISSING_SUBJECT_DIGEST` / `UNSUPPORTED_CLAIM` |
| Give a configuration with quorum 0 | `invalid/20` | `INVALID_CONFIGURATION` |
| Set a configuration's requiredAction to "approved" to turn approval into review | `invalid/25` | `INVALID_CONFIGURATION` |
| Use the same Ed25519 public key under two keyIds to satisfy quorum 2 | `invalid/26` | `INVALID_PARTICIPANT_SET` |
| Use a non-RFC-3339 timestamp (space separator) | `invalid/27` | `INVALID_TIMESTAMP` |
| Use a non-digest string as a claim digest | `invalid/24` | `INVALID_SUBJECT_DIGEST` |
| Duplicate a principal, or share one signing key across two principals | `invalid/22` / `invalid/23` | `INVALID_PARTICIPANT_SET` |
| Treat any team change as automatically invalidating | `change-02` / `change-06` | `CARRY_FORWARD` when a quorum of original qualifying reviewers still qualify |
| Carry an old review after a qualifying reviewer lost role or key, or quorum lost a member | `change-03` / `change-04` / `change-05` | `REVIEW_REQUIRED` + named lost reviewer and reason |

All failures fail closed: `NOT_EVALUABLE` with named reasons. Empty or
malformed input never returns `ESTABLISHED`.

The change-impact test is not a blanket "digest changed = invalid" rule. It
reports `CARRY_FORWARD` only when at least `quorum` of the original qualifying
human reviewers still hold the required role and the signing key is still
bound to them in the new snapshot. Unrelated additions or removals do not
invalidate; a qualifying reviewer's removal, role loss or key loss does.

## 3. Attacks and facts OUTSIDE this profile

| Limit | Why | What would be needed |
|---|---|---|
| **A key holder can lie** | A signature records that the key holder said "reviewed". It cannot measure reading, comprehension or reasoning. | Human oversight by a different trusted process; sampled audits; not a crypto problem. |
| **`kind: human` is a roster assertion** | Roster might be wrong, stolen or gamed. | Identity proofing / issuer accountability / review of the roster issuer. |
| **A compromised reviewer key** | A thief can sign a valid receipt. | Key custody, revocation, transparency, compromise disclosure. |
| **A malicious roster issuer** | It can mint a snapshot with whoever it wants. | Governance over who issues snapshots; rely only on trusted issuers. |
| **Timestamp is self-chosen** | `reviewedAt` is signed but chosen by the signer; TCEP has no trusted clock. | Append-only log inclusion / trusted timestamping. |
| **Revocation and key history** | TCEP 0.1 does not define revocation or whether a key was valid in the past. | Status-list / transparency / issuer policy outside this draft. |
| **Replay inside the same scope** | A reply could show the same old receipt again; if claim digests are unchanged that is the same claim. | Receipt ids/nonces in a higher-level protocol; freshness policy. |
| **Reading `CARRY_FORWARD` as a new-snapshot verdict** | The carry-forward test checks only whether a quorum of original qualifying reviewers still hold their role/key. It does not put the old `reviewedAt` inside the new snapshot's validity interval. | Treat it as qualification-only. To get `ESTABLISHED` for a claim scoped to the new digest, supply a fresh receipt whose `reviewedAt` is inside that snapshot (see `valid/05`). The result sets `equivalentToEstablishedForNewSnapshot:false`. |
| **Collusion or sybil humans** | Quorum counts distinct principals in the roster, not independent minds. | Rely on roster governance; maybe diversity requirements. |
| **Privacy leak via digest/text** | A digest is a commitment but may permit guessing of low-entropy texts; full reviewer metadata links people. | Minimal disclosure, salting for low-entropy content, data-protection policy. |
| **Correctness of the verifier** | The reference implementation is small and tested but not formally verified. | Independent implementations + cross-implementation conformance. |
| **Standards status** | This is an individual strawman, not a W3C report. | Group discussion / consensus / a charter if the group adopts it. |

## 4. Boundary rules for honest language

Use: "this receipt establishes that a named human with a roster-bound key
attested to reviewing this exact text digest under configuration X".

Avoid: "proves a human read and understood the text", "certifies the review was
adequate", "the team is trustworthy", "W3C standard", "endorsed by W3C".

When the evidence is absent, mismatched, invalid or out of scope, say
`NOT_EVALUABLE` with the reason; do not turn silence into a negative finding.
