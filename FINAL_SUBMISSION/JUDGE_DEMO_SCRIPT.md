# IntentLock — Judge Demonstration Script (5–7 Minutes)

**Live Demo URL:** https://intentlock-ebon.vercel.app  
**Core Story:** *"Most AI tools guess what the client meant. IntentLock locks every confirmed requirement to verbatim evidence, predicts hidden risks, simulates trade-offs safely, freezes immutable client baselines, and refuses delivery acceptance without verified proof."*

---

### Minute 0:00 – 0:45 | Introduction & Problem Proof (Landing Page)
1. Open https://intentlock-ebon.vercel.app showing the **Landing Page** and interactive **Tri-State Verification Preview**.
2. Explain the root problem: ambiguous client emails (*"Build a modern website quickly for my bakery"*) cause freelancers/agencies to fabricate timelines, budgets, and features, triggering scope creep and rework.
3. Highlight the **5-Stage Hybrid Engine** and click **Run "Bakery Website" Live** (or **Launch Request Analyzer**).

### Minute 0:45 – 2:00 | Core Product Walkthrough (Request Analyzer)
1. Inspect the 3-column Request Analyzer on the Bakery request:
   - **Left Panel (Immutable Source):** `S1` text stays locked; click **`"modern"`** or **`"website"`** to demonstrate bidirectional evidence highlighting.
   - **Center Panel (Tri-State):** Show only **2 Confirmed** facts, **2 Unclear** flags (`modern`, `quickly`), **13 Missing** decisions (`[To be confirmed]` — zero fabricated prices or dates), **Scope Shield** clauses (`Suggested — Requires Client Approval`), and **Readiness `9/100` (Not Ready)**.
2. Notice the honest AI status pill in the top bar (`Deterministic Fallback Active` / `Configuration Required`) — zero hidden illusions.

### Minute 2:00 – 3:45 | Unified Predictive Intelligence Center (`₹50,000` E-Commerce Scenario)
1. Click the **Intelligence Center** CTA button in the Analyzer bar (or left sidebar) and open the preloaded **`E-Commerce Website (₹50k / 30d)`** workspace.
2. Walk the 6-Stage Workflow Stepper quickly:
   - **IntentGraph (`45 nodes`)**: Show the interactive SVG knowledge graph discovering unconfirmed payment gateway, signed webhook, courier, and auth prerequisites (`17 Unresolved`), plus the **Convert -> Clarification Question** control and **Accessible Table View**.
   - **ConflictDNA**: Show a pasted/uploaded commercial proposal quoting **`₹95,000` / `45 days`** triggering automatic `Budgets` & `Delivery Deadlines` side-by-side conflicts preserving both verbatim quotes and optional conversion into a **Draft Scope Change Request**.
   - **FailureLens (`81/100 Critical Risk`)**: Point out how Risk Score stays strictly separate from Readiness Score (`17/100`), flags insufficient inputs lowering confidence, and requires an **Evidence Reference** before closing a risk factor.
   - **IntentTwin**: Show **PERT + Critical Path Method (CPM)** simulation comparing team sizes/deadlines, disclosing missing hourly rate instead of inventing salaries, and promoting a scenario strictly into a `Draft` SCR without editing locked baselines.

### Minute 3:45 – 5:15 | Improvement 3: Client Sign-Off Portal & Diff Ledger + Improvement 1 & 2 Status
1. Click the embedded **Client Portal & Diffs** tab right inside the Intelligence Center (or **Email Sync -> Synchronized Projects**):
   - Show **Generate Scoped Client Portal Link** (creates a SHA-256 hashed `?portal=<token>` URL with optional 6-digit OTP).
   - Open the scoped portal view in a tab: demonstrate blocking gate (`409` if mandatory questions open), approving Scope Shield clauses (`audit_ref`), freezing immutable **`v1.0` Baseline (SHA-256)**, and comparing `v1.0` vs `Scope Change Request` with color + text badges (`ADDED` / `MODIFIED` / `REMOVED`).
2. Switch briefly to **Email Sync**: show live Google OAuth 2.0 (`gmail.readonly`), AES-256-GCM vault status, **Semantic Matching** signals (`thread_id`, `In-Reply-To`, lexical/embedding similarity + `Confirm Match` / `Reject` buttons), and **Live Webhook Queue** (`POST /api/webhooks/gmail` & `/microsoft`, `Retry Failed`).

### Minute 5:15 – 6:15 | ProofChain Traceability & Closing Reliability
1. Switch to **ProofChain** inside Intelligence Center:
   - Point out **7 numerator/denominator coverage cards** (`Not Applicable` on `0` denominators — never `100%`!) and generated test cases strictly marked **`Not Executed`**.
   - Explain why attempting **Client Accepted** without a passed test + verified delivery artifact returns `409 Conflict` (`AI proposes. Evidence verifies. Intelligence anticipates. Humans approve. Delivery proves.`).
2. Close with test evidence (`38/38` pytest tests passing, `0%` unsupported confirmed across 50 synthetic cases, `0` console/HTTP errors on production).

---

### Backup Contingency Plan (If Live Network / External Services Drop During Demo)
1. **Fallback A (Zero Network / Offline Host):** Run locally via `uvicorn app.main:app --port 8000` + `npm run dev` (SQLite ACID DB initialized automatically; deterministic engine executes full pipeline at `~45ms` latency).
2. **Fallback B (Hosted AI / OAuth Unavailable):** Show seeded evaluation/test outputs in `FINAL_SUBMISSION/test-evidence/` and `FINAL_SUBMISSION/screenshots/` alongside the live deterministic Analyzer & Portal.
