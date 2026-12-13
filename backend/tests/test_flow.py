"""End-to-end test against moto (fake AWS): create event -> issue -> verify
(genuine / modified file / tampered record / revoked / not found) -> name check."""
import base64
import hashlib
import json
import os
import sys

import boto3
import pytest
from moto import mock_aws

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

os.environ.update({
    "AWS_DEFAULT_REGION": "ap-south-1", "AWS_ACCESS_KEY_ID": "x", "AWS_SECRET_ACCESS_KEY": "x",
    "EVENTS_TABLE": "rp-events", "CERTS_TABLE": "rp-certificates", "AUDIT_TABLE": "rp-audit",
    "CERTS_BUCKET": "rp-certs-test", "KMS_KEY_ID": "alias/realpaper-signing",
    "VERIFY_BASE_URL": "https://app.example.com/verify", "SES_FROM": "",
})

ISSUER = {"cognito:groups": "[issuers]", "email": "issuer@example.com", "sub": "abc"}


def req(route, body=None, params=None, claims=ISSUER):
    ev = {"routeKey": route, "pathParameters": params or {},
          "body": json.dumps(body) if body is not None else None}
    if claims:
        ev["requestContext"] = {"authorizer": {"jwt": {"claims": claims}}}
    return ev


def call(mod, *a, **k):
    r = mod.handler(req(*a, **k))
    return r["statusCode"], json.loads(r["body"])


@pytest.fixture
def aws():
    with mock_aws():
        ddb = boto3.client("dynamodb")
        ddb.create_table(TableName="rp-events", BillingMode="PAY_PER_REQUEST",
                         AttributeDefinitions=[{"AttributeName": "eventId", "AttributeType": "S"}],
                         KeySchema=[{"AttributeName": "eventId", "KeyType": "HASH"}])
        ddb.create_table(
            TableName="rp-certificates", BillingMode="PAY_PER_REQUEST",
            AttributeDefinitions=[{"AttributeName": n, "AttributeType": "S"}
                                  for n in ("certId", "eventId", "issuedAt", "sha256")],
            KeySchema=[{"AttributeName": "certId", "KeyType": "HASH"}],
            GlobalSecondaryIndexes=[
                {"IndexName": "byEvent", "Projection": {"ProjectionType": "ALL"},
                 "KeySchema": [{"AttributeName": "eventId", "KeyType": "HASH"},
                               {"AttributeName": "issuedAt", "KeyType": "RANGE"}]},
                {"IndexName": "bySha256", "Projection": {"ProjectionType": "ALL"},
                 "KeySchema": [{"AttributeName": "sha256", "KeyType": "HASH"}]}])
        ddb.create_table(TableName="rp-audit", BillingMode="PAY_PER_REQUEST",
                         AttributeDefinitions=[{"AttributeName": n, "AttributeType": "S"} for n in ("eventId", "sk")],
                         KeySchema=[{"AttributeName": "eventId", "KeyType": "HASH"},
                                    {"AttributeName": "sk", "KeyType": "RANGE"}])
        boto3.client("s3").create_bucket(Bucket="rp-certs-test",
                                         CreateBucketConfiguration={"LocationConstraint": "ap-south-1"})
        kms = boto3.client("kms")
        key = kms.create_key(KeySpec="ECC_NIST_P256", KeyUsage="SIGN_VERIFY")["KeyMetadata"]["KeyId"]
        kms.create_alias(AliasName="alias/realpaper-signing", TargetKeyId=key)
        # reset module-level cached clients so they bind to this mock
        for m in list(sys.modules):
            if m.startswith(("common", "handlers")):
                del sys.modules[m]
        yield


