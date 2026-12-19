# IntentLock — By Team Asterisk

**Tagline:** *Capture Intent. Eliminate Assumptions.*  
**Engine:** *BriefReady 5-Stage Evidence-Locked Requirement Intelligence*

> **"No silent inventions. If a detail is missing, the tool asks. It does not guess."**

BriefReady is a privacy-first, integration-free web application built for independent freelancers and small productized teams. It transforms a single pasted unstructured client message (email, WhatsApp, Slack, or discovery note) into an **evidence-locked Project Brief**, **interactive Deliverables Checklist**, **Prioritized Client Questions**, **Scope Shield exclusions**, and **Scope Readiness Score (0–100)**.

---

## Key Capabilities & Innovations

1. **5-Stage Hybrid Requirement Intelligence Engine**:
   - **Stage 1 — Input Ingestion (`ingestion.py`)**: Validates length (`<= 25,000` chars), preserves `raw_text` immutably, segments into indexed sentences (`S1, S2...`) with exact character offsets, and isolates prompt-injection attempts.
   - **Stage 2 — Deterministic NLP Scan (`nlp_scanner.py`)**: Context-aware lexical & POS scanner modeled on Waterloo SREE, DARA, and ISO 29148 Smells across 7 ambiguity categories (`vague_adjective`, `weak_modal`, `incomplete_reference`, `unbounded_quantifier`, `ambiguous_timing`, `coordination_ambiguity`, `subjective_expectation`).
   - **Stage 3 — Schema-Locked Ontology Mapping (`ontology.py`, `llm_extractor.py`)**: Maps client prose into an **18-slot Freelance Scope Ontology** with project-type-specific applicability rules using local **Ollama (`qwen2.5:7b` / `llama3.1:8b`)** or a transparent deterministic rule-based fallback.
   - **Stage 4 — Evidence-Locked Verification Gate (`verification_gate.py`)**: Deterministic post-extraction guardrail enforcing verbatim substring match, exact character offsets, zero ungrounded numbers/technologies, and negation/conditional/ambiguity downgrades.
   - **Stage 5 — Brief, Checklist, Questionnaire & Scope Shield (`brief_generator.py`, `readiness.py`, `scope_shield.py`)**: Generates a 14-section editable brief, interactive checklist, prioritized questions (`blocking` / `important` / `optional`), and Scope Shield clauses tagged `Suggested — Requires Client Approval`.
2. **Tri-State Classification**:
   - **Confirmed (Green)**: Locked to an exact verbatim quote and verified character offsets.
   - **Unclear (Amber)**: Subjective, vague, conditional, or conflicting wording flagged with project impact and targeted question.
   - **Missing (Red)**: Critical decision absent from the request—marked `[To be confirmed]` with zero fabricated quotes.
3. **Bidirectional Source Highlighting**: Click any requirement to spotlight and scroll to its exact source phrase, or click any highlighted span in the original message to navigate to its requirement.
4. **Zero Friction & Privacy-First**: No login, no persistent server database, no CRM/Jira/Slack integration, no paid API keys, and opt-in browser `localStorage` draft persistence.

---

## Project Structure

```text
tryhack/
├── Team_Asterisk.pptx              # Primary source of truth presentation (unmodified)
├── backend/
│   ├── requirements.txt
│   ├── app/
│   │   ├── config.py
│   │   ├── main.py                 # FastAPI REST endpoints
│   │   ├── models/schemas.py       # Pydantic v2 schemas
│   │   └── pipeline/
│   │       ├── ingestion.py
│   │       ├── nlp_scanner.py
│   │       ├── ontology.py
│   │       ├── llm_extractor.py
│   │       ├── contradictions.py
│   │       ├── verification_gate.py
│   │       ├── readiness.py
│   │       ├── scope_shield.py
│   │       └── brief_generator.py
│   ├── evaluation/
│   │   └── synthetic_50_benchmark.py
│   └── tests/
├── frontend/
│   ├── public/                     # Updated brand logo assets (logo-full.jpg, logo-mark.png, favicon.png)
│   └── src/
│       ├── components/
│       ├── data/presets.ts
│       ├── utils/exporters.ts
│       ├── types.ts
│       └── App.tsx
├── scripts/
│   ├── start_backend.ps1
│   ├── start_frontend.ps1
│   └── start_all.ps1
├── ARCHITECTURE.md
├── REQUIREMENTS.md
├── API_DOCUMENTATION.md
├── TEST_REPORT.md
├── SECURITY.md
├── DEPLOYMENT.md
└── TRACEABILITY_MATRIX.md
```

