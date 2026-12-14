# RUNS — captured local evidence

Run: 2026-12-14 (Asia/Shanghai), Windows, Python 3.13.15, `cryptography` 50.0.1.
Commands (from repository root):

```powershell
pip install -r requirements.txt
python tools/run_conformance.py
python tools/tcep.py evaluate cases/valid/01-one-human-review.json
python tools/tcep.py evaluate cases/invalid/01-meeting-record-alone.json
python tools/tcep.py reassess cases/valid/01-one-human-review.json cases/rosters/roster-v2.json
python tools/tcep.py reassess cases/valid/01-one-human-review.json cases/rosters/roster-v1-role-lost.json
```

## 1. Full conformance output

```text
ok   invalid/01-meeting-record-alone.json                       NOT_EVALUABLE MEETING_RECORD_ALONE,NO_REVIEW_RECEIPT
ok   invalid/02-meeting-record-with-digest-no-receipt.json      NOT_EVALUABLE MEETING_RECORD_ALONE,NO_REVIEW_RECEIPT
ok   invalid/03-subject-digest-mismatch.json                    NOT_EVALUABLE NO_QUALIFYING_REVIEW_RECEIPT,SUBJECT_DIGEST_MISMATCH
ok   invalid/04-agent-reviewer.json                             NOT_EVALUABLE NO_QUALIFYING_REVIEW_RECEIPT,REVIEWER_NOT_HUMAN
ok   invalid/05-reviewer-lacks-role.json                        NOT_EVALUABLE NO_QUALIFYING_REVIEW_RECEIPT,REVIEWER_LACKS_ROLE
ok   invalid/06-reviewer-not-in-participant-set.json            NOT_EVALUABLE NO_QUALIFYING_REVIEW_RECEIPT,REVIEWER_NOT_IN_PARTICIPANT_SET
ok   invalid/07-participant-set-digest-mismatch.json            NOT_EVALUABLE UNKNOWN_PARTICIPANT_SET
ok   invalid/08-tampered-signature.json                         NOT_EVALUABLE INVALID_SIGNATURE,NO_QUALIFYING_REVIEW_RECEIPT
ok   invalid/09-untrusted-key.json                              NOT_EVALUABLE NO_QUALIFYING_REVIEW_RECEIPT,UNTRUSTED_KEY
ok   invalid/10-review-outside-roster-validity.json             NOT_EVALUABLE NO_QUALIFYING_REVIEW_RECEIPT,REVIEW_OUTSIDE_ROSTER_VALIDITY
ok   invalid/11-approval-is-not-review.json                     NOT_EVALUABLE ACTION_NOT_ACCEPTED,NO_QUALIFYING_REVIEW_RECEIPT
ok   invalid/12-quorum-not-met.json                             NOT_EVALUABLE QUORUM_NOT_MET
ok   invalid/13-old-receipt-for-current-team.json               NOT_EVALUABLE NO_QUALIFYING_REVIEW_RECEIPT,PARTICIPANT_SET_MISMATCH
ok   invalid/14-unknown-configuration.json                      NOT_EVALUABLE UNKNOWN_CONFIGURATION
ok   invalid/15-reviewer-key-not-bound.json                     NOT_EVALUABLE NO_QUALIFYING_REVIEW_RECEIPT,REVIEWER_KEY_NOT_BOUND
ok   invalid/16-no-evidence.json                                NOT_EVALUABLE NO_REVIEW_RECEIPT
ok   invalid/17-missing-subject-digest.json                     NOT_EVALUABLE MISSING_SUBJECT_DIGEST
ok   invalid/18-unsupported-claim-kind.json                     NOT_EVALUABLE UNSUPPORTED_CLAIM
ok   invalid/19-quorum-needs-distinct-reviewers.json            NOT_EVALUABLE QUORUM_NOT_MET
ok   invalid/20-invalid-configuration.json                      NOT_EVALUABLE INVALID_CONFIGURATION
ok   invalid/21-configuration-digest-mismatch.json              NOT_EVALUABLE CONFIGURATION_DIGEST_MISMATCH,NO_QUALIFYING_REVIEW_RECEIPT
ok   invalid/22-duplicate-principal-in-roster.json              NOT_EVALUABLE INVALID_PARTICIPANT_SET
ok   invalid/23-one-key-bound-to-two-principals.json            NOT_EVALUABLE INVALID_PARTICIPANT_SET
ok   invalid/24-not-a-digest-value.json                         NOT_EVALUABLE INVALID_SUBJECT_DIGEST
ok   invalid/25-approved-cannot-be-review-action.json           NOT_EVALUABLE INVALID_CONFIGURATION
ok   invalid/26-public-key-alias-quorum.json                    NOT_EVALUABLE INVALID_PARTICIPANT_SET
ok   invalid/27-non-rfc3339-timestamp.json                      NOT_EVALUABLE INVALID_TIMESTAMP,NO_QUALIFYING_REVIEW_RECEIPT
ok   valid/01-one-human-review.json                             ESTABLISHED   
ok   valid/02-quorum-of-two.json                                ESTABLISHED   
ok   valid/03-rejected-decision-still-review.json               ESTABLISHED   
ok   valid/04-historical-claim-after-change.json                ESTABLISHED   
ok   valid/05-fresh-review-after-change.json                    ESTABLISHED   
ok   valid/06-meeting-record-plus-receipt.json                  ESTABLISHED   
ok   valid/07-validity-boundary-inclusive.json                  ESTABLISHED   
ok   valid/08-alice-newer-snapshot-fresh.json                   ESTABLISHED   
ok   roster diff: v1 -> v2; added=['clerk-agent'] changed=['carol']
ok   change-01-same-snapshot                          UNCHANGED       still=['alice']
ok   change-02-unrelated-additions                    CARRY_FORWARD   still=['alice']
ok   change-03-reviewer-role-lost                     REVIEW_REQUIRED still=[]
ok   change-04-reviewer-key-rotated                   REVIEW_REQUIRED still=[]
ok   change-05-quorum-two-bob-removed                 REVIEW_REQUIRED still=['alice']
ok   change-06-unrelated-bob-removed-alice-sufficient CARRY_FORWARD   still=['alice']
ok   change-07-basis-not-established                  NOT_EVALUABLE   still=[]
ok   negative control: wrong expected verdict is detected
-- 35 claim cases + 7 change cases, 0 failures
RESULT: PASS
```

