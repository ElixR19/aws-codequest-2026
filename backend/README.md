# Real Paper backend (SAM)

Everything here follows `PLAN.md` (routes §6, tables §4, signing §5). Run all commands in **PowerShell from the `backend\` folder** unless a step says otherwise.

## What's in here

| Path | What it does |
|---|---|
| `template.yaml` | All AWS resources: 3 DynamoDB tables, private S3 bucket, KMS signing key + alias, Cognito pool + `issuers` group, HTTP API with JWT authorizer, 7 Lambdas, reportlab layer |
| `samconfig.toml` | Deploy settings (stack `realpaper`, ap-south-1, profile `codequest`) and the 3 parameters |
| `src/common/` | Shared helpers: JSON responses and errors, issuer check, IDs, KMS sign/verify, name normalising, audit writer |
| `src/handlers/` | One file per Lambda. Each has a `handler` that picks the function by route (e.g. `"POST /verify"`) |
| `src/certgen/` | **Temporary stub**. Aditya replaces it with the real PDF + email code (same function names) |
| `layer/` | reportlab, built with Linux wheels (step 3) |
| `tests/test_flow.py` | Full flow against fake AWS (moto): issue, verify all 4 statuses, revoke, audit, offline signature check |

Lambda → routes: **EventsFn** `GET/POST /issuer/events` · **IssueFn** `POST /issuer/events/{eventId}/certificates` · **CertificatesFn** list + download · **RevokeFn** · **AuditFn** · **VerifyFn** `GET /verify/{certId}`, `POST /verify`, `POST /verify/{certId}/name-check` · **PublicKeyFn** `GET /public-key`.

Only IssueFn can `kms:Sign`, only VerifyFn can `kms:Verify`, only PublicKeyFn can `kms:GetPublicKey`.

## 1. Sign in

```powershell
aws login --profile codequest
aws sts get-caller-identity --profile codequest     # should show your IAM user, not root
```
If SAM later says it can't find credentials, run this in the same window:
```powershell
aws configure export-credentials --profile codequest --format powershell | Invoke-Expression
```

## 2. Prove KMS signing works (2 minutes, do this first)

From the **repo root**:
```powershell
.\scripts\kms-smoke-test.ps1
```
You want to see `SignatureValid = True`. It deletes its own test key (7-day wait, costs nothing meaningful). If PowerShell refuses to run scripts: `Set-ExecutionPolicy -Scope Process Bypass`.

## 3. Build the reportlab layer (Linux wheels)

```powershell
python -m pip install --platform manylinux2014_x86_64 --only-binary=:all: --python-version 3.12 --implementation cp -t layer/python reportlab
```
This fills `layer\python\` (gitignored). Lambda runs Linux, so we must not ship Windows Pillow.

## 4. Build and deploy

```powershell
sam validate --lint
sam build
sam deploy
```
The first deploy takes about 3 to 5 minutes. At the end SAM prints **Outputs**. Send these to the frontend teammate:

| Output | Frontend env var |
|---|---|
| `ApiUrl` | `VITE_API_URL` |
| `UserPoolId` | `VITE_USER_POOL_ID` |
| `UserPoolClientId` | `VITE_USER_POOL_CLIENT_ID` |

To see them again: `sam list stack-outputs --stack-name realpaper --profile codequest --region ap-south-1`

## 5. Create the demo issuer

From the repo root:
```powershell
.\scripts\create-issuer.ps1 -Email demo-issuer@example.com
```
It asks for the password (hidden). Put that password **only** in the submission form, never in the repo.

## 6. Smoke-test the API

```powershell
$api = "<ApiUrl from step 4>"
irm "$api/public-key"                                   # public, should return a PEM
irm "$api/verify/RP-AAAAAAAA"                            # public, should say NOT_FOUND
irm "$api/issuer/events"                                 # no token -> 401 (good)

$env:TOKEN = ..\scripts\get-token.ps1 -Email demo-issuer@example.com
$h = @{ Authorization = "Bearer $env:TOKEN" }
$ev = irm "$api/issuer/events" -Method Post -Headers $h -ContentType "application/json" `
  -Body '{"name":"HackFest 2026 Participation","date":"2026-12-13","issuerOrg":"KIIT Coding Club","description":"For participating in the 12-hour hackathon"}'
$eid = $ev.event.eventId
$res = irm "$api/issuer/events/$eid/certificates" -Method Post -Headers $h -ContentType "application/json" `
  -Body '{"recipients":[{"name":"Ananya Rao","email":"ananya.rao@example.com"}],"sendEmail":false}'
$res.issued
$cid = $res.issued[0].certId
irm "$api/verify/$cid"                                   # status GENUINE
(irm "$api/issuer/certificates/$cid/download" -Headers $h).url   # open in a browser to see the PDF
```

## 7. When the Amplify URL exists (by 1:30)

QR codes bake in `VerifyBaseUrl`, so set it **before** issuing demo certificates. Edit the `parameter_overrides` line in `samconfig.toml`:
```toml
parameter_overrides = "SesFrom=\"realpaper.demo@gmail.com\" VerifyBaseUrl=\"https://main.dXXXX.amplifyapp.com/verify\" AllowedOrigin=\"https://main.dXXXX.amplifyapp.com\""
```
then `sam build; sam deploy`. `SesFrom` must be verified in SES (ap-south-1). Leave it out and emails show `SKIPPED`.

## 8. When Aditya's certgen arrives

Replace the files in `src\certgen\` with his, keep the function names, then `sam build; sam deploy`.

## Run the tests locally (optional)

```powershell
python -m pip install pytest "moto[all]" boto3 reportlab cryptography
python -m pytest -q tests
```

## Small additions to the plan (tell the team)

- The Cognito app client also allows `ALLOW_USER_PASSWORD_AUTH`, only so `scripts/get-token.ps1` can fetch a token for testing. The frontend still uses SRP.
- `emailStatus` is briefly `PENDING` inside IssueFn while the email sends; the API only ever returns `SENT`, `FAILED` or `SKIPPED`.
- One Lambda per handler file (7 functions) instead of one per route, with handler `handlers.<file>.handler`.
