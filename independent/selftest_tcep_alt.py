#!/usr/bin/env python3
"""Self-tests for the clean-room TCEP 0.1 evaluator.

All cases below are generated here (fresh Ed25519 keys), except for the one
case the task explicitly allowed reading: cases/valid/01-one-human-review.json.
Nothing outside independent/ is written.
"""

from __future__ import annotations

import base64
import copy
import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import tcep_alt as t  # noqa: E402


SUBJECT = "sha256:" + hashlib.sha256(b"clean-room selftest draft").hexdigest()
OTHER_SUBJECT = "sha256:" + hashlib.sha256(b"some other text").hexdigest()


def b64url(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def new_environment() -> tuple[dict[str, Ed25519PrivateKey], dict[str, dict[str, str]]]:
    privs: dict[str, Ed25519PrivateKey] = {}
    trusted: dict[str, dict[str, str]] = {}
    for key_id in (
        "alice-2026",
        "bob-2026",
        "carol-2026",
        "dave-2026",
        "reviewer-agent-2026",
        "extra-2026",
    ):
        private_key = Ed25519PrivateKey.generate()
        privs[key_id] = private_key
        public_raw = private_key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
        trusted[key_id] = {"algorithm": "Ed25519", "publicKey": b64url(public_raw)}
    return privs, trusted


def new_config(**overrides: object) -> dict[str, object]:
    config: dict[str, object] = {
        "profile": t.CONFIG_PROFILE,
        "id": "single-reviewer",
        "requiredRole": "reviewer",
        "requiredAction": "reviewed",
        "quorum": 1,
    }
    config.update(overrides)
    return config


def member(principal: str, kind: str, roles: list[str], keys: list[str]) -> dict[str, object]:
    return {
        "principal": principal,
        "kind": kind,
        "roles": list(roles),
        "keys": list(keys),
    }


def new_roster(
    *,
    version: str = "v1",
    valid_from: str = "2026-12-01T00:00:00Z",
    valid_until: str = "2026-12-10T23:59:59Z",
    members: list[dict[str, object]] | None = None,
    **overrides: object,
) -> dict[str, object]:
    if members is None:
        members = [
            member("alice", "human", ["reviewer"], ["alice-2026"]),
            member("bob", "human", ["reviewer"], ["bob-2026"]),
            member("carol", "human", ["observer"], ["carol-2026"]),
            member("dave", "human", ["reviewer"], ["dave-2026"]),
            member("reviewer-agent", "agent", ["reviewer"], ["reviewer-agent-2026"]),
        ]
    roster: dict[str, object] = {
        "profile": t.PARTICIPANT_PROFILE,
        "team": "team-alpha",
        "version": version,
        "validFrom": valid_from,
        "validUntil": valid_until,
        "members": members,
    }
    roster.update(overrides)
    return roster


def make_payload(
    config: dict[str, object],
    roster: dict[str, object],
    *,
    reviewer: str = "alice",
    receipt_id: str = "rcpt-1",
    reviewed_at: str = "2026-12-05T10:00:00Z",
    **overrides: object,
) -> dict[str, object]:
    payload: dict[str, object] = {
        "profile": t.RECEIPT_PROFILE,
        "receiptId": receipt_id,
        "subjectDigest": SUBJECT,
        "configurationDigest": t.digest_object(config),
        "participantSetDigest": t.digest_object(roster),
        "reviewer": reviewer,
        "action": "reviewed",
        "decision": "approved",
        "reviewedAt": reviewed_at,
    }
    payload.update(overrides)
    return payload


def sign_payload(
    payload: dict[str, object],
    private_key: Ed25519PrivateKey,
    key_id: str,
) -> dict[str, object]:
    signature = private_key.sign(t.SIGNATURE_DOMAIN + t.canonical_bytes(payload))
    return {
        "payload": payload,
        "signature": {
            "algorithm": "Ed25519",
            "keyId": key_id,
            "value": b64url(signature),
        },
    }


def make_receipt(
    privs: dict[str, Ed25519PrivateKey],
    config: dict[str, object],
    roster: dict[str, object],
    *,
    reviewer: str = "alice",
    key_id: str = "alice-2026",
    **payload_overrides: object,
) -> dict[str, object]:
    payload = make_payload(
        config,
        roster,
        reviewer=reviewer,
        **payload_overrides,
    )
    return sign_payload(payload, privs[key_id], key_id)


def make_case(
    trusted: dict[str, dict[str, str]],
    *,
    config: dict[str, object] | None = None,
    roster: dict[str, object] | None = None,
    receipts: list[object] | None = None,
    meeting_records: list[object] | None = None,
    configurations: list[object] | None = None,
    participant_sets: list[object] | None = None,
    claim: dict[str, object] | None = None,
    profile: str = t.PROFILE,
) -> dict[str, object]:
    if config is None:
        config = new_config()
    if roster is None:
        roster = new_roster()
    if receipts is None:
        receipts = []
    if claim is None:
        claim = {
            "kind": "human_review",
            "subjectDigest": SUBJECT,
            "configurationDigest": t.digest_object(config),
            "participantSetDigest": t.digest_object(roster),
        }
    evidence: dict[str, object] = {
        "configurations": [config] if configurations is None else configurations,
        "participantSets": [roster] if participant_sets is None else participant_sets,
        "receipts": receipts,
    }
    if meeting_records is not None:
        evidence["meetingRecords"] = meeting_records
    else:
        evidence["meetingRecords"] = []
    return {
        "profile": profile,
        "id": "selftest",
        "claim": claim,
        "evidence": evidence,
        "trustedKeys": trusted,
    }


def assert_reasons(result: dict[str, object], expected: list[str]) -> None:
    assert result["reasons"] == sorted(expected), (
        f"expected reasons {sorted(expected)!r}, got {result['reasons']!r}"
    )


def derived_v2(roster: dict[str, object]) -> dict[str, object]:
    new = copy.deepcopy(roster)
    new["version"] = "v2"
    new["validFrom"] = "2026-12-11T00:00:00Z"
    new["validUntil"] = "2026-12-20T23:59:59Z"
    new["members"].append(
        member("clerk-agent", "agent", ["clerk"], ["clerk-2026"])
    )
    for entry in new["members"]:
        if entry["principal"] == "carol":
            entry["roles"] = ["reviewer"]
    return new


TESTS = []


def test(func):
    TESTS.append((func.__name__, func))
    return func


# ---------------------------------------------------------------------------
# Canonicalisation / JSON strictness
# ---------------------------------------------------------------------------

@test
def test_canonical_bytes_example() -> None:
    assert t.canonical_bytes({"b": 1, "a": "é"}) == '{"a":"é","b":1}'.encode("utf-8")
    try:
        t.canonical_bytes({"x": 1.5})
    except t.CanonicalError:
        pass
    else:
        raise AssertionError("float should not be canonicalisable")


@test
def test_strict_json_rejects_duplicates_floats_nan() -> None:
    for bad in (
        '{"a":1,"a":2}',
        '{"quorum":1.0}',
        '{"x":NaN}',
        '{"x":Infinity}',
        '{"x":-Infinity}',
        '\ufeff{"x":1}',
    ):
        try:
            t.parse_json_text(bad)
        except t.StrictJSONError:
            continue
        raise AssertionError(f"strict parser accepted {bad!r}")
    assert t.parse_json_text('{"x":1,"y":[true,null,"é"]}') == {
        "x": 1,
        "y": [True, None, "é"],
    }


@test
def test_allowed_valid_case_and_known_digests() -> None:
    allowed = REPO / "cases" / "valid" / "01-one-human-review.json"
    case, error = t.read_json_file(allowed)
    assert error is None, error
    assert case["evidence"]["configurations"][0] is not None
    config = case["evidence"]["configurations"][0]
    roster = case["evidence"]["participantSets"][0]
    assert t.digest_object(config) == (
        "sha256:99995ce49ef83be2c9efec9e7a8255c8f7b38cf994a0b10a7f2e0e4bd3fc509d"
    )
    assert t.digest_object(roster) == (
        "sha256:b42bfdbd420f3bad6e1c364456588ab436466962ec7f008d2717638ef47b0a86"
    )
    result = t.evaluate_case(case)
    assert result["verdict"] == "ESTABLISHED"
    assert result["qualifyingReviewers"] == ["alice"]
    assert result["reasons"] == []
    assert result["matchedReceiptIds"] == ["rcpt-alice-001"]


# ---------------------------------------------------------------------------
# Evaluate: positives and negatives
# ---------------------------------------------------------------------------

@test
def test_valid_single_reviewer() -> None:
    privs, trusted = new_environment()
    config, roster = new_config(), new_roster()
    receipt = make_receipt(privs, config, roster)
    result = t.evaluate_case(make_case(trusted, config=config, roster=roster, receipts=[receipt]))
    assert result["verdict"] == "ESTABLISHED"
    assert result["qualifyingReviewers"] == ["alice"]
    assert result["qualifyingReceipts"] == [
        {"receiptId": "rcpt-1", "reviewer": "alice", "keyId": "alice-2026"}
    ]
    assert result["reasons"] == []


@test
def test_valid_two_reviewers_and_receipt_order_independence() -> None:
    privs, trusted = new_environment()
    config = new_config(quorum=2)
    roster = new_roster()
    bob = make_receipt(privs, config, roster, reviewer="bob", key_id="bob-2026", receipt_id="rcpt-b")
    alice = make_receipt(privs, config, roster, receipt_id="rcpt-a")
    one = t.evaluate_case(make_case(trusted, config=config, roster=roster, receipts=[bob, alice]))
    two = t.evaluate_case(make_case(trusted, config=config, roster=roster, receipts=[alice, bob]))
    assert one["verdict"] == "ESTABLISHED" and two["verdict"] == "ESTABLISHED"
    assert one["qualifyingReviewers"] == ["alice", "bob"]
    assert one["qualifyingReviewers"] == two["qualifyingReviewers"]
    assert one["qualifyingReceipts"] == two["qualifyingReceipts"]
    assert one["reasons"] == two["reasons"] == []


@test
def test_meeting_record_alone_is_not_a_review() -> None:
    _privs, trusted = new_environment()
    case = make_case(
        trusted,
        receipts=[],
        meeting_records=[{"minutes": "The team approved " + SUBJECT}],
    )
    result = t.evaluate_case(case)
    assert result["verdict"] == "NOT_EVALUABLE"
    assert result["qualifyingReviewers"] == []
    assert_reasons(result, ["NO_REVIEW_RECEIPT", "MEETING_RECORD_ALONE"])


@test
def test_no_receipts_no_meeting_records() -> None:
    _privs, trusted = new_environment()
    result = t.evaluate_case(make_case(trusted, receipts=[]))
    assert result["verdict"] == "NOT_EVALUABLE"
    assert_reasons(result, ["NO_REVIEW_RECEIPT"])


@test
def test_tampered_payload_invalid_signature() -> None:
    privs, trusted = new_environment()
    config, roster = new_config(), new_roster()
    receipt = make_receipt(privs, config, roster)
    receipt["payload"]["decision"] = "rejected"
    result = t.evaluate_case(make_case(trusted, config=config, roster=roster, receipts=[receipt]))
    assert result["verdict"] == "NOT_EVALUABLE"
    assert_reasons(result, ["INVALID_SIGNATURE", "NO_QUALIFYING_REVIEW_RECEIPT"])


@test
def test_untrusted_key() -> None:
    privs, trusted = new_environment()
    config, roster = new_config(), new_roster()
    receipt = make_receipt(privs, config, roster)
    trusted_without_alice = {k: v for k, v in trusted.items() if k != "alice-2026"}
    result = t.evaluate_case(
        make_case(trusted_without_alice, config=config, roster=roster, receipts=[receipt])
    )
    assert result["verdict"] == "NOT_EVALUABLE"
    assert_reasons(result, ["UNTRUSTED_KEY", "NO_QUALIFYING_REVIEW_RECEIPT"])


@test
def test_unsupported_signature_algorithm() -> None:
    privs, trusted = new_environment()
    config, roster = new_config(), new_roster()
    receipt = make_receipt(privs, config, roster)
    receipt["signature"]["algorithm"] = "RSASSA-PKCS1-v1_5"
    result = t.evaluate_case(make_case(trusted, config=config, roster=roster, receipts=[receipt]))
    assert result["verdict"] == "NOT_EVALUABLE"
    assert_reasons(
        result, ["UNSUPPORTED_SIGNATURE_ALGORITHM", "NO_QUALIFYING_REVIEW_RECEIPT"]
    )


@test
def test_invalid_public_key_encoding() -> None:
    privs, trusted = new_environment()
    config, roster = new_config(), new_roster()
    receipt = make_receipt(privs, config, roster)
    trusted = copy.deepcopy(trusted)
    trusted["alice-2026"]["publicKey"] += "="  # padded, not unpadded base64url
    result = t.evaluate_case(make_case(trusted, config=config, roster=roster, receipts=[receipt]))
    assert result["verdict"] == "NOT_EVALUABLE"
    assert_reasons(result, ["INVALID_PUBLIC_KEY", "NO_QUALIFYING_REVIEW_RECEIPT"])


@test
def test_action_not_accepted() -> None:
    privs, trusted = new_environment()
    config, roster = new_config(), new_roster()
    receipt = make_receipt(privs, config, roster, action="approved")
    result = t.evaluate_case(make_case(trusted, config=config, roster=roster, receipts=[receipt]))
    assert result["verdict"] == "NOT_EVALUABLE"
    assert_reasons(result, ["ACTION_NOT_ACCEPTED", "NO_QUALIFYING_REVIEW_RECEIPT"])


@test
def test_agent_reviewer_does_not_qualify() -> None:
    privs, trusted = new_environment()
    config, roster = new_config(), new_roster()
    receipt = make_receipt(
        privs,
        config,
        roster,
        reviewer="reviewer-agent",
        key_id="reviewer-agent-2026",
    )
    result = t.evaluate_case(make_case(trusted, config=config, roster=roster, receipts=[receipt]))
    assert result["verdict"] == "NOT_EVALUABLE"
    assert_reasons(result, ["REVIEWER_NOT_HUMAN", "NO_QUALIFYING_REVIEW_RECEIPT"])


@test
def test_reviewer_lacks_role() -> None:
    privs, trusted = new_environment()
    config, roster = new_config(), new_roster()
    receipt = make_receipt(privs, config, roster, reviewer="carol", key_id="carol-2026")
    result = t.evaluate_case(make_case(trusted, config=config, roster=roster, receipts=[receipt]))
    assert result["verdict"] == "NOT_EVALUABLE"
    assert_reasons(result, ["REVIEWER_LACKS_ROLE", "NO_QUALIFYING_REVIEW_RECEIPT"])


@test
def test_reviewer_key_not_bound() -> None:
    privs, trusted = new_environment()
    config, roster = new_config(), new_roster()
    receipt = make_receipt(privs, config, roster, reviewer="bob", key_id="alice-2026")
    result = t.evaluate_case(make_case(trusted, config=config, roster=roster, receipts=[receipt]))
    assert result["verdict"] == "NOT_EVALUABLE"
    assert_reasons(result, ["REVIEWER_KEY_NOT_BOUND", "NO_QUALIFYING_REVIEW_RECEIPT"])


@test
def test_reviewer_not_in_participant_set() -> None:
    privs, trusted = new_environment()
    config, roster = new_config(), new_roster()
    receipt = make_receipt(privs, config, roster, reviewer="mallory", key_id="alice-2026")
    result = t.evaluate_case(make_case(trusted, config=config, roster=roster, receipts=[receipt]))
    assert result["verdict"] == "NOT_EVALUABLE"
    assert_reasons(
        result, ["REVIEWER_NOT_IN_PARTICIPANT_SET", "NO_QUALIFYING_REVIEW_RECEIPT"]
    )


@test
def test_review_outside_roster_validity() -> None:
    privs, trusted = new_environment()
    config, roster = new_config(), new_roster()
    receipt = make_receipt(
        privs, config, roster, reviewed_at="2026-12-11T00:00:00Z"
    )
    result = t.evaluate_case(make_case(trusted, config=config, roster=roster, receipts=[receipt]))
    assert result["verdict"] == "NOT_EVALUABLE"
    assert_reasons(
        result, ["REVIEW_OUTSIDE_ROSTER_VALIDITY", "NO_QUALIFYING_REVIEW_RECEIPT"]
    )


@test
def test_review_at_inclusive_boundaries() -> None:
    privs, trusted = new_environment()
    config, roster = new_config(), new_roster()
    start = make_receipt(
        privs, config, roster, receipt_id="rcpt-start", reviewed_at="2026-12-01T00:00:00Z"
    )
    end = make_receipt(
        privs, config, roster, receipt_id="rcpt-end", reviewed_at="2026-12-10T23:59:59Z"
    )
    result = t.evaluate_case(make_case(trusted, config=config, roster=roster, receipts=[start, end]))
    assert result["verdict"] == "ESTABLISHED"
    assert result["qualifyingReviewers"] == ["alice"]


@test
def test_invalid_non_rfc3339_timestamp() -> None:
    privs, trusted = new_environment()
    config, roster = new_config(), new_roster()
    # A space separator and a missing offset are both non-RFC-3339 here.
    bad_values = ["2026-12-05 10:00:00Z", "2026-12-05T10:00:00"]
    for index, bad in enumerate(bad_values):
        receipt = make_receipt(
            privs, config, roster, receipt_id=f"rcpt-bad-{index}", reviewed_at=bad
        )
        result = t.evaluate_case(
            make_case(trusted, config=config, roster=roster, receipts=[receipt])
        )
        assert result["verdict"] == "NOT_EVALUABLE"
        assert_reasons(result, ["INVALID_TIMESTAMP", "NO_QUALIFYING_REVIEW_RECEIPT"])


@test
def test_subject_digest_mismatch_signed() -> None:
    privs, trusted = new_environment()
    config, roster = new_config(), new_roster()
    receipt = make_receipt(privs, config, roster, subjectDigest=OTHER_SUBJECT)
    result = t.evaluate_case(make_case(trusted, config=config, roster=roster, receipts=[receipt]))
    assert result["verdict"] == "NOT_EVALUABLE"
    assert_reasons(result, ["SUBJECT_DIGEST_MISMATCH", "NO_QUALIFYING_REVIEW_RECEIPT"])


@test
def test_participant_set_mismatch_signed() -> None:
    privs, trusted = new_environment()
    config, roster = new_config(), new_roster()
    receipt = make_receipt(
        privs, config, roster, participantSetDigest="sha256:" + "0" * 64
    )
    result = t.evaluate_case(make_case(trusted, config=config, roster=roster, receipts=[receipt]))
    assert result["verdict"] == "NOT_EVALUABLE"
    assert_reasons(result, ["PARTICIPANT_SET_MISMATCH", "NO_QUALIFYING_REVIEW_RECEIPT"])


@test
def test_configuration_digest_mismatch_signed() -> None:
    privs, trusted = new_environment()
    config, roster = new_config(), new_roster()
    receipt = make_receipt(
        privs, config, roster, configurationDigest="sha256:" + "f" * 64
    )
    result = t.evaluate_case(make_case(trusted, config=config, roster=roster, receipts=[receipt]))
    assert result["verdict"] == "NOT_EVALUABLE"
    assert_reasons(
        result, ["CONFIGURATION_DIGEST_MISMATCH", "NO_QUALIFYING_REVIEW_RECEIPT"]
    )


@test
def test_quorum_not_met_with_partial_qualifier() -> None:
    privs, trusted = new_environment()
    config, roster = new_config(quorum=2), new_roster()
    receipt = make_receipt(privs, config, roster)
    result = t.evaluate_case(make_case(trusted, config=config, roster=roster, receipts=[receipt]))
    assert result["verdict"] == "NOT_EVALUABLE"
    assert result["qualifyingReviewers"] == ["alice"]
    assert_reasons(result, ["QUORUM_NOT_MET"])


@test
def test_duplicate_reviewer_does_not_double_count_quorum() -> None:
    privs, trusted = new_environment()
    config, roster = new_config(quorum=2), new_roster()
    first = make_receipt(privs, config, roster, receipt_id="rcpt-1")
    second = make_receipt(privs, config, roster, receipt_id="rcpt-2")
    result = t.evaluate_case(
        make_case(trusted, config=config, roster=roster, receipts=[first, second])
    )
    assert result["verdict"] == "NOT_EVALUABLE"
    assert result["qualifyingReviewers"] == ["alice"]
    assert len(result["qualifyingReceipts"]) == 2
    assert_reasons(result, ["QUORUM_NOT_MET"])


@test
def test_alias_public_key_across_principals_invalidates_roster() -> None:
    privs, trusted = new_environment()
    trusted = copy.deepcopy(trusted)
    trusted["bob-alias"] = dict(trusted["alice-2026"])
    roster = new_roster(
        members=[
            member("alice", "human", ["reviewer"], ["alice-2026"]),
            member("bob", "human", ["reviewer"], ["bob-2026", "bob-alias"]),
            member("carol", "human", ["observer"], ["carol-2026"]),
        ]
    )
    config = new_config()
    receipt = make_receipt(privs, config, roster)
    result = t.evaluate_case(make_case(trusted, config=config, roster=roster, receipts=[receipt]))
    assert result["verdict"] == "NOT_EVALUABLE"
    assert_reasons(result, ["INVALID_PARTICIPANT_SET"])


@test
def test_invalid_configuration_configured_approved_action() -> None:
    _privs, trusted = new_environment()
    config = new_config(requiredAction="approved")
    result = t.evaluate_case(make_case(trusted, config=config, roster=new_roster(), receipts=[]))
    assert result["verdict"] == "NOT_EVALUABLE"
    assert_reasons(result, ["INVALID_CONFIGURATION"])


@test
def test_invalid_configuration_zero_quorum() -> None:
    _privs, trusted = new_environment()
    config = new_config(quorum=0)
    result = t.evaluate_case(make_case(trusted, config=config, roster=new_roster(), receipts=[]))
    assert result["verdict"] == "NOT_EVALUABLE"
    assert_reasons(result, ["INVALID_CONFIGURATION"])


@test
def test_unknown_configuration() -> None:
    _privs, trusted = new_environment()
    config, roster = new_config(), new_roster()
    other = new_config(quorum=2)
    claim = {
        "kind": "human_review",
        "subjectDigest": SUBJECT,
        "configurationDigest": t.digest_object(other),
        "participantSetDigest": t.digest_object(roster),
    }
    case = make_case(trusted, config=config, roster=roster, receipts=[], claim=claim)
    result = t.evaluate_case(case)
    assert result["verdict"] == "NOT_EVALUABLE"
    assert_reasons(result, ["UNKNOWN_CONFIGURATION"])


@test
def test_unknown_participant_set() -> None:
    _privs, trusted = new_environment()
    config, roster = new_config(), new_roster()
    other = new_roster(version="v-other")
    claim = {
        "kind": "human_review",
        "subjectDigest": SUBJECT,
        "configurationDigest": t.digest_object(config),
        "participantSetDigest": t.digest_object(other),
    }
    case = make_case(trusted, config=config, roster=roster, receipts=[], claim=claim)
    result = t.evaluate_case(case)
    assert result["verdict"] == "NOT_EVALUABLE"
    assert_reasons(result, ["UNKNOWN_PARTICIPANT_SET"])


@test
def test_malformed_subject_digest_shape_reason() -> None:
    _privs, trusted = new_environment()
    config, roster = new_config(), new_roster()
    claim = {
        "kind": "human_review",
        "subjectDigest": "not-a-digest",
        "configurationDigest": t.digest_object(config),
        "participantSetDigest": t.digest_object(roster),
    }
    result = t.evaluate_case(make_case(trusted, config=config, roster=roster, claim=claim))
    assert result["verdict"] == "NOT_EVALUABLE"
    assert_reasons(result, ["INVALID_SUBJECT_DIGEST"])


@test
def test_unsupported_claim_kind_and_profile() -> None:
    _privs, trusted = new_environment()
    config, roster = new_config(), new_roster()
    claim = {
        "kind": "approval",
        "subjectDigest": SUBJECT,
        "configurationDigest": t.digest_object(config),
        "participantSetDigest": t.digest_object(roster),
    }
    result = t.evaluate_case(make_case(trusted, config=config, roster=roster, claim=claim))
    assert result["verdict"] == "NOT_EVALUABLE"
    assert_reasons(result, ["UNSUPPORTED_CLAIM"])
    result = t.evaluate_case(
        make_case(trusted, config=config, roster=roster, profile="tcep/9.9")
    )
    assert result["verdict"] == "NOT_EVALUABLE"
    assert_reasons(result, ["UNSUPPORTED_PROFILE"])


@test
def test_missing_evidence_and_malformed_evidence() -> None:
    _privs, trusted = new_environment()
    case = make_case(trusted, receipts=[])
    del case["evidence"]
    result = t.evaluate_case(case)
    assert result["verdict"] == "NOT_EVALUABLE"
    assert_reasons(result, ["MISSING_EVIDENCE"])

    case = make_case(trusted, receipts=[])
    case["evidence"]["configurations"] = "not-a-list"
    result = t.evaluate_case(case)
    assert result["verdict"] == "NOT_EVALUABLE"
    assert_reasons(result, ["MALFORMED_EVIDENCE"])


@test
def test_roster_reversed_validity_invalid() -> None:
    _privs, trusted = new_environment()
    roster = new_roster(
        valid_from="2026-12-10T23:59:59Z", valid_until="2026-12-01T00:00:00Z"
    )
    result = t.evaluate_case(make_case(trusted, roster=roster, receipts=[]))
    assert result["verdict"] == "NOT_EVALUABLE"
    assert_reasons(result, ["INVALID_PARTICIPANT_SET"])


@test
def test_duplicate_principal_roster_rejected() -> None:
    _privs, trusted = new_environment()
    roster = new_roster(
        members=[
            member("alice", "human", ["reviewer"], ["alice-2026"]),
            member("alice", "human", ["reviewer"], ["bob-2026"]),
            member("bob", "human", ["reviewer"], ["bob-2026"]),
        ]
    )
    result = t.evaluate_case(make_case(trusted, roster=roster, receipts=[]))
    assert result["verdict"] == "NOT_EVALUABLE"
    assert_reasons(result, ["INVALID_PARTICIPANT_SET"])


# ---------------------------------------------------------------------------
# Reassess
# ---------------------------------------------------------------------------

def established_case(quorum: int = 1, reviewers: tuple[str, ...] = ("alice",)):
    privs, trusted = new_environment()
    config, roster = new_config(quorum=quorum), new_roster()
    receipts = [
        make_receipt(
            privs,
            config,
            roster,
            reviewer=reviewer,
            key_id=f"{reviewer}-2026",
            receipt_id=f"rcpt-{reviewer}",
        )
        for reviewer in reviewers
    ]
    case = make_case(trusted, config=config, roster=roster, receipts=receipts)
    result = t.evaluate_case(case)
    assert result["verdict"] == "ESTABLISHED", result
    return case, roster


@test
def test_reassess_unchanged() -> None:
    case, roster = established_case()
    result = t.reassess_case(case, copy.deepcopy(roster))
    assert result["status"] == "UNCHANGED"
    assert result["stillQualifyingReviewers"] == ["alice"]
    assert result["lostReviewers"] == []
    assert result["reasons"] == []
    assert result["oldParticipantSetDigest"] == result["newParticipantSetDigest"]
    assert result["equivalentToEstablishedForNewSnapshot"] is True
    assert result["scope"] == "carry_forward_qualification"


@test
def test_reassess_carry_forward_added_agent_and_promotion() -> None:
    case, roster = established_case()
    new = derived_v2(roster)
    result = t.reassess_case(case, new)
    assert result["status"] == "CARRY_FORWARD"
    assert result["stillQualifyingReviewers"] == ["alice"]
    assert result["lostReviewers"] == []
    assert result["reasons"] == []
    assert result["oldParticipantSetDigest"] != result["newParticipantSetDigest"]
    assert result["equivalentToEstablishedForNewSnapshot"] is False
    diff = result["rosterDiff"]
    assert diff["addedMembers"] == ["clerk-agent"]
    assert diff["removedMembers"] == []
    assert diff["changedMembers"] == [
        {
            "principal": "carol",
            "changes": {"roles": {"from": ["observer"], "to": ["reviewer"]}},
        }
    ]
    assert diff["version"] == {"from": "v1", "to": "v2"}


def _mutated_v2(roster: dict[str, object]) -> dict[str, object]:
    new = derived_v2(roster)
    return new


@test
def test_reassess_review_required_role_removed() -> None:
    case, roster = established_case()
    new = _mutated_v2(roster)
    for entry in new["members"]:
        if entry["principal"] == "alice":
            entry["roles"] = ["observer"]
    result = t.reassess_case(case, new)
    assert result["status"] == "REVIEW_REQUIRED"
    assert result["stillQualifyingReviewers"] == []
    assert result["lostReviewers"] == [
        {"reviewer": "alice", "reasons": ["REVIEWER_LACKS_ROLE"]}
    ]
    assert result["reasons"] == ["REVIEWER_LACKS_ROLE"]
    assert result["equivalentToEstablishedForNewSnapshot"] is False


@test
def test_reassess_review_required_key_rotated() -> None:
    case, roster = established_case()
    new = _mutated_v2(roster)
    for entry in new["members"]:
        if entry["principal"] == "alice":
            entry["keys"] = ["alice-2027"]
    result = t.reassess_case(case, new)
    assert result["status"] == "REVIEW_REQUIRED"
    assert result["stillQualifyingReviewers"] == []
    assert result["lostReviewers"] == [
        {"reviewer": "alice", "reasons": ["REVIEWER_KEY_NOT_BOUND"]}
    ]
    assert result["reasons"] == ["REVIEWER_KEY_NOT_BOUND"]


@test
def test_reassess_review_required_not_human() -> None:
    case, roster = established_case()
    new = _mutated_v2(roster)
    for entry in new["members"]:
        if entry["principal"] == "alice":
            entry["kind"] = "agent"
    result = t.reassess_case(case, new)
    assert result["status"] == "REVIEW_REQUIRED"
    assert result["stillQualifyingReviewers"] == []
    assert result["lostReviewers"] == [
        {"reviewer": "alice", "reasons": ["REVIEWER_NOT_HUMAN"]}
    ]
    assert result["reasons"] == ["REVIEWER_NOT_HUMAN"]


@test
def test_reassess_review_required_removed() -> None:
    case, roster = established_case()
    new = _mutated_v2(roster)
    new["members"] = [m for m in new["members"] if m["principal"] != "alice"]
    result = t.reassess_case(case, new)
    assert result["status"] == "REVIEW_REQUIRED"
    assert result["stillQualifyingReviewers"] == []
    assert result["lostReviewers"] == [
        {"reviewer": "alice", "reasons": ["REVIEWER_REMOVED"]}
    ]
    assert result["reasons"] == ["REVIEWER_REMOVED"]


@test
def test_reassess_quorum_two_one_reviewer_removed() -> None:
    case, roster = established_case(quorum=2, reviewers=("alice", "bob"))
    new = _mutated_v2(roster)
    new["members"] = [m for m in new["members"] if m["principal"] != "bob"]
    result = t.reassess_case(case, new)
    assert result["status"] == "REVIEW_REQUIRED"
    assert result["stillQualifyingReviewers"] == ["alice"]
    assert result["lostReviewers"] == [
        {"reviewer": "bob", "reasons": ["REVIEWER_REMOVED"]}
    ]
    assert result["reasons"] == ["REVIEWER_REMOVED"]


@test
def test_reassess_carry_forward_with_lost_extra_reviewer_reports_loss() -> None:
    case, roster = established_case(quorum=1, reviewers=("alice", "bob"))
    new = _mutated_v2(roster)
    new["members"] = [m for m in new["members"] if m["principal"] != "bob"]
    result = t.reassess_case(case, new)
    assert result["status"] == "CARRY_FORWARD"
    assert result["stillQualifyingReviewers"] == ["alice"]
    assert result["lostReviewers"] == [
        {"reviewer": "bob", "reasons": ["REVIEWER_REMOVED"]}
    ]
    assert result["reasons"] == ["REVIEWER_REMOVED"]


@test
def test_reassess_different_team() -> None:
    case, roster = established_case()
    new = _mutated_v2(roster)
    new["team"] = "team-beta"
    result = t.reassess_case(case, new)
    assert result["status"] == "NOT_EVALUABLE"
    assert result["reasons"] == ["DIFFERENT_TEAM"]
    assert result["stillQualifyingReviewers"] == []
    assert result["lostReviewers"] == []
    assert result["equivalentToEstablishedForNewSnapshot"] is False


@test
def test_reassess_invalid_new_roster() -> None:
    case, roster = established_case()
    new = _mutated_v2(roster)
    new["validUntil"] = new["validFrom"]  # equality invalidates the snapshot
    result = t.reassess_case(case, new)
    assert result["status"] == "NOT_EVALUABLE"
    assert result["reasons"] == ["INVALID_NEW_PARTICIPANT_SET"]
    assert result["stillQualifyingReviewers"] == []
    assert result["lostReviewers"] == []


@test
def test_reassess_invalid_new_roster_alias_key() -> None:
    case, roster = established_case()
    new = _mutated_v2(roster)
    case["trustedKeys"]["bob-alias"] = dict(case["trustedKeys"]["alice-2026"])
    for entry in new["members"]:
        if entry["principal"] == "bob":
            entry["keys"].append("bob-alias")
    result = t.reassess_case(case, new)
    assert result["status"] == "NOT_EVALUABLE"
    assert result["reasons"] == ["INVALID_NEW_PARTICIPANT_SET"]


@test
def test_reassess_basis_not_established() -> None:
    _privs, trusted = new_environment()
    config, roster = new_config(), new_roster()
    case = make_case(trusted, config=config, roster=roster, receipts=[])
    new = derived_v2(roster)
    result = t.reassess_case(case, new)
    assert result["status"] == "NOT_EVALUABLE"
    assert result["reasons"] == ["BASIS_NOT_ESTABLISHED"]
    assert result["stillQualifyingReviewers"] == []
    assert result["lostReviewers"] == []
    assert result["basisVerdict"] == "NOT_EVALUABLE"
    assert "NO_REVIEW_RECEIPT" in result["basisReasons"]


@test
def test_reassess_reviewed_at_outside_new_interval_is_not_required() -> None:
    case, roster = established_case()
    new = _mutated_v2(roster)
    result = t.reassess_case(case, new)
    # New v2 starts 2026-12-11; alice's original reviewedAt is 2026-12-05.
    assert result["status"] == "CARRY_FORWARD"
    assert result["lostReviewers"] == []


# ---------------------------------------------------------------------------
# CLI smoke tests
# ---------------------------------------------------------------------------

ALLOWED_CASE = REPO / "cases" / "valid" / "01-one-human-review.json"


@test
def test_cli_evaluate_allowed_case() -> None:
    proc = subprocess.run(
        [sys.executable, str(HERE / "tcep_alt.py"), "evaluate", str(ALLOWED_CASE)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    result = json.loads(proc.stdout)
    assert result["verdict"] == "ESTABLISHED"
    assert result["qualifyingReviewers"] == ["alice"]
    assert result["reasons"] == []


@test
def test_cli_reassess_allowed_case_with_derived_v2() -> None:
    case, error = t.read_json_file(ALLOWED_CASE)
    assert error is None, error
    old_roster = copy.deepcopy(case["evidence"]["participantSets"][0])
    new_roster = copy.deepcopy(old_roster)
    new_roster["version"] = "v2"
    new_roster["validFrom"] = "2026-12-11T00:00:00Z"
    new_roster["validUntil"] = "2026-12-20T23:59:59Z"
    new_roster["members"].append(
        {
            "principal": "clerk-agent",
            "kind": "agent",
            "roles": ["clerk"],
            "keys": ["clerk-agent-2026"],
        }
    )
    for entry in new_roster["members"]:
        if entry["principal"] == "carol":
            entry["roles"] = ["reviewer"]
    with tempfile.TemporaryDirectory(dir=str(HERE)) as temp_dir:
        new_path = Path(temp_dir) / "derived-roster-v2.json"
        new_path.write_text(
            json.dumps(new_roster, ensure_ascii=False, sort_keys=True),
            encoding="utf-8",
        )
        proc = subprocess.run(
            [
                sys.executable,
                str(HERE / "tcep_alt.py"),
                "reassess",
                str(ALLOWED_CASE),
                str(new_path),
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )
    assert proc.returncode == 0, proc.stderr
    result = json.loads(proc.stdout)
    assert result["status"] == "CARRY_FORWARD"
    assert result["stillQualifyingReviewers"] == ["alice"]
    assert result["lostReviewers"] == []
    assert result["equivalentToEstablishedForNewSnapshot"] is False
    assert result["scope"] == "carry_forward_qualification"


def main() -> int:
    passed = 0
    failed = 0
    for name, function in TESTS:
        try:
            function()
        except Exception as exc:  # noqa: BLE001 - selftest should report every failure
            failed += 1
            print(f"FAIL {name}: {type(exc).__name__}: {exc}")
        else:
            passed += 1
            print(f"ok   {name}")
    print(f"tcep_alt selftest: {passed} passed, {failed} failed, {len(TESTS)} total")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
