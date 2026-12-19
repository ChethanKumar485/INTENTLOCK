# BriefReady API Documentation

Base URL (local dev): `http://127.0.0.1:8000`

## Endpoints

### 1. `GET /api/health`
Returns service liveness and stateless privacy guarantees.
- **200 Response**:
```json
{
  "status": "ok",
  "service": "BriefReady",
  "team": "Team Asterisk",
  "stateless": true,
  "persistent_db": false,
  "max_input_chars": 25000
}
```

### 2. `GET /api/model-status`
Probes local Ollama (`OLLAMA_BASE_URL/api/tags`) and NLP engine availability.
- **200 Response**: Reports `ollama.available`, `active_model`, `nlp_engine` (`spacy_en_core_web_sm` or `deterministic_pos_lexical_engine`), and `default_inference_mode`.

### 3. `POST /api/analyze`
Executes the complete 5-stage Hybrid Requirement Intelligence Engine.
- **Request Body**:
```json
{
  "raw_text": "Build a modern website quickly for my bakery.",
  "prefer_llm": true,
  "thresholds": {
    "not_ready_max": 39,
    "clarification_required_max": 69,
    "nearly_ready_max": 89
  }
}
```
- **Responses**:
  - `200 OK`: `AnalysisResponse` containing `inference`, `ingested`, `ambiguity_findings`, `ontology_assessments`, `verification_audit`, `confirmed_requirements`, `unclear_requirements`, `missing_requirements`, `contradictions`, `deliverables`, `questions`, `scope_shield`, `readiness`, `brief`, and `risk_indicators`.
  - `400 Bad Request`: Empty/whitespace input.
  - `413 Payload Too Large`: Request body exceeds payload limit.
  - `422 Unprocessable Entity`: Schema validation error (`raw_text > 25,000` chars).

### 4. `POST /api/validate`
Runs Stage 4 Evidence-Locked Verification Gate directly on candidate requirements.
- **Request Body**: `{ "raw_text": "...", "candidates": [CandidateRequirement] }`
- **200 Response**: `{ "confirmed": [...], "unclear": [...], "audit": [...], "rejected_count": int }`

### 5. `POST /api/clarify`
Recalculates brief and readiness after client answers are recorded, preserving `raw_text` immutably and recording answers as `Client Clarification` provenance.
- **Request Body**: `{ "raw_text": "...", "clarifications": [{ "question_id": "Q-001", "linked_slot": "budget", "question": "...", "answer": "$3,500" }], "prefer_llm": false }`
- **200 Response**: Updated `AnalysisResponse`.

### 6. `POST /api/readiness`
Computes Scope Readiness Score directly from aggregate counts and optional custom band thresholds.
- **Request Body**: `ReadinessRequest`
- **200 Response**: `ReadinessAssessment`

---

## Email Integration, OAuth & Synchronization Endpoints

