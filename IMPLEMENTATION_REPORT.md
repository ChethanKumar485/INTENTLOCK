# IntentLock — Production Upgrade Implementation Report

**Project:** IntentLock (by Team Asterisk)  
**Scope:** Improvement 1 (Hosted Open-Weights LLM & Hybrid Semantic Thread Matching), Improvement 2 (Inbound Client Reply Webhooks & Evidence Reconciliation), Improvement 3 (Client Sign-Off Portal & Versioned Scope Change Diff Ledger)  
**Stage 4 Integrity Guarantee:** Verified via `git diff -- backend/app/pipeline/verification_gate.py` (0 lines changed — Stage 4 Evidence-Locked Verification Gate preserved strictly unchanged).

---

## 1. Status Classification Matrix

| Capability | Classification | Notes / External Requirements |
|---|---|---|
| Configurable Hosted LLM Provider (`groq`, `together`, `huggingface`, `openai_compatible`, `ollama`) | **Implemented and Verified** (`Implemented — External Configuration Required` for live remote provider) | Tested end-to-end with `httpx.MockTransport` (structured JSON validation, secret redaction, timeout/JSON error fallback). Live hosted calls require `LLM_PROVIDER`, `LLM_API_KEY`, and `LLM_MODEL` in Vercel. |
| Remote Embedding Client & Deterministic Lexical Fallback (`embeddings.py`, `email_embeddings`) | **Implemented and Verified** (`Implemented — External Configuration Required` for hosted embeddings) | Pure-Python cosine similarity + `lexical-ngram-256` works with zero heavy ML binaries on Vercel. Set `EMBEDDING_PROVIDER`, `EMBEDDING_API_KEY`, `EMBEDDING_MODEL` for remote `BAAI/bge-small-en-v1.5`. |
| Hybrid Email-to-Project Matcher (`matcher.py` + `project_matching_records` + UI Confirm/Reject/Assign) | **Implemented and Verified** | Combines `thread_id`, `In-Reply-To`/`References` headers, `sender_email`, project ID/name, subject tokens, terminology overlap, and embeddings; enforces anti-solo-embedding corroboration and cross-tenant isolation. |
| Gmail Pub/Sub Push Webhook & History Sync (`POST /api/webhooks/gmail`, `register_gmail_watch`, `fetch_gmail_history_messages`) | **Implemented and Verified** (`Implemented — External Configuration Required` for live GCP Pub/Sub) | Token/OIDC auth, idempotent `webhook_events` + `processing_jobs` queueing, History API fetch, and `404` expired-history batch recovery tested via `MockTransport`. Live GCP requires `GMAIL_PUBSUB_TOPIC` & Pub/Sub IAM setup. |
| Microsoft Graph Mail Webhook (`POST /api/webhooks/microsoft`, `register_microsoft_subscription`, renewal) | **Implemented and Verified** (`Implemented — External Configuration Required` for live tenant webhook) | `validationToken` handshake, constant-time `clientState` hash validation, dead-letter retry, and `reauthorizationRequired` renewal tested. Live tenant requires `WEBHOOK_BASE_URL` & `MS_WEBHOOK_CLIENT_STATE_SECRET`. |
| Client Clarification Evidence Reconciliation & Contradiction Center (`reconciler.py`) | **Implemented and Verified** | Maps replies to open/awaiting/verified/partial/contradicted statuses via untouched Stage 4 gate, preserves both quotes on contradictions without overwriting baselines, and recalculates dynamic Readiness Score + history. |
| Client Sign-Off Portal (`ClientPortalPage.tsx`, `POST /api/portal/{token}/*`) | **Implemented and Verified** | Isolated `?portal=<token>` UI, hashed DB tokens (`client_access_tokens`), expiry/revocation, optional 6-digit OTP verification, Scope Shield clause approvals, direct clarifications, blocking-item enforcement (`409 Conflict`). |
| Immutable Versioned Baselines & Scope Change Diff Ledger (`brief_versions`, `scope_change_requests`, `portal_versioning.py`, `VersionDiffLedgerView.tsx`) | **Implemented and Verified** | Canonical SHA-256 baseline snapshots (`v1.0`, `v1.1`), write-once `409 Conflict` guard against `PUT`/`DELETE`, requirement-level `Added`/`Removed`/`Modified`/`Unchanged` diff with accessible non-color badges, impact estimate notice, and full SCR lifecycle. |
| Distributed DB Rate Limiting (`rate_limit_buckets`) | **Implemented and Verified** | Replaces pure in-memory per-instance limits with PostgreSQL/SQLite bucket persistence when DB is reachable. |

