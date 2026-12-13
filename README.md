# Real Paper

**Certificates anyone can verify in seconds.** Built for AWS CodeQuest 2026 (KIIT), Track 4 "Real Paper".

> 🚧 Work in progress, being built on 13 Dec 2026. Each owner keeps their section of this file up to date as they build. The contract (API, tables, signing, layout) lives in [PLAN.md](PLAN.md). Change that file first, then this one.

| | |
|---|---|
| **Live app** | _TODO (Frontend): Amplify URL_ |
| **Verify page** | _TODO: `<amplify-url>/verify`_ |
| **Demo video** | _TODO (Aditya)_ |
| **AWS video** | _TODO (Backend)_ |
| **Test login** | Given in the submission form only (never committed) |

---

## The problem

Club certificates and college letters are easy to fake in any PDF or photo editor. Recruiters and college offices have no quick way to check them, so they email the club and wait days. Meanwhile, students with genuine certificates get doubted along with the fakes.

## What Real Paper does

- **Issue:** a trusted issuer (a club or office) signs in, creates an event, uploads a CSV of names, and gets a PDF certificate for each name, with a unique ID and a QR code. Each certificate is emailed to its holder.
- **Sign:** each PDF's SHA-256 fingerprint is signed by an asymmetric **AWS KMS** key (ECDSA P-256). The private key never leaves KMS.
- **Verify:** anyone scans the QR code or drops the PDF on the public verify page. The file is hashed **in the browser** and never uploaded. The result is **Genuine**, **Modified**, **Revoked** or **Not found**.
- **Privacy:** the verify page shows only the event, the date, the issuer and the holder's initials. A "type the name on the certificate" box answers match or no match without revealing the name.
- **Revoke and audit:** issuers can revoke a certificate with a reason, and every issue and revoke is logged.
- **Trust without us:** the public key is published, so anyone can check a signature with openssl.

## Architecture

_TODO (Aditya): add `docs/architecture.png`._

```
React (Amplify Hosting) → API Gateway HTTP API (Cognito JWT) → Lambda (Python 3.12)
   → DynamoDB (events, certificates, audit) · S3 (PDFs) · KMS (sign/verify) · SES (email)
   CloudTrail (KMS key usage) · CloudWatch (logs)
```

## AWS services and why

| Service | What it does here |
|---|---|
| Amplify Hosting | Hosts the React app, with CI/CD from GitHub |
| Cognito | Issuer sign-in. Self-signup is off, and issuers are created by an admin in the `issuers` group |
| API Gateway (HTTP API) | Protected issuer routes plus public verify routes, with a JWT authorizer, throttling and CORS |
| Lambda | Issue (PDF + QR, hash, sign), verify, revoke, audit, public key |
| DynamoDB | Events, certificates (looked up by ID or by hash) and the audit log |
| S3 | Private storage for issued PDFs |
| KMS | Asymmetric signing key (ECC_NIST_P256), used to sign and verify |
| SES | Emails each certificate to its holder |
| CloudTrail / CloudWatch | Record of every KMS signing call, plus logs and metrics |

## Repo layout

```
backend/      SAM template + Python Lambdas (Backend)
  src/certgen/  PDF + QR generator and SES mailer (Aditya)
frontend/     React + Vite app (Frontend)
sample-data/  made-up CSVs for demos
demo/         genuine / tampered / forged PDFs for the demo
scripts/      helper scripts (create issuer, preview cert, make tampered PDF)
docs/         diagram and scripts
PLAN.md       the team contract: API, tables, signing flow
```

## Running it

### Prerequisites
Node 22+, Python 3.12, AWS CLI v2, AWS SAM CLI, and an AWS profile `codequest` in `ap-south-1` (`aws login --profile codequest`).

### Backend (owner: Backend)
_TODO: build the reportlab layer, then `sam build` and `sam deploy`. List the stack outputs and how to create an issuer user._

```powershell
# placeholder: fill in as it's built
pip install --platform manylinux2014_x86_64 --only-binary=:all: --python-version 3.12 --implementation cp -t backend/layer/python reportlab
cd backend; sam build; sam deploy --profile codequest
```

### Frontend (owner: Frontend)
_TODO: copy `.env.example` to `.env.local`, then `npm install` and `npm run dev`. Add the Amplify Hosting setup._

### Certificate generator (owner: Aditya)
_TODO: preview a certificate locally with `python scripts/preview_cert.py`._

## Verify a signature yourself

_TODO: finalise once `/public-key` is live._

```bash
curl -s <api>/public-key | jq -r .pem > realpaper.pem
printf '%s' "<signedPayload from the verify page>" > payload.txt
echo "<signatureB64>" | base64 -d > sig.der
openssl dgst -sha256 -verify realpaper.pem -signature sig.der payload.txt   # Verified OK
```

## Security and privacy

- Only admin-created users in the `issuers` group can create records.
- Public APIs never return the holder's name or email, and the PDF is hashed in the browser.
- The S3 bucket is private, IAM is least-privilege per function, and only the issue function can sign.
- No secrets in the repo, and all data is made up.

## Built with

React (Vite), Python 3.12, reportlab, AWS SAM, aws-amplify (JS auth library). AI tools: Claude (planning and coding assistance).

## Team

| Name | Role |
|---|---|
| _TODO_ | Backend / AWS |
| _TODO_ | Frontend |
| Aditya | Certificate generator, email, demo, docs |

## Changelog

Add a line when you merge something that matters.

- 13 Dec, 12:35 IST: plan, README and CLAUDE.md added.
