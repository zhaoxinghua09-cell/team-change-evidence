# Worked example — a publishing service's “human reviewed” badge

**Status:** illustrative story using the signed fixtures in `cases/`. All
organisations and people here are fictional. It is not a claim that any real
publishing service has implemented TCEP. Date: 2026-12-14.

This follows the first test in the W3C Persistent Human–AI Teams proposal:
can a publishing service infer human review of a specific text from a meeting
record of approval alone?

## The set-up

A service wants to show one badge on a text: **“Human reviewed: exact text,
named reviewer, team v1”**. The text is `samples/draft-text.txt`; its exact
bytes hash to:

```
subjectDigest = sha256:1061a756a85522a07902f2344749da619f22863b7e576c657523b8ec61da6f49
```

The team snapshot `v1` (2026-12-01 → 2026-12-10) lists human `alice` with role
`reviewer` and key `alice-2026`. The review configuration requires role
`reviewer`, action `reviewed`, quorum 1. The v1 snapshot digest is
`sha256:b42bfdbd420f3bad6e1c364456588ab436466962ec7f008d2717638ef47b0a86`.

## Step 1 — only a meeting record

The minutes say: *“After discussion the group approved the draft text.”* No
digest, no named reviewer, no roster snapshot.

```json
{"verdict": "NOT_EVALUABLE",
 "reasons": ["MEETING_RECORD_ALONE", "NO_REVIEW_RECEIPT"]}
```

**Correct badge:** `NOT EVALUABLE — approval record alone does not establish
human review of this text.` Not PASS, not an error accusing anyone.

The same answer holds if the minutes quote the sha256 (a record that names a
digest still has no review receipt):

```powershell
python tools/tcep.py evaluate cases/invalid/02-meeting-record-with-digest-no-receipt.json
```

## Step 2 — a qualifying review receipt

Alice signs a review receipt for exactly that text digest, configuration and
v1 snapshot; the trusted key belongs to alice-2026, and the action is
`reviewed` (the decision can be approved or rejected — both show review
occurred).

```powershell
python tools/tcep.py evaluate cases/valid/01-one-human-review.json
# -> ESTABLISHED, qualifyingReviewers ["alice"]
```

**Badge now:** `Human reviewed — alice (reviewer) · 2026-12-05 ·
team v1 snapshot b42b… · claim-bound receipt`. This does **not** mean the text
is correct or approved; it means a named human in the cited snapshot with a
bound key attested to reviewing this exact text digest.

## Step 3 — the team changes

On 2026-12-11 the team becomes v2: `clerk-agent` is added and `carol` is
promoted observer→reviewer. The v2 snapshot digest is
`sha256:539eb6651af128e435cc2b2a677bee5b9893b8e5ae5275e8e2d51e577fb4ad10`.

The old alice receipt is still true about v1. A claim *explicitly scoped to v2*
that presents only the old v1 receipt is `NOT_EVALUABLE`
(`PARTICIPANT_SET_MISMATCH`) — evidence is not relabelled by editing claim
text (`invalid/13-old-receipt-for-current-team.json`).

But the service need not always demand a new signature: the conservative
carry-forward test asks whether at least quorum of the original qualifying
reviewers still hold the required role and bound key in v2.

```powershell
python tools/tcep.py reassess cases/valid/01-one-human-review.json cases/rosters/roster-v2.json
# -> status: CARRY_FORWARD
#    stillQualifyingReviewers: ["alice"]
#    scope: carry_forward_qualification
#    equivalentToEstablishedForNewSnapshot: false
```

`CARRY_FORWARD` is a qualification-only reuse decision: alice's original
review predates the v2 interval. It is not a v2-scoped `ESTABLISHED` claim,
and it does not say that the newly added clerk-agent reviewed anything.

Now suppose alice loses the reviewer role or rotates her signing key:

```powershell
python tools/tcep.py reassess cases/valid/01-one-human-review.json cases/rosters/roster-v1-role-lost.json
# -> REVIEW_REQUIRED, lostReviewers[0].reviewer "alice", reason REVIEWER_LACKS_ROLE
```

**Badge after a qualifying-reviewer loss:** `Review required — previous
reviewer no longer qualifies under current snapshot.` If a *fresh* v2 review is
recorded by a qualified reviewer, a v2-scoped claim is `ESTABLISHED`
(`valid/05-fresh-review-after-change.json`).

## What a service should display (and not)

| Situation | Display | Do not display |
|---|---|---|
| meeting record only | `NOT EVALUABLE — no review receipt binding this text` | “Human reviewed” / “Approved by the team” |
| valid receipt, claim scoped to its snapshot | `Human reviewed: alice, reviewer, 2026-12-05, exact text digest …` | “Proves the text is correct/approved” |
| unrelated team change, qualifying reviewers remain | `Prior review may be carried forward (same reviewer still qualifies in v2)` | “The whole v2 team reviewed it” |
| qualifying reviewer lost role/key | `Review required` | silent badge / “team change invalidates all past facts” |
| fresh v2 receipt in v2 interval | `ESTABLISHED for v2-scoped claim` | “W3C certified” |

## Run the whole story

```powershell
python tools/run_conformance.py            # 35 claim + 7 change cases
python tools/cross_implementation_check.py # reference vs clean-room, 0 mismatch
```

The signed fixtures are the reproducible surrogate for this service flow. A
real deployment (real team roster, real review UI, real key management) is
still external validation; this example does not claim one exists.
