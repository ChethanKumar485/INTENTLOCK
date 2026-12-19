# IntentLock — End-to-End User Guide

IntentLock guarantees: **"AI proposes. Evidence verifies. Intelligence anticipates. Humans approve. Delivery proves."**

---

## 1. Request Analyzer (Immediate Evidence-Locked Briefs)
1. Open the workspace and click **Request Analyzer** in the left sidebar (or pick an instant template like *Bakery Website*, *E-Commerce Store*, or *SaaS MVP*).
2. Paste any unstructured client request (email, WhatsApp, chat transcript) into **Client Request Intake** and click **Analyze Request**.
3. Inspect the **Tri-State Requirements** split view:
   - **Confirmed (Green)**: Click any requirement to highlight and jump directly to its exact verified substring quote and character offset in the immutable left-hand client message.
   - **Unclear (Amber)**: Review flagged vague expressions (*"modern"*, *"quickly"*, *"scalable"*), conditional statements, or negations alongside targeted clarification questions.
   - **Missing (Red)**: Review critical absent ontology decisions marked `[To be confirmed]` without fabricated guesses.
4. Switch tabs/dedicated windows for **Project Brief** (14 editable sections with `User Edited` provenance), **Deliverables Checklist**, **Client Questions** (including one-click email send), and **Scope Shield** (`Suggested — Requires Client Approval` protection clauses).

---

## 2. Email Sync, Semantic Matching & Inbound Webhooks
1. Navigate to **Email Sync** in the sidebar and connect **Gmail** (OAuth 2.0 PKCE `gmail.readonly`) or **Outlook** (`Mail.Read`).
2. Click **Sync Inbox** or enable push notifications (**Enable Push Watch**). Irrelevant newsletters/spam are automatically discarded without storing bodies.
3. For emails showing medium/ambiguous project similarity, review the **Semantic Matching Panel** (`thread_id`, headers, sender, subject overlap, embedding similarity) and choose **Confirm Match**, **Reject Match**, or **Assign Manually**.
4. Open any synchronized project's **Governance & Ledger** drawer to:
   - Issue a scoped **Client Sign-Off Portal** link (`?portal=<token>`, optional 6-digit OTP lock).
   - Lock an immutable **SHA-256 Brief Baseline** (`v1.0`, blocked automatically if mandatory questions or contradictions remain open).
   - Inspect **Version Diffs** (`Added` / `Removed` / `Modified`) and approve/incorporate **Scope Change Requests (SCR)** without ever altering prior approved baselines.

---

## 3. Predictive Intelligence Center (5-Module Suite)

Click **Intelligence Center** in the left sidebar to govern your active project from pre-development through verified client acceptance:

### Tab 1: Overview
- Create a workspace directly from your pasted prompt (**Analyze & Open in Intelligence Center**) or select an existing project.
- Monitor 8 live cards: Verified Requirements, Missing Dependencies, Blocking Prerequisites, Open Contradictions, **FailureLens Risk Score** (separate from Readiness Score), Saved IntentTwin Scenarios, Conflicts/Docs Count, and **ProofChain Delivery Coverage**.

### Tab 2: IntentGraph (Dependency Knowledge Graph)
- Click **Rebuild IntentGraph** to map verified requirements against functional, security, data, third-party integration, and compliance prerequisites.
- Toggle between **Interactive SVG Graph** (click any node to inspect dependents & rationale) and **Accessible Table View**.
- Use **Approve Dependency**, **Reject**, or **Convert -> Client Question** on any suggested prerequisite. Circular dependencies (`Cycle Detected`) highlight automatically.

### Tab 3: ConflictDNA (Cross-Document Conflict Intelligence)
- Upload `.txt`, `.md`, `.docx`, or `.pdf` proposals, contracts, or meeting transcripts (executables rejected cleanly; scanned image PDFs flagged for OCR/manual review).
- Click **Scan Cross-Document Conflicts** to compare normalized INR (`₹`, `lakh`, `cr`), USD, EUR, durations (`days`/`weeks`/`months`), dates, and mutual tech exclusions.
- Resolve each conflict side-by-side (**Source A vs Source B** with authority hierarchy `Approved Baseline > Contract > Proposal > Email > Transcript`), preserving both original quotes and optionally spawning a **Draft Scope Change Request**.

### Tab 4: FailureLens (Pre-Development Risk Intelligence)
- Click **Run FailureLens Risk Scan** to compute a transparent, deterministic `0–100` Risk Score (`Low`, `Moderate`, `High`, `Critical`), assessment confidence, and 4-pillar heatmap.
- Mitigate factors by providing an explicit **Verification Evidence Reference** (required by the backend) or recording a documented **Accept Residual Risk** decision.

### Tab 5: IntentTwin (Digital Twin & What-If Simulation)
- Click **Capture Twin Snapshot** to isolate a baseline PERT + Critical Path Method (CPM) model.
- Configure **Team Size**, **Deadline Days**, **Budget Cap**, **Optional Developer Hourly Rate** (disclosed as missing unless entered), and **Add/Exclude Features**.
- Click **Save & Run What-If** to compare Baseline vs Scenario A/B trade-offs (`Expected Duration`, `PERT Effort`, `Critical Path`, `Simulated Risk`).
- Click **Promote -> Draft SCR** to convert a chosen scenario into a governance **Draft Scope Change Request** (never overwriting locked baselines).

### Tab 6: ProofChain (Requirement-to-Delivery Traceability)
- Click **Generate Tasks, GWT Criteria & Tests**: proposed tests initialize strictly as **`Not Executed`**.
- Mark tasks `Done`, review **Given-When-Then Criteria**, execute tests with environment/summary/verification mode (**Automated** or **Manual**), attach delivery artifacts, and optionally link a **GitHub Repository**.
- Record **Client Delivery Acceptance**:
  - **Accepted** requires >= 1 verified passing test and verified delivery evidence (`409 Conflict` otherwise).
  - **Corrections Requested** with new scope checked spawns a **Draft Scope Change Request** cleanly without mutating the approved baseline.
- Inspect the 7 explicit numerator/denominator coverage cards (`Not Applicable` whenever denominator is `0`, never `100%`).