> All Email Integration endpoints enforce strict per-user session isolation via the HttpOnly `intentlock_session` cookie (or `X-IntentLock-Session` header).

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/api/email/providers` | Initializes workspace session cookie, reports OAuth configuration (`google` `gmail.readonly`, `microsoft` `Mail.Read`), AES-256-GCM encryption status, and DB mode. |
| `POST` | `/api/email/oauth/start` | Generates PKCE `S256` challenge + CSRF `state` and returns real Google/Microsoft OAuth 2.0 `authorize_url`. |
| `GET` | `/api/email/oauth/callback/{provider}` | Verifies CSRF `state`, exchanges auth code for encrypted tokens, and links mailbox cleanly. |
| `GET` | `/api/email/accounts` | Lists connected mailboxes (tokens never exposed). |
| `DELETE` | `/api/email/accounts/{account_id}` | Revokes OAuth token (Google) and purges all synced emails, threads, failed jobs & sync history inside an ACID transaction. |
| `POST` | `/api/email/sync/{account_id}` | Triggers idempotent incremental inbox synchronization with optional `date_from`, `date_to`, `sender_filters`, and `idempotency_key`. |
| `GET` | `/api/email/jobs/{job_id}` | Returns live sync job progress, counters, and checkpoint state. |
| `POST` | `/api/email/retry-failed` | Replays persisted dead-letter items from `failed_email_jobs`. |
| `GET` | `/api/email/dashboard` | Returns real database metrics (`total_emails_scanned`, `relevant_emails_identified`, `ignored_emails`, `new_project_requests`, `existing_project_updates`, `pending_approvals`, `requirement_conflicts`, `failed_sync_jobs`, `last_successful_sync`). |
| `GET` | `/api/email/messages` | Searchable, filterable, paginated list of synchronized relevant emails. |
| `GET` | `/api/email/messages/{email_id}` | Full sanitized email body, full thread siblings, AI classification evidence, Stage 1-5 extracted brief, and detected conflicts. |
| `POST` | `/api/email/messages/{email_id}/match` | Resolves ambiguous multi-project matches (`assign_existing` or `create_new`). |
| `POST` | `/api/email/messages/{email_id}/review` | Approves (recording new project version + conflicts cleanly) or rejects synchronized email updates. |
| `POST` | `/api/email/conflicts/{conflict_id}/resolve` | Resolves open requirement conflicts (`resolved_keep_existing`, `resolved_accept_new`, `resolved_merged`). |
| `GET` | `/api/projects` & `GET /api/projects/{project_id}` | Lists user projects and retrieves full cumulative brief, traceability records, conflicts, `requirement_versions`, immutable `brief_versions`, `change_requests`, and `readiness_history`. |
| `GET` | `/api/email/audit-logs` | Returns user-scoped security & synchronization audit log trail. |

---

## Hosted AI Inference, Semantic Matching, Webhooks & Reconciliation Endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/api/model-status` | Reports honest live status across Hosted Open-Weights LLM (`provider_state`: `hosted_ai_active`, `local_ollama_active`, `deterministic_fallback`, `provider_unavailable`, `configuration_required`) and Embedding provider (`hosted_embedding` vs `lexical-ngram-256`). |
| `POST` | `/api/email/messages/{email_id}/match` | Resolves project match with actions `confirm`, `reject_match`, `assign_existing`, or `create_new` and updates `project_matching_records`. |
| `POST` | `/api/webhooks/gmail` | Authenticated Google Cloud Pub/Sub push webhook ingress (`Authorization` / verification token / audience check), idempotently persisting mailbox history updates. |
| `POST` | `/api/webhooks/microsoft` | Handles `?validationToken=` subscription handshake and verifies `clientState` hash on incoming Microsoft Graph change notifications. |
| `POST` | `/api/email/webhooks/gmail/register/{account_id}` | Registers a Gmail `users.watch` push subscription onto `GMAIL_PUBSUB_TOPIC`. |
| `POST` | `/api/email/webhooks/microsoft/subscribe/{account_id}` | Creates a Microsoft Graph mail subscription on `/me/mailFolders('Inbox')/messages`. |
| `GET` | `/api/email/webhooks/status` | Lists active push subscriptions, queued/dead-letter webhook events, and setup readiness. |
| `POST` | `/api/email/webhooks/process` & `POST /api/webhooks/process-pending` | Durable DB-backed worker processing queued webhook notifications (supports `CRON_SECRET` Bearer auth for Vercel Cron). |
| `POST` | `/api/email/webhooks/events/{event_id}/retry` | Resets a failed or `dead_letter` webhook event cleanly and replays processing. |
| `POST` | `/api/webhooks/renew-subscriptions` | Renews expiring Gmail watches and Microsoft Graph subscriptions within 24 hours of expiry. |
| `GET` | `/api/projects/{project_id}/reconciliation` & `POST /api/projects/{project_id}/reconcile/{email_id}` | Retrieves reconciliation timeline + readiness score history, or triggers evidence reconciliation via untouched Stage 4 gate. |

