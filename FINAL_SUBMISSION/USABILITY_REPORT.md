# IntentLock — Usability, Real-World Fit & Accessibility Report

> **Evaluation Disclosure:** Formal multi-participant external user testing was not conducted in this evaluation window; therefore, Section 2 records a **Structured Heuristic Usability Evaluation** paired with verified real-browser scenario executions on https://intentlock-ebon.vercel.app.

---

## 1. End-to-End Onboarding & UX Enhancements Delivered
1. **Landing Page Discovery (`LandingPage.tsx`)**: Added direct `Predictive Intelligence Center` studio card and hero CTA alongside Interactive Tri-State Preview (`Bakery`, `Fitness App`, `Static + Payments`).
2. **One-Click Analyzer -> Intelligence Bridge (`App.tsx`)**: Added `Intelligence Center` action button right next to `Copy Brief` / `Export Report` / `Print / PDF` carrying pasted client requests directly into persistent governance.
3. **Unified 6-Stage Stepper & Governance Integration (`IntelligenceCenterView.tsx`)**: Embedded `Client Portal & Diffs` (`VersionDiffLedgerView`) directly inside `IntelligenceCenterView`, added a 6-step clickable lifecycle bar (`1. Verified Brief` -> `2. IntentGraph` -> `3. ConflictDNA` -> `4. Risk & Twin` -> `5. Client Sign-Off` -> `6. ProofChain`), and added one-click Markdown intelligence report export.

## 2. Structured Heuristic Evaluation (Nielsen's 10 Heuristics Applied)
- **Visibility of System Status**: Honest top-bar badges (`Deterministic Fallback Active`, `Configuration Required`, `Readiness 9/100`, `FailureLens 81/100`, `Not Executed` test chips) ensure users never confuse fallbacks with live AI or unexecuted tests with proof.
- **Match Between System and Real World**: Uses clear developer/freelancer concepts (`Scope Shield`, `Blocking Questions`, `Budget Conflict`, `Critical Path`, `Client Acceptance`) and explains every deduction/risk score in plain language.
- **User Control & Error Prevention**: `Edit / New` toggle keeps original prose immutable during inspection; `Clear` wipes device local drafts; `409 Conflict` blocks premature baseline locks & unverified delivery acceptance.
- **Consistency & Standards**: Accessible non-color pills (`ADDED`, `REMOVED`, `MODIFIED`) supplement semantic colors across Diff Ledger and Tri-State cards; IntentGraph pairs interactive SVG visualization with a keyboard-navigable **Accessible Table View**.
- **Responsive Design**: Verified cleanly at `1440x960` desktop (`01`–`09`) and `390x844` mobile (`10_mobile_responsive.png`) with zero horizontal overflow or console errors.

## 3. Real-World Scenarios Validated
- **Scenario A (Ambiguous Bakery Website)**: `"Build a modern website quickly for my bakery."` -> `2 Confirmed`, `2 Unclear` (`modern`, `quickly`), `13 Missing` (`[To be confirmed]`), Readiness `9/100`, zero fabricated features (`02_request_analyzer_bakery.png`).
- **Scenario B (₹50k / 30d Indian E-Commerce)**: Surfaced 45 IntentGraph nodes (`17 Unresolved` payment/auth/delivery prerequisites) & FailureLens `81/100 Critical Risk` strictly separate from `17/100` Readiness (`04`–`06`).
- **Scenario C (Conflicting Commercial Proposal)**: ConflictDNA flags `₹50,000` vs `₹95,000` and `30 days` vs `45 days`, preserving both verbatim quotes and creating Draft SCR.
- **Scenario D (Post-Approval Scope Creep)**: IntentTwin What-If promotes only to Draft SCR, preserving locked `v1.0` SHA-256 baseline (`test_full_18_step_ecommerce_intelligence_and_tenant_isolation`).
- **Scenario E (Delivery Verification)**: ProofChain initializes tests `'Not Executed'`, keeps zero denominators `'Not Applicable'`, blocks premature `'Accepted'` (`409`), and verifies artifacts + acceptance.
- **Scenario F (External AI Outage)**: Core analyzer, reconciliation, portal, and all 5 Intelligence modules operate cleanly in deterministic fallback (`https://intentlock-ebon.vercel.app`).
