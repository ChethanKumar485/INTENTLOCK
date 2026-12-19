# IntentLock — Technical Architecture & Technology Stack Analysis

## 1. Unified Platform Overview
IntentLock merges a zero-assumption **5-Stage Requirement Intelligence Engine** with an **OAuth Email Synchronization & Reconciliation Engine**, an **Isolated Client Sign-Off Portal & Version Diff Ledger**, and a **5-Module Predictive Intelligence Center** (`IntentGraph`, `ConflictDNA`, `FailureLens`, `IntentTwin`, `ProofChain`).

Rendered System Diagram: [system_architecture.png](./architecture/system_architecture.png)

```mermaid
flowchart TB
    Client["Browser Client<br/>React 18 + TypeScript + Tailwind CSS"] --> Edge["Vercel Edge CDN + FastAPI ASGI (api/index.py)"]
    Edge --> P1["Stage 1-2: Ingestion & NLP Scan<br/>(Immutable Offsets + Injection Shield)"]
    P1 --> P3["Stage 3: Schema-Locked Extraction<br/>(Hosted Open-Weights / Ollama / Deterministic)"]
    P3 --> Gate["Stage 4: Evidence-Locked Verification Gate<br/>(UNTOUCHED · Verbatim Quote & Anti-Invention)"]
    Gate --> Brief["Stage 5: Brief, Deliverables, Questions & Scope Shield"]
    Edge --> Gov["OAuth Email Sync, Webhooks, Client Portal & Baselines"]
    Edge --> Intel["Predictive Intelligence Center<br/>(IntentGraph · ConflictDNA · FailureLens · IntentTwin · ProofChain)"]
    Gov & Intel --> DB["Neon PostgreSQL / ACID SQLite (41 Tables)"]
```

---

## 2. Technology Stack & Engineering Justification

| Component | Exact Tech Used | Purpose & Where Used | Advantages | Limitations | Alternatives Considered |
|---|---|---|---|---|---|
| **Frontend SPA** | React 18 + TypeScript + Vite 5 + Tailwind CSS + Lucide | `frontend/src/*` split-screen workspace, dedicated studio windows, SVG graph, charts, print reports | Code-split chunks (`vite build`), strict compile safety, accessible dark/light UI | Requires Node build step | Next.js, SvelteKit |
| **API Layer** | Python 3.12 (Vercel) / 3.10+ (local) + FastAPI + Pydantic v2 | `backend/app/main.py`, `routes_email.py`, `routes_portal.py`, `routes_intelligence.py` | Native async I/O, strict Pydantic v2 validation, OpenAPI schema guarantees | `250 MB` Vercel function bundle ceiling | Django, Flask, Node Express |
| **Database Layer** | Neon PostgreSQL (`pg8000`) in prod; SQLite in local/test | `backend/app/db/database.py`, `schema.py`, `schema_intelligence.py` (41 tables + 10 hot indexes) | Pure-Python `pg8000` avoids binary wheel bloat; full ACID transactions | Single connection/tx pooling overhead under burst cold starts (~200–350ms on cloud PG) | Prisma, SQLAlchemy, MongoDB |
| **NLP & Verification** | Pure-Python POS/Lexical Engine + Stage 4 Verification Gate | `pipeline/ingestion.py`, `nlp_scanner.py`, untouched `verification_gate.py` | `100%` ambiguity recall on 50-case synthetic set; `spaCy` optional locally so Vercel bundle stays <25 MB | Deterministic rules rely on curated lexicon & context guards when LLM offline | Heavy `spaCy` / transformer NER |
| **AI Inference & Matching** | OpenAI-compatible client (`groq`/`together`/`hf`) + Ollama + Lexical N-Gram Fallback | `pipeline/llm_extractor.py`, `email/embeddings.py`, `email/matcher.py` | Zero paid-key lock-in, automatic deterministic fallback, redacted telemetry | Requires external API key for remote Qwen/Llama | Proprietary single-vendor SDKs |
| **Graph & Simulation** | Pure-Python 3-Color DFS + BFS + PERT `(O+4M+P)/6` + CPM | `intelligence/intent_graph.py`, `intelligence/intent_twin.py` | Zero C-extension weight (no `networkx`), deterministic slack & critical path | Heuristic PERT baselines require user review; never invents salary rates | `networkx`, Monte Carlo JS libs |
| **Document Parsing** | `zipfile` + `ElementTree` OOXML `.docx` & PDF stream extractor | `intelligence/conflict_dna.py` | Rejects PE/ELF/NUL binaries, parses `.docx` cleanly, detects scanned PDFs without crashing | Scanned image PDFs explicitly flagged for OCR/manual entry rather than guessed | `PyMuPDF` (`fitz`), `python-docx` |
| **Security & Crypto** | AES-256-GCM (`cryptography`), SHA-256 PKCE & Portal tokens, `hmac.compare_digest` | `email/security.py`, `main.py` middleware, `routes_portal.py` | Encrypts OAuth tokens, synced email bodies, and ConflictDNA docs; key rotation ready | Relies on `INTENTLOCK_ENCRYPTION_KEY` in environment | KMS, Vault |
