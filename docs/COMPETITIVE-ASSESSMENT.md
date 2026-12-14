# Competitive assessment: what is best, and where TCEP stands

**Date:** 2026-12-15 · **Status:** evidence-based assessment, not a marketing claim.
Sources are primary documents (specs, official product docs, the public repository
commit). This note adds two entries found after the 14 December landscape scan:
**Licensed Professional Attestation (LPA) v0.1** and **chant's review/quorum work**.
It does not claim that TCEP is “best” or that its author is a standards authority.

## 1. Short answer

There is no single surveyed leader. The best practice is split across products and
drafts. TCEP is **competitive on one narrow axis** — an explicit, executable
team-change predicate for a human-review claim — and **behind the best** on
identity/credential depth, licence/registry lookup, provenance at media scale,
service UX and adoption.

| Need done well | What currently sets the bar | What TCEP can actually match today |
|---|---|---|
| Exact text / artifact integrity | C2PA, in-toto/SLSA, LPA, chant digest rule | yes: `subjectDigest`; a small restricted JSON canonicalisation, not RFC 8785 |
| Named human + action ≠ approval | AI Content Disclosure (definition), C2PA `c2pa.reviewed`, LPA, LightRest | yes: `reviewer` must be a `human` roster member; action must be `reviewed` |
| Checkable licence / external registry | **LPA** (licence registry lookup by a third party) | **no**: TCEP explicitly does not prove identity, licensure or competence |
| Review quorum in a real review workflow | **chant** (latest verdict per reviewer; excludes decider/agent/older-digest; open objections) | yes, but on a **static roster snapshot**: required role, quorum, per-key qualification; no decider/objection workflow |
| Team / authority state and change | **Nelson-15** `authorityStateCommitment` + drift policy; LPA's digest-voids rule is per-artifact only | **narrow lead candidate**: structured participant-set (member→kind→roles→keys) plus per-reviewer carry-forward/review-required |
| Portable proof / transparency | VCs + Data Integrity, COSE/SCITT, Sigstore/Rekor | no: TCEP has a fixture Ed25519 envelope; portability/registration is future work |
| Provenance of rendered vs source artifact | **LPA** makes the distinction and warns “never digest an HTML response” | **not covered**: one subject digest only (a gap to discuss, not claim) |
| Executable conformance | mostly no public conformance suite in the surveyed drafts/products | **strong differentiator**: 35 claim + 7 change cases, reference + clean-room implementation, 49 selftests |
| Deployed trust and scale | C2PA, GitHub/GitLab/Gerrit, LightRest, DocuSign | **no**: individual strawman, no external expert sign-off or real publisher yet |

## 2. The two new high-bar findings

### 2.1 Licensed Professional Attestation (LPA) v0.1 — 2026-09-01

Source: <https://thegastrologer.com/spec/attestation/> (draft; editor
Muddasir Ayaz, MD; CC BY 4.0).

- Binds **one credentialed human, one artifact version, one decision and a
  scope statement**, with a `verifyUrl` pointing to an independent licensing
  registry. It explicitly does **not** prove the key holder or that the
  publisher can't impersonate the attestor.
- Good idea TCEP does not have: `subject.digest` (what was reviewed) vs
  `subject.renderedDigest` (what readers actually receive). It requires
  `renderedDigest.attested=false` and says **never hash an HTML response**
  because CDNs inject per-request markup. This is directly relevant to the
  group's “specific text” question.
- Also useful: “revocation by digest” — an attestation is void the moment the
  subject digest changes; no revocation list is needed for that narrow case.
- Its reference implementation has 89 clinician-reviewed modules with published
  hash-bound approval records. That is real use, not a toy: TCEP has nothing
  comparable.
- Limits for our comparison: it is a single-attestor, licence-centred markdown
  profile, not a team roster/quorum/member-change model. It has a small
  validator; we did not run it and do not claim it is a general standard.

### 2.2 chant workspace review/quorum work — commit 24a741b, 24 Sep 2026

Source: <https://github.com/INTENTIUS/chant/commit/24a741bd35b7a1029afb3936414673ed955c5218>
(documented in the `workspace records` page; product code and tests in that repo).

- A verdict names the **digest of the record text it judged**. The digest is
  SHA-256 over LF-normalised text with the `reviews` block removed, so adding a
  verdict leaves the digest unchanged; any other amendment makes old verdicts
  stop counting. TCEP's `subjectDigest` works differently (exact supplied text,
  no canonical "record without reviews" rule). This is a real competitor for
  the **“which text did you review?”** question.