---

## Quick Start (Local & Vercel Production)

### Vercel Production Deployment
See [DEPLOYMENT.md](DEPLOYMENT.md) for full Vercel serverless configuration (`vercel.json`, `api/index.py`, and root `requirements.txt`).

### 1. Backend (Local Dev)
```powershell
cd backend
pip install -r requirements.txt
# Optional when online/SSL configured:
# python -m spacy download en_core_web_sm
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

### 2. Optional Local LLM (Ollama)
```powershell
ollama pull qwen2.5:7b
# BriefReady automatically detects Ollama at http://127.0.0.1:11434.
# If Ollama is not running, BriefReady transparently activates Deterministic Fallback Mode.
```

### 3. Frontend
```powershell
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173`.

---

## Predictive Intelligence & Scope Governance Modules (v3.0)

Click **Intelligence Center** in the workspace sidebar to run:
1. **IntentGraph (`intent_graph.py`)**: Hybrid dependency knowledge graph with 3-color DFS circular-dependency detection, interactive SVG canvas + accessible table view, Approve/Reject/Convert-to-Question controls, and strict isolation from confirmed scope.
2. **ConflictDNA (`conflict_dna.py`)**: Cross-document evidence comparison across emails, proposals, contracts, portal answers, and meeting notes (`.txt`, `.md`, OOXML `.docx`, `.pdf` + scanned-OCR notice), normalizing INR (`₹`/lakh/cr), USD, EUR, durations, and dates with authority precedence.
3. **FailureLens (`failure_lens.py`)**: Deterministic `0–100` pre-development risk engine strictly separated from Readiness Score, tracking assessment confidence, 4-pillar risk heatmaps, evidence-gated mitigations, and historical risk curves.
4. **IntentTwin (`intent_twin.py`)**: Isolated What-If Digital Twin using three-point PERT `(O+4M+P)/6` and Critical Path Method (CPM) forward/backward passes, disclosing missing rates instead of inventing salaries, and promoting scenarios only into `Draft` Scope Change Requests.
5. **ProofChain (`proof_chain.py`)**: End-to-end traceability linking Verified Requirements -> Tasks -> Given-When-Then Acceptance Criteria -> Tests (`Not Executed` by default) -> Delivery Evidence -> Formal Client Acceptance, reporting 7 numerator/denominator metrics (`Not Applicable` on `0` denominator).

### Additional Documentation
- [DATABASE_SCHEMA.md](DATABASE_SCHEMA.md) — 27+ core + 14 Predictive Intelligence tables & indexes
- [ENVIRONMENT_SETUP.md](ENVIRONMENT_SETUP.md) — Environment configuration for AI, OAuth, Pub/Sub & PostgreSQL
- [USER_GUIDE.md](USER_GUIDE.md) — End-to-end walkthrough across Analyzer, Email Sync, Portal & Intelligence Center
- [IMPLEMENTATION_REPORT.md](IMPLEMENTATION_REPORT.md) — Feature status matrix & implementation summary
- [TEST_REPORT.md](TEST_REPORT.md) — Automated pytest, synthetic 50-case benchmark & build verification

---

## Team Asterisk

- **Amuna Raj** — Product and Requirements Engineering
- **Chinmayi D A** — NLP and Backend Engineering
- **Chethan P** — Frontend and UX Engineering
