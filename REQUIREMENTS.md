# BriefReady Requirements Specification

## 1. Functional Requirements (FR)

- **FR-01 Single-Paste Intake & Immutability**: Accept a single unstructured client message (`1` to `25,000` chars), segment into sentence IDs (`S1, S2...`) with exact character offsets, and preserve `raw_text` immutably.
- **FR-02 Context-Aware Deterministic Ambiguity Scan**: Flag vague adjectives, weak modals, incomplete references, unbounded quantifiers, ambiguous timing, coordination ambiguity, and subjective expectations without blindly flagging numerically bounded terms (e.g., `fast (<200ms)`).
- **FR-03 18-Slot Freelance Scope Ontology**: Evaluate `project_objective`, `project_type`, `target_audience`, `functional_requirements`, `non_functional_requirements`, `deliverables`, `design_expectations`, `content_ownership`, `budget`, `timeline`, `integrations`, `hosting`, `security`, `accessibility`, `maintenance`, `revision_limits`, `acceptance_criteria`, and `definition_of_done` using project-type applicability rules.
- **FR-04 Schema-Locked Local LLM + Transparent Fallback**: Support local Ollama JSON-schema extraction and automatically fall back to deterministic rule extraction when Ollama is unavailable, explicitly disclosing active mode.
- **FR-05 Evidence-Locked Verification Gate**: Block unquoted claims, extra ungrounded numbers/technologies/currencies, and negated statements from Confirmed status; downgrade conditional/ambiguous/conflicting claims to Unclear.
- **FR-06 Tri-State Classification**: Present Confirmed (Green), Unclear (Amber), and Missing (Red `[To be confirmed]`) items separately with zero fabricated quotes.
- **FR-07 Bidirectional Evidence Highlighting**: Clicking a requirement scrolls to and spotlights its exact source span; clicking a highlighted span navigates to its requirement. Support overlapping spans without text corruption.
- **FR-08 Scope Readiness Intelligence (0–100)**: Compute weighted readiness with configurable band thresholds (`0–39`, `40–69`, `70–89`, `90–100`), explicit deduction ledger, and remediation actions.
- **FR-09 Contradiction & Dependency Detection**: Flag conflicting constraints (e.g., static site + login/payments, greenfield rebuild + legacy DB zero-downtime, heavy scope + tiny budget/tight deadline) and missing client assets/credentials.
- **FR-10 Scope Shield**: Generate boundary/exclusion clauses always labelled `Suggested — Requires Client Approval` unless explicitly confirmed.
- **FR-11 Editable Brief, Checklist & Questionnaire**: Support inline editing of all 14 brief sections (updating provenance to `User Edited`/`User Confirmed`), full deliverables CRUD/reordering, and prioritized client questions with live readiness recalculation via `/api/clarify`.
- **FR-12 Export & Copy**: One-click Copy Brief, Copy Deliverables, Copy Questions (Email/WhatsApp format), Copy individual requirement, `.md` download, `.json` download, and print-friendly brief.

## 2. Non-Functional Requirements (NFR)

- **NFR-01 Privacy & Statelessness**: Zero mandatory login, zero permanent server database, zero client-message logging, opt-in `localStorage` draft persistence only.
- **NFR-02 Security**: Untrusted input isolation against prompt injection, XSS-safe React rendering, Pydantic schema validation, payload limits (`25,000` chars), and strict CORS allowlist.
- **NFR-03 Performance**: Deterministic pipeline completes in well under 1 second; target < 10 seconds with local LLM where hardware permits.
- **NFR-04 Accessibility & Responsiveness**: Semantic landmarks, keyboard-accessible buttons/tabs, dark/light high-contrast themes, and responsive layout across desktop, tablet, and mobile viewports.
