# IntentLock — Database Schema Reference

IntentLock runs on a unified ACID transactional database layer (`backend/app/db/database.py`) supporting **SQLite** (local dev / fallback) and **PostgreSQL** (`pg8000` via `DATABASE_URL` in Vercel / production). Every workspace record enforces strict multi-tenant isolation (`user_id`).

---

## 1. Schema Entity-Relationship Overview

```mermaid
erDiagram
    users ||--o{ user_sessions : owns
    users ||--o{ email_accounts : connects
    users ||--o{ projects : owns
    projects ||--o{ project_requirements : contains
    projects ||--o{ requirement_conflicts : tracks
    projects ||--o{ brief_versions : locks_immutable
    projects ||--o{ scope_change_requests : governs
    projects ||--o{ client_access_tokens : issues
    projects ||--o{ intent_graph_nodes : maps
    projects ||--o{ intent_graph_edges : connects
    projects ||--o{ project_documents : stores_encrypted
    projects ||--o{ cross_document_conflicts : flags
    projects ||--o{ risk_assessments : evaluates
    risk_assessments ||--o{ risk_factors : details
    projects ||--o{ simulation_snapshots : snapshots
    simulation_snapshots ||--o{ simulation_scenarios : simulates
    projects ||--o{ proof_tasks : tracks
    projects ||--o{ proof_acceptance_criteria : defines
    projects ||--o{ proof_test_cases : tests
    projects ||--o{ proof_delivery_evidence : verifies
    projects ||--o{ proof_delivery_acceptances : approves
    projects ||--o| project_github_links : links_info
```

---

## 2. Core Workspace & Email Integration Tables (`schema.py`)

| Table | Purpose | Key Constraints / Encryption |
|---|---|---|
| `users` | Workspace identity records | `id PK` |
| `user_sessions` | HttpOnly browser session store | `token_hash UNIQUE` (SHA-256) |
| `oauth_states` | Short-lived OAuth PKCE CSRF tokens | `state PK` |
| `email_accounts` | Connected Gmail / Outlook mailboxes | `access_token_enc`, `refresh_token_enc` (AES-256-GCM) |
| `projects` | Master project workspace & brief JSON | `(user_id, name)` |
| `sync_jobs` | Idempotent mailbox sync checkpoints | `UNIQUE (account_id, idempotency_key)` |
| `email_threads` | Conversation thread grouping | `UNIQUE (account_id, provider_thread_id)` |
| `synced_emails` | Processed relevant messages & metadata stubs | `UNIQUE (account_id, provider_message_id)`, `body_text_enc` (AES-256-GCM) |
| `project_requirements` | Requirement items + evidence quotes/offsets | `state`, `status`, `version` |
| `requirement_conflicts` | Single-source / reply contradictions | Preserves both quotes |
| `requirement_versions` | Historical snapshots per sync update | Immutable history |
| `failed_email_jobs` | Dead-letter inbox sync retry queue | Error classification + backoff |
| `audit_logs` | Security, auth, sync, and governance log | User-scoped audit trail |
| `ai_inference_logs` | Redacted hosted/local LLM execution telemetry | Provider state, latency |
| `email_embeddings` | Cached vector representations (remote or n-gram) | Keyed by content SHA-256 |
| `project_matching_records` | Hybrid multi-signal match confidence + decision | Signal breakdown JSON |
| `webhook_subscriptions` | Gmail `users.watch` & MS Graph subscriptions | Expiry & history cursor |
| `webhook_events` | Inbound webhook push event queue | `UNIQUE (provider, idempotency_key)` |
| `processing_jobs` | Durable serverless background retry queue | Retries, dead-letter state |
| `evidence_reconciliation_records` | Clarification answer reconciliation history | Stage 4 gate verification |
| `readiness_history` | Time-series Scope Readiness score deltas | Reason + source ref |
| `client_access_tokens` | Scoped Client Portal links & OTP hashes | `token_hash UNIQUE` |
| `clause_approvals` | Client Scope Shield clause decisions | Audit ref + wording |
| `client_portal_responses` | Client clarification submissions via portal | Contradiction flag |
| `brief_versions` | Immutable approved project baselines (`v1.0+`) | Canonical `document_sha256` |
| `scope_change_requests` | Governed Scope Change Diff Ledger (`Draft` -> `Incorporated`) | Diff & impact JSON |
| `rate_limit_buckets` | Distributed sliding-window API rate limits | Persistent across cold starts |