---

## Client Sign-Off Portal, Immutable Baselines & Scope Diff Ledger Endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| `POST` / `GET` | `/api/projects/{project_id}/portal-links` | Generates cryptographically random, SHA-256 hashed, time-limited scoped client portal tokens (with optional 6-digit OTP lock). |
| `POST` | `/api/projects/{project_id}/portal-links/{token_id}/revoke` | Immediately revokes a client portal access link. |
| `GET` / `POST` | `/api/projects/{project_id}/versions` & `/versions/approve` | Lists immutable approved brief baselines (`v1.0`, `v1.1`, `v2.0`) or formally locks a SHA-256 baseline after blocking-question/contradiction checks pass. (`PUT`/`DELETE` returns `409 Conflict`). |
| `GET` | `/api/projects/{project_id}/diff` | Computes requirement-level diff (`Added`, `Removed`, `Modified`, `Unchanged`), evidence references, and engineering impact estimate (`is_estimate: true`). |
| `GET` / `POST` | `/api/projects/{project_id}/change-requests` | Manages Scope Change Requests (`Draft -> Under Review -> Awaiting Client Approval -> Approved / Rejected -> Incorporated into New Baseline`). |
| `POST` | `/api/projects/{project_id}/change-requests/{scr_id}/transition` | Advances change request state cleanly or incorporates approved changes into a new immutable baseline version. |
| `GET` | `/api/projects/{project_id}/change-requests/{scr_id}/export` | Exports formatted Markdown Scope Change Report with diff and impact analysis. |
| `GET` | `/api/portal/{token}` | Public scoped client portal endpoint (never exposes internal developer notes, OAuth tokens, or unrelated tenants; enforces `Referrer-Policy: no-referrer`). |
| `POST` | `/api/portal/{token}/otp/request` & `/otp/verify` | Issues and verifies 6-digit time-limited client OTP challenges. |
| `POST` | `/api/portal/{token}/clarify` | Submits client clarification answers directly through `reconciler` + untouched Stage 4 verification gate. |
| `POST` | `/api/portal/{token}/clauses/{clause_id}/decide` | Records client decision (`approved`, `rejected`, `modification_requested`) with audit reference on Scope Shield clauses. |
| `POST` | `/api/portal/{token}/approve-baseline` | Formal client brief baseline sign-off requiring exact version acknowledgement and zero mandatory blockers. |
| `POST` | `/api/portal/{token}/change-requests/{scr_id}/decide` | Client approval/rejection of pending Scope Change Requests. |

---

## Predictive Intelligence Center Endpoints (`routes_intelligence.py`)

> All routes below require an authenticated workspace session (`intentlock_session` cookie or `X-IntentLock-Session` header) and enforce `user_id` tenant scoping (`404` across tenants).

