"""certgen inside the real IssueFn, on moto (fake AWS): render -> hash -> sign -> S3 -> DynamoDB -> SES.

Skips until the backend's handlers/ and template.yaml are on this branch.
Checks the things that only break at the seam between the two packages:
  * the bytes in S3 hash to the sha256 stored in DynamoDB and returned by the API,
  * the PDF attached to the email is byte-identical to the one in S3,
  * the QR and footer point at VERIFY_BASE_URL/{certId},
  * an SES failure leaves the certificate issued with emailStatus FAILED.
"""
import email
import email.policy
import hashlib
import io
import json
import os
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parents[2] / "src"
if not (SRC / "handlers" / "issue.py").exists():
    pytest.skip("backend handlers not on this branch yet", allow_module_level=True)

boto3 = pytest.importorskip("boto3")
moto = pytest.importorskip("moto")
from pypdf import PdfReader  # noqa: E402

SENDER = "realpaper.demo@example.com"
ENV = {
    "AWS_DEFAULT_REGION": "ap-south-1", "AWS_ACCESS_KEY_ID": "x", "AWS_SECRET_ACCESS_KEY": "x",
    "EVENTS_TABLE": "rp-events", "CERTS_TABLE": "rp-certificates", "AUDIT_TABLE": "rp-audit",
    "CERTS_BUCKET": "rp-certs-test", "KMS_KEY_ID": "alias/realpaper-signing",
    "VERIFY_BASE_URL": "https://app.example.com/verify", "SES_FROM": SENDER,
}
ISSUER = {"cognito:groups": "[issuers]", "email": "issuer@example.com", "sub": "abc"}


def _req(route, body=None, params=None):
    return {"routeKey": route, "pathParameters": params or {},
            "body": json.dumps(body) if body is not None else None,
            "requestContext": {"authorizer": {"jwt": {"claims": ISSUER}}}}


@pytest.fixture
def aws(monkeypatch):
    for k, v in ENV.items():
        monkeypatch.setenv(k, v)
    with moto.mock_aws():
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
                         AttributeDefinitions=[{"AttributeName": "eventId", "AttributeType": "S"},
                                               {"AttributeName": "sk", "AttributeType": "S"}],
                         KeySchema=[{"AttributeName": "eventId", "KeyType": "HASH"},
                                    {"AttributeName": "sk", "KeyType": "RANGE"}])
        boto3.client("s3").create_bucket(Bucket="rp-certs-test",
                                         CreateBucketConfiguration={"LocationConstraint": "ap-south-1"})
        kms = boto3.client("kms")
        key = kms.create_key(KeySpec="ECC_NIST_P256", KeyUsage="SIGN_VERIFY")["KeyMetadata"]["KeyId"]
        kms.create_alias(AliasName="alias/realpaper-signing", TargetKeyId=key)
        ses = boto3.client("ses")
        ses.verify_email_identity(EmailAddress=SENDER)

        import certgen.mailer
        import handlers.events as events
        import handlers.issue as issue
        monkeypatch.setattr(certgen.mailer, "_ses_client", None)  # fresh client inside moto
        for mod in (events, issue):
            for attr in ("_s3",):
                if hasattr(mod, attr):
                    monkeypatch.setattr(mod, attr, None)
        yield {"events": events, "issue": issue, "ses": ses}


def _issue(aws, recipients):
    r = aws["events"].handler(_req("POST /issuer/events", {
        "name": "HackFest 2026 Participation", "date": "2026-12-13", "issuerOrg": "KIIT Coding Club",
        "description": "For participating in the 12-hour hackathon"}))
    event_id = json.loads(r["body"])["event"]["eventId"]
    r = aws["issue"].handler(_req("POST /issuer/events/{eventId}/certificates",
                                  {"recipients": recipients, "sendEmail": True}, {"eventId": event_id}))
    assert r["statusCode"] == 200, r["body"]
    return event_id, json.loads(r["body"])


def test_issue_end_to_end_with_email(aws):
    event_id, body = _issue(aws, [{"name": "Ananya Rao", "email": "ananya.rao@example.com"}])
    assert body["failed"] == []
    (cert,) = body["issued"]
    assert cert["emailStatus"] == "SENT"

    s3_key = f"certs/{event_id}/{cert['certId']}.pdf"
    pdf = boto3.client("s3").get_object(Bucket=ENV["CERTS_BUCKET"], Key=s3_key)["Body"].read()
    assert hashlib.sha256(pdf).hexdigest() == cert["sha256"]

    item = boto3.resource("dynamodb").Table("rp-certificates").get_item(
        Key={"certId": cert["certId"]})["Item"]
    assert item["sha256"] == cert["sha256"] and item["emailStatus"] == "SENT"

    text = PdfReader(io.BytesIO(pdf)).pages[0].extract_text()
    assert f"Certificate ID: {cert['certId']} · Verify at {cert['verifyUrl']}" in text
    assert cert["verifyUrl"] == f"{ENV['VERIFY_BASE_URL']}/{cert['certId']}"

    # The attachment moto captured must be the very same bytes.
    from moto.backends import get_backend
    sent = get_backend("ses")["123456789012"]["ap-south-1"].sent_messages
    raw = sent[-1].raw_data
    msg = email.message_from_bytes(raw.encode() if isinstance(raw, str) else raw, policy=email.policy.default)
    (att,) = list(msg.iter_attachments())
    assert att.get_filename() == f"{cert['certId']}.pdf"
    assert att.get_content() == pdf


def test_ses_failure_still_issues(aws, monkeypatch):
    monkeypatch.setenv("SES_FROM", "unverified.sender@example.com")
    _, body = _issue(aws, [{"name": "Rohan Mehta", "email": "rohan.mehta@example.com"}])
    (cert,) = body["issued"]
    assert cert["emailStatus"] == "FAILED"
    item = boto3.resource("dynamodb").Table("rp-certificates").get_item(
        Key={"certId": cert["certId"]})["Item"]
    assert item["status"] == "ISSUED" and item["emailStatus"] == "FAILED"
