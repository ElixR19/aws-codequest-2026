"""End-to-end check of the DEPLOYED Real Paper API, and the source of the demo PDFs.

    python scripts/live_check.py --email demo-issuer@example.com
    python scripts/live_check.py --email demo-issuer@example.com --save-demo   # also writes demo/*.pdf

It asks for the issuer's password (hidden), signs in with Cognito, then walks the whole flow
through the public HTTPS API, exactly as the web app will:

   1. GET  /public-key                       PEM published
   2. POST /issuer/events                    new event
   3. POST /issuer/events/{id}/certificates  2 certificates
   4. GET  /issuer/certificates/{id}/download  bytes hash to the sha256 the API returned
   5. POST /verify (id + hash)               GENUINE, and the signature checks out OFFLINE with the PEM
   6. GET  /verify/{id}                      GENUINE, initials only, no name/email/s3Key leaked
   7. POST /verify/{id}/name-check           right name matches, wrong one doesn't
   8. tampered copy (name swapped)           MODIFIED / FILE_HASH_MISMATCH
   9. forged certificate (unissued ID)       NOT_FOUND, by ID and by hash
  10. POST /issuer/certificates/{id}/revoke  then verify -> REVOKED; second revoke -> 409
  11. GET  /issuer/events/{id}/audit         EVENT_CREATED, CERT_ISSUED, CERT_REVOKED logged
  12. no token / bad body                    401 / 400 in the §6 error shape

It creates one small event ("Live check ...") in the real tables; that's expected.
Needs: boto3, pypdf, cryptography (dev venv). Uses the `codequest` profile to read stack outputs.
"""
from __future__ import annotations

import argparse
import base64
import getpass
import hashlib
import json
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend" / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

import make_tampered  # noqa: E402

PII_KEYS = {"recipientName", "recipientEmail", "s3Key", "email", "nameNorm"}  # plus a top-level "name"


# ----------------------------------------------------------------------------- transport
class HttpApi:
    """Talks to the deployed HTTP API over HTTPS."""

    def __init__(self, base_url: str, token: str | None):
        self.base = base_url.rstrip("/")
        self.token = token

    def call(self, method, path, body=None, auth=True):
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(self.base + path, data=data, method=method)
        req.add_header("content-type", "application/json")
        if auth and self.token:
            req.add_header("authorization", f"Bearer {self.token}")
        try:
            with urllib.request.urlopen(req, timeout=40) as r:
                return r.status, json.loads(r.read() or b"{}")
        except urllib.error.HTTPError as e:
            raw = e.read()
            try:
                return e.code, json.loads(raw or b"{}")
            except json.JSONDecodeError:
                return e.code, {"raw": raw.decode("utf-8", "replace")}

    def fetch(self, url):
        with urllib.request.urlopen(url, timeout=40) as r:
            return r.read()


# ----------------------------------------------------------------------------- checks
class Checker:
    def __init__(self, api):
        self.api = api
        self.results = []

    def check(self, label, cond, detail=""):
        self.results.append((bool(cond), label, detail))
        mark = "PASS" if cond else "FAIL"
        print(f"  [{mark}] {label}" + (f"  ({detail})" if detail and not cond else ""))
        return bool(cond)

    @property
    def failed(self):
        return [r for r in self.results if not r[0]]


def _leaks_pii(obj, top=True) -> bool:
    """True if a public response carries the holder's name, email or S3 key anywhere.
    ("name" is only PII at the top level: event.name is the event's name.)"""
    if isinstance(obj, dict):
        if top and "name" in obj:
            return True
        return any(k in PII_KEYS for k in obj) or any(_leaks_pii(v, False) for v in obj.values())
    if isinstance(obj, list):
        return any(_leaks_pii(v, False) for v in obj)
    return False


def _offline_signature_ok(pem: str, payload: str, sig_b64: str) -> bool:
    """The README's openssl check, in Python: verify the KMS signature with only the public key."""
    from cryptography.exceptions import InvalidSignature
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec

    key = serialization.load_pem_public_key(pem.encode())
    try:
        key.verify(base64.b64decode(sig_b64), payload.encode(), ec.ECDSA(hashes.SHA256()))
        return True
    except InvalidSignature:
        return False