`RESULT: PASS` — 35 claim cases (8 valid, 27 invalid) and 7 change cases.

## 2. Core examples (abridged from actual output)

`evaluate cases/invalid/01-meeting-record-alone.json`:

```json
{
  "caseId": "invalid-01",
  "claimKind": "human_review",
  "qualifyingReviewers": [],
  "reasons": ["MEETING_RECORD_ALONE", "NO_REVIEW_RECEIPT"],
  "verdict": "NOT_EVALUABLE"
}
```

`reassess cases/valid/01-one-human-review.json cases/rosters/roster-v2.json`:

- `baseVerdict`: `ESTABLISHED`
- `status`: `CARRY_FORWARD`
- `stillQualifyingReviewers`: `["alice"]`
- `scope`: `carry_forward_qualification`
- `equivalentToEstablishedForNewSnapshot`: `false`
- `rosterDiff.added`: `["clerk-agent"]`
- `rosterDiff.changed`: carol roles `["observer"]` -> `["reviewer"]`

`reassess cases/valid/01-one-human-review.json cases/rosters/roster-v1-role-lost.json`:

- `status`: `REVIEW_REQUIRED`
- `stillQualifyingReviewers`: `[]`
- `lostReviewers`: `[{"reviewer": "alice", "reason": "REVIEWER_LACKS_ROLE"}]`

The negative control in `tools/run_conformance.py` flips a valid case's expected
verdict and requires the harness to reject that expectation. It does.

These outputs are from the local checkout; `MANIFEST.sha256` pins the bytes.

## 3. Clean-room second implementation (same model, fresh context)

The second implementation was written from `spec/tcep-0.1.md` and the schema
only; it did not read the reference evaluator or expected results. It is not an
external independent implementer.

```text
$ python -B independent/selftest_tcep_alt.py
...
tcep_alt selftest: 49 passed, 0 failed, 49 total

$ python tools/cross_implementation_check.py
-- 35 claim + 7 change cases; load-bearing mismatches=0, reason-only notes=0
RESULT: PASS
```

`independent/README.md` lists 19 points where the spec leaves auxiliary result
shape or error-accumulation order unspecified; the load-bearing outcomes and
reason sets still match exactly on all 42 cases.
