"""CertificatesFn: list an event's certificates, and give a 5-minute presigned
download link. Issuer-only, so full name/email are allowed here."""
import os

import boto3
from boto3.dynamodb.conditions import Key
from botocore.config import Config

from common import db
from common.auth import require_issuer
from common.http import ApiError, api, ok, path_param

_s3 = None


def s3():
    global _s3
    if _s3 is None:
        _s3 = boto3.client("s3", config=Config(signature_version="s3v4",
                                               s3={"addressing_style": "virtual"}))
    return _s3


def list_certificates(event):
    require_issuer(event)
    event_id = path_param(event, "eventId")
    items, kwargs = [], {"IndexName": "byEvent", "ScanIndexForward": False,
                         "KeyConditionExpression": Key("eventId").eq(event_id)}
    while True:
        r = db.certs().query(**kwargs)
        items += r.get("Items", [])
        if "LastEvaluatedKey" not in r:
            break
        kwargs["ExclusiveStartKey"] = r["LastEvaluatedKey"]
    return ok({"certificates": [{
        "certId": i["certId"], "name": i.get("recipientName"), "email": i.get("recipientEmail") or None,
        "initials": i.get("initials"), "status": i.get("status"), "issuedAt": i.get("issuedAt"),
        "emailStatus": i.get("emailStatus"), "revokedAt": i.get("revokedAt"),
        "revokeReason": i.get("revokeReason")} for i in items]})


def download_url(event):
    require_issuer(event)
    cert_id = path_param(event, "certId")
    item = db.certs().get_item(Key={"certId": cert_id}).get("Item")
    if not item:
        raise ApiError("NOT_FOUND", "certificate not found")
    url = s3().generate_presigned_url(
        "get_object", ExpiresIn=300,
        Params={"Bucket": os.environ["CERTS_BUCKET"], "Key": item["s3Key"],
                "ResponseContentDisposition": f'attachment; filename="{cert_id}.pdf"'})
    return ok({"url": url})


handler = api({
    "GET /issuer/events/{eventId}/certificates": list_certificates,
    "GET /issuer/certificates/{certId}/download": download_url,
})
