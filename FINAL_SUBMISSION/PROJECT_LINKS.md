# IntentLock — Official Project Links & Verification Metadata

**Team:** Team Asterisk (`Amuna Raj`, `Chinmayi D A`, `Chethan P`)  
**Product:** IntentLock — *Predictive Requirement Intelligence & Scope Governance Platform*  
**Tagline:** *Understand Intent. Verify Evidence. Anticipate Risk. Protect Scope. Prove Delivery.*

---

## 1. Live Production Application
- **Primary Production URL:** https://intentlock-ebon.vercel.app
- **Platform:** Vercel (`Frontend: Vite Static SPA` + `Backend: Python 3.12 FastAPI ASGI Serverless`) + Neon PostgreSQL (`DATABASE_URL`)
- **Latest Verified Deployment ID:** `dpl_2QdpkTwNWGMg47U3NMvt9nVTnN6z` (`readyState: READY`, `deploymentProtection: []`)
- **Health Check Endpoint:** https://intentlock-ebon.vercel.app/api/health
- **Inference Status Endpoint:** https://intentlock-ebon.vercel.app/api/model-status
- **OAuth Providers Endpoint:** https://intentlock-ebon.vercel.app/api/email/providers

## 2. Source-Code Repository
- **GitHub Repository URL:** https://github.com/ChethanKumar485/INTENTLOCK
- **Default Branch:** `main`
- **Security Guarantee:** No `.env`, API keys, OAuth client secrets, or personal client emails are committed to version control (`.gitignore` & secret hygiene verified prior to submission).
- **Local Verification Note:** Local workspace changes completed for the Final Round will be synced cleanly to `main` once the user pushes or approves push (per explicit push discipline).

## 3. Production Feature Availability Matrix
| Capability | Live Production Status | Notes |
|---|---|---|
| Core 5-Stage Requirement Analyzer, Exports, 108 Templates | **Live & Verified** | Verified via browser on `https://intentlock-ebon.vercel.app/?view=analyzer` (`console_errors: []`, `http_errors: []`) |
| Google Gmail OAuth 2.0 (`gmail.readonly`), Inbox Sync & Clarification Emailing | **Live & Configured** | Live PostgreSQL + AES-256-GCM encryption + multi-session OAuth fix (`users_primary_email_key` resolved) |
| Client Sign-Off Portal (`?portal=<token>`), Immutable Baselines (`v1.0+`), Diff Ledger | **Live & Verified** | Zero extra external keys required; stored atomically in Neon PostgreSQL |
| Unified Intelligence Center (`IntentGraph`, `ConflictDNA`, `FailureLens`, `IntentTwin`, `ProofChain`) | **Live & Verified** | All 14 PostgreSQL tables active; pure-Python serverless execution |
| Hosted Open-Weights LLM Inference (`groq`/`together`/`huggingface`) | **Code Ready — Awaiting Env Keys** | Deterministic fallback active cleanly (`configuration_required` shown honestly until `LLM_PROVIDER` & `LLM_API_KEY` set) |
| Automated Gmail Pub/Sub & Microsoft Outlook OAuth/Webhooks | **Code Ready — External Console Setup Required** | Requires `GMAIL_PUBSUB_TOPIC`, `MICROSOFT_CLIENT_ID`/`SECRET`, `CRON_SECRET` cron trigger |
