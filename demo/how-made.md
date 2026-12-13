# Demo files: what they are and how they were made

All names, IDs and addresses here are made up.

| File | What it is | What /verify shows | Why |
|---|---|---|---|
| `genuine.pdf` | A certificate issued by the live app and downloaded with the **Download** button | **Real** (`GENUINE`) | Its SHA-256 matches the hash KMS signed at issue time |
| `tampered.pdf` | `genuine.pdf` with the holder's name changed, as a PDF editor would do it | **Edited** (`MODIFIED`), reason `FILE_HASH_MISMATCH` | The ID and QR are real, so the record is found, but the bytes no longer match the signed hash |
| `forged.pdf` | A convincing certificate made with our own layout, for an ID we never issued (`RP-ZXQW7HNM`) | **Not found** (`NOT_FOUND`) | No record and no signature exist for that ID or hash |

## The current set (13 Dec 2026)

- `genuine.pdf`: **RP-YZSVHP9C**, Ananya Rao, event *HackFest 2026 Participation* (KIIT Coding Club), issued on the live stack with the other 9 people in `sample-data/members.csv`. Its QR opens `https://main.d1jntmrrnxfr7s.amplifyapp.com/verify/RP-YZSVHP9C`.
- `tampered.pdf`: the same file with the name changed to Ankita Rao.
- `forged.pdf`: Kabir Malhotra, **RP-ZXQW7HNM** (never issued).

Checked against the live API: GENUINE (file checked), MODIFIED (`FILE_HASH_MISMATCH`), NOT_FOUND.

## How to make them (after the Amplify URL is final)

```powershell
$py = "C:\Users\KIIT\venvs\codequest\Scripts\python.exe"
# 1. Issue "Ananya Rao" from members.csv in the live app, click Download, save as demo\genuine.pdf
# 2. Tampered: swap the name in place, keeping the ID, QR and metadata
& $py scripts\make_tampered.py tampered --genuine demo\genuine.pdf --old-name "Ananya Rao" --new-name "Ankita Rao"
# 3. Forged: our layout, an ID that was never issued
& $py scripts\make_tampered.py forged --base-url https://<amplify-url>/verify
```

## How the tamper works

`make_tampered.py tampered` opens the genuine PDF, finds the name in the page's content stream,
replaces it, and re-centres it so the edit is invisible on screen. It saves the change as an
**incremental update**, which is how Acrobat and most editors save: the original bytes stay and the
edit is appended. The metadata, which holds the certificate ID in plain text, is untouched, so the
verify page still finds the ID automatically and then sees that the file's hash is wrong.

On screen the tampered file looks identical to the real one apart from the name. That is the point
of the demo: a human can't tell, the hash can.

## What to check before recording

- [ ] `genuine.pdf` shows **Real** when dropped on the live `/verify` page
- [ ] `tampered.pdf` shows **Edited**
- [ ] `forged.pdf` shows **Not found**
- [ ] Scanning the QR on `genuine.pdf` with a phone opens the right `/verify/RP-…` page
- [ ] A revoked certificate shows **Cancelled** with the date and reason
