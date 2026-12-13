"""KMS signing (PLAN §5). We sign a short canonical string that binds the
certificate ID, the event and the PDF's SHA-256. KMS holds the private key."""
import base64
import os

import boto3

KMS_KEY_ID = os.environ.get("KMS_KEY_ID", "alias/realpaper-signing")
ALG = "ECDSA_SHA_256"
_kms = None


def kms():
    global _kms
    if _kms is None:
        _kms = boto3.client("kms")
    return _kms


def canonical_payload(cert_id, event_id, sha256, issued_at):
    return f"RP1|{cert_id}|{event_id}|{sha256}|{issued_at}"


def kms_sign(payload):
    """Returns (signature_b64, key_arn)."""
    r = kms().sign(KeyId=KMS_KEY_ID, Message=payload.encode("utf-8"),
                   MessageType="RAW", SigningAlgorithm=ALG)
    return base64.b64encode(r["Signature"]).decode("ascii"), r["KeyId"]


def kms_verify(payload, signature_b64):
    """True only if KMS says the signature is valid for this exact payload."""
    try:
        sig = base64.b64decode(signature_b64 or "", validate=True)
    except Exception:
        return False
    if not sig:
        return False
    try:
        r = kms().verify(KeyId=KMS_KEY_ID, Message=payload.encode("utf-8"),
                         MessageType="RAW", Signature=sig, SigningAlgorithm=ALG)
        return bool(r.get("SignatureValid"))
    except kms().exceptions.KMSInvalidSignatureException:
        return False
