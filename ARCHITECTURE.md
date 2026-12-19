# BriefReady System Architecture

## 1. High-Level Architecture Diagram

```mermaid
flowchart TB
    User["Freelancer / Product Team Browser<br/>(React + TypeScript + Tailwind CSS)"]
    Vite["Vite Dev Proxy / Static UI"]
    API["FastAPI Stateless REST API<br/>(/api/analyze, /api/validate, /api/clarify, /api/readiness)"]

    subgraph Engine["5-Stage Hybrid Requirement Intelligence Engine"]
        S1["Stage 1: Input Ingestion<br/>• Immutable raw_text<br/>• Sentence IDs + Char Offsets<br/>• Prompt-Injection Guard"]
        S2["Stage 2: Deterministic NLP Scan<br/>• AIC Dictionary (SREE/DARA/ISO 29148)<br/>• Context-Aware POS & Bounding Check"]
        S3["Stage 3: Schema-Locked Extraction<br/>• 18-Slot Freelance Scope Ontology<br/>• Ollama (Qwen 2.5 7B / Llama 3.1 8B)<br/>• Transparent Deterministic Fallback"]
        CD["Contradiction & Dependency Detector"]
        S4["Stage 4: Evidence-Locked Verification Gate<br/>• Exact Substring & Offset Check<br/>• Anti-Invention (Numbers/Tech/Scope)<br/>• Negation / Conditional / Ambiguity Guard"]
        S5["Stage 5: Output Synthesis<br/>• Tri-State Requirements<br/>• 14-Section Editable Brief<br/>• Deliverables Checklist & Questions<br/>• Scope Shield & Readiness Score"]
    end

    Ollama["Local Ollama Daemon<br/>http://127.0.0.1:11434"]

    User --> Vite --> API --> S1 --> S2 --> S3
    S3 -.->|"When available"| Ollama
    S3 --> CD --> S4 --> S5 --> API --> User
```

## 2. Sequence Diagram (Analyze & Clarify Flow)

```mermaid
sequenceDiagram
    actor U as Freelancer
    participant UI as React Split-Screen UI
    participant API as FastAPI Backend
    participant P1 as Stage 1 & 2 (Ingestion + NLP)
    participant P3 as Stage 3 (Ollama or Fallback)
    participant P4 as Stage 4 (Verification Gate)
    participant P5 as Stage 5 (Brief & Readiness)

    U->>UI: Paste client email/chat & click Analyze
    UI->>API: POST /api/analyze { raw_text, prefer_llm }
    API->>P1: Validate, segment sentences, scan AIC ambiguities
    P1-->>API: IngestedRequest + AmbiguityFinding[]
    API->>P3: Extract into 18-slot Ontology (schema-locked)
    P3-->>API: CandidateRequirement[] + ProjectType
    API->>P4: Verify quotes, offsets, negations, extra details
    P4-->>API: Confirmed[], Unclear[], AuditLog[]
    API->>P5: Build Missing[], Deliverables, Questions, Scope Shield, Readiness
    P5-->>UI: AnalysisResponse JSON
    U->>UI: Enter client replies in Questionnaire & click Recalculate
    UI->>API: POST /api/clarify { raw_text, clarifications[] }
    API-->>UI: Updated Readiness & Brief (raw_text remains immutable)
```

## 3. Data Flow & Epistemic Boundary

```mermaid
flowchart LR
    Raw["raw_text (Untrusted, Immutable)"] --> Cand["Candidate Claim + quote"]
    Cand --> V1{"Quote exists verbatim<br/>in raw_text?"}
    V1 -- No --> Rej1["REJECTED_UNGROUNDED_QUOTE"]
    V1 -- Yes --> V2{"Introduces ungrounded<br/>numbers / tech / currency?"}
    V2 -- Yes --> Rej2["REJECTED_EXTRA_DETAILS"]
    V2 -- No --> V3{"Negated clause?"}
    V3 -- Yes --> Rej3["REJECTED_NEGATED -> Unclear"]
    V3 -- No --> V4{"Conditional / Ambiguous /<br/>Contradiction overlap?"}
    V4 -- Yes --> Unc["UNCLEAR (Amber) + Question"]
    V4 -- No --> Conf["CONFIRMED (Green) + Exact Offsets"]
```

