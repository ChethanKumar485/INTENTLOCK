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

## 5. Hosted Inference, Webhooks & Client Portal Hardening
- **Server-Side Inference Keys & Redaction**: `LLM_API_KEY` and `EMBEDDING_API_KEY` are read solely on the server (`config.py`), never prefixed with `VITE_`, and redacted (`_redact_secret_text`) from any fallback/error diagnostics.
- **Untouched Stage 4 Verification Gate**: `backend/app/pipeline/verification_gate.py` remains the sole authority able to mark any requirement or clarification answer as Confirmed/Verified; hosted LLMs cannot bypass substring, offset, or negation checks.
- **Webhook Spoofing & Replay Protection**:
  - `POST /api/webhooks/gmail` authenticates Google Cloud Pub/Sub push delivery (`Authorization` OIDC tokeninfo audience/service-account validation and/or shared verification token) and deduplicates via `(provider, idempotency_key)` unique constraints.
  - `POST /api/webhooks/microsoft` verifies per-subscription SHA-256 `clientState` digests in constant time (`secrets.compare_digest`).
  - `POST /api/webhooks/process-pending` & `/renew-subscriptions` enforce `CRON_SECRET` Bearer verification or authenticated owner session.
- **Distributed Rate Limiting**: `main.py` enforces persistent PostgreSQL/SQLite sliding-window buckets (`rate_limit_buckets`) shared across serverless instances.
- **Scoped Client Sign-Off Portal Isolation**:
  - Client portal URLs carry high-entropy cryptographic tokens stored strictly as SHA-256 digests (`client_access_tokens.token_hash`), supporting expiration, instant owner revocation, optional 6-digit OTP verification before formal approvals, `Referrer-Policy: no-referrer`, and `Cache-Control: no-store`.
  - Portal views strip internal developer notes, audit histories, prompt-injection details, OAuth credentials, and cross-tenant data.
- **Immutable Baselines**: Approved `brief_versions` snapshots store a canonical `document_sha256` and block `PUT`/`DELETE` mutations (`409 Conflict`), forcing post-approval scope updates through versioned `scope_change_requests`.

---

## 6. Predictive Intelligence Center Hardening
- **Upload Validation & Malware Binary Blocking (`conflict_dna.py`)**: Enforces a `2 MB` size limit, rejects PE (`MZ`) / ELF (`\x7fELF`) executables and binary NUL-byte payloads disguised as plain text (`HTTP 400`), safely parses OOXML ZIP archives (`word/document.xml`) without executing macros, gracefully flags scanned PDFs (`needs_ocr_or_manual = True`), encrypts stored document text using AES-256-GCM (`sanitized_text_enc`), and runs Stage 1 prompt-injection scanning on extracted document paragraphs.
- **No Auto-Confirmed AI Suggestions (`intent_graph.py`)**: Suggested prerequisites and edges retain `verification_status = "suggested"` and `review_status = "pending_review"`, never polluting confirmed requirements or approved baselines.
- **Evidence-Gated Risk Mitigation & Delivery Acceptance (`failure_lens.py`, `proof_chain.py`)**:
  - Marking a FailureLens risk factor `resolved_with_evidence` without an `evidence_ref` is rejected (`HTTP 400`).
  - Marking a ProofChain requirement `Accepted` without at least one passing test (`execution_status = "Passed"`) and verified delivery evidence is blocked (`HTTP 409 Conflict`).
  - Linked GitHub commits/PRs remain informational only and never count automatically as delivery verification proof.
- **Isolated Simulation Sandboxes (`intent_twin.py`)**: Scenarios run strictly inside isolated snapshots; promoting a scenario spawns only a `Draft` Scope Change Request requiring normal developer/client review before updating any baseline.
- **Zero-Denominator Honesty**: ProofChain metrics return `"Not Applicable"` (`percentage = None`) when denominators equal zero—preventing false `100%` completion reporting.
