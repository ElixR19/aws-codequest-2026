# Real Paper frontend

React + TypeScript (Vite) single-page app, hosted on Amplify Hosting. Setup and deploy steps are in the [root README](../README.md#frontend-owner-manish).

| Path | What it is |
|---|---|
| `src/pages/Landing.tsx` | Home page: what Real Paper is, quick certificate ID lookup |
| `src/pages/Verify.tsx` | Public verify page (`/verify`, `/verify/:certId`): QR deep links, PDF drop zone hashed in the browser, name check, technical details |
| `src/pages/Login.tsx` | Organiser sign-in with Cognito (SRP), including the first-login new-password step |
| `src/pages/Dashboard.tsx` | Organiser's events and the new-event form |
| `src/pages/EventDetail.tsx` | CSV upload with row checks, batched issuing with progress, certificates table (download, revoke, copy link), audit log |
| `src/lib/api.ts` | Client for the API in [PLAN.md §6](../PLAN.md); the ID token is sent only on `/issuer/*` calls |
| `src/lib/hash.ts` | SHA-256 in the browser and certificate ID extraction from PDF bytes |
| `src/lib/csv.ts` | CSV parsing and the same validation rules as the API |
| `src/lib/mocks.ts` | Example responses for offline work (`VITE_USE_MOCKS=true`) |

```powershell
copy .env.example .env.local   # VITE_API_URL, VITE_USER_POOL_ID, VITE_USER_POOL_CLIENT_ID, VITE_REGION
npm ci
npm run dev     # http://localhost:5173
npm run build   # type-check + production build in dist/
npm run lint    # oxlint
```
