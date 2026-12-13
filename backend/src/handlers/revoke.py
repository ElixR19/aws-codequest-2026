"""RevokeFn: POST /issuer/certificates/{certId}/revoke.
A conditional update (status = ISSUED) makes revocation safe against double clicks."""
from botocore.exceptions import ClientError

from common import db
from common.audit import write_audit
from common.auth import owned_cert, require_issuer
from common.http import ApiError, api, ok, parse_body, path_param
from common.ids import now_iso


def revoke(event):
    user = require_issuer(event)
    cert_id = path_param(event, "certId")
    reason = parse_body(event).get("reason", "")
    reason = reason.strip() if isinstance(reason, str) else ""
    if not 3 <= len(reason) <= 200:
        raise ApiError("VALIDATION_ERROR", "reason must be 3-200 characters")
    owned_cert(cert_id, user)  # 404 for a missing certificate or another issuer's

    at = now_iso()
    try:
        r = db.certs().update_item(
            Key={"certId": cert_id},
            UpdateExpression="SET #s = :rev, revokedAt = :at, revokedBy = :by, revokeReason = :why",
            ConditionExpression="attribute_exists(certId) AND #s = :issued",
            ExpressionAttributeNames={"#s": "status"},
            ExpressionAttributeValues={":rev": "REVOKED", ":issued": "ISSUED", ":at": at,
                                       ":by": user["email"], ":why": reason},
            ReturnValues="ALL_NEW")
    except ClientError as e:
        if e.response["Error"]["Code"] != "ConditionalCheckFailedException":
            raise
        if db.certs().get_item(Key={"certId": cert_id}).get("Item"):
            raise ApiError("ALREADY_REVOKED", "certificate is already revoked")
        raise ApiError("NOT_FOUND", "certificate not found")

    write_audit(r["Attributes"]["eventId"], "CERT_REVOKED", user["email"], cert_id=cert_id, reason=reason)
    return ok({"certId": cert_id, "status": "REVOKED", "revokedAt": at})


handler = api({"POST /issuer/certificates/{certId}/revoke": revoke})
