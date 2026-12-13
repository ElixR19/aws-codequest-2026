# Demo files: what they are and how they were made

All names, IDs and addresses here are made up.

| File | What it is | What /verify shows | Why |
|---|---|---|---|
| `genuine.pdf` | A certificate issued by the live app and downloaded with the **Download** button | **Genuine** (green) | Its SHA-256 matches the hash KMS signed at issue time |
| `tampered.pdf` | `genuine.pdf` with the holder's name changed, as a PDF editor would do it | **Modified** (red), reason `FILE_HASH_MISMATCH` | The ID and QR are real, so the record is found, but the bytes no longer match the signed hash |
| `forged.pdf` | A convincing certificate made with our own layout, for an ID we never issued (`RP-ZXQW7HNM`) | **Not found** (grey) | No record and no signature exist for that ID or hash |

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

- [ ] `genuine.pdf` shows **Genuine** when dropped on the live `/verify` page
- [ ] `tampered.pdf` shows **Modified**
- [ ] `forged.pdf` shows **Not found**
- [ ] Scanning the QR on `genuine.pdf` with a phone opens the right `/verify/RP-…` page
- [ ] A revoked certificate shows **Revoked** with the date and reason