## 4. Technology Choices & Trade-Off Analysis

| Technology | What It Is | Why Used | Where Used | How It Works | Alternatives Considered | Advantages & Limitations |
|---|---|---|---|---|---|---|
| **React 18 + TypeScript + Vite** | Typed component UI framework & fast bundler | Strict compile-time safety for complex tri-state schemas and instant split-screen interactivity | `frontend/src/` | Virtual DOM renders immutable span buttons, inline editors, and tabs | Next.js, SvelteKit, Vanilla JS | (+) Strong ecosystem, fast HMR; (-) Requires Node.js build step |
| **Tailwind CSS + Lucide Icons** | Utility-first CSS & crisp vector icon set | Consistent deep-navy/cyan theme, responsive grid, print styles | `frontend/src/index.css`, components | Scans TSX classes at build time | Bootstrap, Material UI | (+) Zero unused CSS, easy dark/light toggle; (-) Verbose class strings |
| **Python + FastAPI + Pydantic v2** | Async typed REST framework & schema validator | Enforces strict input/output contracts and clean OpenAPI docs | `backend/app/` | Validates JSON requests, executes 5-stage async pipeline | Flask, Django, Node Express | (+) Native Pydantic validation, fast async I/O; (-) Requires Python runtime |
| **spaCy (`en_core_web_sm`) + Deterministic POS Engine** | Industrial NLP pipeline + rule-based fallback | Sentence segmentation, POS tagging, and context-aware ambiguity bounding | `ingestion.py`, `nlp_scanner.py` | Tries `spacy.load("en_core_web_sm")`, seamlessly falls back to regex/POS heuristics if unavailable | NLTK, pure regex | (+) High recall & context checks; (-) spaCy install blocked behind strict SSL proxies without wheel cache |
| **Ollama (`qwen2.5:7b` / `llama3.1:8b`)** | Local open-weights LLM runtime with JSON schema mode | Privacy-first local inference with zero paid API keys | `llm_extractor.py` | Calls `/api/chat` with `format` JSON schema and `temperature: 0` | OpenAI API, Anthropic API, vLLM | (+) Free, offline, private; (-) Requires ~5GB RAM/VRAM; mitigated via explicit deterministic fallback |

### Local Model Selection Rationale
`qwen2.5:7b` is configured as the default Ollama model (with `llama3.1:8b` supported via `OLLAMA_MODEL`), because Qwen 2.5 7B provides strong structured JSON-schema adherence at ~4.7 GB quantized footprint—fitting typical 8–16 GB developer laptops without paid cloud keys. When Ollama is offline or unavailable, IntentLock transparently switches to `deterministic_fallback` and labels `inference.mode = "deterministic_fallback"` in both API responses and the UI status pill.

## 5. Intelligent Email Integration, Verification & Sync Architecture

```mermaid
flowchart TB
    Browser["IntentLock React UI (Email Sync Tab)"] --> API["FastAPI Email Router (/api/email/*, /api/projects/*)"]
    API --> OAuth["OAuth 2.0 + PKCE (Gmail readonly / Outlook Mail.Read)"]
    API --> Sync["Idempotent Sync Engine + Per-Account Lock"]
    Sync --> Providers["Gmail REST v1 / Microsoft Graph v1.0"]
    Providers --> Sanitizer["HTML Sanitizer & Prompt-Injection Scanner"]
    Sanitizer --> Classifier["9-Category Classifier (Ollama JSON + Deterministic Fallback)"]
    Classifier -->|"Irrelevant"| Ignore["Metadata-Only Dedup Stub (No Personal Body Stored)"]
    Classifier -->|"Relevant"| Intel["5-Stage Evidence-Locked Engine"]
    Intel --> Matcher["Multi-Signal Project Matcher + Ambiguity Guard"]
    Matcher --> DB["ACID DB (SQLite Dev / PostgreSQL Prod): 13 Normalized Tables"]
    Matcher --> Conflicts["Conflict Detector & Requirement Version Control"]
```

