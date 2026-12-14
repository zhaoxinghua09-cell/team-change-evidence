# TCEP 0.2 clarification docket — from the clean-room ambiguity list

**Status:** discussion draft · 2026-12-14 · **not yet normative**. The clean-room
implementation (`independent/README.md`, 19 items) exposed points the TCEP 0.1
text does not fully determine. This docket records them instead of hiding
them. None is changed silently; the 35+7 fixtures currently agree on the
load-bearing outcomes and reasons.

| # | Area (0.1 section) | What is underspecified today | Candidate 0.2 decision |
|---|---|---|---|
| 1 | Strict JSON (§3.1/§4.1) | duplicate keys/floats/BOM/UTF-8: parse error reason; `1.0` vs `INVALID_CONFIGURATION` | One strict JSON parse rule; parse failure → `NOT_EVALUABLE` + `MALFORMED_EVIDENCE` for case; invalid new roster → `INVALID_NEW_PARTICIPANT_SET`. Distinguish parse from shape. |
| 2 | Shape failure aggregation (§4.1) | stop at first shape fault, or report all? | Report all found shape codes (sorted unique) before semantic checks. |
| 3 | missing/malformed `trustedKeys` (§3.2) | error or empty trust store? | Treat as empty trust store; receipts → `UNTRUSTED_KEY`; no receipts → `NO_REVIEW_RECEIPT`. |
| 4 | Evidence containers (§3.2/§4.2) | non-object evidence / non-list arrays: ignore vs malformed | Non-object `evidence` → MISSING_EVIDENCE; wrong field types → MALFORMED_EVIDENCE; absent `meetingRecords` = `[]`. |
| 5 | Resolution/validation accumulation (§4.2–4.3) | combine unknown config and unknown roster? | Accumulate both; return before parsing receipts. |
| 6 | Config validity (§3.3) | is profile/id required? extras? | Filter by exact profile; require string `id`; invalid → INVALID_CONFIGURATION; extra fields allowed and hashed. |
| 7 | Roster details (§3.4) | team/version types, empty member list, duplicate principal, extras | team/version strings; members array may be empty; duplicate principal invalid; kind exactly human/agent; extras allowed/hashed. |
| 8 | Public-key alias (§3.4) | does it use every roster member or only reviewers? invalid public key? same principal? | Check all principals; resolve valid 32-byte Ed25519 keys; absent/invalid trusted entries do not alias; same principal's aliases allowed; cross-principal = INVALID_PARTICIPANT_SET. |
| 9 | Receipt gate order (§4.4) | stop vs accumulate; dependency skipping | Shape/profile → signature → three digest bindings → membership/key/kind/role → time → action; stop at gate group; accumulate only applicable codes in that group. |
| 10 | Receipt field/reason mapping (§3.5) | which missing field gives MALFORMED_RECEIPT vs other code; unsupported alg; base64 strictness | schema-listed fields non-string/absent → MALFORMED_RECEIPT; wrong receipt profile → UNSUPPORTED_RECEIPT_PROFILE; invalid digest string as binding → MISMATCH; strict canonical unpadded base64url. |
| 11 | RFC 3339 strictness (§3.4/§3.5) | what counts as RFC3339; leap second | 4-digit year, T/t, HH:MM:SS, optional fraction, Z/z or ±HH:MM; offset bounds; no leap second `:60` (declared limitation). |
| 12 | Verdict reason combinations (§4.5) | NO_QUALIFYING vs QUORUM_NOT_MET vs failed-receipt codes | No receipts → NO_REVIEW_RECEIPT (+MEETING_RECORD_ALONE if records). Receipts exist but none qualify → failure codes + NO_QUALIFYING_REVIEW_RECEIPT. Some qualify < quorum → QUORUM_NOT_MET (+ any failed-receipt codes). Quorum met → ESTABLISHED, reasons=[]. |
| 13 | Result helper fields (§4) | shape of qualifyingReceipts/matchedReceiptIds/dependencies/verifier | Normative minimal: verdict/qualifyingReviewers/reasons; qualifyingReceipts sorted {receiptId, reviewer, keyId}; matchedReceiptIds = unique receiptIds of qualifiers; dependencies null for unavailable; verifier name/version. |
| 14 | Reassess precedence (§5.2) | several defects at once | Order: new roster invalid → original basis not established → different team → unchanged → carry-forward test. Top-level reason for basis fail = BASIS_NOT_ESTABLISHED; preserve original reasons separately. |
| 15 | lostReviewers shape (§5.2) | singular reason or list; losses under CARRY_FORWARD | Choose one shape; report every lost original qualifier (one entry) and top-level unique reasons even when other qualifiers still meet quorum. |
| 16 | Multiple receipts per reviewer (§5.2) | which “the signing key” counts | Reviewer remains qualified if at least one of the original qualifying receipts' keys is still bound (with same principal/kind/role). |
| 17 | rosterDiff (§5.2) | exact JSON shape | Choose one: `addedMembers`, `removedMembers`, `changedMembers` plus team/version/validity from-to; null when incomparable. |
| 18 | Reassess I/O failure (§5.2) | unreadable/malformed original case vs new roster | New roster unreadable → INVALID_NEW_PARTICIPANT_SET; valid new roster + bad original → BASIS_NOT_ESTABLISHED. |
| 19 | Subject digest scope (§3.2) | `subjectDigest` does not say whether it is the reviewed source bytes or the served/rendered form. LPA v0.1 separates the two and warns that rendered HTML changes per request. | Keep `subjectDigest` as the exact bytes to which the review claim applies; if delivered-form integrity is needed, add a separate `renderedDigest` (a delivery-integrity field, `attested:false`, never a review claim). Do not silently accept one digest for both. |
| 20 | Exclusion semantics (§4.4) | chant's review/quorum work excludes the decider and an agent role and tracks open dissents, while TCEP only has `kind:human` and `action:reviewed`. | For v0.2, define explicitly whether any self-review or objection semantics are in scope. TCEP 0.1 has no decider field and treats `decision` as descriptive; adding `decider` exclusion or "met with objections" requires a new claim, fixtures and reason codes, not a wording change. |

**Why this matters:** the clean-room check showed the load-bearing outcomes
agree; these 19 areas are where a second independent implementation could
diverge without either one being “wrong”. They are candidates for a v0.2
document/reference revision, not current PASS claims. `independent/README.md`
is the authoritative detail and reproduces its choices.
