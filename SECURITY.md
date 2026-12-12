# BriefReady Security & Privacy Design

## 1. Privacy-First Stateless Architecture
- **No Persistent Server Database**: Pasted client emails, messages, and generated briefs are processed strictly in memory per request and discarded immediately after the HTTP response.
- **Zero Client-Message Logging**: `backend/app/main.py` logs only error type names on unexpected failures and never logs `raw_text` or generated outputs.
- **No External Integrations or Telemetry**: Zero Slack, Jira, CRM, analytics SDKs, or paid external LLM APIs are used.
- **Opt-In Browser Persistence**: Browser `localStorage` draft saving is disabled by default (`persistLocal = false`), clearly disclosed in the UI, and wiped immediately by the **Clear** button.

## 2. Untrusted Input & Prompt-Injection Isolation
- All pasted client messages are treated as untrusted data.
- **Stage 1 Prompt-Injection Scanner (`ingestion.py`)**: Detects instruction-override patterns (`ignore previous instructions`, `reveal system prompt`, `mark all confirmed`, `[SYSTEM]`, `<|im_start|>`) and surfaces `InjectionAlert` warnings in the UI.
- **Delimiter Isolation**: When local Ollama is active, `raw_text` is wrapped inside `<client_message>...</client_message>` with an explicit system-level constraint forbidding instruction execution.
- **Stage 4 Deterministic Gate**: Even if an LLM were tricked by an adversarial client message into emitting fabricated slots or marking everything confirmed, Stage 4 independently verifies exact verbatim substrings, offsets, non-negation, and zero ungrounded numbers/technologies.

## 3. Web & API Hardening
- **XSS Protection**: React JSX text escaping renders all untrusted client spans safely without `dangerouslySetInnerHTML`.
- **Payload & Input Validation**: Pydantic v2 enforces `1 <= len(raw_text) <= 25000`, and HTTP middleware rejects oversized bodies (`413`).
- **Strict CORS**: Configured via `INTENTLOCK_CORS_ORIGINS` allowing explicit origins and `GET`/`POST`/`DELETE`/`OPTIONS` with HttpOnly credentials.
- **Timeouts**: Outbound Ollama probes and email API requests use strict timeouts, exponential backoff retries, and `429 Retry-After` handling.

## 4. Email OAuth, Token Encryption & Multi-User Isolation
- **Read-Only Minimal Scopes**: Google OAuth requests only `openid email profile https://www.googleapis.com/auth/gmail.readonly`; Microsoft OAuth requests only `openid profile email offline_access Mail.Read`. No send/reply/delete permissions are requested.
- **Zero Password Storage**: Authenticates solely via OAuth 2.0 Authorization Code flow with PKCE (`S256`) and single-use CSRF `state`.
- **AES-256-GCM Encryption at Rest**: OAuth `access_token`, `refresh_token`, and relevant email bodies are encrypted using AES-256-GCM (`INTENTLOCK_ENCRYPTION_KEY`) before database persistence and never returned to clients.
- **Strict User Isolation**: `intentlock_session` (`HttpOnly`, `SameSite=Lax`, `Secure` in production, stored SHA-256 hashed in `user_sessions`) scopes every query (`WHERE user_id = ?`).
- **HTML & Prompt-Injection Defense**: `sanitize_email_content()` strips `<script>`, `<style>`, `<iframe>`, comments, zero-width overrides, and hidden elements (`display:none`, `font-size:0`), while Stage 1 treats all email & attachment text strictly as untrusted data.
- **No Unnecessary Personal Data**: Promotions, newsletters, and irrelevant emails are pre-filtered and recorded only as deduplication metadata stubs without retaining body text.
- **Right to Erasure**: `DELETE /api/email/accounts/{account_id}` revokes provider tokens and cascade-deletes all synced emails, threads, and job records for that mailbox.
