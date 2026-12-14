# Mapping TCEP to existing vocabularies — what we reuse, what we add

**Status:** discussion note for TCEP 0.1 · 2026-12-14 · not a W3C submission.
TCEP is a small **profile / test surface**, not a replacement for the standards
below. The goal of this note is to make that explicit so the group can decide
which parts to express in an existing vocabulary instead of a new JSON shape.

## 1. Four bindings → candidate standards

| TCEP concept (where defined) | Closest existing building block | What TCEP adds | What to reuse, not reinvent |
|---|---|---|---|
| **subjectDigest** — exact text bytes, `sha256:` (§3.2, §3.5) | W3C VC `credentialSubject` / `evidence`; Data Integrity `digestMultibase`; in-toto Statement `subject[].digest`; C2PA asset hash | Fixed content commitment + requirement that claim, receipt and validator all name the same digest | The digest algorithm and claim carrier. TCEP-JSON-1 is deliberately a small subset; do not call it RFC 8785 |
| **reviewer principal** + `reviewed` action (§3.5) | VC `credentialSubject.id`; PROV-O `prov:Agent` / `prov:Activity`; C2PA `c2pa.reviewed` action; AI Content Disclosure `human review` definition | A `human_review` claim that requires an explicitly attested `reviewed` action by a human principal; `approved` alone is not review | The person/agent identity and the action vocabulary. C2PA 2.5 adds `c2pa.reviewed` for assets; its semantics is read/assessed, not natural-person proof |
| **configuration**: requiredRole, requiredAction=reviewed, quorum (§3.3) | Policy/plan (`prov:Plan`), deployment policy, credential status/profile | One small, fixed configuration object addressed by digest; `requiredAction` hard-wired to reviewed; quorum counts distinct reviewers. Configuration is part of the claim scope | The policy documents; TCEP does not define a general policy language |
| **participant set** (team snapshot: team, version, validity, members → kind/roles/keys) (§3.4) | PROV-O `Collection` + `hadMember`; `qualifiedAssociation` + `hadRole`; OIDC/SCIM group snapshot; VC role credentials; Nelson-15 `authorityStateCommitment` (opaque hash) | Canonical structured snapshot: member → kind → roles → keys, whole-document digest; eligibility checks against the cited snapshot | Group/role notions and membership source of truth; TCEP does not decide who is authoritative for a roster |
| **verifier** identity and version (§4 result) | Data Integrity `cryptosuite`/verification method; SCITT Transparency Service and receipt | Recorded in the evaluation result; not a claim issuer signature. Verification policy is selected by the relying party | Signature/verification machinery; TCEP's Ed25519 envelope is a concrete fixture convenience, not a new crypto suite |
| **signature envelope** (§3.5) | W3C Data Integrity proof; JOSE/COSE (VC-JOSE-COSE); in-toto DSSE; SCITT Signed Statement | Domain-separated `tcep/0.1 review-receipt` bound to canonical payload; this is swappable in a profile | The envelope and key discovery. A TCEP receipt could be carried as a VC/in-toto/SCITT statement instead of this minimal envelope |

## 2. What the change question maps to

- **PROV-O** already models entity / activity / agent, collection membership,
  roles and delegation. It does not prescribe a verdict for "does this claim
  still apply after the participant set changes".
- **W3C VC / status list** can say a credential is valid or revoked at a time;
  **WIMSE / OAuth** can express current authorisation. Neither states a general
  carry-forward rule for an earlier review.
- **Nelson-15** is the closest: optional `authorityStateCommitment` (a hash
  over roles/groups/entitlements/attributes) with `reauthPolicy.onAuthorityStateDrift`
  → block/reauth. It detects an opaque drift and can only block/reauth wholesale.
- TCEP's narrow addition: define a **canonical roster shape** and a
  **dependency-aware check** that asks whether a quorum of the *original
  qualifying reviewers* still holds the required role and bound signing key in
  the new snapshot. `UNCHANGED` / `CARRY_FORWARD` / `REVIEW_REQUIRED` are an
  explicit, conservative default; they do not claim what a standards body
  would decide.
- Under TCEP 0.1, `CARRY_FORWARD` is **qualification-only**, not a new-snapshot
  `ESTABLISHED` claim. The original `reviewedAt` may predate the new interval.
  A fresh receipt inside the new interval still needed for a new-snapshot
  claim (`valid/05`).

## 3. Interoperability sketch (informative)

A publishing service could carry a TCEP review receipt inside a VC, an in-toto
statement, or a SCITT signed statement. One illustrative mapping:

| TCEP receipt field | VC-style carrier (illustrative) |
|---|---|
| `subjectDigest` | `credentialSubject.evidence` text digest / `digestSRI` |
| `reviewer` | `credentialSubject.id` (person) |
| `reviewedAt` | `credentialSubject.reviewedAt` or activity time |
| `configurationDigest` | `credentialSubject.configuration` commitment |
| `participantSetDigest` | `credentialSubject.participantSet` commitment |
| `action:"reviewed"`, `decision` | `credentialSubject.reviewAction` / decision |
| proof envelope | Data Integrity proof or COSE signature |

The sketch is **not a normative mapping**; the group should decide the
vocabulary. Until then, the minimal JSON envelope is a reproducible test
surface for the claim semantics — not a competing standard.

## 4. What would make TCEP adoptable by existing ecosystems

1. Express the receipt as a W3C VC or in-toto statement with a chosen
   predicate/credential type; use its proof suite rather than a TCEP-specific
   signature description.
2. Refer to a role/group snapshot defined by the relying organisation (e.g.
   an OIDC group state or a signed roster document) rather than requiring a new
   registry.
3. Proof-of-concept with one real publishing/review workflow: take its existing
   approval record and show the missing bindings (exact text, human actor,
   role/key at time). The fixtures in `cases/` are the small surrogate; a real
   workflow remains external validation.
4. Carry the receipt to a SCITT Transparency Service if registration proof is
   wanted; SCITT receipts are about inclusion, not truth.

## 5. Deliberately not claimed

- TCEP is not a new signature suite, DID method, transparency log, identity
  system, policy engine, or timestamp authority.
- It is not a W3C Standard, not endorsed by W3C; not an external independent
  validation (E3=0).
- This mapping is a discussion aid; it does not claim those standards are
  equivalent or that any of them adopts TCEP.
