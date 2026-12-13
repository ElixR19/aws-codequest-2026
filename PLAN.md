# Real Paper: team build plan

AWS CodeQuest 2026 · Track 4 "Real Paper" · 13 Dec 2026 · Region **ap-south-1 (Mumbai)**

> **Note:** this is the plan the team wrote at 12:30 on build day. The API, data model and signing sections (§4–§7) still match the code. The timeline, video plan and prompts (§9–§12) are kept as a record of how we worked. The [README](README.md) describes the finished product.
>
> This file is the **single source of truth** for the API contract, data model and folder layout. If you need to change the contract, tell the team first, then change this file in the same commit.

---

## 0. TL;DR

- A trusted issuer signs in, creates an event, uploads a CSV of names, and Real Paper generates a PDF certificate for each name, with a QR code and a certificate ID.
- Each PDF's SHA-256 fingerprint is **signed with an asymmetric KMS key** (ECC_NIST_P256, ECDSA_SHA_256) and stored in DynamoDB. The PDF goes to S3 and is emailed with SES.
- Anyone can scan the QR or drop the PDF on `/verify`. The browser hashes the file locally and the API returns **GENUINE / MODIFIED / REVOKED / NOT_FOUND**, with the signature checked by KMS.
- The verify page shows only the event, date, issuer and holder **initials**, plus a "type the name on the certificate" box that answers match or no match.
- Roles: **Backend** = SAM, KMS, DynamoDB, Cognito, API and Lambdas. **Frontend** = React on Amplify Hosting. **Aditya** = the `certgen` package (PDF, QR, SES), sample data, the tampered demo PDFs, diagram, README, videos and submission.

