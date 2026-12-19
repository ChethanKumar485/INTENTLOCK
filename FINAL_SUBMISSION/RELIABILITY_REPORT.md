# IntentLock — Reliability, Data Integrity & Performance Report

## 1. Failure Handling & Edge-Case Verification
Every failure path below is implemented in code and verified via automated tests (`38/38 passed`) or live production probes:
- **Hosted AI / Ollama Offline / Invalid JSON / Timeout**: Transitions cleanly to deterministic fallback (`provider_state = "configuration_required"` or `"provider_unavailable"`), redacting API keys from diagnostics (`test_hosted_llm_invalid_json_timeout_fallback_and_prompt_injection`).
- **Expired / Revoked OAuth Access & Duplicate Multi-Session Email**: Automatic refresh token exchange + recovery; reconnecting the exact same Gmail account (`oauth.user@example.com`) across cleared/incognito sessions succeeds cleanly without triggering `users_primary_email_key` (`test_10_same_oauth_email_across_new_sessions`, deployed to Vercel).
- **Duplicate Webhook & Sync Retries**: Enforces `UNIQUE (provider, idempotency_key)` on `webhook_events` and `UNIQUE (account_id, idempotency_key)` on `sync_jobs`; failed items move cleanly into retry/dead-letter replay (`test_gmail_pubsub_webhook_auth_dedup_history_sync_and_expired_recovery`, `test_6_database_failure_rollback_and_failed_job_recovery`).
- **Unsupported / Malicious / Scanned File Uploads**: PE (`MZ`) & ELF executables and NUL-byte binaries return `HTTP 400`; scanned PDFs without embedded text flag `needs_ocr_or_manual = True` cleanly without crashing (`test_conflictdna_parsing_normalization_and_security`).
- **Empty / Oversized Requests**: Empty `raw_text` returns `HTTP 400`; `>25,000` chars or oversized payloads return `HTTP 413`/`422` (`test_error_recovery_invalid_inputs`).
- **API Burst Protection**: Persistent DB-backed `rate_limit_buckets` (`60 POST/min`) triggered `HTTP 429` accurately during unthrottled load bursts, verified in under `12ms`.

## 2. Data Integrity Invariants Verified
1. `verification_gate.py` untouched (`0` git diff lines).
2. Original client prose (`raw_text`) preserved character-for-character across clarification recalculations (`POST /api/clarify`).
3. Approved baselines (`brief_versions`) reject `PUT`/`DELETE` (`HTTP 409 Conflict`).
4. IntentTwin scenarios operate in isolated snapshots and promote only into `Draft` `scope_change_requests`.
5. ProofChain test cases initialize strictly as `'Not Executed'`; premature client `'Accepted'` returns `HTTP 409` without verified passing test + delivery evidence.
6. Zero-denominator ProofChain coverage returns `"Not Applicable"` (`None`), never `100%`.

## 3. Measured Endpoint Performance (`benchmark_metrics.json`)
- **Test Environment**: Local Windows Python 3.10 + ACID SQLite + FastAPI `TestClient`, Deterministic Fallback active, `15` iterations per endpoint (`150` requests total), `0.0%` error rate.
- **App Boot & Schema Init**: `1,570.38 ms`
- **Measured Latencies**:
  - `GET /api/health`: avg `11.53 ms` · P50 `11.61 ms` · P95 `14.15 ms`
  - `POST /api/analyze` (Bakery short request): avg `48.11 ms` · P50 `45.14 ms` · P95 `88.90 ms`
  - `POST /api/analyze` (E-Commerce multi-feature RFP): avg `46.17 ms` · P50 `45.61 ms` · P95 `52.68 ms`
  - `GET /api/intelligence/projects/{id}/overview`: avg `62.37 ms` · P50 `61.90 ms` · P95 `76.41 ms`
  - `POST /api/intelligence/projects/{id}/graph/analyze`: avg `73.34 ms` · P50 `72.57 ms` · P95 `92.14 ms`
  - `POST /api/intelligence/projects/{id}/conflicts/analyze`: avg `94.03 ms` · P50 `88.29 ms` · P95 `146.61 ms`
  - `POST /api/intelligence/projects/{id}/risk/assess`: avg `94.46 ms` · P50 `94.78 ms` · P95 `109.93 ms`
  - `POST /api/intelligence/projects/{id}/twin/scenarios`: avg `107.26 ms` · P50 `96.03 ms` · P95 `229.76 ms`
  - `POST /api/intelligence/projects/{id}/proofchain/generate`: avg `62.22 ms` · P50 `61.51 ms` · P95 `72.62 ms`
  - `GET /api/projects/{id}/diff`: avg `32.13 ms` · P50 `31.81 ms` · P95 `38.75 ms`
- **50-Case Synthetic Benchmark**: Avg `22.10 ms` / Max `821.72 ms` (`0.0%` unsupported confirmed rate, `100.0%` ambiguity recall).
- **Live Vercel Telemetry (`telemetry.json`)**: `console_errors: []`, `http_errors: []` across 11 live production screen interactions.