def run(api, *, base_verify_url=None, save_demo_to: Path | None = None, revoke=True) -> Checker:
    c = Checker(api)
    stamp = datetime.now(timezone.utc).strftime("%H:%M:%S")

    print("Public key")
    st, pk = api.call("GET", "/public-key", auth=False)
    c.check("GET /public-key returns a PEM", st == 200 and "BEGIN PUBLIC KEY" in pk.get("pem", ""), str(st))

    print("Issue")
    st, ev = api.call("POST", "/issuer/events", {
        "name": f"Live check {stamp}", "date": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        "issuerOrg": "KIIT Coding Club", "description": "Automated end-to-end check"})
    if not c.check("POST /issuer/events -> 201", st == 201, f"{st} {ev}"):
        return c
    event_id = ev["event"]["eventId"]

    st, res = api.call("POST", f"/issuer/events/{event_id}/certificates", {
        "recipients": [{"name": "Ananya Rao", "email": "ananya.rao@example.com"},
                       {"name": "Rohan Mehta", "email": "rohan.mehta@example.com"},
                       {"name": "X", "email": "bad"}],
        "sendEmail": False})
    ok = c.check("POST certificates -> 200, 2 issued, 1 rejected",
                 st == 200 and len(res.get("issued", [])) == 2 and len(res.get("failed", [])) == 1, f"{st} {res}")
    if not ok:
        return c
    keep, other = res["issued"]
    cid = keep["certId"]
    c.check("initials computed", keep.get("initials") == "A. R.", keep.get("initials"))
    c.check("emailStatus SKIPPED when sendEmail is false", keep.get("emailStatus") == "SKIPPED")
    if base_verify_url:
        c.check("verifyUrl uses VERIFY_BASE_URL", keep["verifyUrl"] == f"{base_verify_url.rstrip('/')}/{cid}",
                keep["verifyUrl"])
    if "localhost" in keep["verifyUrl"] or "example" in keep["verifyUrl"]:
        print(f"  [WARN] QR codes point at {keep['verifyUrl']}: set VerifyBaseUrl to the Amplify URL before the demo")

    print("Download")
    st, dl = api.call("GET", f"/issuer/certificates/{cid}/download")
    c.check("download URL issued", st == 200 and dl.get("url", "").startswith("http"), str(st))
    pdf = api.fetch(dl["url"])
    sha = hashlib.sha256(pdf).hexdigest()
    c.check("downloaded PDF hashes to the issued sha256", sha == keep["sha256"])
    c.check("cert ID findable in the raw bytes (browser regex)", cid in pdf.decode("latin1"))

    print("Verify: genuine")
    st, v = api.call("POST", "/verify", {"certId": cid, "sha256": sha}, auth=False)
    c.check("POST /verify -> GENUINE, fileChecked", v.get("status") == "GENUINE" and v.get("fileChecked") is True,
            f"{st} {v.get('status')} {v.get('reason')}")
    sig = v.get("signature") or {}
    c.check("signature valid (KMS Verify)", sig.get("valid") is True)
    c.check("signature verifies OFFLINE with the public PEM",
            _offline_signature_ok(pk["pem"], sig.get("signedPayload", ""), sig.get("signatureB64", "")))
    c.check("signedPayload binds this file's hash", sha in sig.get("signedPayload", ""))
    st, g = api.call("GET", f"/verify/{cid}", auth=False)
    c.check("GET /verify/{id} -> GENUINE, fileChecked false",
            g.get("status") == "GENUINE" and g.get("fileChecked") is False, str(g.get("status")))
    c.check("public responses never include name, email or s3Key", not _leaks_pii(v) and not _leaks_pii(g))
    st, h = api.call("POST", "/verify", {"sha256": sha}, auth=False)
    c.check("lookup by hash alone -> GENUINE", h.get("status") == "GENUINE" and h.get("certId") == cid)

    print("Name check")
    _, m1 = api.call("POST", f"/verify/{cid}/name-check", {"name": "  ananya   RAO "}, auth=False)
    _, m2 = api.call("POST", f"/verify/{cid}/name-check", {"name": "Ankita Rao"}, auth=False)
    c.check("right name (any case/spacing) matches", m1.get("match") is True)
    c.check("wrong name doesn't match", m2.get("match") is False)

    print("Verify: tampered and forged")
    tampered = make_tampered.tamper_name(pdf, "Ananya Rao", "Ankita Rao")
    t_sha = hashlib.sha256(tampered).hexdigest()
    _, t = api.call("POST", "/verify", {"certId": cid, "sha256": t_sha}, auth=False)
    c.check("tampered.pdf -> MODIFIED / FILE_HASH_MISMATCH",
            t.get("status") == "MODIFIED" and t.get("reason") == "FILE_HASH_MISMATCH", str(t.get("status")))
    verify_base = keep["verifyUrl"].rsplit("/", 1)[0]
    forged = make_tampered.make_forged(verify_base)
    _, f1 = api.call("POST", "/verify", {"certId": make_tampered.FORGED_ID,
                                         "sha256": hashlib.sha256(forged).hexdigest()}, auth=False)
    _, f2 = api.call("POST", "/verify", {"sha256": hashlib.sha256(forged).hexdigest()}, auth=False)
    c.check("forged.pdf -> NOT_FOUND (by ID)", f1.get("status") == "NOT_FOUND")
    c.check("forged.pdf -> NOT_FOUND (by hash only)", f2.get("status") == "NOT_FOUND")

    if revoke:
        print("Revoke")
        rid = other["certId"]
        st, r = api.call("POST", f"/issuer/certificates/{rid}/revoke", {"reason": "Issued in error"})
        c.check("revoke -> 200 REVOKED", st == 200 and r.get("status") == "REVOKED", f"{st} {r}")
        _, rv = api.call("GET", f"/verify/{rid}", auth=False)
        c.check("verify revoked -> REVOKED with date and reason",
                rv.get("status") == "REVOKED" and rv.get("revokedAt") and rv.get("revokeReason") == "Issued in error")
        st, r2 = api.call("POST", f"/issuer/certificates/{rid}/revoke", {"reason": "again"})
        c.check("second revoke -> 409 ALREADY_REVOKED",
                st == 409 and r2.get("error", {}).get("code") == "ALREADY_REVOKED", str(st))

    print("Audit and errors")
    st, a = api.call("GET", f"/issuer/events/{event_id}/audit")
    actions = {e.get("action") for e in a.get("entries", [])}
    want = {"EVENT_CREATED", "CERT_ISSUED"} | ({"CERT_REVOKED"} if revoke else set())
    c.check("audit log has " + ", ".join(sorted(want)), st == 200 and want <= actions, str(actions))
    st, _ = api.call("GET", "/issuer/events", auth=False)
    c.check("issuer route without a token -> 401", st == 401, str(st))
    st, e = api.call("POST", "/verify", {}, auth=False)
    c.check("empty verify body -> 400 VALIDATION_ERROR", st == 400 and
            e.get("error", {}).get("code") == "VALIDATION_ERROR", str(st))

    if save_demo_to:
        save_demo_to.mkdir(parents=True, exist_ok=True)
        for name, data in (("genuine.pdf", pdf), ("tampered.pdf", tampered), ("forged.pdf", forged)):
            (save_demo_to / name).write_bytes(data)
        print(f"Saved genuine.pdf ({cid}), tampered.pdf, forged.pdf to {save_demo_to}")
    return c


