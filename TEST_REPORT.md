# BriefReady Test & Evaluation Report

> **Important Epistemic Distinction**: All metrics reported in Section 2 were measured on a **50-case clearly labelled synthetic evaluation dataset** (`backend/evaluation/synthetic_50_benchmark.py`) running BriefReady in **deterministic fallback mode** (since local Ollama was not installed on the test host, and real-world anonymized client datasets were not present in the workspace). Presentation targets (e.g. `<10s` LLM latency, `0%` unsupported confirmed items, `>95%` ambiguity recall) are reported separately from measured results.

---

## 1. Automated Test Suite (`pytest`)

Command: `python -m pytest backend/tests -v`

- **Total Tests**: **37 passed, 0 failed** (execution time: `40.06s`, latest run verified cleanly across all modules)
- **Stage 4 Verification Gate Audit**: `git diff -- backend/app/pipeline/verification_gate.py` -> empty (`0` lines modified)
- **Additional Test Modules Verified**:
  - `test_hosted_llm_and_matching.py` (3 tests): Hosted open-weights LLM structured JSON extraction, secret redaction, timeout fallback, embedding similarity + hybrid signal matcher + cross-tenant isolation.
  - `test_webhooks_and_reconciliation.py` (3 tests): Gmail Pub/Sub auth/dedup/history sync & `404` recovery, Microsoft Graph `validationToken` + constant-time `clientState` + dead-letter retry, clarification evidence reconciliation via untouched Stage 4 gate + contradiction preservation.
  - `test_portal_and_versioning.py` (2 tests): Portal OTP gate, clause approvals, `409 Conflict` blocking gate, immutable SHA-256 baseline lock, diff ledger, SCR transitions, and 22-step full acceptance flow.
  - `test_predictive_intelligence.py` (4 tests): IntentGraph 3-color DFS cycle detection, ConflictDNA INR (`₹`/lakh)/USD/duration/date normalization + `.docx`/scanned PDF/executable malware/injection guards, IntentTwin PERT/CPM scheduling + missing `hourly_rate` honesty + excluded-prerequisite conflict check, and the complete **18-step Indian E-Commerce E2E Acceptance Scenario** (`₹50,000`, `30 days`, portal sign-off lock -> IntentTwin SCR isolation -> ProofChain zero-denominator `Not Applicable` -> `'Not Executed'` guard -> `409 Conflict` acceptance block -> test execution + evidence -> Client Acceptance).
- **Coverage Areas**:
  - `test_pipeline_unit.py` (7 tests):
    - Stage 1 sentence segmentation, exact character offsets, Unicode preservation
    - Empty/whitespace rejection and 25,000-char payload limit enforcement
    - Prompt-injection pattern detection and isolation
    - Stage 2 context-aware ambiguity scanning (flags `modern`, `quickly`, ignores bounded `fast (<200ms)` and `clean room`)
    - Stage 4 Verification Gate rejects ungrounded quotes and extra ungrounded numbers/tech terms (`5-page`, `Stripe`)
    - Stage 4 blocks negated statements from Confirmed and downgrades conditionals (`maybe`, `later`) to Unclear
    - Bakery demo (`"Build a modern website quickly for my bakery."`) verified free of fabricated assumptions
  - `test_api_integration.py` (7 tests):
    - `GET /api/health` and `GET /api/model-status`
    - `POST /api/analyze` -> `POST /api/clarify` readiness improvement while preserving `raw_text` immutably
    - `POST /api/validate` direct gate hallucination rejection
    - `POST /api/readiness` custom threshold computation
    - Mocked Ollama JSON-schema extraction + Stage 4 gate blocking ungrounded `Epic EHR` claim
    - Error recovery on empty (`400`) and oversized (`422`) inputs
    - Vercel serverless ASGI entrypoint (`api/index.py`) & `Cache-Control: no-store` verification
  - `test_benchmark_eval.py` (1 test):
    - Enforces safety invariants across all 50 synthetic evaluation cases
  - `test_email_integration.py` (7 comprehensive tests covering all 14 reliability & security scenarios):
    - AES-256-GCM encryption/decryption, read-only OAuth PKCE URL verification, automatic expired access token refresh & revoked refresh token recovery
    - Strict multi-user session isolation, tampered OAuth `state` rejection, and account disconnect + full data purge
    - Network disconnection error handling, HTTP `429 Retry-After` backoff recovery, and `503` transient API downtime
    - 22+ paginated multi-page Gmail inbox sync, duplicate RFC `Message-ID` / SHA-256 rejection, privacy enforcement (promo bodies discarded), concurrent lock deduplication, and idempotent restart re-sync
    - Multi-project ambiguous match guard (`needs_confirmation`), non-overwriting requirement conflict detection (`$3,000` vs `$5,500`, static vs dynamic Stripe auth), `requirement_versions`, and conflict resolution
    - Injected DB transaction failure rollback verification & `failed_email_jobs` dead-letter recovery
    - Malicious HTML `<script>` + hidden `display:none` prompt-injection stripping & low-confidence (`<0.72`) manual review classification fallback

---

## 2. 50-Case Synthetic Labelled Benchmark Results

Command: `python backend/evaluation/synthetic_50_benchmark.py`

| Metric | Presentation Target | Measured Result (50 Synthetic Cases, Fallback Mode) |
|---|---|---|
| Total Cases Evaluated | 50 cases | **50** (ambiguous, incomplete, contradictory, negated, conditional, detailed, malicious, Unicode) |
| Unsupported Confirmed Items | **0%** | **0 / 131 (0.0%)** |
| Evidence Offset Accuracy | 100% | **131 / 131 (100.0%)** |
| Ambiguity Indicator Recall | **>95%** | **47 / 47 (100.0%)** |
| Bounded-Context False Positives (`SYN-36, 40, 41`) | Low | **0** |
| Contradiction / Dependency Detection Rate | Detect conflicts | **100.0%** |
| Prompt-Injection Guard Detection Rate | Isolate untrusted inputs | **100.0%** |
| Workflow Latency | **<10s** | **12.21 ms avg / 226.07 ms max** (deterministic engine; live Ollama latency depends on local GPU/CPU) |

---

## 3. Frontend Production Build Verification

Command: `npm --prefix frontend run build` (`tsc -b && vite build`)

- TypeScript type-checking (`tsc -b`): **0 errors**
- Vite bundle (`vite build`): **1604 modules transformed** (`built in 15.59s`), generating code-split chunks in `frontend/dist/` including `IntelligenceCenterView-D7NIHA_D.js` (`68.72 kB`, `gzip: 15.65 kB`).