### Database Tables (`backend/app/db/schema.py`)
`users`, `user_sessions`, `oauth_states`, `email_accounts`, `projects`, `sync_jobs`, `email_threads`, `synced_emails`, `project_requirements`, `requirement_conflicts`, `requirement_versions`, `failed_email_jobs`, `audit_logs`, plus `schema_extensions` (`ai_inference_logs`, `email_embeddings`, `project_matching_records`, `webhook_subscriptions`, `webhook_events`, `processing_jobs`, `evidence_reconciliation_records`, `readiness_history`, `client_access_tokens`, `clause_approvals`, `client_portal_responses`, `brief_versions`, `scope_change_requests`, `rate_limit_buckets`) — backed by `sqlite3` locally and `pg8000` PostgreSQL via `DATABASE_URL` in production.

---

## 6. Predictive Intelligence Center Architecture

> **Core Operating Principle:** *"AI proposes. Evidence verifies. Intelligence anticipates. Humans approve. Delivery proves."*

```mermaid
flowchart TB
    Verified["Verified Project Brief & Active Requirements<br/>(Stage 4 Gate Untouched)"]
    Docs["ConflictDNA Uploaded Docs<br/>(.txt, .docx ZIP+XML, .pdf)<br/>+ Emails & Portal Answers"]

    subgraph Intel["Unified Predictive Intelligence Engine (Pure-Python / Vercel Safe)"]
        IG["IntentGraph<br/>• Domain Patterns + Optional AI<br/>• 3-Color DFS Cycle Detection<br/>• Prerequisite Criticality Rank"]
        CDNA["ConflictDNA<br/>• Currency (₹/Lakh/Cr, USD, EUR)<br/>• Duration & Date Normalization<br/>• Authority Precedence Hierarchy"]
        FL["FailureLens<br/>• Deterministic 0-100 Risk Score<br/>• Confidence & Insufficient Inputs<br/>• Evidence-Gated Mitigation"]
        IT["IntentTwin<br/>• Isolated Twin Snapshot<br/>• Three-Point PERT & CPM DAG<br/>• What-If Scenario Compare"]
        PC["ProofChain<br/>• Tasks & GWT Criteria<br/>• Tests Default: Not Executed<br/>• 7-Metric Zero-Safe Coverage"]
    end

    Governance["Scope Change Request Governance<br/>(Draft -> Under Review -> Approved Baseline v1.x)"]

    Verified --> IG & CDNA & FL & IT & PC
    Docs --> CDNA
    IG & CDNA --> FL
    IG --> IT
    CDNA & IT & PC -->|"Promotes Only as Draft SCR"| Governance
```

### Pure-Python & Serverless Engineering Decisions
- **Zero Native Dependency Bloat**: All graph analytics (3-color DFS cycles, BFS chains), PERT `(O+4M+P)/6` + Critical Path Method (forward/backward pass slack), OOXML `.docx` XML parsing, and PDF stream text extraction execute cleanly in Python standard library modules (`zipfile`, `xml.etree.ElementTree`, `zlib`, `re`), avoiding heavy binaries like `networkx` or `PyMuPDF` (`fitz`) on Vercel Functions.
- **Stage 4 Isolation Preserved**: `backend/app/pipeline/verification_gate.py` remains untouched (`0` lines diff); AI-suggested IntentGraph prerequisites and ConflictDNA discoveries never mutate `Confirmed` requirements or locked `brief_versions`.
- **IntentTwin Salary Honesty**: Never fabricates hourly developer rates; discloses missing `hourly_rate` explicitly inside `assumptions` and computes financial cost estimates only when user-supplied.
