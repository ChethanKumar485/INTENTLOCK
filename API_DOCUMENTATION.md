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
| `GET` | `/api/projects` & `GET /api/projects/{project_id}` | Lists user projects and retrieves full cumulative brief, traceability records, conflicts, and `requirement_versions`. |
| `GET` | `/api/email/audit-logs` | Returns user-scoped security & synchronization audit log trail. |
