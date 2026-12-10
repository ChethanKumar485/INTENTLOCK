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
