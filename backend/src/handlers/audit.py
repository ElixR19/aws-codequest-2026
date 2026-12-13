"""AuditFn: GET /issuer/events/{eventId}/audit, newest first, max 200."""
from boto3.dynamodb.conditions import Key

from common import db
from common.auth import require_issuer
from common.http import api, ok, path_param


def list_audit(event):
    require_issuer(event)
    r = db.audit().query(KeyConditionExpression=Key("eventId").eq(path_param(event, "eventId")),
                         ScanIndexForward=False, Limit=200)
    return ok({"entries": [{"at": i.get("at"), "action": i.get("action"), "actor": i.get("actor"),
                            "certId": i.get("certId"), "reason": i.get("reason")}
                           for i in r.get("Items", [])]})


handler = api({"GET /issuer/events/{eventId}/audit": list_audit})
