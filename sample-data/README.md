# Sample data (all made up)

| File | Use |
|---|---|
| `members.csv` | 10 clean rows (`name,email`, all `@example.com`). Upload it in the demo to issue 10 certificates. |
| `members-with-errors.csv` | 6 rows, 3 of them invalid (a 1-letter name, a broken email, a name with digits), to show the "failed rows" list. |
| `events.json` | 2 events in the exact `POST /issuer/events` body shape (PLAN §6). |

`@example.com` addresses can't receive mail, so their certificates are issued with
`emailStatus: FAILED` (shown as "Not emailed"), which is expected while SES is in sandbox mode.

## Live email rows (not committed)

To show a real email arriving, copy `members.csv` to `members.local.csv` and add rows with team
members' own SES-verified addresses. `*.local.csv` is gitignored, so real addresses never reach the
public repo.

```powershell
Copy-Item sample-data\members.csv sample-data\members.local.csv
Add-Content sample-data\members.local.csv "Your Name,your.verified.address@gmail.com"
```