| Method | Endpoint | Purpose |
|---|---|---|
| `POST` | `/api/intelligence/projects/from-analysis` | Runs the 5-stage analysis on pasted `raw_text` and persists it directly as a workspace project for Predictive Intelligence. |
| `GET` | `/api/intelligence/projects/{project_id}/overview` | Unified dashboard summary across verified requirements, dependencies, open contradictions, FailureLens Risk Score, scenarios, docs, and ProofChain coverage. |
| `POST` | `/api/intelligence/projects/{project_id}/graph/analyze` | Rebuilds the IntentGraph dependency network (deterministic domain rules + optional hosted AI) and computes DFS cycles + chains. |
| `GET` | `/api/intelligence/projects/{project_id}/graph` | Returns stored IntentGraph nodes, edges, and analytics. |
| `POST` | `/api/intelligence/projects/{project_id}/graph/edges/{edge_id}/review` | Approves, rejects, or converts a suggested dependency edge into a prioritized client clarification question. |
| `POST` | `/api/intelligence/projects/{project_id}/documents/text` | Stores structured text/transcript/contract source securely encrypted with AES-256-GCM. |
| `POST` | `/api/intelligence/projects/{project_id}/documents/upload` | Multipart `.txt`/`.md`/`.docx`/`.pdf` upload with executable binary guard (`400`), prompt-injection scanner, and scanned PDF detection. |
| `POST` | `/api/intelligence/projects/{project_id}/conflicts/analyze` | Runs ConflictDNA cross-source scan across documents, emails, portal answers, and active brief baseline. |
| `GET` | `/api/intelligence/projects/{project_id}/conflicts` | Lists uploaded project documents and cross-document conflicts. |
| `POST` | `/api/intelligence/projects/{project_id}/conflicts/{conflict_id}/resolve` | Records resolution decision, superseded source, and optional `Draft` Scope Change Request while preserving both original quotes. |
| `POST` | `/api/intelligence/projects/{project_id}/risk/assess` | Runs deterministic FailureLens risk assessment (0–100) separate from Readiness Score and stores history. |
| `GET` | `/api/intelligence/projects/{project_id}/risk` | Returns latest FailureLens assessment, factors, heatmap, and historical trend. |
| `POST` | `/api/intelligence/projects/{project_id}/risk/factors/{factor_id}` | Updates mitigation status (`resolved_with_evidence` enforces non-empty `evidence_ref` returning `400` otherwise) or accepts documented residual risk. |
| `POST` | `/api/intelligence/projects/{project_id}/twin/snapshot` | Captures an isolated Digital Twin snapshot + baseline PERT/CPM schedule without mutating project scope. |
| `POST` | `/api/intelligence/projects/{project_id}/twin/scenarios` | Evaluates What-If team capacity, PERT effort, CPM slack, feasibility, and risk delta across saved scenarios. |
| `GET` | `/api/intelligence/projects/{project_id}/twin/compare` | Returns side-by-side scenario comparisons vs Baseline and numeric trade-off summaries. |
| `POST` | `/api/intelligence/projects/{project_id}/twin/scenarios/{scenario_id}/convert-to-scr` | Promotes a selected scenario strictly into a `Draft` Scope Change Request (`404` if unauthorized, never mutates approved baseline). |
| `POST` | `/api/intelligence/projects/{project_id}/proofchain/generate` | Generates proposed dev tasks, Given-When-Then acceptance criteria, and test cases strictly initialized as `execution_status = "Not Executed"`. |
| `GET` | `/api/intelligence/projects/{project_id}/proofchain` | Returns end-to-end Traceability Matrix and all 7 explicit numerator/denominator coverage metrics (`Not Applicable` on zero denominator). |
| `POST` | `/api/intelligence/projects/{project_id}/proofchain/tasks/{task_id}` | Updates task completion, approval status, assignee, or GitHub issue ref. |
| `POST` | `/api/intelligence/projects/{project_id}/proofchain/criteria/{criterion_id}` | Records developer/client review status on a Given-When-Then acceptance criterion. |
| `POST` | `/api/intelligence/projects/{project_id}/proofchain/tests/{test_id}/execute` | Records test execution status (`Passed`/`Failed`/`Blocked`), environment, tester, and verification evidence. |
| `POST` | `/api/intelligence/projects/{project_id}/proofchain/evidence` | Attaches delivery evidence artifact (deployment URL, report, demo, screenshot) verified against the requirement. |
| `POST` | `/api/intelligence/projects/{project_id}/proofchain/accept` | Records client delivery verdict (`Accepted` blocked with `409 Conflict` without passed test + evidence; `Corrections Requested` + `introduces_new_scope` spawns a `Draft` SCR). |
| `POST` | `/api/intelligence/projects/{project_id}/proofchain/github` | Links optional GitHub repository metadata (informational only; live check uses optional server `GITHUB_TOKEN`). |
