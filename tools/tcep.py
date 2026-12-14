#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""TCEP 0.1 reference evaluator.

A small, deterministic, offline checker for the Team-Change Evidence Profile.
It does not decide whether a review was good; it only decides whether the
evidence establishes the narrowly defined claim "a human reviewed this exact
text", and whether the claim still has the scope it cites.

CLI:
  python tools/tcep.py evaluate CASE.json
  python tools/tcep.py diff ROSTER_A.json ROSTER_B.json
  python tools/tcep.py digest-text FILE
"""
from __future__ import annotations

import argparse
import base64
import datetime as dt
import hashlib
import json
import re
import sys
from typing import Any

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

PROFILE = "tcep/0.1"
RECEIPT_PROFILE = "tcep.review-receipt/0.1"
CONFIG_PROFILE = "tcep.review-configuration/0.1"
PARTICIPANT_SET_PROFILE = "tcep.participant-set/0.1"
SIGNING_DOMAIN = b"tcep/0.1 review-receipt\n"
VERIFIER = {"name": "tcep-reference", "version": "0.1.0", "profile": PROFILE}
_DIGEST_RE = re.compile(r"^sha256:[0-9a-f]{64}$")
_RFC3339_RE = re.compile(
    r"^\d{4}-\d{2}-\d{2}[Tt]\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:[Zz]|[+-]\d{2}:\d{2})$"
)


class DuplicateKeyError(ValueError):
    pass


def _no_dupes(pairs):
    out = {}
    for k, v in pairs:
        if k in out:
            raise DuplicateKeyError("duplicate JSON member: %r" % (k,))
        out[k] = v
    return out


def load_json(path: str) -> Any:
    raw = open(path, "rb").read()
    text = raw.decode("utf-8")            # strict: no lossy replacement
    return json.loads(text, object_pairs_hook=_no_dupes)


def _assert_supported_numbers(v: Any) -> None:
    """TCEP-JSON-1 has no floating point numbers; booleans are allowed."""
    if isinstance(v, bool) or v is None or isinstance(v, str):
        return
    if isinstance(v, int):
        if abs(v) > (1 << 53) - 1:
            raise TypeError("integer outside safe range")
        return
    if isinstance(v, float):
        raise TypeError("floating point numbers are not part of TCEP-JSON-1")
    if isinstance(v, list):
        for x in v:
            _assert_supported_numbers(x)
        return
    if isinstance(v, dict):
        for k, x in v.items():
            if not isinstance(k, str):
                raise TypeError("non-string object key")
            _assert_supported_numbers(x)
        return
    raise TypeError("unsupported JSON value: %r" % (type(v).__name__,))


def canonical_bytes(obj: Any) -> bytes:
    """TCEP-JSON-1 canonical bytes (restricted, deterministic JSON subset).

    Keys are sorted by code point, whitespace is removed, non-ASCII is UTF-8
    literal.  TCEP objects contain strings, booleans, null, arrays, objects
    and small integers only; floats are rejected.  This is intentionally a
    small, verifiable profile, not a claim to implement RFC 8785.
    """
    _assert_supported_numbers(obj)
    return json.dumps(
        obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False
    ).encode("utf-8")


def sha256_hex(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def digest_obj(obj: Any) -> str:
    return "sha256:" + sha256_hex(canonical_bytes(obj))


def digest_text_file(path: str) -> str:
    return "sha256:" + sha256_hex(open(path, "rb").read())


def b64url_encode(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode("ascii")


def b64url_decode(s: str) -> bytes:
    if not isinstance(s, str) or not s or re.search(r"[^A-Za-z0-9_-]", s):
        raise ValueError("not base64url")
    pad = "=" * ((4 - len(s) % 4) % 4)
    return base64.urlsafe_b64decode(s + pad)


def signing_bytes(payload: dict) -> bytes:
    return SIGNING_DOMAIN + canonical_bytes(payload)


def _is_digest(v: Any) -> bool:
    return isinstance(v, str) and bool(_DIGEST_RE.match(v))


def _parse_time(v: Any):
    if not isinstance(v, str):
        raise ValueError("timestamp must be a string")
    if not _RFC3339_RE.match(v):
        raise ValueError("timestamp must be RFC 3339 (YYYY-MM-DDTHH:MM:SS[.frac](Z|±HH:MM))")
    if v[-1] in "Zz":
        v = v[:-1] + "+00:00"
    x = dt.datetime.fromisoformat(v)
    if x.tzinfo is None:
        raise ValueError("timestamp needs a UTC offset")
    return x.astimezone(dt.timezone.utc)


def _lookup_trusted(trusted: Any, key_id: str):
    """Return (ok, reason_code, Ed25519PublicKey|None)."""
    if not isinstance(trusted, dict) or key_id not in trusted:
        return False, "UNTRUSTED_KEY", None
    ent = trusted[key_id]
    if not isinstance(ent, dict):
        return False, "UNTRUSTED_KEY", None
    if ent.get("algorithm") != "Ed25519":
        return False, "UNSUPPORTED_SIGNATURE_ALGORITHM", None
    try:
        raw = b64url_decode(ent.get("publicKey", ""))
        if len(raw) != 32:
            raise ValueError("bad Ed25519 public key length")
        return True, "", Ed25519PublicKey.from_public_bytes(raw)
    except Exception:
        return False, "INVALID_PUBLIC_KEY", None


def verify_envelope(env: Any, trusted: Any):
    """Verify one receipt envelope. Returns (payload, key_id) or (None, reason)."""
    if not isinstance(env, dict):
        return None, "MALFORMED_RECEIPT"
    payload = env.get("payload")
    sig = env.get("signature")
    if not isinstance(payload, dict) or not isinstance(sig, dict):
        return None, "MALFORMED_RECEIPT"
    if payload.get("profile") != RECEIPT_PROFILE:
        return None, "UNSUPPORTED_RECEIPT_PROFILE"
    if sig.get("algorithm") != "Ed25519":
        return None, "UNSUPPORTED_SIGNATURE_ALGORITHM"
    key_id = sig.get("keyId")
    if not isinstance(key_id, str) or not key_id:
        return None, "UNTRUSTED_KEY"
    ok, reason, pub = _lookup_trusted(trusted, key_id)
    if not ok:
        return None, reason
    try:
        raw_sig = b64url_decode(sig.get("value", ""))
        if len(raw_sig) != 64:
            raise ValueError("bad Ed25519 signature length")
        pub.verify(raw_sig, signing_bytes(payload))
        return payload, key_id
    except InvalidSignature:
        return None, "INVALID_SIGNATURE"
    except Exception:
        return None, "INVALID_SIGNATURE"


def _parse_roster(roster: Any):
    """Validate a participant-set snapshot; return (valid_from, valid_until, by_principal)."""
    if not isinstance(roster, dict) or roster.get("profile") != PARTICIPANT_SET_PROFILE:
        raise ValueError("not a TCEP participant-set snapshot")
    valid_from = _parse_time(roster.get("validFrom"))
    valid_until = _parse_time(roster.get("validUntil"))
    if valid_until <= valid_from:
        raise ValueError("validity interval is empty")
    members = roster.get("members")
    if not isinstance(members, list):
        raise ValueError("members is not a list")
    by_principal = {}
    seen_keys = set()
    for m in members:
        if not isinstance(m, dict):
            raise ValueError("member is not an object")
        principal = m.get("principal")
        if not isinstance(principal, str) or not principal or principal in by_principal:
            raise ValueError("principal missing or duplicated")
        if m.get("kind") not in ("human", "agent"):
            raise ValueError("kind must be human or agent")
        roles = m.get("roles")
        keys = m.get("keys")
        if (not isinstance(roles, list) or not all(isinstance(x, str) and x for x in roles) or
                not isinstance(keys, list) or not all(isinstance(x, str) and x for x in keys)):
            raise ValueError("roles/keys must be lists of strings")
        # One signing key must not belong to two principals: otherwise one
        # key could satisfy quorum under two reviewer names.
        if seen_keys.intersection(keys):
            raise ValueError("a key is shared by more than one principal")
        seen_keys.update(keys)
        by_principal[principal] = m
    return valid_from, valid_until, by_principal


def evaluate(case: Any) -> dict:
    """Evaluate a TCEP case. Never raises on a well-formed JSON input."""
    result = {
        "profile": PROFILE,
        "caseId": case.get("id") if isinstance(case, dict) else None,
        "claimKind": None,
        "verdict": "NOT_EVALUABLE",
        "reasons": [],
        "qualifyingReviewers": [],
        "qualifyingReceipts": [],
        "matchedReceiptIds": [],
        "dependencies": {},
        "verifier": VERIFIER,
    }
    reasons = set()

    if not isinstance(case, dict) or case.get("profile") != PROFILE:
        reasons.add("UNSUPPORTED_PROFILE")
        return _finish(result, reasons)

    claim = case.get("claim")
    if not isinstance(claim, dict):
        reasons.add("MISSING_CLAIM")
        return _finish(result, reasons)
    result["claimKind"] = claim.get("kind")
    if claim.get("kind") != "human_review":
        reasons.add("UNSUPPORTED_CLAIM")
        return _finish(result, reasons)

    subj = claim.get("subjectDigest")
    cfgd = claim.get("configurationDigest")
    psd = claim.get("participantSetDigest")
    for name, value, code in (
            ("subjectDigest", subj, "MISSING_SUBJECT_DIGEST"),
            ("configurationDigest", cfgd, "MISSING_CONFIGURATION_DIGEST"),
            ("participantSetDigest", psd, "MISSING_PARTICIPANT_SET_DIGEST")):
        if not isinstance(value, str) or not value:
            reasons.add(code)
        elif not _is_digest(value):
            reasons.add("INVALID_" + name.replace("Digest", "_DIGEST").replace("participantSet", "PARTICIPANT_SET").replace("configuration", "CONFIGURATION").upper())
    result["dependencies"] = {
        "subjectDigest": subj if isinstance(subj, str) else None,
        "configurationDigest": cfgd if isinstance(cfgd, str) else None,
        "participantSetDigest": psd if isinstance(psd, str) else None,
    }
    if reasons:
        return _finish(result, reasons)

    ev = case.get("evidence")
    if not isinstance(ev, dict):
        reasons.add("MISSING_EVIDENCE")
        return _finish(result, reasons)

    # Digest-addressed supporting objects are computed locally; never trust a
    # self-declared digest field.
    configs = {}
    for obj in ev.get("configurations", []) if isinstance(ev.get("configurations"), list) else []:
        try:
            if isinstance(obj, dict) and obj.get("profile") == CONFIG_PROFILE:
                configs[digest_obj(obj)] = obj
        except Exception:
            pass
    config = configs.get(cfgd)
    if config is None:
        reasons.add("UNKNOWN_CONFIGURATION")

    rosters = {}
    for obj in ev.get("participantSets", []) if isinstance(ev.get("participantSets"), list) else []:
        try:
            if isinstance(obj, dict) and obj.get("profile") == PARTICIPANT_SET_PROFILE:
                rosters[digest_obj(obj)] = obj
        except Exception:
            pass
    roster = rosters.get(psd)
    if roster is None:
        reasons.add("UNKNOWN_PARTICIPANT_SET")

    if config is None or roster is None:
        return _finish(result, reasons)

    # Configuration sanity.
    required_role = config.get("requiredRole")
    required_action = config.get("requiredAction")
    quorum = config.get("quorum")
    if (not isinstance(required_role, str) or not required_role or
            not isinstance(required_action, str) or not required_action or
            not isinstance(quorum, int) or isinstance(quorum, bool) or quorum < 1):
        reasons.add("INVALID_CONFIGURATION")
        return _finish(result, reasons)
    # Without this guard a deployment could set requiredAction="approved"
    # and thereby relabel approval as review inside the profile itself.
    if required_action != "reviewed":
        reasons.add("INVALID_CONFIGURATION")
        return _finish(result, reasons)

    try:
        valid_from, valid_until, by_principal = _parse_roster(roster)
    except Exception:
        reasons.add("INVALID_PARTICIPANT_SET")
        return _finish(result, reasons)

    trusted = case.get("trustedKeys")
    # Distinct keyIds can carry the same raw public key.  If two principals
    # in this roster share key material, one private key could satisfy quorum
    # under two reviewer names; reject the snapshot.
    if isinstance(trusted, dict):
        pub_owner = {}
        for principal, m in by_principal.items():
            for kid in m.get("keys", []):
                ent = trusted.get(kid)
                if not isinstance(ent, dict) or ent.get("algorithm") != "Ed25519":
                    continue
                try:
                    raw = b64url_decode(ent.get("publicKey", ""))
                    if len(raw) != 32:
                        continue
                except Exception:
                    continue
                owner = pub_owner.get(raw)
                if owner is not None and owner != principal:
                    reasons.add("INVALID_PARTICIPANT_SET")
                    return _finish(result, reasons)
                pub_owner[raw] = principal
    receipts = ev.get("receipts", [])
    if not isinstance(receipts, list):
        receipts = []
        reasons.add("MALFORMED_EVIDENCE")

    qualifying = set()
    seen_any_receipt = bool(receipts)
    for env in receipts:
        payload, code = verify_envelope(env, trusted)
        if payload is None:
            reasons.add(code)
            continue

        # Only an envelope addressed to *this* claim counts; mismatches are
        # still reported as diagnostics for the reader.
        if payload.get("subjectDigest") != subj:
            reasons.add("SUBJECT_DIGEST_MISMATCH")
            continue
        if payload.get("configurationDigest") != cfgd:
            reasons.add("CONFIGURATION_DIGEST_MISMATCH")
            continue
        if payload.get("participantSetDigest") != psd:
            reasons.add("PARTICIPANT_SET_MISMATCH")
            continue

        reviewer = payload.get("reviewer")
        if not isinstance(reviewer, str) or not reviewer:
            reasons.add("MALFORMED_RECEIPT")
            continue
        member = by_principal.get(reviewer)
        if member is None:
            reasons.add("REVIEWER_NOT_IN_PARTICIPANT_SET")
            continue
        try:
            key_id = env["signature"]["keyId"]
            if key_id not in (member.get("keys") or []):
                reasons.add("REVIEWER_KEY_NOT_BOUND")
                continue
        except Exception:
            reasons.add("MALFORMED_RECEIPT")
            continue
        if member.get("kind") != "human":
            reasons.add("REVIEWER_NOT_HUMAN")
            continue
        roles = member.get("roles")
        if not isinstance(roles, list) or required_role not in roles:
            reasons.add("REVIEWER_LACKS_ROLE")
            continue
        try:
            reviewed_at = _parse_time(payload.get("reviewedAt"))
        except Exception:
            reasons.add("INVALID_TIMESTAMP")
            continue
        if not (valid_from <= reviewed_at <= valid_until):
            reasons.add("REVIEW_OUTSIDE_ROSTER_VALIDITY")
            continue
        if payload.get("action") != required_action:
            reasons.add("ACTION_NOT_ACCEPTED")
            continue

        qualifying.add(reviewer)
        result["matchedReceiptIds"].append(payload.get("receiptId"))
        result["qualifyingReceipts"].append({
            "receiptId": payload.get("receiptId"),
            "reviewer": reviewer,
            "keyId": env["signature"]["keyId"],
        })

    result["qualifyingReviewers"] = sorted(qualifying)
    if len(qualifying) >= quorum:
        result["verdict"] = "ESTABLISHED"
        reasons.clear()
        return _finish(result, reasons)

    if qualifying:
        reasons.add("QUORUM_NOT_MET")
    elif seen_any_receipt:
        reasons.add("NO_QUALIFYING_REVIEW_RECEIPT")
    else:
        reasons.add("NO_REVIEW_RECEIPT")
        if ev.get("meetingRecords"):
            reasons.add("MEETING_RECORD_ALONE")

    return _finish(result, reasons)


def _finish(result: dict, reasons: set) -> dict:
    result["reasons"] = sorted(reasons)
    result["qualifyingReceipts"] = sorted(
        result.get("qualifyingReceipts", []),
        key=lambda x: (str(x.get("reviewer")), str(x.get("keyId")), str(x.get("receiptId"))),
    )
    return result


def diff_rosters(old: Any, new: Any) -> dict:
    """A small structural diff of two participant-set snapshots."""
    for obj in (old, new):
        if not isinstance(obj, dict) or obj.get("profile") != PARTICIPANT_SET_PROFILE:
            raise ValueError("not a TCEP participant-set snapshot")
    od = digest_obj(old)
    nd = digest_obj(new)
    by_o = {m["principal"]: m for m in old.get("members", []) if isinstance(m, dict) and "principal" in m}
    by_n = {m["principal"]: m for m in new.get("members", []) if isinstance(m, dict) and "principal" in m}
    added = sorted(set(by_n) - set(by_o))
    removed = sorted(set(by_o) - set(by_n))
    changed = []
    for principal in sorted(set(by_o) & set(by_n)):
        a, b = by_o[principal], by_n[principal]
        fields = {}
        for f in ("kind", "roles", "keys"):
            if a.get(f) != b.get(f):
                fields[f] = {"from": a.get(f), "to": b.get(f)}
        if fields:
            changed.append({"principal": principal, "fields": fields})
    return {"oldDigest": od, "newDigest": nd, "same": od == nd,
            "added": added, "removed": removed, "changed": changed}


def _find_by_digest(items: Any, wanted: str):
    for obj in items if isinstance(items, list) else []:
        try:
            if isinstance(obj, dict) and digest_obj(obj) == wanted:
                return obj
        except Exception:
            pass
    return None


def assess_change(case: Any, new_roster: Any) -> dict:
    """Conservative carry-forward test for an established human_review claim.

    This is deliberately not "any digest change invalidates".  It asks whether
    at least quorum of the originally qualifying reviewers still qualify in the
    new snapshot (same human principal, same required role, and the signing
    key still bound to that principal).  Unrelated additions/removals do not
    affect the result.
    """
    base = evaluate(case)
    out = {
        "profile": PROFILE,
        "caseId": case.get("id") if isinstance(case, dict) else None,
        "baseVerdict": base.get("verdict"),
        "status": "NOT_EVALUABLE",
        "reasons": [],
        "oldDigest": None,
        "newDigest": None,
        "quorum": None,
        "requiredRole": None,
        "stillQualifyingReviewers": [],
        "lostReviewers": [],
        "rosterDiff": None,
        "scope": "carry_forward_qualification",
        "equivalentToEstablishedForNewSnapshot": False,
    }
    if base.get("verdict") != "ESTABLISHED":
        out["reasons"] = ["BASIS_NOT_ESTABLISHED"]
        return out
    claim = case["claim"]
    old_digest = claim.get("participantSetDigest")
    out["oldDigest"] = old_digest
    ev = case.get("evidence", {})
    config = _find_by_digest(ev.get("configurations"), claim.get("configurationDigest"))
    if not isinstance(config, dict):
        out["reasons"] = ["UNKNOWN_CONFIGURATION"]
        return out
    quorum = config.get("quorum")
    role = config.get("requiredRole")
    out["quorum"] = quorum
    out["requiredRole"] = role
    try:
        _vf, _vu, new_by = _parse_roster(new_roster)
        new_digest = digest_obj(new_roster)
    except Exception:
        out["reasons"] = ["INVALID_NEW_PARTICIPANT_SET"]
        return out
    out["newDigest"] = new_digest
    out["equivalentToEstablishedForNewSnapshot"] = (new_digest == old_digest)
    old_roster = _find_by_digest(ev.get("participantSets"), old_digest)
    try:
        if isinstance(old_roster, dict):
            out["rosterDiff"] = diff_rosters(old_roster, new_roster)
            if new_roster.get("team") != old_roster.get("team"):
                out["reasons"] = ["DIFFERENT_TEAM"]
                return out
    except Exception:
        pass

    still = set()
    lost = {}
    for qr in base.get("qualifyingReceipts", []):
        reviewer = qr.get("reviewer")
        key_id = qr.get("keyId")
        m = new_by.get(reviewer)
        if m is None:
            reason = "REVIEWER_REMOVED"
        elif m.get("kind") != "human":
            reason = "REVIEWER_NOT_HUMAN"
        elif role not in (m.get("roles") or []):
            reason = "REVIEWER_LACKS_ROLE"
        elif key_id not in (m.get("keys") or []):
            reason = "REVIEWER_KEY_NOT_BOUND"
        else:
            still.add(reviewer)
            continue
        lost.setdefault(reviewer, reason)
    for reviewer in still:
        lost.pop(reviewer, None)

    out["stillQualifyingReviewers"] = sorted(still)
    out["lostReviewers"] = [{"reviewer": r, "reason": lost[r]} for r in sorted(lost)]
    out["reasons"] = sorted(set(lost.values()))
    if new_digest == old_digest:
        out["status"] = "UNCHANGED"
    elif isinstance(quorum, int) and len(still) >= quorum:
        out["status"] = "CARRY_FORWARD"
    else:
        out["status"] = "REVIEW_REQUIRED"
        if not out["reasons"]:
            out["reasons"] = ["QUORUM_NOT_MET"]
    return out


def _print(obj: Any) -> None:
    print(json.dumps(obj, ensure_ascii=False, indent=2, sort_keys=True))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="TCEP 0.1 reference evaluator")
    sub = ap.add_subparsers(dest="cmd", required=True)
    e = sub.add_parser("evaluate", help="evaluate one TCEP case JSON")
    e.add_argument("case")
    d = sub.add_parser("diff", help="structural diff of two participant-set snapshots")
    d.add_argument("old")
    d.add_argument("new")
    t = sub.add_parser("digest-text", help="sha256 of the exact bytes of a text file")
    t.add_argument("file")
    r = sub.add_parser("reassess", help="conservative carry-forward test after a team snapshot change")
    r.add_argument("case")
    r.add_argument("new_roster")
    args = ap.parse_args(argv)

    if args.cmd == "digest-text":
        print(digest_text_file(args.file))
        return 0
    try:
        if args.cmd == "evaluate":
            _print(evaluate(load_json(args.case)))
            return 0
        if args.cmd == "diff":
            _print(diff_rosters(load_json(args.old), load_json(args.new)))
            return 0
        if args.cmd == "reassess":
            _print(assess_change(load_json(args.case), load_json(args.new_roster)))
            return 0
    except DuplicateKeyError as exc:
        print("invalid JSON: %s" % exc, file=sys.stderr)
        return 2
    except Exception as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 2
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
