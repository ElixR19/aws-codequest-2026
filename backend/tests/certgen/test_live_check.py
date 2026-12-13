"""Runs scripts/live_check.py against the REAL backend handlers on moto, through a fake HTTP layer
that mimics API Gateway (route matching, JWT claims, 401 on issuer routes without a token).
If this passes, the live run can only fail on deployment config, not on logic."""
import json
import re
from urllib.parse import unquote, urlparse

import pytest

from test_issue_integration import ENV, ISSUER, aws  # noqa: F401  (fixture)

boto3 = pytest.importorskip("boto3")
pytest.importorskip("cryptography")

import live_check  # noqa: E402

ROUTES = [  # (method, path template, handler module) as in template.yaml
    ("GET", "/issuer/events", "events"), ("POST", "/issuer/events", "events"),
    ("POST", "/issuer/events/{eventId}/certificates", "issue"),
    ("GET", "/issuer/events/{eventId}/certificates", "certificates"),
    ("GET", "/issuer/certificates/{certId}/download", "certificates"),
    ("POST", "/issuer/certificates/{certId}/revoke", "revoke"),
    ("GET", "/issuer/events/{eventId}/audit", "audit"),
    ("GET", "/verify/{certId}", "verify"), ("POST", "/verify", "verify"),
    ("POST", "/verify/{certId}/name-check", "verify"),
    ("GET", "/public-key", "public_key"),
]


class FakeApiGateway:
    def __init__(self):
        import importlib

        self.mods = {m: importlib.import_module(f"handlers.{m}") for _, _, m in ROUTES}
        for mod in self.mods.values():  # fresh clients inside this moto context
            for attr in ("_s3", "_cached"):
                if hasattr(mod, attr):
                    setattr(mod, attr, None)

    def call(self, method, path, body=None, auth=True):
        for m, tmpl, mod in ROUTES:
            rx = "^" + re.sub(r"\{(\w+)\}", r"(?P<\1>[^/]+)", tmpl) + "$"
            match = re.match(rx, path)
            if m == method and match:
                if tmpl.startswith("/issuer") and not auth:
                    return 401, {"message": "Unauthorized"}
                ev = {"routeKey": f"{m} {tmpl}", "pathParameters": match.groupdict(),
                      "body": json.dumps(body) if body is not None else None}
                if auth:
                    ev["requestContext"] = {"authorizer": {"jwt": {"claims": ISSUER}}}
                r = self.mods[mod].handler(ev)
                return r["statusCode"], json.loads(r["body"])
        return 404, {"message": "Not Found"}

    def fetch(self, url):
        u = urlparse(url)
        bucket = u.netloc.split(".")[0]
        return boto3.client("s3").get_object(Bucket=bucket, Key=unquote(u.path.lstrip("/")))["Body"].read()


def test_live_check_passes_against_real_handlers(aws, tmp_path):  # noqa: F811
    c = live_check.run(FakeApiGateway(), base_verify_url=ENV["VERIFY_BASE_URL"], save_demo_to=tmp_path)
    assert c.failed == [], c.failed
    assert len(c.results) >= 25
    assert {p.name for p in tmp_path.iterdir()} == {"genuine.pdf", "tampered.pdf", "forged.pdf"}


def test_live_check_catches_a_broken_backend(aws, monkeypatch):  # noqa: F811
    """Sanity: if verify wrongly said GENUINE for everything, the checker must fail."""
    import handlers.verify as verify

    monkeypatch.setattr(verify, "_decide", lambda cid, sha: {"status": "GENUINE", "signature": {}})
    c = live_check.run(FakeApiGateway(), base_verify_url=ENV["VERIFY_BASE_URL"])
    labels = {label for ok, label, _ in c.failed}
    assert any("MODIFIED" in l for l in labels) and any("NOT_FOUND" in l for l in labels)


def test_pii_detector():
    assert live_check._leaks_pii({"a": [{"recipientEmail": "x"}]})
    assert live_check._leaks_pii({"name": "Ananya Rao", "status": "GENUINE"})
    assert not live_check._leaks_pii({"holderInitials": "A. R.", "event": {"name": "HackFest"}})