# ----------------------------------------------------------------------------- CLI
def _stack_outputs(profile, region, stack="realpaper"):
    import boto3

    cf = boto3.Session(profile_name=profile, region_name=region).client("cloudformation")
    s = cf.describe_stacks(StackName=stack)["Stacks"][0]
    outs = {o["OutputKey"]: o["OutputValue"] for o in s.get("Outputs", [])}
    params = {p["ParameterKey"]: p.get("ParameterValue", "") for p in s.get("Parameters", [])}
    return outs, params


def _id_token(profile, region, client_id, email, password):
    import boto3

    idp = boto3.Session(profile_name=profile, region_name=region).client("cognito-idp")
    r = idp.initiate_auth(ClientId=client_id, AuthFlow="USER_PASSWORD_AUTH",
                          AuthParameters={"USERNAME": email, "PASSWORD": password})
    if "AuthenticationResult" not in r:
        raise SystemExit(f"Cognito wants a challenge first ({r.get('ChallengeName')}); sign in once in the app.")
    return r["AuthenticationResult"]["IdToken"]


def main(argv=None):
    ap = argparse.ArgumentParser(description="End-to-end check of the deployed Real Paper API")
    ap.add_argument("--email", required=True, help="issuer login (in the issuers group)")
    ap.add_argument("--profile", default="codequest")
    ap.add_argument("--region", default="ap-south-1")
    ap.add_argument("--save-demo", action="store_true", help="write demo/genuine|tampered|forged.pdf")
    ap.add_argument("--no-revoke", action="store_true")
    a = ap.parse_args(argv)

    outs, params = _stack_outputs(a.profile, a.region)
    print(f"API: {outs['ApiUrl']}\nVerifyBaseUrl: {params.get('VerifyBaseUrl')}  SesFrom: "
          f"{'(set)' if params.get('SesFrom') else '(empty: emails SKIPPED)'}")
    password = getpass.getpass(f"Password for {a.email}: ")
    token = _id_token(a.profile, a.region, outs["UserPoolClientId"], a.email, password)
    del password

    t0 = time.time()
    c = run(HttpApi(outs["ApiUrl"], token), base_verify_url=params.get("VerifyBaseUrl"),
            save_demo_to=ROOT / "demo" if a.save_demo else None, revoke=not a.no_revoke)
    print(f"\n{len(c.results) - len(c.failed)}/{len(c.results)} checks passed in {time.time() - t0:.1f}s")
    sys.exit(1 if c.failed else 0)


if __name__ == "__main__":
    main()