- Quorum is computed, not hand-waved: it counts distinct normalised reviewers,
  never counts the decider or an agent role, drops reviewers whose digest is
  older, and handles duplicates (latest wins). It tracks open dissents separately
  (`met` vs `metWithObjections`), mirroring RFC 7282's distinction between a
  count and consensus.
- Limits: it governs repository/project decisions, not a publishing workflow's
  “human reviewed this text” claim. It has no signed receipt for the review, no
  team roster snapshot or membership-change carry-forward. It is a product
  implementation, not a standard.
- What we should learn: (a) make the **excluded actors** explicit (decider,
  agent role, stale digest); (b) debate/objection is not the same as a quorum
  count; (c) digest derivation needs a precise, reproducible rule.

## 3. What TCEP genuinely leads (narrow, falsifiable)

Among the surveyed artifacts, none combines **all** of the following in one
executable profile:

1. `human_review` is a claim about a **named human in a cited roster snapshot**
   and requires action `reviewed`; `approved` alone is `NOT_EVALUABLE`.
2. The claim is bound to **three digests** — subject, review configuration,
   participant set — not just to a group approval.
3. Team change is **dependency-aware**, not all-or-nothing: still-qualifying
   reviewers are named, lost reviewers have reason codes, and unrelated changes
   do not automatically invalidate the old claim.
4. Those rules are a **machine-checkable test suite**:
   35 claim cases + 7 change cases, reference evaluator, a clean-room second
   implementation, 49 selftests and a 0-mismatch cross-check.
5. The test harness accepts disagreement as a result: 27 negative fixtures,
   a false-expected-verdict negative control, and explicit `NOT_EVALUABLE`.

That is a defensible first-mover claim for **a conformance-grade predicate**,
not a claim of technical superiority over C2PA/LPA/chant on their home turf.

## 4. Where the best is clearly better — the honest gap list

- **Identity and credentials:** LPA's independent licence registry and
  credential check; LightRest's passkey/DID; VC/DI proofs. TCEP has only a
  public key in a trusted-keys map and asserts `kind:human`.
- **Provenance and rendered-vs-source:** LPA's two-digest split; C2PA's
  asset capture/edit provenance and large deployment; in-toto/SLSA for builds.
- **Transparency and status:** SCITT/COSE receipts, Rekor, status lists and
  revocation. TCEP explicitly leaves revocation/key compromise out of scope.
- **Deployed review workflow:** GitHub/GitLab/Gerrit are where approvals
  actually happen; LightRest has a commercial review UX. TCEP is a library and
  fixtures, not a usable service.
- **Trust and adoption:** the standard-quality docs of C2PA/VC/SCITT and their
  implementations; TCEP has no named external expert sign-off, no external AI
  receipt, no real publishing-service pilot. Pre-release gate remains BLOCKED.
- **Scope discipline:** we should borrow LPA's “scope and limits” discipline
  more explicitly in the claim; a hash is not a statement about comprehension.

## 5. Upgrade actions adopted from this scan

1. **Update LANDSCAPE** with LPA and chant as new adjacent work, with primary
   links and exact statuses (draft / product commit; not standard).
2. **Add a v0.2 clarification docket item** on the two-digest problem: whether
   TCEP's `subjectDigest` should mean signed bytes only, or whether a separate
   rendered-digest field (attested=false) is needed. Do not silently change 0.1.
3. **Add an exclusion/mapping question** for v0.2: decider self-review,
   agent-authored verdicts (TCEP already restricts `human`), stale-digest
   verdicts and open dissents. Record candidate semantics only; do not pretend
   the current evaluator implements them.
4. **Keep TCEP's current strengths and do not bolt on a licence registry**: use
   LPA/VC credentials by reference when ready. That is a better path than
   inventing identity proofing ourselves.
5. **Measurable “best” standard for next round:** at least one external
   implementation from the text alone, independent expert sign-off, a real
   publisher pilot, and a public W3C group discussion with an issue/PR. None is
   present as of this note; treating them as done would be a false claim.

## 6. Sources added by this assessment

- Licensed Professional Attestation v0.1 — <https://thegastrologer.com/spec/attestation/> (draft, 2026-09-01)
- chant review/quorum commit — <https://github.com/INTENTIUS/chant/commit/24a741bd35b7a1029afb3936414673ed955c5218> (24 Sep 2026)
- Existing source list and status labels: `docs/LANDSCAPE.md` §2–§7 (as of 2026-12-14).