def test_full_flow(aws):
    from handlers import audit, certificates, events, issue, public_key, revoke, verify

    # not an issuer -> 403
    s, b = call(events, "GET /issuer/events", claims={"cognito:groups": "[]", "email": "x@example.com"})
    assert s == 403 and b["error"]["code"] == "NOT_ISSUER"

    s, b = call(events, "POST /issuer/events", {"name": "HackFest 2026 Participation", "date": "2026-12-13",
                                                "issuerOrg": "KIIT Coding Club", "description": "12-hour hackathon"})
    assert s == 201, b
    eid = b["event"]["eventId"]
    s, b = call(events, "POST /issuer/events", {"name": "x", "date": "2026-13-45", "issuerOrg": "K"})
    assert s == 400

    s, b = call(issue, "POST /issuer/events/{eventId}/certificates",
                {"recipients": [{"name": "Ananya Rao", "email": "ananya.rao@example.com"},
                                {"name": "Ravi Kumar"}, {"name": "B4d R0w"}], "sendEmail": True},
                {"eventId": eid})
    assert s == 200, b
    assert len(b["issued"]) == 2 and len(b["failed"]) == 1
    c = b["issued"][0]
    assert c["initials"] == "A. R." and c["emailStatus"] == "SKIPPED"
    cid = c["certId"]

    # PDF in S3 hashes to the stored sha256
    pdf = boto3.client("s3").get_object(Bucket="rp-certs-test", Key=f"certs/{eid}/{cid}.pdf")["Body"].read()
    assert hashlib.sha256(pdf).hexdigest() == c["sha256"]
    assert cid.encode() in pdf  # browser can find the ID in the raw bytes

    s, b = call(events, "GET /issuer/events")
    assert b["events"][0]["certCount"] == 2

    s, b = call(verify, "GET /verify/{certId}", params={"certId": cid}, claims=None)
    assert b["status"] == "GENUINE" and b["fileChecked"] is False and b["signature"]["valid"]
    assert "recipientName" not in json.dumps(b) and "Ananya" not in json.dumps(b)

    s, b = call(verify, "POST /verify", {"certId": cid, "sha256": c["sha256"]}, claims=None)
    assert b["status"] == "GENUINE" and b["fileChecked"] is True
    s, b = call(verify, "POST /verify", {"sha256": c["sha256"]}, claims=None)
    assert b["status"] == "GENUINE" and b["certId"] == cid
    s, b = call(verify, "POST /verify", {"certId": cid, "sha256": "0" * 64}, claims=None)
    assert b["status"] == "MODIFIED" and b["reason"] == "FILE_HASH_MISMATCH"
    s, b = call(verify, "POST /verify", {"certId": "RP-AAAAAAAA"}, claims=None)
    assert b["status"] == "NOT_FOUND" and b["event"] is None
    s, b = call(verify, "POST /verify", {}, claims=None)
    assert s == 400

    s, b = call(verify, "POST /verify/{certId}/name-check", {"name": "  ánanya   RAO"}, {"certId": cid}, claims=None)
    assert b == {"match": True}
    s, b = call(verify, "POST /verify/{certId}/name-check", {"name": "Someone Else"}, {"certId": cid}, claims=None)
    assert b == {"match": False}

    s, b = call(certificates, "GET /issuer/events/{eventId}/certificates", params={"eventId": eid})
    assert len(b["certificates"]) == 2
    s, b = call(certificates, "GET /issuer/certificates/{certId}/download", params={"certId": cid})
    assert b["url"].startswith("https://")

    # tamper with the DB row directly -> signature check catches it
    other = [x for x in boto3.resource("dynamodb").Table("rp-certificates").scan()["Items"] if x["certId"] != cid][0]
    boto3.resource("dynamodb").Table("rp-certificates").update_item(
        Key={"certId": other["certId"]}, UpdateExpression="SET sha256 = :h",
        ExpressionAttributeValues={":h": "f" * 64})
    s, b = call(verify, "POST /verify", {"certId": other["certId"], "sha256": "f" * 64}, claims=None)
    assert b["status"] == "MODIFIED" and b["reason"] == "RECORD_SIGNATURE_INVALID"

    s, b = call(revoke, "POST /issuer/certificates/{certId}/revoke", {"reason": "Issued in error"}, {"certId": cid})
    assert s == 200 and b["status"] == "REVOKED"
    s, b = call(revoke, "POST /issuer/certificates/{certId}/revoke", {"reason": "again"}, {"certId": cid})
    assert s == 409
    s, b = call(revoke, "POST /issuer/certificates/{certId}/revoke", {"reason": "nope"}, {"certId": "RP-ZZZZZZZZ"})
    assert s == 404
    s, b = call(verify, "GET /verify/{certId}", params={"certId": cid}, claims=None)
    assert b["status"] == "REVOKED" and b["revokeReason"] == "Issued in error"

    s, b = call(audit, "GET /issuer/events/{eventId}/audit", params={"eventId": eid})
    actions = [e["action"] for e in b["entries"]]
    assert actions[0] == "CERT_REVOKED" and "EVENT_CREATED" in actions and actions.count("CERT_ISSUED") == 2

    s, b = call(public_key, "GET /public-key", claims=None)
    assert b["pem"].startswith("-----BEGIN PUBLIC KEY-----")

    # offline check of the signature with the published PEM (what the README shows with openssl)
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    pub = serialization.load_pem_public_key(b["pem"].encode())
    s, v = call(verify, "POST /verify", {"certId": cid}, claims=None)
    pub.verify(base64.b64decode(v["signature"]["signatureB64"]),
               v["signature"]["signedPayload"].encode(), ec.ECDSA(hashes.SHA256()))
