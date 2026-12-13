"""Issuer check. API Gateway's JWT authorizer has already validated the Cognito
ID token (issuer + audience). Here we only check group membership.
In HTTP APIs the cognito:groups claim arrives as a STRING like "[issuers]",
so we use a substring test, as PLAN §6 says."""
import os

from common.http import ApiError

ISSUER_GROUP = os.environ.get("ISSUER_GROUP", "issuers")


def require_issuer(event):
    claims = (((event.get("requestContext") or {}).get("authorizer") or {})
              .get("jwt") or {}).get("claims") or {}
    if not claims:
        raise ApiError("UNAUTHORIZED", "missing token")
    groups = claims.get("cognito:groups", "")
    if isinstance(groups, list):
        groups = " ".join(groups)
    if ISSUER_GROUP not in str(groups):
        raise ApiError("NOT_ISSUER", "your account is not in the issuers group")
    return {"sub": claims.get("sub", ""), "email": claims.get("email", claims.get("sub", ""))}


def _same(a, b):
    return bool(a) and str(a).strip().casefold() == str(b or "").strip().casefold()


def owned_event(event_id, user):
    """Return the event if this issuer created it. Another issuer's event looks exactly
    like a missing one (404), so one issuer can't read, issue into or revoke another's."""
    from common import db  # imported here so auth.py stays importable without boto3 config

    ev = db.events().get_item(Key={"eventId": event_id}).get("Item") if event_id else None
    if not ev or not _same(ev.get("createdBy"), user["email"]):
        raise ApiError("NOT_FOUND", "event not found")
    return ev


def owned_cert(cert_id, user):
    """Return the certificate if it belongs to one of this issuer's events, else 404."""
    from common import db

    item = db.certs().get_item(Key={"certId": cert_id}).get("Item") if cert_id else None
    if not item:
        raise ApiError("NOT_FOUND", "certificate not found")
    try:
        owned_event(item.get("eventId"), user)
    except ApiError:
        raise ApiError("NOT_FOUND", "certificate not found")
    return item
