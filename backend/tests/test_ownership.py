"""Issuers can only see and change their own events (one issuer's event is a 404 to another)."""
from test_flow import aws, call  # noqa: F401  (aws is a pytest fixture)

ALICE = {"cognito:groups": "[issuers]", "email": "alice@example.com", "sub": "a"}
BOB = {"cognito:groups": "[issuers]", "email": "bob@example.com", "sub": "b"}
ISSUE = "POST /issuer/events/{eventId}/certificates"


def _setup():
    from handlers import events, issue
    s, b = call(events, "POST /issuer/events", {"name": "Alice Event", "date": "2026-12-13",
                                                "issuerOrg": "Org A"}, claims=ALICE)
    assert s == 201, b
    eid = b["event"]["eventId"]
    s, b = call(issue, ISSUE, {"recipients": [{"name": "Ananya Rao"}]}, {"eventId": eid}, claims=ALICE)
    assert s == 200 and b["issued"], b
    return eid, b["issued"][0]["certId"]


def test_other_issuer_gets_404_everywhere(aws):
    from handlers import audit, certificates, events, issue, revoke, verify
    eid, cid = _setup()

    s, b = call(events, "GET /issuer/events", claims=BOB)
    assert s == 200 and b["events"] == []
    for mod, route, body, params in [
        (certificates, "GET /issuer/events/{eventId}/certificates", None, {"eventId": eid}),
        (certificates, "GET /issuer/certificates/{certId}/download", None, {"certId": cid}),
        (issue, ISSUE, {"recipients": [{"name": "Fake Person"}]}, {"eventId": eid}),
        (revoke, "POST /issuer/certificates/{certId}/revoke", {"reason": "not mine"}, {"certId": cid}),
        (audit, "GET /issuer/events/{eventId}/audit", None, {"eventId": eid}),
    ]:
        s, b = call(mod, route, body, params, claims=BOB)
        assert s == 404 and b["error"]["code"] == "NOT_FOUND", (route, s, b)

    # Bob's attempts changed nothing
    s, b = call(verify, "GET /verify/{certId}", None, {"certId": cid}, claims=None)
    assert b["status"] == "GENUINE"
    s, b = call(certificates, "GET /issuer/events/{eventId}/certificates", None, {"eventId": eid}, claims=ALICE)
    assert len(b["certificates"]) == 1


def test_owner_still_has_full_access(aws):
    from handlers import audit, certificates, events, revoke
    eid, cid = _setup()
    alice_upper = dict(ALICE, email="Alice@Example.com")  # email case doesn't matter
    s, b = call(events, "GET /issuer/events", claims=alice_upper)
    assert [e["eventId"] for e in b["events"]] == [eid]
    s, b = call(certificates, "GET /issuer/certificates/{certId}/download", None, {"certId": cid}, claims=ALICE)
    assert s == 200 and b["url"].startswith("https://")
    s, b = call(revoke, "POST /issuer/certificates/{certId}/revoke", {"reason": "issued in error"},
                {"certId": cid}, claims=ALICE)
    assert s == 200 and b["status"] == "REVOKED"
    s, b = call(revoke, "POST /issuer/certificates/{certId}/revoke", {"reason": "again"}, {"certId": cid}, claims=ALICE)
    assert s == 409
    s, b = call(audit, "GET /issuer/events/{eventId}/audit", None, {"eventId": eid}, claims=ALICE)
    assert {e["action"] for e in b["entries"]} >= {"EVENT_CREATED", "CERT_ISSUED", "CERT_REVOKED"}
