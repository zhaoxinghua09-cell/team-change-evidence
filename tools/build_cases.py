#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Deterministically build the TCEP 0.1 conformance cases.

This is test-fixture infrastructure: the private keys here are derived from
public, fixed strings and are for TEST ONLY. Never use them for real evidence.
"""
from __future__ import annotations

import base64
import copy
import hashlib
import json
import os
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

import tcep

ROOT = Path(__file__).resolve().parents[1]
CASES = ROOT / "cases"
SAMPLE = ROOT / "samples" / "draft-text.txt"

CONFIG_PROFILE = tcep.CONFIG_PROFILE
PARTICIPANT_SET_PROFILE = tcep.PARTICIPANT_SET_PROFILE
RECEIPT_PROFILE = tcep.RECEIPT_PROFILE

# Public test-key derivation. Never use for real evidence.
KEY_IDS = [
    "alice-2026", "bob-2026", "carol-2026", "dave-2026",
    "reviewer-agent-2026", "stephanie-2026", "mallory-2026",
    "clerk-agent-2026",
]
TRUSTED = [k for k in KEY_IDS if k != "mallory-2026"]


def keypair(kid: str):
    seed = hashlib.sha256(("tcep/0.1 test seed|" + kid).encode("utf-8")).digest()
    sk = Ed25519PrivateKey.from_private_bytes(seed)
    pk = sk.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw
    )
    return sk, tcep.b64url_encode(pk)


def build_keys():
    return {kid: keypair(kid) for kid in KEY_IDS}


def key_store(keys):
    return {
        kid: {"algorithm": "Ed25519", "publicKey": pub}
        for kid, (_sk, pub) in keys.items() if kid in TRUSTED
    }


def sign(payload, kid, keys):
    sk, _ = keys[kid]
    return {
        "payload": payload,
        "signature": {
            "algorithm": "Ed25519",
            "keyId": kid,
            "value": tcep.b64url_encode(sk.sign(tcep.signing_bytes(payload))),
        },
    }


def roster(version, valid_from, valid_until, members):
    return {
        "profile": PARTICIPANT_SET_PROFILE,
        "team": "team-alpha",
        "version": version,
        "validFrom": valid_from,
        "validUntil": valid_until,
        "members": members,
    }


def member(principal, kind, roles, keys):
    return {"principal": principal, "kind": kind, "roles": roles, "keys": keys}


def config(cid, quorum, role="reviewer", action="reviewed"):
    return {
        "profile": CONFIG_PROFILE,
        "id": cid,
        "requiredRole": role,
        "requiredAction": action,
        "quorum": quorum,
    }


def receipt_payload(rid, subject, cfgd, psd, reviewer, when,
                    action="reviewed", decision="approved"):
    return {
        "profile": RECEIPT_PROFILE,
        "receiptId": rid,
        "subjectDigest": subject,
        "configurationDigest": cfgd,
        "participantSetDigest": psd,
        "reviewer": reviewer,
        "action": action,
        "decision": decision,
        "reviewedAt": when,
    }


def write_json(path: Path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(obj, fh, ensure_ascii=False, indent=2, sort_keys=True)
        fh.write("\n")


def main():
    keys = build_keys()
    subj = "sha256:" + tcep.sha256_hex(SAMPLE.read_bytes())
    c1 = config("single-reviewer", 1)
    c2 = config("two-reviewers", 2)
    c1d = tcep.digest_obj(c1)
    c2d = tcep.digest_obj(c2)

    r1 = roster("v1", "2026-12-01T00:00:00Z", "2026-12-10T23:59:59Z", [
        member("alice", "human", ["reviewer"], ["alice-2026"]),
        member("bob", "human", ["reviewer"], ["bob-2026"]),
        member("carol", "human", ["observer"], ["carol-2026"]),
        member("dave", "human", ["reviewer"], ["dave-2026"]),
        member("reviewer-agent", "agent", ["reviewer"], ["reviewer-agent-2026"]),
    ])
    r2 = roster("v2", "2026-12-11T00:00:00Z", "2026-12-31T23:59:59Z", [
        member("alice", "human", ["reviewer"], ["alice-2026"]),
        member("bob", "human", ["reviewer"], ["bob-2026"]),
        member("carol", "human", ["reviewer"], ["carol-2026"]),
        member("dave", "human", ["reviewer"], ["dave-2026"]),
        member("reviewer-agent", "agent", ["reviewer"], ["reviewer-agent-2026"]),
        member("clerk-agent", "agent", ["observer"], ["clerk-agent-2026"]),
    ])
    r1d = tcep.digest_obj(r1)
    r2d = tcep.digest_obj(r2)
    role_lost = copy.deepcopy(r1)
    role_lost["version"] = "v1-role-lost"
    role_lost["members"][0]["roles"] = ["observer"]
    key_rotated = copy.deepcopy(r1)
    key_rotated["version"] = "v1-key-rotated"
    key_rotated["members"][0]["keys"] = ["alice-2027"]
    bob_removed = copy.deepcopy(r1)
    bob_removed["version"] = "v1-bob-removed"
    bob_removed["members"] = [m for m in bob_removed["members"] if m["principal"] != "bob"]

    def env_for(rid, reviewer, kid, when, cfg=c1, rost=r1, sub=subj,
                action="reviewed", decision="approved"):
        p = receipt_payload(rid, sub, tcep.digest_obj(cfg), tcep.digest_obj(rost),
                            reviewer, when, action, decision)
        return sign(p, kid, keys)

    alice_r1 = env_for("rcpt-alice-001", "alice", "alice-2026", "2026-12-05T10:00:00Z")
    bob_r1 = env_for("rcpt-bob-001", "bob", "bob-2026", "2026-12-05T11:00:00Z")
    alice_r1_c2 = env_for("rcpt-alice-001-c2", "alice", "alice-2026",
                          "2026-12-05T10:00:00Z", cfg=c2)
    bob_r1_c2 = env_for("rcpt-bob-001-c2", "bob", "bob-2026",
                        "2026-12-05T11:00:00Z", cfg=c2)
    reject_r1 = env_for("rcpt-alice-reject-001", "alice", "alice-2026",
                        "2026-12-06T10:00:00Z", decision="rejected")
    carol_r1 = env_for("rcpt-carol-001", "carol", "carol-2026", "2026-12-06T12:00:00Z")
    agent_r1 = env_for("rcpt-agent-001", "reviewer-agent", "reviewer-agent-2026",
                       "2026-12-06T13:00:00Z")
    steph_r1 = env_for("rcpt-stephanie-001", "stephanie", "stephanie-2026",
                       "2026-12-06T14:00:00Z")
    carol_r2 = env_for("rcpt-carol-r2-001", "carol", "carol-2026",
                       "2026-12-12T09:00:00Z", rost=r2)
    alice_r2 = env_for("rcpt-alice-r2-001", "alice", "alice-2026",
                       "2026-12-12T10:00:00Z", rost=r2)

    meeting = {
        "id": "minutes-2026-12-05",
        "kind": "meeting-record",
        "text": "Minutes: after discussion the group approved the draft text. No text digest, reviewer list, or roster snapshot was recorded.",
    }
    meeting_with_digest = {
        "id": "minutes-2026-12-05-digest",
        "kind": "meeting-record",
        "text": "Minutes: the group approved the draft text whose sha256 is " + subj + ". No individual reviewer receipt was recorded.",
        "subjectDigest": subj,
    }

    def case(cid, configs=None, rosters=None, receipts=None, meetings=None,
             claim=None, extra=None):
        configs = [c1] if configs is None else configs
        rosters = [r1] if rosters is None else rosters
        receipts = [] if receipts is None else receipts
        meetings = [] if meetings is None else meetings
        c = {
            "profile": tcep.PROFILE,
            "id": cid,
            "claim": claim if claim is not None else {
                "kind": "human_review",
                "subjectDigest": subj,
                "configurationDigest": c1d,
                "participantSetDigest": r1d,
            },
            "evidence": {
                "configurations": configs,
                "participantSets": rosters,
                "receipts": receipts,
                "meetingRecords": meetings,
            },
            "trustedKeys": key_store(keys),
        }
        if extra:
            c.update(extra)
        return c

    def c_claim(cfg=c1, rost=r1, sub=subj, kind="human_review"):
        return {"kind": kind, "subjectDigest": sub,
                "configurationDigest": tcep.digest_obj(cfg),
                "participantSetDigest": tcep.digest_obj(rost)}

    cases = {}

    # ---------------------------------------------------------------- valid
    cases["valid/01-one-human-review.json"] = case(
        "valid-01", receipts=[alice_r1])
    cases["valid/02-quorum-of-two.json"] = case(
        "valid-02", configs=[c2], receipts=[alice_r1_c2, bob_r1_c2],
        claim=c_claim(cfg=c2))
    cases["valid/03-rejected-decision-still-review.json"] = case(
        "valid-03", receipts=[reject_r1])
    cases["valid/04-historical-claim-after-change.json"] = case(
        "valid-04", rosters=[r1, r2], receipts=[alice_r1])
    cases["valid/05-fresh-review-after-change.json"] = case(
        "valid-05", rosters=[r1, r2], receipts=[carol_r2],
        claim=c_claim(rost=r2))
    cases["valid/06-meeting-record-plus-receipt.json"] = case(
        "valid-06", receipts=[alice_r1], meetings=[meeting])
    boundary = env_for("rcpt-boundary-001", "alice", "alice-2026",
                       "2026-12-01T00:00:00Z")
    cases["valid/07-validity-boundary-inclusive.json"] = case(
        "valid-07", receipts=[boundary])
    cases["valid/08-alice-newer-snapshot-fresh.json"] = case(
        "valid-08", rosters=[r1, r2], receipts=[alice_r2],
        claim=c_claim(rost=r2))

    # -------------------------------------------------------------- invalid
    cases["invalid/01-meeting-record-alone.json"] = case(
        "invalid-01", meetings=[meeting])
    cases["invalid/02-meeting-record-with-digest-no-receipt.json"] = case(
        "invalid-02", meetings=[meeting_with_digest])
    bad_sub = env_for("rcpt-other-text-001", "alice", "alice-2026",
                      "2026-12-05T10:00:00Z",
                      sub="sha256:" + "0" * 64)
    cases["invalid/03-subject-digest-mismatch.json"] = case(
        "invalid-03", receipts=[bad_sub])
    cases["invalid/04-agent-reviewer.json"] = case(
        "invalid-04", receipts=[agent_r1])
    cases["invalid/05-reviewer-lacks-role.json"] = case(
        "invalid-05", receipts=[carol_r1])
    cases["invalid/06-reviewer-not-in-participant-set.json"] = case(
        "invalid-06", receipts=[steph_r1])
    # The claim cites the untampered r1 digest, but the submitted roster was edited.
    tampered_r1 = copy.deepcopy(r1)
    tampered_r1["members"][0]["roles"] = ["observer"]
    cases["invalid/07-participant-set-digest-mismatch.json"] = case(
        "invalid-07", rosters=[tampered_r1], receipts=[alice_r1])
    # Change a field in a signed payload after signing.
    tampered_receipt = copy.deepcopy(alice_r1)
    tampered_receipt["payload"]["decision"] = "denied"
    cases["invalid/08-tampered-signature.json"] = case(
        "invalid-08", receipts=[tampered_receipt])
    mallory_env = sign(receipt_payload("rcpt-mallory-001", subj, c1d, r1d, "alice",
                                       "2026-12-05T10:00:00Z"), "mallory-2026", keys)
    cases["invalid/09-untrusted-key.json"] = case(
        "invalid-09", receipts=[mallory_env])
    early = env_for("rcpt-early-001", "alice", "alice-2026",
                    "2026-11-30T23:59:59Z")
    cases["invalid/10-review-outside-roster-validity.json"] = case(
        "invalid-10", receipts=[early])
    approval_not_review = env_for("rcpt-approval-only-001", "alice", "alice-2026",
                                  "2026-12-05T10:00:00Z",
                                  action="approved", decision="approved")
    cases["invalid/11-approval-is-not-review.json"] = case(
        "invalid-11", receipts=[approval_not_review])
    cases["invalid/12-quorum-not-met.json"] = case(
        "invalid-12", configs=[c2], receipts=[alice_r1_c2], claim=c_claim(cfg=c2))
    old_for_new = env_for("rcpt-alice-old-001", "alice", "alice-2026",
                          "2026-12-05T10:00:00Z")
    cases["invalid/13-old-receipt-for-current-team.json"] = case(
        "invalid-13", rosters=[r1, r2], receipts=[old_for_new],
        claim=c_claim(rost=r2))
    cases["invalid/14-unknown-configuration.json"] = case(
        "invalid-14", configs=[c1], receipts=[alice_r1],
        claim=c_claim(cfg=c2))
    wrong_key = env_for("rcpt-wrong-key-001", "alice", "bob-2026",
                        "2026-12-05T10:00:00Z")
    cases["invalid/15-reviewer-key-not-bound.json"] = case(
        "invalid-15", receipts=[wrong_key])
    cases["invalid/16-no-evidence.json"] = case("invalid-16")
    missing_subject_claim = c_claim()
    missing_subject_claim.pop("subjectDigest")
    cases["invalid/17-missing-subject-digest.json"] = case(
        "invalid-17", claim=missing_subject_claim)
    wrong_kind = c_claim()
    wrong_kind["kind"] = "approved"
    cases["invalid/18-unsupported-claim-kind.json"] = case(
        "invalid-18", claim=wrong_kind)
    alice_again_c2 = env_for("rcpt-alice-002-c2", "alice", "alice-2026",
                             "2026-12-06T10:00:00Z", cfg=c2)
    cases["invalid/19-quorum-needs-distinct-reviewers.json"] = case(
        "invalid-19", configs=[c2], receipts=[alice_r1_c2, alice_again_c2],
        claim=c_claim(cfg=c2))
    bad_cfg = config("zero-quorum", 0)
    cases["invalid/20-invalid-configuration.json"] = case(
        "invalid-20", configs=[bad_cfg], claim=c_claim(cfg=bad_cfg))
    cases["invalid/21-configuration-digest-mismatch.json"] = case(
        "invalid-21", configs=[c1, c2], receipts=[alice_r1_c2],
        claim=c_claim(cfg=c1))
    dup_roster = copy.deepcopy(r1)
    dup_roster["members"].append(copy.deepcopy(dup_roster["members"][0]))
    cases["invalid/22-duplicate-principal-in-roster.json"] = case(
        "invalid-22", rosters=[dup_roster], claim=c_claim(rost=dup_roster))
    shared_key_roster = copy.deepcopy(r1)
    shared_key_roster["members"][1]["keys"].append("alice-2026")
    cases["invalid/23-one-key-bound-to-two-principals.json"] = case(
        "invalid-23", rosters=[shared_key_roster],
        claim=c_claim(rost=shared_key_roster))
    bad_digest_claim = c_claim()
    bad_digest_claim["subjectDigest"] = "not-a-sha256-digest"
    cases["invalid/24-not-a-digest-value.json"] = case(
        "invalid-24", claim=bad_digest_claim)
    approved_action_cfg = config("approved-as-review", 1, action="approved")
    approved_action_receipt = env_for(
        "rcpt-approved-as-review-001", "alice", "alice-2026",
        "2026-12-05T10:00:00Z", cfg=approved_action_cfg, action="approved")
    cases["invalid/25-approved-cannot-be-review-action.json"] = case(
        "invalid-25", configs=[approved_action_cfg],
        receipts=[approved_action_receipt], claim=c_claim(cfg=approved_action_cfg))
    alias_roster = copy.deepcopy(r1)
    alias_roster["version"] = "v1-key-alias"
    alias_roster["members"][1]["keys"] = ["alice-2026-alias"]
    alias_trust = key_store(keys)
    alias_trust["alice-2026-alias"] = {
        "algorithm": "Ed25519", "publicKey": keys["alice-2026"][1],
    }
    alice_alias_c2 = env_for(
        "rcpt-alice-alias-c2-001", "alice", "alice-2026",
        "2026-12-05T10:00:00Z", cfg=c2, rost=alias_roster)
    bob_alias_c2 = env_for(
        "rcpt-bob-alias-c2-001", "bob", "alice-2026",
        "2026-12-05T11:00:00Z", cfg=c2, rost=alias_roster)
    bob_alias_c2["signature"]["keyId"] = "alice-2026-alias"
    alias_case = case(
        "invalid-26", configs=[c2], rosters=[alias_roster],
        receipts=[alice_alias_c2, bob_alias_c2],
        claim=c_claim(cfg=c2, rost=alias_roster))
    alias_case["trustedKeys"] = alias_trust
    cases["invalid/26-public-key-alias-quorum.json"] = alias_case
    bad_time = env_for(
        "rcpt-bad-time-001", "alice", "alice-2026",
        "2026-12-05 10:00:00+00:00")
    cases["invalid/27-non-rfc3339-timestamp.json"] = case(
        "invalid-27", receipts=[bad_time])

    # expected outcomes: only the explicit expectations are asserted.
    expected = {
        "valid/01-one-human-review.json": {"verdict": "ESTABLISHED", "reviewers": ["alice"]},
        "valid/02-quorum-of-two.json": {"verdict": "ESTABLISHED", "reviewers": ["alice", "bob"]},
        "valid/03-rejected-decision-still-review.json": {"verdict": "ESTABLISHED", "reviewers": ["alice"]},
        "valid/04-historical-claim-after-change.json": {"verdict": "ESTABLISHED", "reviewers": ["alice"]},
        "valid/05-fresh-review-after-change.json": {"verdict": "ESTABLISHED", "reviewers": ["carol"]},
        "valid/06-meeting-record-plus-receipt.json": {"verdict": "ESTABLISHED", "reviewers": ["alice"]},
        "valid/07-validity-boundary-inclusive.json": {"verdict": "ESTABLISHED", "reviewers": ["alice"]},
        "valid/08-alice-newer-snapshot-fresh.json": {"verdict": "ESTABLISHED", "reviewers": ["alice"]},
        "invalid/01-meeting-record-alone.json": {"verdict": "NOT_EVALUABLE", "reasons_incl": ["MEETING_RECORD_ALONE"]},
        "invalid/02-meeting-record-with-digest-no-receipt.json": {"verdict": "NOT_EVALUABLE", "reasons_incl": ["MEETING_RECORD_ALONE"]},
        "invalid/03-subject-digest-mismatch.json": {"verdict": "NOT_EVALUABLE", "reasons_incl": ["SUBJECT_DIGEST_MISMATCH"]},
        "invalid/04-agent-reviewer.json": {"verdict": "NOT_EVALUABLE", "reasons_incl": ["REVIEWER_NOT_HUMAN"]},
        "invalid/05-reviewer-lacks-role.json": {"verdict": "NOT_EVALUABLE", "reasons_incl": ["REVIEWER_LACKS_ROLE"]},
        "invalid/06-reviewer-not-in-participant-set.json": {"verdict": "NOT_EVALUABLE", "reasons_incl": ["REVIEWER_NOT_IN_PARTICIPANT_SET"]},
        "invalid/07-participant-set-digest-mismatch.json": {"verdict": "NOT_EVALUABLE", "reasons_incl": ["UNKNOWN_PARTICIPANT_SET"]},
        "invalid/08-tampered-signature.json": {"verdict": "NOT_EVALUABLE", "reasons_incl": ["INVALID_SIGNATURE"]},
        "invalid/09-untrusted-key.json": {"verdict": "NOT_EVALUABLE", "reasons_incl": ["UNTRUSTED_KEY"]},
        "invalid/10-review-outside-roster-validity.json": {"verdict": "NOT_EVALUABLE", "reasons_incl": ["REVIEW_OUTSIDE_ROSTER_VALIDITY"]},
        "invalid/11-approval-is-not-review.json": {"verdict": "NOT_EVALUABLE", "reasons_incl": ["ACTION_NOT_ACCEPTED"]},
        "invalid/12-quorum-not-met.json": {"verdict": "NOT_EVALUABLE", "reasons_incl": ["QUORUM_NOT_MET"]},
        "invalid/13-old-receipt-for-current-team.json": {"verdict": "NOT_EVALUABLE", "reasons_incl": ["PARTICIPANT_SET_MISMATCH"]},
        "invalid/14-unknown-configuration.json": {"verdict": "NOT_EVALUABLE", "reasons_incl": ["UNKNOWN_CONFIGURATION"]},
        "invalid/15-reviewer-key-not-bound.json": {"verdict": "NOT_EVALUABLE", "reasons_incl": ["REVIEWER_KEY_NOT_BOUND"]},
        "invalid/16-no-evidence.json": {"verdict": "NOT_EVALUABLE", "reasons_incl": ["NO_REVIEW_RECEIPT"]},
        "invalid/17-missing-subject-digest.json": {"verdict": "NOT_EVALUABLE", "reasons_incl": ["MISSING_SUBJECT_DIGEST"]},
        "invalid/18-unsupported-claim-kind.json": {"verdict": "NOT_EVALUABLE", "reasons_incl": ["UNSUPPORTED_CLAIM"]},
        "invalid/19-quorum-needs-distinct-reviewers.json": {"verdict": "NOT_EVALUABLE", "reasons_incl": ["QUORUM_NOT_MET"]},
        "invalid/20-invalid-configuration.json": {"verdict": "NOT_EVALUABLE", "reasons_incl": ["INVALID_CONFIGURATION"]},
        "invalid/21-configuration-digest-mismatch.json": {"verdict": "NOT_EVALUABLE", "reasons_incl": ["CONFIGURATION_DIGEST_MISMATCH"]},
        "invalid/22-duplicate-principal-in-roster.json": {"verdict": "NOT_EVALUABLE", "reasons_incl": ["INVALID_PARTICIPANT_SET"]},
        "invalid/23-one-key-bound-to-two-principals.json": {"verdict": "NOT_EVALUABLE", "reasons_incl": ["INVALID_PARTICIPANT_SET"]},
        "invalid/24-not-a-digest-value.json": {"verdict": "NOT_EVALUABLE", "reasons_incl": ["INVALID_SUBJECT_DIGEST"]},
        "invalid/25-approved-cannot-be-review-action.json": {"verdict": "NOT_EVALUABLE", "reasons_incl": ["INVALID_CONFIGURATION"]},
        "invalid/26-public-key-alias-quorum.json": {"verdict": "NOT_EVALUABLE", "reasons_incl": ["INVALID_PARTICIPANT_SET"]},
        "invalid/27-non-rfc3339-timestamp.json": {"verdict": "NOT_EVALUABLE", "reasons_incl": ["INVALID_TIMESTAMP"]},
    }

    # clean old case JSON files so generation is reproducible
    for sub in ("valid", "invalid"):
        for p in (CASES / sub).glob("*.json"):
            p.unlink()

    for rel, obj in cases.items():
        write_json(CASES / rel, obj)
    write_json(CASES / "expected.json", expected)

    # shared public-key / roster / sample info for readers
    write_json(CASES / "test-keys.json", {
        "warning": "Deterministic TEST-ONLY keys; seeds are ...sha256('tcep/0.1 test seed|' + keyId) in tools/build_cases.py. Never use for real evidence.",
        "keys": {k: {"algorithm": "Ed25519", "publicKey": v[1]} for k, v in keys.items() if k != "mallory-2026"},
    })
    write_json(CASES / "rosters" / "roster-v1.json", r1)
    write_json(CASES / "rosters" / "roster-v2.json", r2)
    write_json(CASES / "rosters" / "diff-v1-v2.json", tcep.diff_rosters(r1, r2))
    write_json(CASES / "rosters" / "roster-v1-role-lost.json", role_lost)
    write_json(CASES / "rosters" / "roster-v1-key-rotated.json", key_rotated)
    write_json(CASES / "rosters" / "roster-v1-bob-removed.json", bob_removed)

    # Change-impact fixtures: same evidence as the named base case, assessed
    # against a second snapshot under TCEP's conservative carry-forward rule.
    change_cases = [
        {"id": "change-01-same-snapshot", "base": "valid/01-one-human-review.json",
         "newRoster": "rosters/roster-v1.json",
         "expect": {"status": "UNCHANGED", "still": ["alice"]}},
        {"id": "change-02-unrelated-additions", "base": "valid/01-one-human-review.json",
         "newRoster": "rosters/roster-v2.json",
         "expect": {"status": "CARRY_FORWARD", "still": ["alice"]}},
        {"id": "change-03-reviewer-role-lost", "base": "valid/01-one-human-review.json",
         "newRoster": "rosters/roster-v1-role-lost.json",
         "expect": {"status": "REVIEW_REQUIRED", "still": [], "lostReason": ["REVIEWER_LACKS_ROLE"]}},
        {"id": "change-04-reviewer-key-rotated", "base": "valid/01-one-human-review.json",
         "newRoster": "rosters/roster-v1-key-rotated.json",
         "expect": {"status": "REVIEW_REQUIRED", "still": [], "lostReason": ["REVIEWER_KEY_NOT_BOUND"]}},
        {"id": "change-05-quorum-two-bob-removed", "base": "valid/02-quorum-of-two.json",
         "newRoster": "rosters/roster-v1-bob-removed.json",
         "expect": {"status": "REVIEW_REQUIRED", "still": ["alice"], "lostReason": ["REVIEWER_REMOVED"]}},
        {"id": "change-06-unrelated-bob-removed-alice-sufficient",
         "base": "valid/01-one-human-review.json",
         "newRoster": "rosters/roster-v1-bob-removed.json",
         "expect": {"status": "CARRY_FORWARD", "still": ["alice"]}},
        {"id": "change-07-basis-not-established", "base": "invalid/01-meeting-record-alone.json",
         "newRoster": "rosters/roster-v2.json",
         "expect": {"status": "NOT_EVALUABLE", "reasons_incl": ["BASIS_NOT_ESTABLISHED"]}},
    ]
    write_json(CASES / "change.json", change_cases)

    print("WROTE", len(cases), "cases")
    print("subjectDigest", subj)
    print("config c1", c1d)
    print("config c2", c2d)
    print("roster r1", r1d)
    print("roster r2", r2d)
    # quick internal consistency: each expected case exists and result matches its stated expected verdict
    for rel, ex in expected.items():
        got = tcep.evaluate(cases[rel])
        if got["verdict"] != ex["verdict"]:
            print("MISMATCH", rel, got["verdict"], ex["verdict"], got["reasons"])
            raise SystemExit(1)
    print("all expected verdicts reproducible")
    for ch in change_cases:
        base_case = cases[ch["base"]]
        nr = json.loads((CASES / ch["newRoster"]).read_text(encoding="utf-8"))
        got = tcep.assess_change(base_case, nr)
        ex = ch["expect"]
        if got["status"] != ex["status"]:
            print("CHANGE MISMATCH", ch["id"], got["status"], ex["status"], got.get("reasons"))
            raise SystemExit(1)
        if "still" in ex and got["stillQualifyingReviewers"] != ex["still"]:
            print("CHANGE MISMATCH still", ch["id"], got["stillQualifyingReviewers"], ex["still"])
            raise SystemExit(1)
        for code in ex.get("lostReason", []):
            if code not in got.get("reasons", []):
                print("CHANGE MISMATCH reason", ch["id"], code, got.get("reasons"))
                raise SystemExit(1)
        for code in ex.get("reasons_incl", []):
            if code not in got.get("reasons", []):
                print("CHANGE MISMATCH reason", ch["id"], code, got.get("reasons"))
                raise SystemExit(1)
    print("all change expectations reproducible")


if __name__ == "__main__":
    main()