**Non-negotiables:** no Bedrock (it's blocked on the account), no Step Functions, no Amplify backend (Amplify is used for **Hosting only**), no Aurora, NAT, OpenSearch, EKS, Redshift or SageMaker, made-up data only, and no secrets in the repo.

---

## 1. Architecture

```
 Issuer (browser)                      Verifier (phone / browser)
      │  Cognito sign-in (SRP)              │  scan QR → /verify/RP-XXXXXXXX
      ▼                                     ▼  drop PDF → SHA-256 in browser
 ┌──────────────── Amplify Hosting: React (Vite) SPA ────────────────┐
 └───────────────────────────────┬───────────────────────────────────┘
                                 │ HTTPS (JSON)
                  ┌──────────────▼──────────────┐
                  │ API Gateway HTTP API        │  JWT authorizer (Cognito ID token)
                  │  /issuer/* = protected      │  public /verify* routes throttled
                  └──────────────┬──────────────┘
                                 │
     ┌──────────────┬────────────┼──────────────┬───────────────┐
     ▼              ▼            ▼              ▼               ▼
  EventsFn      IssueFn      RevokeFn       VerifyFn       PublicKeyFn
  (list/create) (PDF+QR,     (status +      (lookup, hash  (KMS GetPublicKey
                 hash, sign,  audit)         compare, KMS    → PEM)
                 S3, SES)                    Verify)
     │              │            │              │
     ▼              ▼            ▼              ▼
  DynamoDB: rp-events · rp-certificates (GSIs: byEvent, bySha256) · rp-audit
  S3: rp-certs-<acct>-aps1 (private PDFs)    KMS: alias/realpaper-signing (ECC P-256)
  SES (sandbox, verified senders/receivers)  CloudTrail (KMS Sign events) · CloudWatch Logs
```

**Request trace for the AWS video (issue → verify):**
1. The issuer signs in with Cognito and the SPA gets an ID token.
2. `POST /issuer/events/{eventId}/certificates` goes through API Gateway, where the JWT authorizer validates the token, then to IssueFn, which checks the `issuers` group.
3. IssueFn: `certgen.render_certificate()` builds the PDF with the QR, then computes SHA-256, then calls KMS `Sign`, then `PutObject` to S3, then `PutItem` to certificates and audit, then `certgen.send_certificate_email()` through SES.
4. The verifier opens `/verify/RP-…` and drops the PDF. The browser computes SHA-256 and calls `POST /verify`. VerifyFn looks the record up in DynamoDB, compares hashes and calls KMS `Verify`, and the result is shown.
5. CloudTrail shows the KMS `Sign`/`Verify` events and CloudWatch shows the Lambda logs.

**Services (aim for 9 that do real work):** Amplify Hosting, Cognito, API Gateway, Lambda, DynamoDB, S3, KMS, SES, CloudTrail (+ CloudWatch).

---

## 2. Naming, IDs and env vars

| Thing | Value |
|---|---|
| SAM stack | `realpaper` (region ap-south-1, profile `codequest`) |
| Resource prefix | `rp-` |
| Tables | `rp-events`, `rp-certificates`, `rp-audit` |
| Bucket | `rp-certs-${AWS::AccountId}-aps1` |
| KMS alias | `alias/realpaper-signing` |
| Cognito group | `issuers` |
| Certificate ID | `RP-` + 8 chars from `ABCDEFGHJKMNPQRSTUVWXYZ23456789` (no 0/O/1/I/L), e.g. `RP-7KQ2MX9A`. Regex: `^RP-[A-HJ-NP-Z2-9]{8}$` |
| Event ID | `EV-` + 6 chars, same alphabet, e.g. `EV-K3P9QZ` |
| Timestamps | ISO 8601 UTC with `Z`, e.g. `2026-12-13T09:15:02Z` |
| Hashes | SHA-256, **lowercase hex**, 64 chars |

**Lambda env vars (set in SAM `Globals`):**

| Var | Example |
|---|---|
| `EVENTS_TABLE` | `rp-events` |
| `CERTS_TABLE` | `rp-certificates` |
| `AUDIT_TABLE` | `rp-audit` |
| `CERTS_BUCKET` | `rp-certs-123456789012-aps1` |
| `KMS_KEY_ID` | `alias/realpaper-signing` |
| `SES_FROM` | a verified sender, e.g. `realpaper.demo@gmail.com` (SAM parameter) |
| `VERIFY_BASE_URL` | `https://main.dxxxx.amplifyapp.com/verify` (SAM parameter, set once Amplify exists) |
| `ISSUER_GROUP` | `issuers` |
| `ALLOWED_ORIGIN` | the Amplify URL (CORS); also allow `http://localhost:5173` |

**Frontend env (`frontend/.env.local`, also set in the Amplify console):**
`VITE_API_URL`, `VITE_USER_POOL_ID`, `VITE_USER_POOL_CLIENT_ID`, `VITE_REGION=ap-south-1`.
These values are not secrets, but keep `.env.local` gitignored anyway and commit a `.env.example`.

---

## 3. Repo layout

```
aws-codequest-2026/
├── PLAN.md                  ← this file (contract)
├── CLAUDE.md                ← short pointer: "read PLAN.md; stay in your folder"
├── README.md                ← Aditya (final)
├── .gitignore               ← .env*, .aws-sam/, node_modules/, dist/, __pycache__/, layer/python/
├── backend/                 ← BACKEND owns (except src/certgen/)
│   ├── template.yaml
│   ├── samconfig.toml
│   ├── layer/requirements.txt   (reportlab)   ← built for Linux, see §8
│   ├── src/
│   │   ├── handlers/
│   │   │   ├── events.py        (list_events, create_event)
│   │   │   ├── issue.py         (issue_certificates)
│   │   │   ├── certificates.py  (list_certificates, download_url)
│   │   │   ├── revoke.py
│   │   │   ├── audit.py         (list_audit)
│   │   │   ├── verify.py        (get_verify, post_verify, name_check)
│   │   │   └── public_key.py
│   │   ├── common/
│   │   │   ├── http.py      (ok(), err(), parse_body(), CORS headers)
│   │   │   ├── auth.py      (require_issuer(event) → {sub, email})
│   │   │   ├── ids.py       (new_cert_id(), new_event_id(), now_iso())
│   │   │   ├── signing.py   (canonical_payload(), kms_sign(), kms_verify())
│   │   │   ├── names.py     (normalize_name(), initials())
│   │   │   └── audit.py     (write_audit())
│   │   └── certgen/         ← ADITYA owns
│   │       ├── __init__.py  (exports render_certificate, send_certificate_email)
│   │       ├── pdf.py
│   │       ├── mailer.py
│   │       └── assets/      (logo.png, fonts if any)
│   └── tests/
├── frontend/                ← FRONTEND owns (Vite + React + TS)
│   ├── src/pages/ (Login, Dashboard, EventDetail, Verify, NotFound)
│   ├── src/lib/   (api.ts, auth.ts, hash.ts, csv.ts)
│   └── amplify.yml
├── sample-data/             ← ADITYA: members.csv, events.json
├── demo/                    ← ADITYA: genuine.pdf, tampered.pdf, forged.pdf, how-made.md
├── scripts/                 ← create-issuer.ps1, make_tampered.py, seed.py
└── docs/                    ← architecture.png/.drawio, demo-script.md, video scripts
```

`names.py` lives in `common/`. The backend writes it first; Aditya's `certgen` may import `from common.names import initials`.

---

## 4. Data model (DynamoDB, all PAY_PER_REQUEST, PITR off)

### `rp-events`
| Attr | Type | Notes |
|---|---|---|
| **eventId** (PK) | S | `EV-K3P9QZ` |
| name | S | "HackFest 2026 Participation" |
| date | S | `2026-12-13` (event date, YYYY-MM-DD) |
| issuerOrg | S | "KIIT Coding Club" |
| description | S | optional, ≤ 200 chars, printed on the certificate |
| createdBy | S | Cognito email |
| createdAt | S | ISO |
| certCount | N | incremented on issue |

Listing uses a Scan (fine for under 100 events).

### `rp-certificates`
| Attr | Type | Notes |
|---|---|---|
| **certId** (PK) | S | `RP-7KQ2MX9A` |
| eventId | S | GSI `byEvent` PK |
| issuedAt | S | GSI `byEvent` SK |
| sha256 | S | GSI `bySha256` PK (projection ALL) |
| recipientName | S | full name (never returned by public APIs) |
| recipientEmail | S | never returned by public APIs |
| initials | S | `A. R.` |
| nameNorm | S | normalised name, used for the name check |
| status | S | `ISSUED` \| `REVOKED` |
| signedPayload | S | canonical string (§5) |
| signature | S | base64 DER from KMS |
| signingAlg | S | `ECDSA_SHA_256` |
| keyId | S | key ARN returned by KMS |
| s3Key | S | `certs/EV-K3P9QZ/RP-7KQ2MX9A.pdf` |
| emailStatus | S | `SENT` \| `FAILED` \| `SKIPPED` |
| issuedBy | S | Cognito email |
| revokedAt / revokedBy / revokeReason | S | set on revoke |

### `rp-audit`
| Attr | Type | Notes |
|---|---|---|
| **eventId** (PK) | S | |
| **sk** (SK) | S | `{ISO ts}#{certId or '-'}#{4 random chars}` |
| action | S | `EVENT_CREATED` \| `CERT_ISSUED` \| `CERT_REVOKED` \| `EMAIL_FAILED` |
| actor | S | Cognito email |
| certId | S | optional |
| reason | S | for a revoke |
| at | S | ISO |

The audit log is written by our code, because CloudTrail does **not** log DynamoDB writes without paid data events. CloudTrail is only cited as independent evidence of the KMS `Sign` calls.

---

## 5. Signing and verification

**Canonical payload** (UTF-8, `|`-separated, no spaces):
```
RP1|{certId}|{eventId}|{sha256}|{issuedAt}
e.g. RP1|RP-7KQ2MX9A|EV-K3P9QZ|9f86d0…0a08|2026-12-13T09:15:02Z
```

**Issue:**
1. `certId = new_cert_id()`, `issuedAt = now_iso()`, `verify_url = f"{VERIFY_BASE_URL}/{certId}"`.
2. `pdf_bytes = certgen.render_certificate(...)`. The PDF already contains the cert ID (footer + metadata) and the QR (`verify_url`).
3. `sha256 = hashlib.sha256(pdf_bytes).hexdigest()`. Hash **these exact bytes**: the same bytes go to S3 and into the email. Never regenerate them.
4. `kms.sign(KeyId=KMS_KEY_ID, Message=payload.encode(), MessageType='RAW', SigningAlgorithm='ECDSA_SHA_256')` → base64-encode `Signature`.
5. Put the object to S3 (`ContentType=application/pdf`), then put the certificates item, then the audit item, then send the email.

**Verify (`POST /verify`, see §6) decision order:**
1. Find the record: by `certId` if one is given, otherwise query `bySha256` with the hash.
2. No record → `NOT_FOUND`.
3. Rebuild the payload from the stored fields and call `kms.verify(... Signature=b64decode(sig))`. If it is invalid → `MODIFIED` with `reason: "RECORD_SIGNATURE_INVALID"` (this catches someone editing DynamoDB directly).
4. `status == REVOKED` → `REVOKED`.
5. A `sha256` was supplied and differs from the stored one → `MODIFIED` with `reason: "FILE_HASH_MISMATCH"`.
6. Otherwise → `GENUINE`. `fileChecked` is true if a hash was supplied and matched.

**Public key:** `GET /public-key` returns the PEM from KMS `GetPublicKey` (cached in the Lambda's memory). The README shows how to check a signature offline:
```
printf '%s' "RP1|..." > payload.txt ; base64 -d sig.b64 > sig.der
openssl dgst -sha256 -verify realpaper.pem -signature sig.der payload.txt   # → Verified OK
```
Stretch goal: verify in the browser with WebCrypto. This needs the DER signature converted to raw r‖s, so it's only worth doing if there's time.

**KMS key (SAM):** `AWS::KMS::Key` with `KeySpec: ECC_NIST_P256` and `KeyUsage: SIGN_VERIFY`, plus `AWS::KMS::Alias`. The key policy gives the account root full access. Lambda roles get `kms:Sign` (IssueFn only), `kms:Verify` (VerifyFn) and `kms:GetPublicKey` (PublicKeyFn). Cost is about $1/month prorated, plus requests: fine.

---

## 6. API contract

Base URL: `{VITE_API_URL}`, for example `https://abc123.execute-api.ap-south-1.amazonaws.com`. JSON everywhere.
**Protected routes** (`/issuer/*`) need `Authorization: Bearer <Cognito ID token>`. The HTTP API JWT authorizer checks the token's issuer and `aud`. The Lambda then checks that the `cognito:groups` claim contains `issuers`. Note that in HTTP API the claim arrives as a **string** like `"[issuers]"` or `"issuers"`, so check with `"issuers" in claims.get("cognito:groups","")`. If the group is missing, return 403 `NOT_ISSUER`.

**Error shape (all routes):**
```json
{ "error": { "code": "VALIDATION_ERROR", "message": "recipients must have 1-10 items" } }
```
**Ownership:** an issuer only sees and changes the events they created (`createdBy`). Another issuer's event or certificate answers 404 `NOT_FOUND`, exactly like a missing one.

Codes: `VALIDATION_ERROR` (400), `UNAUTHORIZED` (401, from API GW), `NOT_ISSUER` (403), `NOT_FOUND` (404), `ALREADY_REVOKED` (409), `INTERNAL` (500).

### Protected (issuer) routes

**`GET /issuer/events`** → 200
```json
{ "events": [ { "eventId": "EV-K3P9QZ", "name": "HackFest 2026 Participation", "date": "2026-12-13",
  "issuerOrg": "KIIT Coding Club", "description": "For participating in the 12-hour hackathon",
  "certCount": 12, "createdAt": "2026-12-13T07:30:00Z" } ] }
```
Sorted newest first.

**`POST /issuer/events`**
```json
{ "name": "HackFest 2026 Participation", "date": "2026-12-13", "issuerOrg": "KIIT Coding Club",
  "description": "For participating in the 12-hour hackathon" }
```
→ 201 `{ "event": { ...same shape as above, certCount: 0 } }`. Validation: name 3–80 chars, date YYYY-MM-DD, issuerOrg 2–60 chars, description ≤ 200. Writes an `EVENT_CREATED` audit entry.

**`POST /issuer/events/{eventId}/certificates`**: issues a batch of **1–10 recipients** per call. The frontend splits the CSV into chunks of 10 and calls the route sequentially, showing progress. This keeps each call well under API Gateway's 30 s limit.
```json
{ "recipients": [ { "name": "Ananya Rao", "email": "ananya.rao@example.com" } ], "sendEmail": true }
```
→ 200
```json
{ "issued": [ { "certId": "RP-7KQ2MX9A", "name": "Ananya Rao", "initials": "A. R.", "sha256": "…64 hex…",
    "emailStatus": "SENT", "verifyUrl": "https://main.dxxxx.amplifyapp.com/verify/RP-7KQ2MX9A" } ],
  "failed": [ { "name": "Bad Row", "error": "email invalid" } ] }
```
Validation: name 2–60 chars (letters, spaces, `.'-`), email optional but must be valid if present. If sending the email fails (for example because the address isn't verified in the SES sandbox), the certificate **is still issued** with `emailStatus: "FAILED"`, and an `EMAIL_FAILED` audit row is written. If `sendEmail` is false or there's no email, the status is `SKIPPED`.

**`GET /issuer/events/{eventId}/certificates`** → 200
```json
{ "certificates": [ { "certId": "RP-7KQ2MX9A", "name": "Ananya Rao", "email": "ananya.rao@example.com",
  "initials": "A. R.", "status": "ISSUED", "issuedAt": "…", "emailStatus": "SENT",
  "revokedAt": null, "revokeReason": null } ] }
```

**`GET /issuer/certificates/{certId}/download`** → 200 `{ "url": "<S3 presigned GET, 300 s>" }`

**`POST /issuer/certificates/{certId}/revoke`**
```json
{ "reason": "Issued to wrong person" }
```
→ 200 `{ "certId": "RP-7KQ2MX9A", "status": "REVOKED", "revokedAt": "…" }`. The reason must be 3–200 chars. If the certificate is already revoked, return 409. Uses a conditional update (`status = ISSUED`). Writes a `CERT_REVOKED` audit entry.

**`GET /issuer/events/{eventId}/audit`** → 200
```json
{ "entries": [ { "at": "…", "action": "CERT_REVOKED", "actor": "issuer@example.com", "certId": "RP-7KQ2MX9A",
  "reason": "Issued to wrong person" } ] }
```
Newest first, maximum 200 entries.

### Public routes (no auth; throttled per route: verify 5 req/s burst 8, name-check and public-key 3 req/s burst 5)

**`GET /verify/{certId}`**: used for a QR scan before any file is dropped.
**`POST /verify`**
```json
{ "certId": "RP-7KQ2MX9A", "sha256": "…64 hex…" }
```
At least one of the two is required. Both endpoints return 200 with:
```json
{
  "status": "GENUINE",
  "reason": null,
  "fileChecked": true,
  "certId": "RP-7KQ2MX9A",
  "event": { "name": "HackFest 2026 Participation", "date": "2026-12-13", "issuerOrg": "KIIT Coding Club" },
  "holderInitials": "A. R.",
  "issuedAt": "2026-12-13T09:15:02Z",
  "revokedAt": null,
  "revokeReason": null,
  "signature": { "valid": true, "algorithm": "ECDSA_SHA_256", "keyAlias": "alias/realpaper-signing",
                 "signedPayload": "RP1|RP-7KQ2MX9A|EV-K3P9QZ|…|2026-12-13T09:15:02Z",
                 "signatureB64": "MEUCIQ…" }
}
```
`status` is one of `GENUINE | MODIFIED | REVOKED | NOT_FOUND`. For `NOT_FOUND`, every field except `status` and `certId` is null. A `GET` always has `fileChecked: false`. **Never** return the name, email or S3 key.

**`POST /verify/{certId}/name-check`**
```json
{ "name": "ananya  rao" }
```
→ 200 `{ "match": true }`. Both sides are normalised with `normalize_name`: NFKD, strip accents, lowercase, drop everything except a–z and spaces, then collapse spaces. Returns 404 if the certificate doesn't exist. The full name is never returned.

**`GET /public-key`** → 200
```json
{ "keyAlias": "alias/realpaper-signing", "keySpec": "ECC_NIST_P256", "algorithm": "ECDSA_SHA_256",
  "pem": "-----BEGIN PUBLIC KEY-----\n…\n-----END PUBLIC KEY-----\n" }
```

**CORS:** configured on the HTTP API (`CorsConfiguration`): allow origins Amplify URL + `http://localhost:5173`; headers `authorization, content-type`; methods `GET, POST, OPTIONS`. Lambdas don't add CORS headers themselves when the HTTP API handles it.

---

## 7. `certgen` interface (Aditya → used by IssueFn)

```python
# backend/src/certgen/__init__.py
def render_certificate(*, cert_id: str, recipient_name: str, event_name: str, event_date: str,
                       issuer_org: str, description: str, verify_url: str, issued_at: str) -> bytes:
    """Return the final PDF bytes. A4 landscape. QR (reportlab.graphics.barcode.qr) encodes verify_url.
    Footer: 'Certificate ID: RP-XXXXXXXX · Verify at <verify_url>'.
    PDF metadata: title=f"Real Paper {cert_id}", subject=cert_id, keywords=f"realpaper,{cert_id}".
    Set invariant=1 on the Canvas (deterministic output: no random doc ID/timestamp) so tests are reproducible."""

def send_certificate_email(*, to_email: str, recipient_name: str, event_name: str, cert_id: str,
                           verify_url: str, pdf_bytes: bytes, sender: str) -> str:
    """SES SendRawEmail (MIME with the PDF attached as {cert_id}.pdf). Returns 'SENT' or 'FAILED'.
    Never raises: catches ClientError, logs it, returns 'FAILED'."""
```

- **The QR code comes from reportlab's own `QrCodeWidget`**, so there's **no `qrcode` or extra Pillow code path**. The only dependency is `reportlab` (which pulls in Pillow and charset-normalizer).
- The browser finds the cert ID in a dropped PDF by searching the raw bytes (decoded as latin1) for `RP-[A-HJ-NP-Z2-9]{8}`. The metadata (`/Subject`) is uncompressed, so it can be found. If nothing is found, the UI asks for the ID, or falls back to looking it up by hash.

---

## 8. Infra notes and gotchas

- **Lambda runtime:** python3.12, **x86_64**, 512 MB, timeout 29 s for IssueFn and 10 s for the others. All functions use `CodeUri: src/`, with handlers like `handlers.verify.get_verify`.
- **reportlab layer (important on Windows):** `sam build` on Windows would package *Windows* Pillow binaries. Build the layer with Linux wheels instead:
  ```powershell
  pip install --platform manylinux2014_x86_64 --only-binary=:all: --python-version 3.12 --implementation cp -t backend/layer/python reportlab
  ```
  Then in `template.yaml`, use `AWS::Serverless::LayerVersion` with `ContentUri: layer/` and **no** `BuildMethod`, so SAM uploads it as it is. Attach it to IssueFn only.
- **Credentials for SAM:** `aws login --profile codequest`. If SAM complains about credentials, run `aws configure export-credentials --profile codequest --format powershell | Invoke-Expression` in the same shell.
- **One person deploys the backend stack** (the Backend teammate), so there are no conflicting deploys. The others call the deployed API.
- **Cognito:** `AdminCreateUserConfig.AllowAdminCreateUserOnly: true`, an `issuers` group, and an app client with **no secret** that allows `ALLOW_USER_SRP_AUTH` and `ALLOW_REFRESH_TOKEN_AUTH`. Issuers are created with `scripts/create-issuer.ps1` (admin-create-user → admin-set-user-password --permanent → admin-add-user-to-group).
- **Judges' test login:** create `demo-issuer@example.com` with a strong password and put it in the submission form only, **not** in the repo. The SES sandbox only delivers to verified addresses, so an email to a judge shows `FAILED` and the UI shows "Email not sent (SES sandbox)", while the certificate is still issued and downloadable. Optionally request SES production access now; approval isn't guaranteed.
- **S3:** BlockPublicAccess on all four settings, SSE-S3, and no public URLs. Only presigned downloads for issuers.
- **Amplify Hosting:** connect the GitHub repo, set app root `frontend`, and add the SPA rewrite `</^[^.]+$|\.(?!(css|gif|ico|jpg|js|png|txt|svg|woff|woff2|ttf|map|json)$)([^.]+$)/>` → `/index.html` (200), so `/verify/RP-…` deep links work. Create the Amplify app **early (by 1:30)** so its URL can go into `VERIFY_BASE_URL` before the demo certificates are issued, because QR codes bake the URL in.
- **Cost:** everything is pay-per-request. The only fixed cost is the KMS key (about $1/month). Nothing idle.
- **Secrets:** none. Run `gitleaks detect` before the repo goes public.

---

## 9. Timeline (IST), now → submit

| Time | Backend | Frontend | Aditya |
|---|---|---|---|
| **12:30–12:50** | Everyone reads PLAN.md. **12:50: contract frozen.** Questions go in the group chat. | | |
| 12:50–2:00 | SAM skeleton: tables, bucket, KMS, Cognito + group, HTTP API, `/public-key` + `GET /verify` stubs. **First deploy by 1:30.** Create the demo issuer. | Vite app, router, Cognito login, `/verify/:certId` page against mock JSON from §6. **Amplify app live by 1:30**, then share the URL. | `certgen.render_certificate` working locally, PDF looks good, QR scans. Sample CSV. Verify SES sender + 3 team emails. |
| 2:00–3:30 | IssueFn (with certgen + layer), `POST /verify`, signing. | Dashboard: events list/create, CSV upload with chunked issue and progress. Browser SHA-256 + drop zone. | `send_certificate_email`, hand certgen to Backend by **2:15**. Architecture diagram v1. |
| **3:30** | **Milestone: issue one cert in the deployed app, scan the QR on a phone, drop the PDF → GENUINE.** | | |
| 3:30–6:00 | Revoke, audit, name-check, download URL, throttling, error codes. | Revoke dialog, audit tab, name-check box, status badges, mobile layout, empty/error states. | Tampered + forged demo PDFs, test all 4 statuses on the live URL, README draft, demo script. |
| **6:00** | **Feature complete.** | | |
| 6:00–7:30 | Bug fixes only, CloudTrail/CloudWatch screens ready for the AWS video. | Polish, test on a phone over mobile data. | Final diagram, README, gitleaks, seed the demo event. |
| **7:30** | **Code freeze.** Record the AWS video (Backend presents, about 8 min) and the demo video (Aditya, about 5 min). | | |
| 8:15 | Each person explains their code to the others (interview prep). Repo → public. Open every link in a private window. | | |
| **8:30** | **Submit.** | | |

---

## 10. Demo script (about 5 min, product video)

1. **Hook (20 s):** "This certificate took 30 seconds to fake in a PDF editor. A recruiter can't tell. Real Paper fixes that."
2. **Issuer (90 s):** sign in as the demo issuer, create "HackFest 2026 Participation", upload `members.csv` (10 rows), and show the progress bar and the issued list. Open the email in Gmail and show the PDF with the QR and ID.
3. **Verify genuine (45 s):** scan the QR with a phone → the page shows the event, date and initials "A. R." with a green **Genuine** badge. Type the name → "✓ Name matches".
4. **Tampered (45 s):** drop `tampered.pdf` (name changed, same ID) → red **Modified** ("This file was changed after it was issued"). Drop `forged.pdf` (made-up ID) → **Not found**.
5. **Revoke (40 s):** revoke one certificate with the reason "Issued in error", rescan → **Revoked** with the date. Show the audit tab.
6. **Trust (30 s):** open `/public-key` and say "anyone can check our signatures without trusting us". Show the openssl check in a terminal.
7. **Close (20 s):** "Privacy-first: the file never leaves your device, and we show initials only. 9 AWS services, serverless, about $1/month."

**AWS video (Backend, about 8 min):** the diagram, then trace one issue request: Cognito token → API GW authorizer → IssueFn code → KMS Sign in CloudTrail → the S3 object → the DynamoDB items → the SES send. Then trace one verify request: VerifyFn → KMS Verify. Show IAM least privilege (Sign only on IssueFn) and that S3 is private. **Hide the account ID** (crop or blur it).

---

## 11. Judging "take care" checklist

- [ ] **Only trusted issuers create records:** self-signup is off, the API checks for the `issuers` group, and issuer routes return 403 without it. Show this in the video.
- [ ] **Least personal data:** the public API never returns the name, email or S3 key. Initials and a yes/no name match only. The PDF is hashed in the browser and never uploaded.
- [ ] **The signature is really verified** (KMS Verify plus the public key); it isn't decorative.
- [ ] **Every service does real work** and appears in the AWS video: Amplify, Cognito, API GW, Lambda, DynamoDB, S3, KMS, SES, CloudTrail.
- [ ] **Least-privilege IAM** per function (SAM policy templates: `DynamoDBCrudPolicy`/`DynamoDBReadPolicy`, `S3CrudPolicy`/`S3ReadPolicy`, `SESCrudPolicy`, plus an inline KMS statement).
- [ ] **The main flow works live** on the deployed URL from a phone on mobile data.
- [ ] **UI needs no help:** clear empty states, a CSV template download, big status badges with plain-English explanations.
- [ ] **Made-up data only** (`@example.com` addresses plus team members' own verified emails for the live send).
- [ ] **No secrets** in the repo or its history (gitleaks). The test login is only in the submission form.
- [ ] **Repo public, README complete** (setup, stack, services, diagram, AI tools used), and **links tested in a private window**.
- [ ] The app stays live **until 16 Dec**: don't delete the stack, and keep the Amplify branch deployed.

---

## 12. Claude prompts, one per role

Each teammate pastes **their** prompt into a new Claude chat (or Claude Code in the repo) and also attaches or pastes this whole PLAN.md.

### 12.1 Backend prompt

```
You are my pair programmer for a one-day AWS hackathon (AWS CodeQuest 2026, Track 4 "Real Paper").
I am the BACKEND/AWS owner on a 3-person team. The attached plan (PLAN.md) is the single source of truth:
follow its API contract (§6), DynamoDB schemas (§4), signing flow (§5), naming/env vars (§2),
repo layout (§3) and infra notes (§8) EXACTLY. Do not invent new routes or fields; if something is
missing, propose the smallest addition and tell me to announce it to the team.

Stack: AWS SAM (template.yaml in backend/), Python 3.12 Lambdas (x86_64), API Gateway HTTP API with a
Cognito JWT authorizer, DynamoDB (PAY_PER_REQUEST), S3 (private), KMS asymmetric key
(ECC_NIST_P256, SIGN_VERIFY, alias/realpaper-signing), SES, CloudWatch. Region ap-south-1.
I deploy with `sam build && sam deploy --profile codequest` from Windows PowerShell
(auth via `aws login`; fallback `aws configure export-credentials --profile codequest --format powershell | Invoke-Expression`).

What I own: everything in backend/ EXCEPT backend/src/certgen/ (a teammate writes that; it exposes
render_certificate(...) -> bytes and send_certificate_email(...) -> 'SENT'|'FAILED' exactly as in §7;
until it arrives, use a stub that returns a tiny valid PDF made with reportlab).
Also scripts/create-issuer.ps1.

Build in this order, giving me complete files and the exact commands to run after each step:
1. template.yaml: Globals (env vars from §2, runtime, arch, CORS), 3 tables with GSIs byEvent and
   bySha256, S3 bucket (block public access, SSE-S3), KMS key + alias, Cognito user pool
   (AllowAdminCreateUserOnly true) + app client (no secret, SRP + refresh) + `issuers` group,
   HTTP API with JWT authorizer (issuer https://cognito-idp.ap-south-1.amazonaws.com/<poolId>,
   audience = client id), default route throttling, public routes with Authorizer NONE.
   Parameters: SesFrom, VerifyBaseUrl, AllowedOrigin. Outputs: ApiUrl, UserPoolId, UserPoolClientId, BucketName.
   The reportlab layer is built for Linux per §8 (ContentUri layer/, no BuildMethod) and attached to IssueFn only.
2. common/ helpers (http.py, auth.py, ids.py, signing.py, names.py, audit.py) + public_key.py + verify.py
   (GET and POST and name-check) → deploy → test with curl.
3. events.py, issue.py (batch 1-10, the exact order in §5: render → sha256 → KMS Sign → S3 → DynamoDB → audit → email;
   increment certCount), certificates.py (list + presigned download), revoke.py (conditional update), audit.py.
4. scripts/create-issuer.ps1 (admin-create-user, admin-set-user-password --permanent, admin-add-user-to-group).
5. Least-privilege IAM per function (only IssueFn gets kms:Sign; VerifyFn kms:Verify; PublicKeyFn kms:GetPublicKey).

Rules: never hard-code account IDs, ARNs or secrets; no Step Functions, no Amplify backend, no
Aurora/NAT/OpenSearch; keep every Lambda small and commented so I can explain it to judges;
return errors in the §6 shape; never return recipientName/recipientEmail/s3Key from public routes.
The cognito:groups claim arrives as a string in HTTP APIs, so check membership with a substring test.
Milestones: first deploy 1:30 pm IST, issue+verify end-to-end 3:30 pm, all features 6:00 pm, freeze 7:30 pm.
Be concise: give complete files, not fragments, and explain each in 2-3 lines.
```

### 12.2 Frontend prompt

```
You are my pair programmer for a one-day AWS hackathon (AWS CodeQuest 2026, Track 4 "Real Paper").
I am the FRONTEND owner on a 3-person team. The attached plan (PLAN.md) is the single source of truth:
use its API contract (§6) EXACTLY: same paths, request bodies, response fields, error shape and
status values (GENUINE | MODIFIED | REVOKED | NOT_FOUND). Do not invent endpoints.

Stack: Vite + React + TypeScript in frontend/, React Router, plain CSS or Tailwind (pick one, keep it simple),
`aws-amplify` v6 library ONLY for Cognito auth (Amplify.configure with Auth.Cognito userPoolId/userPoolClientId;
signIn/signOut/fetchAuthSession). Do NOT use Amplify Gen 2 / amplify backend / `ampx`. Hosting is
Amplify Hosting connected to GitHub with app root `frontend` and an SPA rewrite to index.html.
Env vars: VITE_API_URL, VITE_USER_POOL_ID, VITE_USER_POOL_CLIENT_ID, VITE_REGION (ap-south-1).
Until the backend is deployed, build against a mock layer that returns the exact JSON examples from §6
(toggle with VITE_USE_MOCKS=true; add VITE_USE_MOCKS to .env.example).

Pages:
1. /login: Cognito sign-in (email + password). Handle NEW_PASSWORD_REQUIRED. No sign-up link (issuers are admin-created).
2. /dashboard (protected): events list + "New event" form (name, date, issuerOrg, description).
3. /events/:eventId (protected): tabs "Certificates" and "Audit log".
   - Upload CSV (columns: name,email; include a "Download CSV template" link). Parse in the browser,
     show a preview table with row validation, then issue in chunks of 10 with sequential calls to
     POST /issuer/events/{eventId}/certificates and a progress bar. Show failed rows.
   - Certificates table: certId, name, status badge, emailStatus (FAILED → "Email not sent (SES sandbox)"),
     Download (gets a presigned URL), Revoke (dialog asking for a reason, 3-200 chars), Copy verify link.
   - Audit tab: newest-first list from GET /issuer/events/{eventId}/audit.
4. /verify and /verify/:certId (PUBLIC, mobile-first, the most important page):
   - If certId is in the URL, call GET /verify/{certId} immediately and show the record.
   - A big drag-and-drop / tap-to-choose zone for a PDF. Hash it IN THE BROWSER with
     crypto.subtle.digest('SHA-256') → lowercase hex. Say clearly "Your file never leaves your device".
     Find the cert ID by decoding the bytes as latin1 and matching /RP-[A-HJ-NP-Z2-9]{8}/; else use the URL's
     certId; else send the hash only. Call POST /verify {certId?, sha256}.
   - A large status card: GENUINE (green, "Issued by {issuerOrg} for {event} on {date}"), MODIFIED (red,
     "This file was changed after it was issued"), REVOKED (amber, with date and reason), NOT_FOUND (grey).
     Show holder initials, "Signature verified with AWS KMS ✓", and a collapsible "Technical details"
     (signedPayload, signatureB64, link to GET /public-key).
   - A "Type the name on the certificate" box → POST /verify/{certId}/name-check → ✓ matches / ✗ does not match.
     Never display the full name from the API (the API never sends it).
   - A manual certificate ID input for when there is no QR.
5. A small landing at / explaining the product with a "Verify a certificate" button and an "Issuer sign in" link.

Rules: attach `Authorization: Bearer <idToken>` only on /issuer/* calls; handle 401 (sign out → /login) and 403
("Your account is not an issuer"); every page needs loading, empty and error states; must look good on a phone;
no secrets in code; .env.local gitignored, commit .env.example; also give me amplify.yml.
Milestones: Amplify URL live by 1:30 pm IST (share it with the team), verify page working against the real API by 3:30,
everything polished by 6:00, freeze 7:30. Give complete files, explain each in 2-3 lines.
```

### 12.3 Aditya prompt (certgen, SES, data, demo, story)

```
You are my pair programmer for a one-day AWS hackathon (AWS CodeQuest 2026, Track 4 "Real Paper").
I own the certificate generator, email, sample data, demo files and the story (diagram, README, videos,
submission) on a 3-person team. The attached plan (PLAN.md) is the single source of truth, especially §5 (signing),
§7 (my exact function signatures) and §3 (folders). I work on Windows (PowerShell, Python 3.12 venv at
C:\Users\KIIT\venvs\codequest, AWS profile `codequest`, region ap-south-1). The backend teammate deploys the stack;
I don't run sam deploy.

Build in this order, giving complete files and the commands to run:
1. backend/src/certgen/pdf.py + __init__.py: render_certificate(...) -> bytes exactly per §7.
   reportlab only (QR via reportlab.graphics.barcode.qr.QrCodeWidget; no `qrcode` lib). A4 landscape, a clean
   professional design: border, issuer org at the top, "Certificate of Participation"/event name, recipient name
   large, description, date, a QR at bottom-right (≈3.5 cm), footer "Certificate ID: RP-XXXXXXXX · Verify at <url>".
   Canvas(invariant=1); set title/subject/keywords metadata to include the cert ID. Long names must shrink to fit.
   Plus a local script scripts/preview_cert.py that writes demo/preview.pdf so I can eyeball it.
2. backend/src/certgen/mailer.py: send_certificate_email(...) with boto3 SES send_raw_email (MIME multipart:
   short HTML + text body with the verify link, PDF attachment named {cert_id}.pdf). Never raises; returns
   'SENT'/'FAILED'. Plus the PowerShell commands to verify the sender and team addresses in SES (sandbox).
3. tests: render twice with the same inputs → identical bytes; the QR decodes to the URL (if a decoder is easy); sha256 stable.
4. sample-data/members.csv (10 made-up Indian names, @example.com emails + 2 rows that use our verified team emails),
   sample-data/events.json (2 made-up events).
5. scripts/make_tampered.py: take a genuine issued PDF and produce demo/tampered.pdf (same cert ID, a changed
   name, e.g. by re-rendering with a different name but the same ID/URL, so the hash differs) and demo/forged.pdf
   (a made-up ID that is not in the DB). Document how each was made in demo/how-made.md.
6. docs/architecture diagram (diagrams.net/draw.io using official AWS icons; give me the step list to draw it,
   or a Python `diagrams` script), README.md (problem, features, architecture, AWS services and why, setup/deploy
   steps, how to verify a signature with openssl, AI tools used: Claude; libraries: reportlab, React, aws-amplify JS;
   made-up data notice), and the demo video script (§10) as a shot list with lines to say.
Rules: dependencies must fit a Lambda layer (reportlab only); no secrets; keep code commented so I can explain it.
Milestones: certgen handed to Backend by 2:15 pm IST, demo PDFs by 5:00, README/diagram by 7:00, submit 8:30.
Be concise; complete files only.
```

---

## 13. Shared CLAUDE.md (commit at repo root)

```
# Real Paper: AWS CodeQuest 2026, Track 4
Read PLAN.md first. It is the contract (API §6, tables §4, signing §5, layout §3).
Stay inside your own folder: backend/ (Backend), frontend/ (Frontend), backend/src/certgen/,
sample-data/, demo/, docs/, scripts/ (Aditya). Contract changes are announced to the team and made in PLAN.md first.
Region ap-south-1, profile codequest. No secrets in the repo. No Bedrock, Step Functions, Amplify backend,
Aurora, NAT, OpenSearch. Made-up data only.
```