---

## 2. Architecture & File Changes Summary

### Backend Modules Created / Updated
- `backend/app/config.py`: Added runtime resolvers `resolve_llm_config()`, `resolve_embedding_config()`, hosted provider base URLs (`together`, `groq`, `huggingface`), webhook/portal/cron/threshold settings, and `resolved_public_base_url`.
- `backend/app/db/schema.py`: Added 14 backward-compatible tables (`ai_inference_logs`, `email_embeddings`, `project_matching_records`, `webhook_subscriptions`, `webhook_events`, `processing_jobs`, `evidence_reconciliation_records`, `readiness_history`, `client_access_tokens`, `clause_approvals`, `client_portal_responses`, `brief_versions`, `scope_change_requests`, `rate_limit_buckets`) plus non-destructive `_ensure_column` migrations on `synced_emails`, `projects`, and `email_accounts`.
- `backend/app/db/repo_extensions.py` & `backend/app/db/repository.py`: Extended `WorkspaceRepository` cleanly with `WorkspaceExtensionsMixin` covering distributed rate limits, AI logs, vector cache, match decisions (`confirm`, `reject_match`, `assign_existing`, `create_new`), webhook idempotency/dead-letter recovery, reconciliation persistence, portal tokens/OTP/clauses, immutable baselines, and SCR lifecycle transitions.
- `backend/app/pipeline/llm_extractor.py` & `backend/app/pipeline/brief_generator.py`: Added OpenAI-compatible hosted LLM extraction with timeout, exponential backoff, secret redaction, strict JSON schema validation, and honest `provider_state` reporting while preserving `ollama` paths and Stage 4 verification untouched.
- `backend/app/email/embeddings.py` & `backend/app/email/matcher.py`: Pure-Python remote embedding client (`lexical-ngram-256` fallback) and hybrid multi-signal matcher with corroboration guardrails.
- `backend/app/email/providers.py`: Extracted RFC `In-Reply-To` & `References` headers and added Gmail `users.watch`, Gmail `history.list`, and Microsoft Graph subscription create/renew/single-fetch APIs.
- `backend/app/email/reconciler.py`: Evidence reconciliation service validating candidate answers via Stage 4 `verification_gate.py`, flagging partial hedges and timeline/budget/architecture contradictions without overwriting prior evidence, and logging dynamic Readiness history.
- `backend/app/email/webhooks.py`: Pub/Sub OIDC/token verification, MS Graph handshake & `clientState` validation, idempotent event queueing, durable retry worker, and expiring subscription renewal.
- `backend/app/portal_versioning.py` & `backend/app/routes_portal.py`: Client portal state isolation, OTP challenge flow, formal sign-off blocker validation, SHA-256 immutable snapshots, requirement-level diff comparison engine, structured impact estimator, and change request REST APIs.
- `backend/app/routes_email.py` & `backend/app/main.py`: Mounted `portal_router`, added webhook/reconciliation routes, updated `GET /api/model-status`, and wired DB-backed distributed rate limiting.

### Frontend Components Created / Updated
- `frontend/src/types.ts`: Added TypeScript interfaces for hosted AI states, hybrid matching signals, webhook status/events, reconciliation timeline, portal views, immutable versions, diff items, and change requests.
- `frontend/src/components/ClientPortalPage.tsx`: Dedicated client-facing portal rendered strictly at `?portal=<token>` without exposing internal workspace data.
- `frontend/src/components/VersionDiffLedgerView.tsx`: Owner workspace controls for generating/revoking scoped portal links, viewing immutable SHA-256 baselines, side-by-side color + badge diff ledger, engineering impact estimates, Scope Change Request transitions, and evidence reconciliation/readiness timeline.
- `frontend/src/components/EmailProjectReviewPanel.tsx` & `frontend/src/components/EmailIntegrationView.tsx`: Added AI engine status badge, Semantic Matching explanation/signal pills + `Confirm Match` / `Reject Match` / `Assign Manually`, live inbound webhook queue strip + `Enable Push Watch` / `Process Pending Events` / `Retry Failed Event`, and embedded `VersionDiffLedgerView` in Synchronized Projects.
- `frontend/src/components/AppSidebar.tsx` & `frontend/src/App.tsx`: Updated AI engine state badges and wired `?portal=<token>` isolated routing.

