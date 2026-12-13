"""VerifyFn (public): GET /verify/{certId}, POST /verify, POST /verify/{certId}/name-check.
Never returns recipientName, recipientEmail or s3Key.
Decision order (PLAN §5): not found -> record signature -> revoked -> file hash -> genuine."""
import re

from boto3.dynamodb.conditions import Key

from common import db
from common.http import ApiError, api, ok, parse_body, path_param
from common.ids import CERT_ID_RE
from common.names import normalize_name
from common.signing import ALG, KMS_KEY_ID, canonical_payload, kms_verify

SHA_RE = re.compile(r"^[0-9a-f]{64}$")


def _not_found(cert_id):
    return {"status": "NOT_FOUND", "reason": None, "fileChecked": False, "certId": cert_id or None,
            "event": None, "holderInitials": None, "issuedAt": None, "revokedAt": None,
            "revokeReason": None, "signature": None}


def _find(cert_id, sha):
    if cert_id:
        return db.certs().get_item(Key={"certId": cert_id}).get("Item")
    r = db.certs().query(IndexName="bySha256", KeyConditionExpression=Key("sha256").eq(sha), Limit=1)
    items = r.get("Items", [])
    return items[0] if items else None


def _decide(cert_id, sha):
    rec = _find(cert_id, sha)
    if not rec:
        return _not_found(cert_id)

    # Rebuild the payload from the stored fields: if anyone edited the row, this fails.
    payload = canonical_payload(rec["certId"], rec["eventId"], rec["sha256"], rec["issuedAt"])
    sig_ok = kms_verify(payload, rec.get("signature"))

    if not sig_ok:
        status, reason = "MODIFIED", "RECORD_SIGNATURE_INVALID"
    elif rec.get("status") == "REVOKED":
        status, reason = "REVOKED", None
    elif sha and sha != rec["sha256"]:
        status, reason = "MODIFIED", "FILE_HASH_MISMATCH"
    else:
        status, reason = "GENUINE", None

    ev = db.events().get_item(Key={"eventId": rec["eventId"]}).get("Item") or {}
    return {
        "status": status,
        "reason": reason,
        "fileChecked": bool(sha) and sha == rec["sha256"],
        "certId": rec["certId"],
        "event": {"name": ev.get("name"), "date": ev.get("date"), "issuerOrg": ev.get("issuerOrg")},
        "holderInitials": rec.get("initials"),
        "issuedAt": rec.get("issuedAt"),
        "revokedAt": rec.get("revokedAt"),
        "revokeReason": rec.get("revokeReason"),
        "signature": {"valid": sig_ok, "algorithm": ALG, "keyAlias": KMS_KEY_ID,
                      "signedPayload": payload, "signatureB64": rec.get("signature")},
    }


def get_verify(event):
    cert_id = path_param(event, "certId").strip().upper()
    if not CERT_ID_RE.match(cert_id):
        return ok(_not_found(cert_id))
    return ok(_decide(cert_id, None))


def post_verify(event):
    body = parse_body(event)
    cert_id = body.get("certId") or ""
    sha = body.get("sha256") or ""
    cert_id = cert_id.strip().upper() if isinstance(cert_id, str) else ""
    sha = sha.strip().lower() if isinstance(sha, str) else ""
    if not cert_id and not sha:
        raise ApiError("VALIDATION_ERROR", "certId or sha256 is required")
    if sha and not SHA_RE.match(sha):
        raise ApiError("VALIDATION_ERROR", "sha256 must be 64 lowercase hex characters")
    if cert_id and not CERT_ID_RE.match(cert_id):
        return ok(_not_found(cert_id))
    return ok(_decide(cert_id, sha))


def name_check(event):
    cert_id = path_param(event, "certId").strip().upper()
    name = parse_body(event).get("name", "")
    if not isinstance(name, str) or not name.strip() or len(name) > 100:
        raise ApiError("VALIDATION_ERROR", "name is required (max 100 characters)")
    rec = db.certs().get_item(Key={"certId": cert_id}).get("Item") if CERT_ID_RE.match(cert_id) else None
    if not rec:
        raise ApiError("NOT_FOUND", "certificate not found")
    return ok({"match": normalize_name(name) == rec.get("nameNorm")})


handler = api({
    "GET /verify/{certId}": get_verify,
    "POST /verify": post_verify,
    "POST /verify/{certId}/name-check": name_check,
})
