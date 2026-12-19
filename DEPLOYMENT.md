# IntentLock — Vercel Production Deployment Guide

## 1. Production Architecture
IntentLock deploys as a unified **Vercel** project combining:
- **Static SPA Frontend (`frontend/dist`)**: React 18 + TypeScript + Vite + Tailwind CSS bundle with code-split lazy tabs (`React.lazy`) and static brand assets (`/logo-full.jpg`, `/logo-mark.png`, `/favicon.png`).
- **Python Serverless API (`api/index.py`)**: Wraps `backend/app/main.py` (FastAPI ASGI app) directly for Vercel's `@vercel/python` runtime using lean dependencies in root [requirements.txt](./requirements.txt) (`fastapi`, `pydantic`, `httpx`, `python-dotenv`).
- **Routing (`vercel.json`)**:
  - `/api/(.*)` → `/api/index.py` (never intercepted by SPA fallback)
  - `/((?!api/).*)` → `/index.html` (SPA refresh & deep-link support)

```mermaid
flowchart LR
    Browser["User Browser (HTTPS)"] --> CDN["Vercel Edge Network"]
    CDN -->|"Static Assets & SPA"| Dist["frontend/dist (Vite Build)"]
    CDN -->|"/api/* (Cache-Control: no-store)"| Fn["Vercel Python Function (api/index.py)"]
    Fn -->|"5-Stage Pipeline"| Core["backend/app/pipeline/*"]
    Fn -.->|"Optional OLLAMA_BASE_URL"| RemoteAI["Separately Hosted Ollama Server (Optional)"]
```

---

## 2. Frontend Deployment Configuration
- **Framework Preset**: `Vite`
- **Install Command**: `npm --prefix frontend install`
- **Build Command**: `npm --prefix frontend run build` (`tsc -b && vite build`)
- **Output Directory**: `frontend/dist`
- **Bundle Optimizations**: Vendor chunking (`react-vendor`, `icons-vendor`) in `frontend/vite.config.ts` and lazy-loaded secondary tabs (`BriefEditorTab`, `DeliverablesTab`, `QuestionnaireTab`, `ScopeShieldReadinessTab`, `AboutModal`).

---

## 3. Backend & AI/NLP Serverless Compatibility
1. **Why `api/index.py` + root `requirements.txt` Work on Vercel**:
   - Vercel Python Functions support ASGI (`app` in `api/index.py`) directly.
   - Root `requirements.txt` excludes `spacy` + `en_core_web_sm` (~300+ MB unpacked with `thinc`/`numpy`) so the serverless package stays lightweight and well under Vercel's **250 MB** unzipped function limit.
   - Stages 1–5 execute cleanly using `deterministic_pos_lexical_engine` with zero local file writes or persistent database dependencies.
2. **AI Inference (`Ollama`) Compatibility**:
   - Vercel Functions are stateless and ephemeral; they cannot run a persistent Ollama daemon or host 7B/8B model weights locally.
   - When `VERCEL=1` is detected and `OLLAMA_BASE_URL` is unset, `backend/app/config.py` sets `ollama_base_url = ""` (never probing `localhost` in production), avoiding timeout penalties and immediately activating **Deterministic Fallback Mode** (`mode: "deterministic_fallback"`), transparently labelled in the UI.
   - **Separately Hosted Inference Option**: You may host Ollama independently on a GPU/CPU VM, Cloud Run GPU, or private server over HTTPS, and configure `OLLAMA_BASE_URL` (and optional `OLLAMA_API_KEY`) in Vercel Environment Variables.
   - **Privacy & Cost Trade-off**: Hosted Ollama keeps client text off third-party commercial AI APIs (no per-token SaaS API fees; infrastructure cost depends on VM/GPU hosting, whereas Vercel Hobby with deterministic fallback costs \$0/month). No paid external AI APIs are used.

---

## 4. Environment Variables (Vercel Dashboard)

