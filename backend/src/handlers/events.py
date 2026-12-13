"""EventsFn: GET /issuer/events (list) and POST /issuer/events (create)."""
import re
from datetime import date as _date

from common import db
from common.audit import write_audit
from common.auth import require_issuer
from common.http import ApiError, api, ok, parse_body
from common.ids import new_event_id, now_iso

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
PUBLIC_FIELDS = ("eventId", "name", "date", "issuerOrg", "description", "certCount", "createdAt")


def _shape(item):
    out = {k: item.get(k) for k in PUBLIC_FIELDS}
    out["description"] = out["description"] or ""
    out["certCount"] = int(out["certCount"] or 0)
    return out


def list_events(event):
    user = require_issuer(event)
    items, kwargs = [], {}
    while True:  # Scan is fine for < 100 events (PLAN §4)
        r = db.events().scan(**kwargs)
        items += r.get("Items", [])
        if "LastEvaluatedKey" not in r:
            break
        kwargs["ExclusiveStartKey"] = r["LastEvaluatedKey"]
    # Each issuer sees only the events they created.
    mine = user["email"].strip().casefold()
    items = [i for i in items if str(i.get("createdBy", "")).strip().casefold() == mine]
    items.sort(key=lambda i: i.get("createdAt", ""), reverse=True)
    return ok({"events": [_shape(i) for i in items]})


def _str(body, key, lo, hi, required=True):
    v = body.get(key, "")
    if v is None:
        v = ""
    if not isinstance(v, str):
        raise ApiError("VALIDATION_ERROR", f"{key} must be a string")
    v = v.strip()
    if (required or v) and not lo <= len(v) <= hi:
        raise ApiError("VALIDATION_ERROR", f"{key} must be {lo}-{hi} characters")
    return v


def create_event(event):
    user = require_issuer(event)
    body = parse_body(event)
    name = _str(body, "name", 3, 80)
    issuer_org = _str(body, "issuerOrg", 2, 60)
    description = _str(body, "description", 0, 200, required=False)
    d = body.get("date", "")
    try:
        if not isinstance(d, str) or not DATE_RE.match(d):
            raise ValueError
        _date.fromisoformat(d)
    except ValueError:
        raise ApiError("VALIDATION_ERROR", "date must be YYYY-MM-DD")

    item = {"eventId": new_event_id(), "name": name, "date": d, "issuerOrg": issuer_org,
            "description": description, "createdBy": user["email"], "createdAt": now_iso(),
            "certCount": 0}
    db.events().put_item(Item=item, ConditionExpression="attribute_not_exists(eventId)")
    write_audit(item["eventId"], "EVENT_CREATED", user["email"])
    return ok({"event": _shape(item)}, 201)


handler = api({
    "GET /issuer/events": list_events,
    "POST /issuer/events": create_event,
})