---

## 3. Automated Verification Results

Executed cleanly after final code edits:
- **Backend Test Suite (`python -m pytest backend/tests -v`)**: **37 passed, 0 failed** (`40.06s`), covering:
  - Baseline 5-stage pipeline (`test_pipeline_unit.py`, `test_api_integration.py`, `test_benchmark_eval.py`)
  - OAuth/PKCE, AES-256-GCM & sync reliability (`test_email_integration.py`)
  - Hosted open-weights inference & hybrid semantic matching (`test_hosted_llm_and_matching.py`)
  - Inbound webhooks & evidence reconciliation (`test_webhooks_and_reconciliation.py`)
  - Client Sign-Off Portal, immutable baselines & diff ledger (`test_portal_and_versioning.py`)
  - **Predictive Intelligence Center (`test_predictive_intelligence.py` — 4 tests)**: IntentGraph DFS cycle detection & prerequisite discovery, ConflictDNA INR/lakh/USD/duration/date normalization + `.docx`/scanned PDF/binary/injection guards, FailureLens deterministic risk scoring & `evidence_ref` mitigation gating, IntentTwin three-point PERT/CPM scheduling + missing `hourly_rate` honesty, ProofChain zero-denominator `"Not Applicable"`, `"Not Executed"` default initialization, `409 Conflict` acceptance block, and full 18-step Indian E-Commerce Scenario (`₹50,000`, `30 days`).
- **Frontend Production Build (`npm --prefix frontend run build`)**: **`tsc -b && vite build` passed with 0 errors** (`1604 modules transformed`, `✓ built in 15.59s`), producing code-split bundle `frontend/dist/assets/IntelligenceCenterView-D7NIHA_D.js` (`68.72 kB`, `gzip: 15.65 kB`).
- **Stage 4 Immutability Audit (`git diff -- backend/app/pipeline/verification_gate.py`)**: **Empty diff (untouched)**.

---

## 4. Predictive Intelligence Upgrade Status Classification (5 New Modules)

| Module | Classification | Implementation & Verification Notes |
|---|---|---|
| **IntentGraph** (`intent_graph.py`, `IntentGraphPanel.tsx`) | **Implemented and Verified** (`External Config Optional` for optional hosted AI expansion) | Hybrid domain pattern discovery + optional LLM suggestions (`verification_status = "suggested"`), 3-color DFS circular dependency detection, BFS reachability chains, interactive SVG graph + accessible table, Approve/Reject/Convert-to-Question APIs. |
| **ConflictDNA** (`conflict_dna.py`, `ConflictDnaPanel.tsx`) | **Implemented and Verified** | Pure-Python OOXML `.docx` ZIP+XML parser, `.txt`/`.md`/`.pdf` stream + scanned-PDF OCR notice, malware PE/ELF/NUL rejection, AES-256-GCM storage, INR (`₹`/lakh/cr)/USD/EUR & duration/date normalization, `AUTHORITY_LEVELS` precedence, side-by-side resolution preserving both quotes + Draft SCR option. |
| **FailureLens** (`failure_lens.py`, `FailureLensPanel.tsx`) | **Implemented and Verified** | Deterministic `0–100` Risk Score strictly isolated from Readiness Score, assessment confidence & missing-input flags, 4-pillar risk heatmap, `evidence_ref`-enforced mitigation (`HTTP 400` if omitted), residual risk acceptance, and risk assessment history. |
| **IntentTwin** (`intent_twin.py`, `IntentTwinPanel.tsx`) | **Implemented and Verified** | Isolated snapshot + three-point PERT `(O+4M+P)/6` + CPM forward/backward pass slack, broken-prerequisite conflict detection, explicit assumption disclosure (zero fabricated salaries), Baseline vs Scenario comparison, and Draft SCR conversion preserving approved baselines. |
| **ProofChain** (`proof_chain.py`, `ProofChainPanel.tsx`) | **Implemented and Verified** (`External Config Optional` for optional live GitHub API verification) | Generates Tasks, Given-When-Then criteria, and `'Not Executed'` tests; 7 numerator/denominator metrics returning `'Not Applicable'` on `0` denominator; `HTTP 409` block on `Accepted` without passing test + evidence; `'Corrections Requested'` with new scope spawns Draft SCR; optional GitHub link (`GITHUB_TOKEN` optional). |