---

## 3. Predictive Intelligence Tables (`schema_intelligence.py`)

### Feature 1: IntentGraph
- `intent_graph_nodes`: `(id, user_id, project_id, node_key, node_type, label, description, ontology_slot, verification_status, provenance, source_ref, metadata_json, created_at)` — `UNIQUE (project_id, node_key)`.
- `intent_graph_edges`: `(id, user_id, project_id, source_node_key, target_node_key, relationship_type, dependency_category, derivation_type, explanation, evidence_quote, uncertainty, confidence, review_status, recommended_action, reviewed_by, reviewed_at, created_at)` — `UNIQUE (project_id, source_node_key, target_node_key, relationship_type)`.

### Feature 4: ConflictDNA
- `project_documents`: `(id, user_id, project_id, title, doc_type, filename, mime_type, content_sha256, source_authority, source_author, doc_date, doc_version, extraction_status, needs_ocr_or_manual, sanitized_text_enc, metadata_json, created_at)` — `UNIQUE (project_id, content_sha256)`. Document text encrypted at rest with AES-256-GCM (`sanitized_text_enc`).
- `cross_document_conflicts`: `(id, user_id, project_id, conflict_category, classification, severity, source_a_type..source_a_authority, source_b_type..source_b_authority, affected_slot, normalized_a, normalized_b, description, suggested_resolution, is_verified_factual, resolution_status, resolution_note, superseded_source, attached_evidence_json, resolved_by, resolved_at, created_at)`.

### Feature 2: FailureLens
- `risk_assessments`: `(id, user_id, project_id, brief_version_label, risk_score, risk_band, assessment_confidence, insufficient_inputs_json, top_factors_json, heatmap_json, readiness_score_snapshot, explanation_summary, created_at)`.
- `risk_factors`: `(id, assessment_id, user_id, project_id, title, category, severity, score_contribution, triggering_condition, affected_requirements_json, supporting_evidence_json, potential_consequences, recommended_mitigation, stakeholder, resolution_status, residual_risk_accepted, mitigation_note, evidence_ref, resolved_at, created_at)`.

### Feature 3: IntentTwin
- `simulation_snapshots`: `(id, user_id, project_id, source_version_label, snapshot_json, created_at)`.
- `simulation_scenarios`: `(id, user_id, project_id, snapshot_id, name, is_baseline, parameters_json, results_json, assumptions_json, status, linked_change_request_id, created_at, updated_at)`.

### Feature 5: ProofChain
- `proof_tasks`: `(id, user_id, project_id, brief_version_label, requirement_id, title, description, expected_outcome, dependencies_json, priority, estimated_hours, assigned_stakeholder, completion_status, approval_status, github_issue_ref, created_at, updated_at)`.
- `proof_acceptance_criteria`: `(id, user_id, project_id, requirement_id, task_id, given_clause, when_clause, then_clause, criteria_source, approval_status, met_status, created_at)`.
- `proof_test_cases`: `(id, user_id, project_id, requirement_id, task_id, criterion_id, title, category, preconditions, test_steps_json, expected_result, actual_result, execution_status, executed_at, environment, evidence_summary, evidence_type, evidence_verification, tester_identity, github_pr_ref, created_at, updated_at)`. Default `execution_status = 'Not Executed'`.
- `proof_delivery_evidence`: `(id, user_id, project_id, requirement_id, test_case_id, evidence_kind, title, artifact_ref, summary, verification_mode, submitted_by, verified_status, created_at)`.
- `proof_delivery_acceptances`: `(id, user_id, project_id, requirement_id, brief_version_label, decision, reviewer_email, reviewer_name, comments, unmet_criteria_json, scope_change_request_id, decided_at)`.
- `project_github_links`: `(id, user_id, project_id, repo_full_name, default_branch, commit_refs_json, created_at, updated_at)` — `UNIQUE (project_id)`.

---

## 4. Performance Indexes (`schema_intelligence.py`)
10 dedicated composite indexes cover hot tenant queries across `(user_id, project_id)` for graph nodes/edges, documents, conflicts, risk history, simulation scenarios, proof tasks, test cases, and delivery evidence.
