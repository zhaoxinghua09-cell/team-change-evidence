#!/usr/bin/env python3
"""Independent clean-room evaluator for TCEP 0.1.

Written from spec/tcep-0.1.md and schema/tcep-case-0.1.schema.json only.
It intentionally does not import or read the project's reference implementation.

CLI:
    python independent/tcep_alt.py evaluate CASE.json
    python independent/tcep_alt.py reassess CASE.json NEW_ROSTER.json
"""

from __future__ import annotations

import base64
import binascii
import json
import re
import sys
from datetime import date
from fractions import Fraction
from pathlib import Path
from typing import Any

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey


PROFILE = "tcep/0.1"
CONFIG_PROFILE = "tcep.review-configuration/0.1"
PARTICIPANT_PROFILE = "tcep.participant-set/0.1"
RECEIPT_PROFILE = "tcep.review-receipt/0.1"
SIGNATURE_DOMAIN = b"tcep/0.1 review-receipt\n"
VERIFIER = {"name": "tcep_alt", "version": "0.1.0"}

_DIGEST_RE = re.compile(r"sha256:[0-9a-f]{64}")
_B64URL_RE = re.compile(r"[A-Za-z0-9_-]+")
_RFC3339_RE = re.compile(
    r"([0-9]{4})-([0-9]{2})-([0-9]{2})[Tt]"
    r"([0-9]{2}):([0-9]{2}):([0-9]{2})(?:\.([0-9]+))?"
    r"([Zz]|[+-][0-9]{2}:[0-9]{2})"
)


class StrictJSONError(Exception):
    """The input is not an acceptable TCEP-JSON-1 JSON document."""


class CanonicalError(Exception):
    """The value cannot be represented as TCEP-JSON-1 canonical bytes."""


