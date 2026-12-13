# Demo video script (product video, about 5 minutes)

Presenter: Aditya. Record at 1080p, browser zoom 110 %, phone mirrored or filmed from above.
Everything shown is made-up data. Hide the AWS account ID anywhere it appears.

## Before you hit record

- [ ] Signed out of the app, browser in a clean profile, bookmarks bar hidden, notifications off
- [ ] `sample-data/members.local.csv` ready (10 made-up rows + your SES-verified address)
- [ ] `demo/genuine.pdf`, `demo/tampered.pdf`, `demo/forged.pdf` on the desktop (see `demo/how-made.md`)
- [ ] Gmail open in a second tab on the verified inbox, the PDF editor open with a copy of a certificate
- [ ] Phone on mobile data, camera app ready, screen mirroring tested
- [ ] One certificate already revoked is **not** needed: we revoke live in scene 8
- [ ] **Never revoke `RP-YZSVHP9C`** (Ananya in the original HackFest event, the one in `demo/genuine.pdf`). A revoke can't be undone, and judges use that file after us. In scene 8, revoke someone from the event you create in scene 4.
- [ ] Backend redeployed with PR 17 + 18 (ownership check, throttles). Check that `demo/genuine.pdf` still shows Genuine on the live site before you start
- [ ] Name the new event so it's easy to spot (e.g. "HackFest 2026 Participation (video)"). There are already older HackFest events in the demo account

## Shot list

| # | Time | On screen | Say |
|---|---|---|---|
| 1 | 0:00–0:20 | A certificate open in a PDF editor. Change the name, save. Side by side with the original. | "This certificate took thirty seconds to fake. A recruiter can't tell which one is real, and neither can you. Real Paper fixes that." |
| 2 | 0:20–0:40 | Landing page. | "Real Paper lets a club or college office issue certificates that anyone can check in seconds, with a QR code or by dropping the PDF, without trusting a screenshot and without emailing anyone." |
| 3 | 0:40–1:00 | Sign in as the demo issuer. | "Issuers are added by an admin. There's no public sign-up, so only trusted issuers can create certificates, and each issuer only sees and controls their own events." |
| 4 | 1:00–2:00 | Create "HackFest 2026 Participation", 13 Dec 2026, KIIT Coding Club. Download the CSV template, upload `members.local.csv`, show the preview table, click Issue. Progress bar, issued list. | "I create the event and upload a spreadsheet of names. For each person Real Paper draws the PDF with a unique ID and QR code, takes its SHA-256 fingerprint, and has AWS KMS sign that fingerprint. The private key never leaves KMS." |
| 5 | 2:00–2:30 | Gmail tab: open the email, open the attached PDF, zoom to the QR and the ID in the footer. | "Every holder gets their certificate by email. The ID and QR are printed on it." |
| 6 | 2:30–3:15 | Phone: scan the QR. Verify page loads: green **Genuine**, event, date, issuer, initials "A. R.". Type "ananya rao" in the name box: "Name matches". | "A recruiter scans the QR. Genuine, issued by KIIT Coding Club on 13 December. We only show initials. If they want to check the name, they type what's printed and we answer yes or no, so nobody can fish for names." |
| 7 | 3:15–4:00 | Desktop `/verify`: drop `genuine.pdf`: Genuine. Drop `tampered.pdf`: red **Modified**. Drop `forged.pdf`: **Not found**. | "Now drop the file itself. It's hashed in your browser, and the file never leaves your device. The real one is genuine. The one where I changed the name has the same ID and the same QR, but its fingerprint doesn't match, so it's flagged as modified. And a convincing fake with a made-up ID simply isn't found." |
| 8 | 4:00–4:30 | Issuer dashboard, **the event from scene 4**: revoke one certificate (not Ananya's original `RP-YZSVHP9C`) with "Issued in error". Rescan it: amber **Revoked** with date and reason. Open the Audit tab. | "If a certificate was issued by mistake, the issuer revokes it with a reason. It's flagged instantly everywhere, and every issue and revoke is in the audit log." |
| 9 | 4:30–4:50 | `/public-key` in the browser, then a terminal: the `openssl dgst -verify` command prints `Verified OK`. | "You don't even have to trust us: the public key is published, and anyone can check our signature with openssl." |
| 10 | 4:50–5:10 | Architecture diagram (`docs/architecture.png`). | "It's fully serverless on AWS: Amplify, Cognito, API Gateway, Lambda, DynamoDB, S3, KMS, SES and CloudTrail. It costs about a dollar a month at rest. Privacy first: the file never leaves your device, and we show initials only. That's Real Paper." |

## AWS video outline (Yuvakshi presents, about 8 minutes)

1. Diagram (1 min): walk the issue path 1–6 and the verify path A–B.
2. Issue trace (3 min): Cognito token, API Gateway JWT authorizer config, IssueFn code (`certgen.render_certificate`, `hashlib.sha256`, `kms.sign`), the CloudTrail `Sign` event, the S3 object (private, SSE-S3), the DynamoDB item and audit row, the SES send in CloudWatch logs.
3. Verify trace (2 min): VerifyFn code path, the CloudTrail `Verify` event, the four statuses.
4. Security (1.5 min): IAM least privilege (only IssueFn has `kms:Sign`), S3 Block Public Access, issuers limited to their own events (another issuer's event is a 404), public routes throttled per route (a flood gets 429 from API Gateway), no PII in public responses or logs.
5. Cost (30 s): pay-per-request everywhere, KMS key about $1/month, nothing idle.

## Rehearsal checklist (run once end to end, timed)

1. Product video dry run with a stopwatch: aim for 5:00, hard stop at 10:00.
2. On a phone over mobile data: scan the QR on `genuine.pdf` → Genuine, and type the name → matches.
3. Drop all three demo PDFs on the live `/verify` page → Genuine, Modified, Not found.
4. Sign in as the judge account: the dashboard is empty. Issue one test certificate to an `@example.com` address → email shows "not sent (SES sandbox)", and the download works.
5. Open every submission link in a private window: repo, live URL, both videos (unlisted YouTube or Drive "anyone with the link").
6. Each person explains their own code to the others in 2 minutes (interview prep).
