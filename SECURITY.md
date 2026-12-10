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
- **Strict CORS**: Configured via `BRIEFREADY_CORS_ORIGINS` allowing only local frontend origins and `GET`/`POST`/`OPTIONS` methods.
- **Timeouts**: Outbound Ollama probes and inference requests use strict timeouts (`1.5s` / `12.0s`) and gracefully fall back without hanging.
