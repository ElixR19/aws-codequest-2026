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
