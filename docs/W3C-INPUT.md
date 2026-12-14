# Draft one-page input for the group's public list

**Status: draft; to be posted only after the Community Group is launched and
under its public-list rules.** This is an individual contribution, not a W3C
submission. Written 2026-12-14, before launch.

---

**Subject:** Pre-launch input: an executable test for "meeting record alone" and for team change (TCEP 0.1)

I am Xinghua Zhao, an individual supporter of the proposed Persistent
Human–AI Teams on the Web Community Group. I am writing in my personal
capacity, as an independent researcher, with no organisation represented.

The first test in the proposal is: *whether a publishing service can infer
human review of a specific text from a meeting record of approval alone.* I
have tried to turn that question, and the "which earlier results still apply"
question, into a small executable strawman so that the group can agree — or
falsify — the answer with fixtures rather than adjectives:

**<https://github.com/zhaoxinghua09-cell/team-change-evidence>**

It is an individual contribution, not a W3C proposal or standard, and it does
not claim to be complete.

### What I propose to test

1. **"Human review of this specific text" is four claims, not one:** an event
   was recorded; a human (not an agent) reviewed it; the thing reviewed is
   this exact text; those people had authority at that time. A meeting record
   usually supports the first. It usually cannot bind the other three.
   Therefore, on the first test, **a meeting record alone returns
   `NOT_EVALUABLE` with a named reason** — not true, and not false either.
2. **A review receipt** can establish the claim when it binds the text digest,
   the review configuration/required role, and the participant set (team
   snapshot). The signing key must belong to a `human` member with the
   required role, inside the snapshot's validity interval, and the claimed
   action must be `reviewed` (an `approved` action alone is not a review).
3. **A team change is a new scope, but an unrelated change need not invalidate
   an old review.** A receipt scoped to participant-set digest v1 remains
   true about v1 after an agent is added or a role changes to v2; simply
   relabelling it as a v2 claim is `NOT_EVALUABLE` (`PARTICIPANT_SET_MISMATCH`).
   A separate, conservative **carry-forward test** asks whether at least
   `quorum` of the original qualifying reviewers still hold the required role
   and bound signing key in the new snapshot: if yes, `CARRY_FORWARD`; if not,
   `REVIEW_REQUIRED` with the lost reviewer and reason. An added agent or an
   unrelated member removal does not by itself invalidate the review.
   `CARRY_FORWARD` is qualification-only: the original `reviewedAt` may
   predate the new snapshot's validity interval, and this is not a
   new-snapshot-scoped `ESTABLISHED` claim.

### What is in the repository

- a short draft profile (TCEP 0.1),
- a deterministic reference evaluator (Python),
- **35 claim cases** (8 positive, 27 negative) plus **7 change-impact cases**,
  including *meeting record alone*, a record that quotes a text digest
  without a receipt, tampered signature/roster, agent reviewer, wrong role,
  quorum, role loss, key rotation, and an unrelated added agent.
- fixture stories the group could adopt directly: negative, positive, and
  team change with carry-forward yes/no.

### Questions I would like the group to settle

- Is `human_review` the right granularity, or should "review occurred" and
  "review approved" be separate claims?
- Which existing vocabularies (verifiable credentials / provenance / signed
  statements) should the participant-set and review receipt map to? What
  should TCEP *not* invent?
- What minimum evidence would a publishing service accept in practice? The
  configuration carries the choice (role, action, quorum).
- How should key compromise and revocation be represented without rewriting
  historical claims?

I would welcome a different answer, especially one with a fixture that makes
the evaluator above fail. If useful, I can walk through the 35 claim plus 7 change cases in a
group call or turn them into a shared test suite after the group sets its
first work item.

Xinghua Zhao  
Independent researcher · individual expert, no organisation represented  
ORCID 0009-0001-0512-1237 · <https://github.com/zhaoxinghua09-cell>
