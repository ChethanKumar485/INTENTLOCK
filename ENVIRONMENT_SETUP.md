# IntentLock — Environment Setup & Configuration Guide

All secrets remain strictly server-side (`backend/app/config.py`). Never prefix private secrets with `VITE_` or commit `.env` files to Git.

---

## 1. Local Quick Start

```powershell
# 1. Install lean backend dependencies (works both locally & on Vercel)
pip install -r requirements.txt

# 2. Configure local environment variables (optional overrides in .env)
copy .env.example .env

# 3. Start FastAPI backend on port 8000
cd backend
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload

# 4. In a second terminal, install & start Vite React frontend
cd frontend
npm install
npm run dev
```

Open **http://localhost:5173** in your browser. Wait for Vite proxy `/api/* -> http://127.0.0.1:8000`.

---

## 2. Environment Variables Reference

### Core Database & Encryption
| Variable | Default / Fallback | Required in Prod | Description |
|---|---|---|---|
| `DATABASE_URL` | Local SQLite (`intentlock_workspace.db` / `/tmp/intentlock.db`) | **Yes (PostgreSQL)** | Pooled PostgreSQL URL (`postgresql://...`, Neon/Supabase supported via `pg8000`). |
| `INTENTLOCK_ENCRYPTION_KEY` | Derived ephemeral/dev key locally | **Yes (32+ chars)** | AES-256-GCM symmetric master key encrypting OAuth tokens, synced email bodies, and ConflictDNA documents. |
| `INTENTLOCK_SESSION_SECRET` | Derived fallback | **Recommended** | HMAC key for workspace session cookie integrity. |
| `INTENTLOCK_CORS_ORIGINS` | Localhost + Vercel deployment URL | Optional | Comma-separated allowed CORS origins. |
| `INTENTLOCK_RATE_LIMIT_PER_MIN` | `60` | Optional | POST requests/min per IP stored in persistent `rate_limit_buckets`. |

### Local or Hosted Open-Weights AI & Embeddings (Optional — Deterministic Fallback Always Active When Unset)
| Variable | Default | Description |
|---|---|---|
| `OLLAMA_BASE_URL` | `http://127.0.0.1:11434` (local) / `""` (Vercel) | Local or self-hosted Ollama server endpoint. |
| `OLLAMA_MODEL` | `qwen2.5:7b` | Ollama model tag (`qwen2.5:7b` or `llama3.1:8b`). |
| `LLM_PROVIDER` | `""` (`ollama` / `groq` / `together` / `huggingface` / `openai_compatible`) | Select hosted open-weights inference backend. |
| `LLM_BASE_URL` | Provider default | OpenAI-compatible chat completions endpoint URL. |
| `LLM_API_KEY` | `""` | Server-side Bearer key (automatically redacted from error logs). |
| `LLM_MODEL` | `""` | e.g., `Qwen/Qwen2.5-7B-Instruct` or `llama-3.1-8b-instant`. |
| `LLM_TIMEOUT_MS` / `LLM_MAX_TOKENS` | `8000` / `1400` | Latency guard & token ceiling. |
| `EMBEDDING_PROVIDER` / `EMBEDDING_MODEL` / `EMBEDDING_API_KEY` | `""` | Optional hosted embedding model (e.g., `BAAI/bge-small-en-v1.5`). Falls back to deterministic `lexical-ngram-256`. |

### Email OAuth 2.0, Webhooks & Client Portal (Required Only for Live Inbox & Push Sync)
| Variable | Provider | Description |
|---|---|---|
| `GOOGLE_CLIENT_ID` & `GOOGLE_CLIENT_SECRET` | Google Cloud Console | OAuth 2.0 credentials requesting minimal `gmail.readonly` + `openid email profile`. |
| `GMAIL_PUBSUB_TOPIC` | Google Cloud Pub/Sub | Topic path `projects/<project>/topics/<topic>` for Gmail `users.watch`. |
| `GMAIL_WEBHOOK_VERIFICATION_TOKEN` / `GMAIL_WEBHOOK_AUDIENCE` | Google Cloud Pub/Sub | Authenticates incoming `POST /api/webhooks/gmail` push notifications. |
| `MICROSOFT_CLIENT_ID` & `MICROSOFT_CLIENT_SECRET` | Entra ID (Azure AD) | OAuth 2.0 credentials requesting `Mail.Read offline_access`. |
| `MS_WEBHOOK_CLIENT_STATE_SECRET` | Microsoft Graph | Secret digest verified in constant time via `POST /api/webhooks/microsoft`. |
| `WEBHOOK_BASE_URL` & `PORTAL_BASE_URL` | Deployment Origin | Canonical HTTPS origin (`https://your-app.vercel.app`) for webhook callbacks and client portal URLs. |
| `CRON_SECRET` | Vercel Cron | Bearer token authorizing `/api/webhooks/process-pending` & `/api/webhooks/renew-subscriptions`. |

### ProofChain GitHub Integration (Optional)
| Variable | Default | Description |
|---|---|---|
| `GITHUB_TOKEN` | `""` | Optional GitHub REST token used strictly when clicking **Link Repo & Verify Live** to increase rate limits (`api.github.com`). Leave empty for offline / public repo linkage without verification. |
