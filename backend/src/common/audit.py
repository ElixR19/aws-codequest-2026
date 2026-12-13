"""Audit log writer (rp-audit). CloudTrail doesn't log DynamoDB writes for free,
so our own code records every issuer action here."""
import os
from datetime import datetime, timezone

import boto3

from common.ids import now_iso, rand4

_table = None


def table():
    global _table
    if _table is None:
        _table = boto3.resource("dynamodb").Table(os.environ["AUDIT_TABLE"])
    return _table


def write_audit(event_id, action, actor, cert_id=None, reason=None):
    at = now_iso()
    # sk uses millisecond precision so entries in the same second still sort in order
    ms = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"
    item = {"eventId": event_id, "sk": f"{ms}#{cert_id or '-'}#{rand4()}",
            "action": action, "actor": actor, "at": at}
    if cert_id:
        item["certId"] = cert_id
    if reason:
        item["reason"] = reason
    table().put_item(Item=item)
    return item