def _object_without_duplicates(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise StrictJSONError(f"duplicate member name: {key!r}")
        result[key] = value
    return result


def _reject_float(token: str) -> Any:
    raise StrictJSONError(f"floating-point value is not allowed: {token!r}")


def _reject_constant(token: str) -> Any:
    raise StrictJSONError(f"NaN/Infinity is not allowed: {token!r}")


def parse_json_text(text: str) -> Any:
    """Parse JSON while rejecting duplicate names, floats and NaN/Infinity."""
    if text.startswith("\ufeff"):
        raise StrictJSONError("a leading BOM is not allowed")
    try:
        return json.loads(
            text,
            object_pairs_hook=_object_without_duplicates,
            parse_float=_reject_float,
            parse_constant=_reject_constant,
        )
    except StrictJSONError:
        raise
    except (json.JSONDecodeError, ValueError, RecursionError) as exc:
        raise StrictJSONError(str(exc)) from exc


def read_json_file(path: str | Path) -> tuple[Any | None, str | None]:
    """Return (value, None) or (None, error message); never print file contents."""
    try:
        raw = Path(path).read_bytes()
        text = raw.decode("utf-8")
        return parse_json_text(text), None
    except (OSError, UnicodeDecodeError, StrictJSONError) as exc:
        return None, str(exc)


def _guard_canonical_value(value: Any) -> None:
    if value is None or isinstance(value, (str, bool, int)):
        return
    if isinstance(value, float):
        raise CanonicalError("floating-point values are not allowed")
    if isinstance(value, list):
        for item in value:
            _guard_canonical_value(item)
        return
    if isinstance(value, dict):
        for key, item in value.items():
            if not isinstance(key, str):
                raise CanonicalError("object member names must be strings")
            _guard_canonical_value(item)
        return
    raise CanonicalError(f"unsupported JSON value type: {type(value).__name__}")


def canonical_bytes(value: Any) -> bytes:
    """TCEP-JSON-1 canonical bytes (spec section 3.1)."""
    try:
        _guard_canonical_value(value)
        text = json.dumps(
            value,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        )
        return text.encode("utf-8")
    except CanonicalError:
        raise
    except (RecursionError, TypeError, ValueError, UnicodeEncodeError) as exc:
        raise CanonicalError(str(exc)) from exc


def digest_object(value: Any) -> str:
    import hashlib

    return "sha256:" + hashlib.sha256(canonical_bytes(value)).hexdigest()


def _is_digest(value: Any) -> bool:
    return isinstance(value, str) and _DIGEST_RE.fullmatch(value) is not None


def _b64url_decode_strict(value: Any) -> bytes | None:
    """Decode unpadded base64url; reject padding, bad characters, non-canonical encodings."""
    if not isinstance(value, str) or _B64URL_RE.fullmatch(value) is None:
        return None
    if len(value) % 4 == 1:
        return None
    padded = value + "=" * ((4 - len(value) % 4) % 4)
    try:
        raw = base64.urlsafe_b64decode(padded.encode("ascii"))
    except (binascii.Error, ValueError):
        return None
    if base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii") != value:
        return None
    return raw


def _parse_rfc3339(value: Any) -> Fraction | None:
    """Return exact UTC seconds since the epoch, or None when not RFC 3339.

    Accepts the RFC 3339 lower-case 't'/'z' spellings and any number of
    fractional-second digits.  Leap second ':60' is not represented by Python's
    date arithmetic and is therefore rejected.
    """
    if not isinstance(value, str):
        return None
    match = _RFC3339_RE.fullmatch(value)
    if match is None:
        return None
    year, month, day, hour, minute, second = (int(match.group(i)) for i in range(1, 7))
    fraction_digits = match.group(7)
    offset_text = match.group(8)
    if hour > 23 or minute > 59 or second > 59:
        return None
    try:
        day_value = date(year, month, day)
    except ValueError:
        return None
    if offset_text in ("Z", "z"):
        offset_seconds = 0
    else:
        sign = 1 if offset_text[0] == "+" else -1
        offset_hour = int(offset_text[1:3])
        offset_minute = int(offset_text[4:6])
        if offset_hour > 23 or offset_minute > 59:
            return None
        offset_seconds = sign * (offset_hour * 3600 + offset_minute * 60)
    days = (day_value - date(1970, 1, 1)).days
    whole_seconds = (
        days * 86400 + hour * 3600 + minute * 60 + second - offset_seconds
    )
    fraction = Fraction(0, 1)
    if fraction_digits:
        try:
            fraction = Fraction(int(fraction_digits), 10 ** len(fraction_digits))
        except (ValueError, OverflowError):
            return None
    return Fraction(whole_seconds, 1) + fraction


def _valid_configuration(configuration: Any) -> bool:
    if not isinstance(configuration, dict):
        return False
    if configuration.get("profile") != CONFIG_PROFILE:
        return False
    if not isinstance(configuration.get("id"), str):
        return False
    required_role = configuration.get("requiredRole")
    if not isinstance(required_role, str) or not required_role:
        return False
    if configuration.get("requiredAction") != "reviewed":
        return False
    quorum = configuration.get("quorum")
    if isinstance(quorum, bool) or not isinstance(quorum, int) or quorum < 1:
        return False
    return True


def _validate_participant_set(
    participant_set: Any, trusted_keys: dict[str, Any]
) -> bool:
    """Validate the snapshot, including the public-key aliasing rule.

    Duplicate principal entries are rejected as an ambiguous snapshot; see the
    README's ambiguity notes.
    """
    if not isinstance(participant_set, dict):
        return False
    if participant_set.get("profile") != PARTICIPANT_PROFILE:
        return False
    if not isinstance(participant_set.get("team"), str):
        return False
    if not isinstance(participant_set.get("version"), str):
        return False
    valid_from = _parse_rfc3339(participant_set.get("validFrom"))
    valid_until = _parse_rfc3339(participant_set.get("validUntil"))
    if valid_from is None or valid_until is None or not (valid_from < valid_until):
        return False
    members = participant_set.get("members")
    if not isinstance(members, list):
        return False

    seen_principals: set[str] = set()
    for member in members:
        if not isinstance(member, dict):
            return False
        principal = member.get("principal")
        if not isinstance(principal, str):
            return False
        if principal in seen_principals:
            return False
        seen_principals.add(principal)
        if member.get("kind") not in ("human", "agent"):
            return False
        roles = member.get("roles")
        if not isinstance(roles, list) or not all(isinstance(r, str) for r in roles):
            return False
        keys = member.get("keys")
        if not isinstance(keys, list) or not all(isinstance(k, str) for k in keys):
            return False

    # Resolve only trusted key ids that are usable raw 32-byte Ed25519 keys.
    resolved_public_keys: dict[str, bytes] = {}
    if not isinstance(trusted_keys, dict):
        trusted_keys = {}
    for key_id, entry in trusted_keys.items():
        if not isinstance(key_id, str) or not isinstance(entry, dict):
            continue
        if entry.get("algorithm") != "Ed25519":
            continue
        raw = _b64url_decode_strict(entry.get("publicKey"))
        if raw is None or len(raw) != 32:
            continue
        resolved_public_keys[key_id] = raw

    public_key_owner: dict[bytes, str] = {}
    for member in members:
        principal = member["principal"]
        for key_id in member["keys"]:
            raw = resolved_public_keys.get(key_id)
            if raw is None:
                continue
            previous_owner = public_key_owner.get(raw)
            if previous_owner is not None and previous_owner != principal:
                return False
            public_key_owner[raw] = principal
    return True


def _dependencies_from_case(case: Any) -> dict[str, str | None]:
    dependencies: dict[str, str | None] = {
        "subjectDigest": None,
        "configurationDigest": None,
        "participantSetDigest": None,
    }
    if isinstance(case, dict) and isinstance(case.get("claim"), dict):
        claim = case["claim"]
        for key in dependencies:
            value = claim.get(key)
            if isinstance(value, str):
                dependencies[key] = value
    return dependencies


def _base_result(dependencies: dict[str, str | None]) -> dict[str, Any]:
    return {
        "verdict": "NOT_EVALUABLE",
        "qualifyingReviewers": [],
        "qualifyingReceipts": [],
        "matchedReceiptIds": [],
        "dependencies": dependencies,
        "verifier": dict(VERIFIER),
        "reasons": [],
    }


def _normalise_reasons(reasons: list[str]) -> list[str]:
    return sorted(set(reasons))


def _fail_result(
    dependencies: dict[str, str | None], reasons: list[str]
) -> dict[str, Any]:
    result = _base_result(dependencies)
    result["reasons"] = _normalise_reasons(reasons)
    return result


def _sorted_qualifying_receipts(
    receipts: list[dict[str, str]],
) -> list[dict[str, str]]:
    return sorted(
        receipts,
        key=lambda item: (item["receiptId"], item["reviewer"], item["keyId"]),
    )


def _process_receipt(
    envelope: Any,
    configuration: dict[str, Any],
    participant_set: dict[str, Any],
    trusted_keys: dict[str, Any],
    claim: dict[str, Any],
) -> tuple[bool, list[str], dict[str, str] | None]:
    """Return (qualified, failure reasons, qualifying receipt info)."""
    if not isinstance(envelope, dict):
        return False, ["MALFORMED_RECEIPT"], None
    payload = envelope.get("payload")
    signature = envelope.get("signature")
    if not isinstance(payload, dict) or not isinstance(signature, dict):
        return False, ["MALFORMED_RECEIPT"], None

    required_payload_fields = (
        "profile",
        "receiptId",
        "subjectDigest",
        "configurationDigest",
        "participantSetDigest",
        "reviewer",
        "action",
        "decision",
        "reviewedAt",
    )
    for field in required_payload_fields:
        if field not in payload or not isinstance(payload[field], str):
            return False, ["MALFORMED_RECEIPT"], None
    if payload["profile"] != RECEIPT_PROFILE:
        return False, ["UNSUPPORTED_RECEIPT_PROFILE"], None

    for field in ("algorithm", "keyId", "value"):
        if field not in signature or not isinstance(signature[field], str):
            return False, ["MALFORMED_RECEIPT"], None
    if signature["algorithm"] != "Ed25519":
        return False, ["UNSUPPORTED_SIGNATURE_ALGORITHM"], None

    key_id = signature["keyId"]
    if not isinstance(trusted_keys, dict) or key_id not in trusted_keys:
        return False, ["UNTRUSTED_KEY"], None
    trusted_entry = trusted_keys[key_id]
    if not isinstance(trusted_entry, dict):
        return False, ["INVALID_PUBLIC_KEY"], None
    if trusted_entry.get("algorithm") != "Ed25519":
        return False, ["UNSUPPORTED_SIGNATURE_ALGORITHM"], None
    raw_public_key = _b64url_decode_strict(trusted_entry.get("publicKey"))
    if raw_public_key is None or len(raw_public_key) != 32:
        return False, ["INVALID_PUBLIC_KEY"], None
    try:
        public_key = Ed25519PublicKey.from_public_bytes(raw_public_key)
    except Exception:
        return False, ["INVALID_PUBLIC_KEY"], None

    raw_signature = _b64url_decode_strict(signature["value"])
    if raw_signature is None or len(raw_signature) != 64:
        return False, ["INVALID_SIGNATURE"], None
    try:
        payload_canonical = canonical_bytes(payload)
    except CanonicalError:
        return False, ["MALFORMED_RECEIPT"], None
    try:
        public_key.verify(raw_signature, SIGNATURE_DOMAIN + payload_canonical)
    except InvalidSignature:
        return False, ["INVALID_SIGNATURE"], None
    except Exception:
        return False, ["INVALID_SIGNATURE"], None

    mismatch_reasons: list[str] = []
    if payload["subjectDigest"] != claim["subjectDigest"]:
        mismatch_reasons.append("SUBJECT_DIGEST_MISMATCH")
    if payload["configurationDigest"] != claim["configurationDigest"]:
        mismatch_reasons.append("CONFIGURATION_DIGEST_MISMATCH")
    if payload["participantSetDigest"] != claim["participantSetDigest"]:
        mismatch_reasons.append("PARTICIPANT_SET_MISMATCH")
    if mismatch_reasons:
        return False, mismatch_reasons, None

    members_by_principal = {
        member["principal"]: member for member in participant_set["members"]
    }
    issues: list[str] = []
    member = members_by_principal.get(payload["reviewer"])
    if member is None:
        issues.append("REVIEWER_NOT_IN_PARTICIPANT_SET")
    else:
        if key_id not in member["keys"]:
            issues.append("REVIEWER_KEY_NOT_BOUND")
        if member["kind"] != "human":
            issues.append("REVIEWER_NOT_HUMAN")
        if configuration["requiredRole"] not in member["roles"]:
            issues.append("REVIEWER_LACKS_ROLE")

    reviewed_at = _parse_rfc3339(payload["reviewedAt"])
    if reviewed_at is None:
        issues.append("INVALID_TIMESTAMP")
    else:
        valid_from = _parse_rfc3339(participant_set["validFrom"])
        valid_until = _parse_rfc3339(participant_set["validUntil"])
        # The participant set was already validated, so both bounds parse.
        if (
            valid_from is None
            or valid_until is None
            or reviewed_at < valid_from
            or reviewed_at > valid_until
        ):
            issues.append("REVIEW_OUTSIDE_ROSTER_VALIDITY")

    if payload["action"] != configuration["requiredAction"]:
        issues.append("ACTION_NOT_ACCEPTED")

    if issues:
        return False, issues, None
    return (
        True,
        [],
        {
            "receiptId": payload["receiptId"],
            "reviewer": payload["reviewer"],
            "keyId": key_id,
        },
    )


def _evaluate(
    case: Any,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Evaluate a case and also return an internal context for reassess."""
    dependencies = _dependencies_from_case(case)
    context: dict[str, Any] = {
        "configuration": None,
        "participantSet": None,
        "configurationDigest": None,
        "participantSetDigest": None,
        "qualifyingReceipts": [],
    }
    if not isinstance(case, dict):
        return _fail_result(dependencies, ["MALFORMED_EVIDENCE"]), context

    shape_reasons: list[str] = []
    if case.get("profile") != PROFILE:
        shape_reasons.append("UNSUPPORTED_PROFILE")

    claim = case.get("claim")
    if not isinstance(claim, dict):
        shape_reasons.append("MISSING_CLAIM")
        return _fail_result(dependencies, shape_reasons), context

    if claim.get("kind") != "human_review":
        shape_reasons.append("UNSUPPORTED_CLAIM")

    digest_fields = (
        ("subjectDigest", "MISSING_SUBJECT_DIGEST", "INVALID_SUBJECT_DIGEST"),
        (
            "configurationDigest",
            "MISSING_CONFIGURATION_DIGEST",
            "INVALID_CONFIGURATION_DIGEST",
        ),
        (
            "participantSetDigest",
            "MISSING_PARTICIPANT_SET_DIGEST",
            "INVALID_PARTICIPANT_SET_DIGEST",
        ),
    )
    for field, missing_code, invalid_code in digest_fields:
        if field not in claim:
            shape_reasons.append(missing_code)
        elif not _is_digest(claim[field]):
            shape_reasons.append(invalid_code)
    if shape_reasons:
        return _fail_result(dependencies, shape_reasons), context

    if "evidence" not in case or case.get("evidence") is None:
        return _fail_result(dependencies, ["MISSING_EVIDENCE"]), context
    evidence = case.get("evidence")
    if not isinstance(evidence, dict):
        return _fail_result(dependencies, ["MALFORMED_EVIDENCE"]), context

    configurations = evidence.get("configurations")
    participant_sets = evidence.get("participantSets")
    receipts = evidence.get("receipts")
    meeting_records = evidence.get("meetingRecords", [])
    if (
        not isinstance(configurations, list)
        or not isinstance(participant_sets, list)
        or not isinstance(receipts, list)
        or not isinstance(meeting_records, list)
    ):
        return _fail_result(dependencies, ["MALFORMED_EVIDENCE"]), context

    trusted_keys = case.get("trustedKeys")
    if not isinstance(trusted_keys, dict):
        # A missing/malformed trust store is an empty trust store: every receipt
        # that needs it will fail with UNTRUSTED_KEY (fail closed).
        trusted_keys = {}

    # Resolve the cited configuration locally by computed digest.
    configuration: dict[str, Any] | None = None
    configuration_matches = False
    for candidate in configurations:
        if not isinstance(candidate, dict):
            continue
        try:
            candidate_digest = digest_object(candidate)
        except CanonicalError:
            continue
        if candidate_digest == claim["configurationDigest"]:
            configuration = candidate
            configuration_matches = True
            context["configurationDigest"] = candidate_digest
            break

    # Resolve the cited participant set locally by computed digest.
    participant_set: dict[str, Any] | None = None
    participant_set_matches = False
    for candidate in participant_sets:
        if not isinstance(candidate, dict):
            continue
        try:
            candidate_digest = digest_object(candidate)
        except CanonicalError:
            continue
        if candidate_digest == claim["participantSetDigest"]:
            participant_set = candidate
            participant_set_matches = True
            context["participantSetDigest"] = candidate_digest
            break

    resolution_reasons: list[str] = []
    if not configuration_matches:
        resolution_reasons.append("UNKNOWN_CONFIGURATION")
    elif not _valid_configuration(configuration):
        resolution_reasons.append("INVALID_CONFIGURATION")

    if not participant_set_matches:
        resolution_reasons.append("UNKNOWN_PARTICIPANT_SET")
    elif not _validate_participant_set(participant_set, trusted_keys):
        resolution_reasons.append("INVALID_PARTICIPANT_SET")

    if resolution_reasons:
        return _fail_result(dependencies, resolution_reasons), context

    # Both have been resolved and validated.
    assert configuration is not None
    assert participant_set is not None
    context["configuration"] = configuration
    context["participantSet"] = participant_set

    qualifying_receipts: list[dict[str, str]] = []
    qualifying_reviewers: set[str] = set()
    receipt_failure_reasons: list[str] = []
    for envelope in receipts:
        qualified, failure_reasons, receipt_info = _process_receipt(
            envelope,
            configuration,
            participant_set,
            trusted_keys,
            claim,
        )
        if qualified:
            assert receipt_info is not None
            qualifying_receipts.append(receipt_info)
            qualifying_reviewers.add(receipt_info["reviewer"])
        else:
            receipt_failure_reasons.extend(failure_reasons)

    sorted_receipts = _sorted_qualifying_receipts(qualifying_receipts)
    matched_ids = sorted({item["receiptId"] for item in sorted_receipts})
    context["qualifyingReceipts"] = sorted_receipts

    if len(qualifying_reviewers) >= configuration["quorum"]:
        result = _base_result(dependencies)
        result["verdict"] = "ESTABLISHED"
        result["qualifyingReviewers"] = sorted(qualifying_reviewers)
        result["qualifyingReceipts"] = sorted_receipts
        result["matchedReceiptIds"] = matched_ids
        result["reasons"] = []
        return result, context

    result = _base_result(dependencies)
    result["qualifyingReviewers"] = sorted(qualifying_reviewers)
    result["qualifyingReceipts"] = sorted_receipts
    result["matchedReceiptIds"] = matched_ids

    verdict_reasons: list[str] = []
    if len(receipts) == 0:
        verdict_reasons.append("NO_REVIEW_RECEIPT")
        if len(meeting_records) > 0:
            verdict_reasons.append("MEETING_RECORD_ALONE")
    else:
        verdict_reasons.extend(receipt_failure_reasons)
        if len(qualifying_reviewers) == 0:
            verdict_reasons.append("NO_QUALIFYING_REVIEW_RECEIPT")
        else:
            verdict_reasons.append("QUORUM_NOT_MET")
    result["reasons"] = _normalise_reasons(verdict_reasons)
    return result, context


def evaluate_case(case: Any) -> dict[str, Any]:
    """Public evaluator: one case object in, one result object out."""
    result, _context = _evaluate(case)
    return result


def _claim_dependency(case: Any, field: str) -> str | None:
    if isinstance(case, dict) and isinstance(case.get("claim"), dict):
        value = case["claim"].get(field)
        if isinstance(value, str):
            return value
    return None


def _reassess_skeleton(case: Any) -> dict[str, Any]:
    return {
        "status": "NOT_EVALUABLE",
        "stillQualifyingReviewers": [],
        "lostReviewers": [],
        "reasons": [],
        "oldParticipantSetDigest": _claim_dependency(case, "participantSetDigest"),
        "newParticipantSetDigest": None,
        "rosterDiff": None,
        "scope": "carry_forward_qualification",
        "equivalentToEstablishedForNewSnapshot": False,
        "verifier": dict(VERIFIER),
    }


def _roster_diff(old: dict[str, Any], new: dict[str, Any]) -> dict[str, Any]:
    old_members = {member["principal"]: member for member in old["members"]}
    new_members = {member["principal"]: member for member in new["members"]}
    added = sorted(set(new_members) - set(old_members))
    removed = sorted(set(old_members) - set(new_members))
    changed: list[dict[str, Any]] = []
    for principal in sorted(set(old_members) & set(new_members)):
        old_member = old_members[principal]
        new_member = new_members[principal]
        changes: dict[str, Any] = {}
        for field in ("kind", "roles", "keys"):
            if old_member[field] != new_member[field]:
                changes[field] = {
                    "from": old_member[field],
                    "to": new_member[field],
                }
        if changes:
            changed.append({"principal": principal, "changes": changes})
    return {
        "team": {"from": old["team"], "to": new["team"]},
        "version": {"from": old["version"], "to": new["version"]},
        "validFrom": {"from": old["validFrom"], "to": new["validFrom"]},
        "validUntil": {"from": old["validUntil"], "to": new["validUntil"]},
        "addedMembers": added,
        "removedMembers": removed,
        "changedMembers": changed,
    }


def reassess_case(case: Any, new_roster: Any) -> dict[str, Any]:
    """Conservative carry-forward test against a new participant set."""
    result = _reassess_skeleton(case)
    trusted_keys = (
        case.get("trustedKeys")
        if isinstance(case, dict) and isinstance(case.get("trustedKeys"), dict)
        else {}
    )

    # 1a. The new snapshot must itself be a valid participant set.
    if not isinstance(new_roster, dict) or not _validate_participant_set(
        new_roster, trusted_keys
    ):
        result["reasons"] = ["INVALID_NEW_PARTICIPANT_SET"]
        return result
    try:
        new_digest = digest_object(new_roster)
    except CanonicalError:
        result["reasons"] = ["INVALID_NEW_PARTICIPANT_SET"]
        return result
    result["newParticipantSetDigest"] = new_digest

    # 1b. Only an established case has a qualifying set to carry forward.
    basis_result, context = _evaluate(case)
    if basis_result["verdict"] != "ESTABLISHED":
        result["reasons"] = ["BASIS_NOT_ESTABLISHED"]
        result["basisVerdict"] = basis_result["verdict"]
        result["basisReasons"] = basis_result["reasons"]
        return result

    old_roster = context["participantSet"]
    configuration = context["configuration"]
    old_digest = context["participantSetDigest"]
    if not isinstance(old_roster, dict) or not isinstance(configuration, dict):
        # Defensive only: an ESTABLISHED evaluation necessarily resolved both.
        result["reasons"] = ["BASIS_NOT_ESTABLISHED"]
        return result
    result["oldParticipantSetDigest"] = old_digest
    result["rosterDiff"] = _roster_diff(old_roster, new_roster)

    # 1c. A same-string team is required; different teams are not comparable.
    if new_roster["team"] != old_roster["team"]:
        result["reasons"] = ["DIFFERENT_TEAM"]
        return result

    # 2. Same snapshot digest: unchanged.
    if new_digest == old_digest:
        result["status"] = "UNCHANGED"
        result["stillQualifyingReviewers"] = list(
            basis_result["qualifyingReviewers"]
        )
        result["lostReviewers"] = []
        result["reasons"] = []
        result["equivalentToEstablishedForNewSnapshot"] = True
        return result

    # 3. Qualification-only test for every original qualifying reviewer.
    new_members = {
        member["principal"]: member for member in new_roster["members"]
    }
    keys_by_reviewer: dict[str, list[str]] = {}
    for qualifying in context["qualifyingReceipts"]:
        keys_by_reviewer.setdefault(qualifying["reviewer"], []).append(
            qualifying["keyId"]
        )
    required_role = configuration["requiredRole"]
    still_qualifying: list[str] = []
    lost_reviewers: list[dict[str, Any]] = []
    for reviewer in sorted(keys_by_reviewer):
        member = new_members.get(reviewer)
        if member is None:
            lost_reviewers.append(
                {"reviewer": reviewer, "reasons": ["REVIEWER_REMOVED"]}
            )
            continue
        reviewer_reasons: list[str] = []
        if member["kind"] != "human":
            reviewer_reasons.append("REVIEWER_NOT_HUMAN")
        if required_role not in member["roles"]:
            reviewer_reasons.append("REVIEWER_LACKS_ROLE")
        if not any(
            key_id in member["keys"] for key_id in keys_by_reviewer[reviewer]
        ):
            reviewer_reasons.append("REVIEWER_KEY_NOT_BOUND")
        if reviewer_reasons:
            lost_reviewers.append(
                {
                    "reviewer": reviewer,
                    "reasons": sorted(set(reviewer_reasons)),
                }
            )
        else:
            still_qualifying.append(reviewer)

    result["stillQualifyingReviewers"] = sorted(still_qualifying)
    result["lostReviewers"] = lost_reviewers
    loss_reasons = sorted(
        {
            reason
            for lost in lost_reviewers
            for reason in lost["reasons"]
        }
    )
    result["reasons"] = loss_reasons
    if len(still_qualifying) >= configuration["quorum"]:
        result["status"] = "CARRY_FORWARD"
    else:
        result["status"] = "REVIEW_REQUIRED"
    return result


def reassess_from_loaded(
    case: Any | None,
    new_roster: Any | None,
    *,
    new_roster_error: bool = False,
) -> dict[str, Any]:
    """CLI adapter: an unreadable/malformed new roster is INVALID_NEW_PARTICIPANT_SET."""
    if new_roster_error:
        result = _reassess_skeleton(case)
        result["reasons"] = ["INVALID_NEW_PARTICIPANT_SET"]
        return result
    return reassess_case(case, new_roster)


def _print_result(result: dict[str, Any]) -> None:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    print(json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2))


def _evaluate_path(path: str) -> dict[str, Any]:
    case, error = read_json_file(path)
    if error is not None:
        return _fail_result(_dependencies_from_case(None), ["MALFORMED_EVIDENCE"])
    return evaluate_case(case)


def _reassess_paths(case_path: str, roster_path: str) -> dict[str, Any]:
    new_roster, roster_error = read_json_file(roster_path)
    case, case_error = read_json_file(case_path)
    if case_error is not None:
        case = None
    return reassess_from_loaded(
        case,
        new_roster,
        new_roster_error=roster_error is not None,
    )


def main(argv: list[str]) -> int:
    if len(argv) == 3 and argv[1] == "evaluate":
        _print_result(_evaluate_path(argv[2]))
        return 0
    if len(argv) == 4 and argv[1] == "reassess":
        _print_result(_reassess_paths(argv[2], argv[3]))
        return 0
    print(
        "usage: python independent/tcep_alt.py evaluate CASE.json\n"
        "       python independent/tcep_alt.py reassess CASE.json NEW_ROSTER.json",
        file=sys.stderr,
    )
    return 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