| Variable | Scope | Required | Description |
|---|---|---|---|
| `OLLAMA_BASE_URL` | Server (`api/index.py`) | Optional | Public HTTPS URL of separately hosted Ollama server. Leave empty for zero-cost deterministic mode. |
| `OLLAMA_API_KEY` | Server (Secret) | Optional | Bearer token if your remote Ollama reverse proxy enforces authentication. Never prefix with `VITE_`. |
| `OLLAMA_MODEL` | Server | Optional | Default `qwen2.5:7b` (or `llama3.1:8b`). |
| `OLLAMA_TIMEOUT_SECONDS` | Server | Optional | Default `8.0` to stay within Vercel's `10s` Hobby function timeout. |
| `LLM_PROVIDER` / `LLM_BASE_URL` / `LLM_API_KEY` / `LLM_MODEL` | Server (Secret) | Optional | Configure hosted open-weights inference (`groq`, `together`, `huggingface`, `openai_compatible`) with timeout (`LLM_TIMEOUT_MS=8000`) & max tokens (`LLM_MAX_TOKENS=1400`). |
| `EMBEDDING_PROVIDER` / `EMBEDDING_MODEL` / `EMBEDDING_API_KEY` | Server (Secret) | Optional | Remote lightweight embedding inference (`BAAI/bge-small-en-v1.5`). Falls back cleanly to deterministic pure-Python `lexical-ngram-256`. |
| `INTENTLOCK_MATCH_HIGH_THRESHOLD` / `_MEDIUM_THRESHOLD` | Server | Optional | Hybrid semantic matching thresholds (defaults `0.64` / `0.36`). |
| `GMAIL_PUBSUB_TOPIC` / `GMAIL_WEBHOOK_VERIFICATION_TOKEN` / `GMAIL_WEBHOOK_AUDIENCE` | Server (Secret) | For Gmail Push | Google Cloud Pub/Sub topic (`projects/<id>/topics/<name>`) + webhook authentication verification token/OIDC audience. |
| `MS_WEBHOOK_CLIENT_STATE_SECRET` | Server (Secret) | For Outlook Push | Secret string hashed & verified against incoming Microsoft Graph `clientState`. |
| `WEBHOOK_BASE_URL` / `PORTAL_BASE_URL` / `CRON_SECRET` | Server (Secret) | Production | Public HTTPS origin (`https://intentlock-ebon.vercel.app`) for Graph subscriptions, client portal links, and cron worker Bearer authentication. |
| `INTENTLOCK_RATE_LIMIT_PER_MIN` | Server | Optional | Default `60` POST requests/minute per IP backed by `rate_limit_buckets` in PostgreSQL/SQLite. |
| `INTENTLOCK_CORS_ORIGINS` | Server | Optional | Comma-separated origins; Vercel's `VERCEL_URL` and `VERCEL_PROJECT_PRODUCTION_URL` are auto-included. |
| `DATABASE_URL` | Server (Secret) | Recommended for Email Sync | PostgreSQL connection string (`postgresql://...`, powered by `pg8000`). Uses local ACID SQLite when unset (`/tmp/intentlock.db` on Vercel is ephemeral across cold starts). |
| `INTENTLOCK_ENCRYPTION_KEY` | Server (Secret) | Required in Prod for Email | 32-byte key / secret for AES-256-GCM encryption of OAuth tokens, synced email bodies, and ConflictDNA uploaded documents. |
| `GITHUB_TOKEN` | Server (Secret) | Optional (ProofChain) | Personal/App token used strictly when calling optional `POST /api/intelligence/projects/{id}/proofchain/github` with `verify_live: true`. |
| `INTENTLOCK_SESSION_SECRET` | Server (Secret) | Recommended | HMAC secret used to hash HttpOnly workspace sessions. |
| `GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_SECRET` | Server (Secret) | For Gmail OAuth | Google Cloud OAuth 2.0 Web Application credentials (`gmail.readonly` scope). |
| `MICROSOFT_CLIENT_ID` / `MICROSOFT_CLIENT_SECRET` | Server (Secret) | For Outlook OAuth | Microsoft Entra ID app credentials (`Mail.Read`, `offline_access` scopes). |
| `OAUTH_REDIRECT_BASE_URL` | Server | Optional | Override public callback origin (e.g. `https://intentlock-ebon.vercel.app`). |
| `VITE_API_BASE_URL` | Frontend Build | Optional | Leave empty for same-origin `/api/*` on Vercel; set only if hosting the backend externally (e.g. Render/Cloud Run). |

### Email API Console Configuration
1. **Google Cloud Console (Gmail)**:
   - Enable **Gmail API**.
   - Configure OAuth Consent Screen with read-only scope `https://www.googleapis.com/auth/gmail.readonly` (never request `gmail.send` or `gmail.modify`).
   - Create OAuth 2.0 Client ID (Web Application) with Authorized Redirect URIs:
     - Local: `http://localhost:5173/api/email/oauth/callback/google` (or `http://localhost:8000/api/email/oauth/callback/google`)
     - Vercel Production: `https://intentlock-ebon.vercel.app/api/email/oauth/callback/google`
