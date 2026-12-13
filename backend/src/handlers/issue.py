"""IssueFn: POST /issuer/events/{eventId}/certificates (1-10 recipients per call).
Order per PLAN §5: render PDF -> sha256 -> KMS Sign -> S3 -> DynamoDB -> audit -> email.
An email failure never fails the certificate."""
import hashlib
import os
import re

import boto3

import certgen
from common import db
from common.audit import write_audit
from common.auth import require_issuer
from common.http import ApiError, api, log, ok, parse_body, path_param
from common.ids import EVENT_ID_RE, new_cert_id, now_iso
from common.names import initials, normalize_name, valid_name
from common.signing import ALG, canonical_payload, kms_sign

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_s3 = None


def s3():
    global _s3
    if _s3 is None:
        _s3 = boto3.client("s3")
    return _s3


def _issue_one(ev, name, email, send_email, actor):
    cert_id = new_cert_id()
    issued_at = now_iso()
    verify_url = f"{os.environ['VERIFY_BASE_URL'].rstrip('/')}/{cert_id}"

    # 1. Render the final PDF (certgen owns the layout, QR and metadata)
    pdf = certgen.render_certificate(
        cert_id=cert_id, recipient_name=name, event_name=ev["name"], event_date=ev["date"],
        issuer_org=ev["issuerOrg"], description=ev.get("description", ""),
        verify_url=verify_url, issued_at=issued_at)

    # 2. Fingerprint these exact bytes. They are the bytes we store and email.
    sha = hashlib.sha256(pdf).hexdigest()

    # 3. KMS signs the canonical payload
    payload = canonical_payload(cert_id, ev["eventId"], sha, issued_at)
    signature, key_arn = kms_sign(payload)

    # 4. Store the PDF privately in S3
    s3_key = f"certs/{ev['eventId']}/{cert_id}.pdf"
    s3().put_object(Bucket=os.environ["CERTS_BUCKET"], Key=s3_key, Body=pdf,
                    ContentType="application/pdf")

    # 5. Certificate record + audit row
    sender = os.environ.get("SES_FROM", "")
    will_send = bool(send_email and email and sender)
    item = {"certId": cert_id, "eventId": ev["eventId"], "issuedAt": issued_at, "sha256": sha,
            "recipientName": name, "recipientEmail": email or "", "initials": initials(name),
            "nameNorm": normalize_name(name), "status": "ISSUED", "signedPayload": payload,
            "signature": signature, "signingAlg": ALG, "keyId": key_arn, "s3Key": s3_key,
            "emailStatus": "PENDING" if will_send else "SKIPPED", "issuedBy": actor}
    db.certs().put_item(Item=item, ConditionExpression="attribute_not_exists(certId)")
    write_audit(ev["eventId"], "CERT_ISSUED", actor, cert_id=cert_id)

    # 6. Email (best effort)
    status = "SKIPPED"
    if will_send:
        try:
            status = certgen.send_certificate_email(
                to_email=email, recipient_name=name, event_name=ev["name"], cert_id=cert_id,
                verify_url=verify_url, pdf_bytes=pdf, sender=sender)
        except Exception:
            log.exception("email send raised for %s", cert_id)
            status = "FAILED"
        db.certs().update_item(Key={"certId": cert_id}, UpdateExpression="SET emailStatus = :s",
                               ExpressionAttributeValues={":s": status})
        if status != "SENT":
            write_audit(ev["eventId"], "EMAIL_FAILED", actor, cert_id=cert_id)

    return {"certId": cert_id, "name": name, "initials": item["initials"], "sha256": sha,
            "emailStatus": status, "verifyUrl": verify_url}


def issue_certificates(event):
    user = require_issuer(event)
    event_id = path_param(event, "eventId")
    if not EVENT_ID_RE.match(event_id):
        raise ApiError("NOT_FOUND", "event not found")
    body = parse_body(event)
    recipients = body.get("recipients")
    if not isinstance(recipients, list) or not 1 <= len(recipients) <= 10:
        raise ApiError("VALIDATION_ERROR", "recipients must have 1-10 items")
    send_email = body.get("sendEmail", True) is not False

    ev = db.events().get_item(Key={"eventId": event_id}).get("Item")
    if not ev:
        raise ApiError("NOT_FOUND", "event not found")

    issued, failed = [], []
    for r in recipients:
        r = r if isinstance(r, dict) else {}
        name = (r.get("name") or "").strip() if isinstance(r.get("name"), str) else ""
        email = (r.get("email") or "").strip() if isinstance(r.get("email"), str) else ""
        if not valid_name(name):
            failed.append({"name": name, "error": "name must be 2-60 letters, spaces or .'-"})
            continue
        if email and not EMAIL_RE.match(email):
            failed.append({"name": name, "error": "email invalid"})
            continue
        try:
            issued.append(_issue_one(ev, name, email, send_email, user["email"]))
        except Exception:
            log.exception("issue failed for a recipient")
            failed.append({"name": name, "error": "internal error while issuing"})

    if issued:
        db.events().update_item(Key={"eventId": event_id}, UpdateExpression="ADD certCount :n",
                                ExpressionAttributeValues={":n": len(issued)})
    return ok({"issued": issued, "failed": failed})


handler = api({"POST /issuer/events/{eventId}/certificates": issue_certificates})