2. **Microsoft Entra ID / Azure App Registration (Outlook / M365)**:
   - Register app supporting Personal + Organizational accounts (`MICROSOFT_TENANT_ID=common`).
   - Add Redirect URI (Web):
     - Local: `http://localhost:5173/api/email/oauth/callback/microsoft`
     - Vercel Production: `https://intentlock-ebon.vercel.app/api/email/oauth/callback/microsoft`
   - Under API Permissions -> Microsoft Graph -> Delegated: add `openid`, `profile`, `email`, `offline_access`, `Mail.Read`.
3. **Google Cloud Pub/Sub + Gmail Watch (Inbound Reply Webhooks)**:
   - Create a Pub/Sub Topic (e.g., `projects/<gcp-project-id>/topics/intentlock-gmail-push`) and grant `roles/pubsub.publisher` on that topic to Gmail's service account `gmail-api-push@system.gserviceaccount.com`.
   - Create a Push Subscription pointing to `https://intentlock-ebon.vercel.app/api/webhooks/gmail?token=<GMAIL_WEBHOOK_VERIFICATION_TOKEN>` (or enable OIDC authentication matching `GMAIL_WEBHOOK_AUDIENCE`).
   - Set `GMAIL_PUBSUB_TOPIC` and `GMAIL_WEBHOOK_VERIFICATION_TOKEN` (and/or `GMAIL_WEBHOOK_AUDIENCE`) in Vercel Environment Variables.
   - Click **Enable Push Watch** in IntentLock Email Sync (calls `POST /api/email/webhooks/gmail/register/{account_id}`); renew watches periodically before 7-day expiry via `POST /api/webhooks/renew-subscriptions` with `Authorization: Bearer <CRON_SECRET>`.
4. **Microsoft Graph Change Notifications (Outlook Inbound Webhooks)**:
   - Set `WEBHOOK_BASE_URL=https://intentlock-ebon.vercel.app` and a strong `MS_WEBHOOK_CLIENT_STATE_SECRET` in Vercel Environment Variables.
   - Click **Enable Push Watch** on an Outlook mailbox (`POST /api/email/webhooks/microsoft/subscribe/{account_id}`). Microsoft Graph calls `POST /api/webhooks/microsoft?validationToken=...` synchronously and receives plain-text echo confirmation.
   - Configure a Vercel Cron or external scheduler invoking `POST /api/webhooks/process-pending` and `POST /api/webhooks/renew-subscriptions` using `Authorization: Bearer <CRON_SECRET>`.

---

## 5. Security & Caching Protections
- `vercel.json` sets `Cache-Control: no-store, no-cache, must-revalidate, private` on all `/api/*` routes (also enforced by FastAPI middleware) so confidential client requests are never cached on shared edges.
- Security headers applied to all responses: `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`, `Permissions-Policy`.
- Prompt-injection patterns are isolated as untrusted data (`ingestion.py`), and pasted payloads are capped at `25,000` characters.

---

## 6. Build, Deploy & Redeploy Commands

### Local Verification
```powershell
cd frontend
npm install
npm run build
cd ..
python -m pytest backend/tests -v
```

### Vercel CLI Deployment
```powershell
npm install -g vercel
vercel login
vercel --prod
```

### GitHub-Connected Auto-Deployment
1. Push repository to GitHub (`git push origin main`).
2. Import repository in Vercel → Framework Preset: **Vite** → Root Directory: `./` → Deploy.
3. Every subsequent `git push` to `main` triggers an automatic production rebuild; PR branches get Preview URLs.

---

## 7. Known Limitations & Troubleshooting
- **Serverless Cold Starts**: First `/api/*` request after idle may take ~1–2s to warm the Python runtime; subsequent requests complete in <200ms.
- **In-Memory Rate Limiter Scope**: Sliding-window rate limiting runs per warm serverless container instance; for strict global throttling across regions, add Upstash Redis if scaling beyond hackathon traffic.
- **10s Hobby Timeout**: If connecting an external `OLLAMA_BASE_URL` on Vercel Hobby (`maxDuration: 10`), keep `OLLAMA_TIMEOUT_SECONDS=8.0` or deploy the API to Render/Cloud Run for slower CPU-only LLM inference.
- **Public Production URL Pattern**: `https://<your-vercel-app>.vercel.app` (Same-Origin API Base: `https://<your-vercel-app>.vercel.app/api`).
- **Ephemeral vs Durable DB on Vercel**: Without `DATABASE_URL` configured, Email Sync falls back to ephemeral `/tmp/intentlock.db` (resetting across cold starts). Provision Neon/Supabase PostgreSQL in Vercel Environment Variables (`DATABASE_URL` + `INTENTLOCK_ENCRYPTION_KEY`) and OAuth Client IDs/Secrets before connecting production mailboxes.
