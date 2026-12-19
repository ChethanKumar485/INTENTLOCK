"""Feature 2: FailureLens — Deterministic, Explainable Pre-Development Risk Intelligence."""

from __future__ import annotations

import json
import re
from typing import Any, Dict, List, Optional

from app.intelligence.conflict_dna import normalize_budget_values, normalize_durations_days


def evaluate_project_risk(
    *,
    project: Dict[str, Any],
    graph_data: Optional[Dict[str, Any]] = None,
    cross_conflicts: Optional[List[Dict[str, Any]]] = None,
    proof_state: Optional[Dict[str, Any]] = None,
    thresholds: Optional[Dict[str, int]] = None,
) -> Dict[str, Any]:
    """Deterministically compute FailureLens Risk Score (0-100), strictly separate from Readiness Score."""
    reqs = [r for r in (project.get("requirements") or []) if r.get("status", "active") == "active"]
    confirmed = [r for r in reqs if r.get("state") == "confirmed"]
    unclear = [r for r in reqs if r.get("state") == "unclear"]
    questions = list(project.get("questions") or [])
    brief = project.get("brief") or {}
    combined_text = " ".join(
        [
            f"{r.get('title', '')} {r.get('description', '')} {r.get('evidence_quote', '')}"
            for r in reqs
        ]
        + [json.dumps(brief)]
        + [str(q.get("answer") or "") for q in questions]
    )

    confirmed_slots = {r["ontology_slot"] for r in confirmed}
    answered_slots = {
        q.get("linked_slot")
        for q in questions
        if q.get("answer") or q.get("reconciliation_status") in ("Answered — Verified", "Resolved")
    }
    covered_slots = confirmed_slots | answered_slots

    factors: List[Dict[str, Any]] = []
    insufficient_inputs: List[str] = []

    # Check data completeness for Assessment Confidence
    for key, lbl in (
        ("budget", "Confirmed numeric budget"),
        ("timeline", "Explicit deadline / duration"),
        ("acceptance_criteria", "Measurable acceptance criteria"),
        ("content_ownership", "Client content/credential responsibility"),
    ):
        if key not in covered_slots:
            insufficient_inputs.append(lbl)

    # 1. Incomplete Requirements & Open Blocking Questions
    open_blocking = [
        q
        for q in questions
        if str(q.get("priority", "")).lower() == "blocking"
        and not q.get("answer")
        and str(q.get("reconciliation_status") or "Open") not in ("Answered — Verified", "Resolved")
    ]
    if open_blocking:
        pts = min(20.0, round(len(open_blocking) * 4.0, 1))
        factors.append(
            {
                "title": f"{len(open_blocking)} Mandatory Blocking Clarification(s) Unresolved",
                "category": "Incomplete Requirements",
                "severity": "critical" if len(open_blocking) >= 4 else "high",
                "score_contribution": pts,
                "triggering_condition": f"{len(open_blocking)} blocking client questions remain unanswered.",
                "affected_requirements": [q.get("linked_slot", "general") for q in open_blocking[:6]],
                "supporting_evidence": [str(q.get("question", "")) for q in open_blocking[:3]],
                "potential_consequences": "Fixed-price quoting or coding without resolving blocking questions leads to rework and missed expectations.",
                "recommended_mitigation": "Collect verified client answers via Email Sync or Client Portal before kickoff.",
                "stakeholder": "Client & Project Owner",
            }
        )

    # 2. Ambiguous Expectations
    if unclear:
        pts = min(10.0, round(len(unclear) * 2.5, 1))
        factors.append(
            {
                "title": f"{len(unclear)} Ambiguous / Subjective Phrase(s) Present",
                "category": "Ambiguous Client Expectations",
                "severity": "moderate" if len(unclear) <= 2 else "high",
                "score_contribution": pts,
                "triggering_condition": "Subjective adjectives or unbounded quantifiers flagged by Stage 2 NLP scanner.",
                "affected_requirements": [u.get("ontology_slot", "general") for u in unclear[:5]],
                "supporting_evidence": [u.get("evidence_quote", u.get("title", "")) for u in unclear[:3]],
                "potential_consequences": "Divergent visual/functional interpretation during acceptance testing.",
                "recommended_mitigation": "Replace vague phrasing with quantitative benchmarks or reference screens.",
                "stakeholder": "Client",
            }
        )

    # 3. Unresolved Contradictions (sync_engine conflicts + ConflictDNA cross_conflicts)
    open_local_c = [c for c in (project.get("conflicts") or []) if c.get("resolution_status", "open") == "open"]
    open_cross_c = [c for c in (cross_conflicts or []) if c.get("resolution_status", "open") == "open"]
    total_open_conflicts = len(open_local_c) + len(open_cross_c)
    if total_open_conflicts > 0:
        pts = min(22.0, round(total_open_conflicts * 11.0, 1))
        ev_quotes = [
            f"{c.get('existing_quote') or c.get('source_a_quote', '')} <> {c.get('new_quote') or c.get('source_b_quote', '')}"
            for c in (open_local_c + open_cross_c)[:3]
        ]
        factors.append(
            {
                "title": f"{total_open_conflicts} Unresolved Contradictory Commitment(s)",
                "category": "Unresolved Contradictions",
                "severity": "critical",
                "score_contribution": pts,
                "triggering_condition": "Conflicting values or scope claims detected across emails/documents/baselines.",
                "affected_requirements": [
                    str(c.get("affected_slot") or c.get("ontology_slot") or "general")
                    for c in (open_local_c + open_cross_c)[:5]
                ],
                "supporting_evidence": ev_quotes,
                "potential_consequences": "Engineers may build against superseded or rejected commitments causing contractual disputes.",
                "recommended_mitigation": "Reconcile conflicting quotes in ConflictDNA and lock via Change Request.",
                "stakeholder": "Project Owner & Client",
            }
        )

    # 4. IntentGraph Unresolved Dependencies & Cycles
    analytics = (graph_data or {}).get("analytics") or {}
    unresolved_prereqs = analytics.get("critical_prerequisites") or []
    has_cycles = bool(analytics.get("has_circular_dependency"))
    if unresolved_prereqs or has_cycles:
        pts = min(16.0, round(len(unresolved_prereqs) * 2.5 + (8.0 if has_cycles else 0.0), 1))
        factors.append(
            {
                "title": f"{len(unresolved_prereqs)} Overlooked Technical/Operational Prerequisite(s)",
                "category": "Missing Dependencies",
                "severity": "high" if (len(unresolved_prereqs) >= 3 or has_cycles) else "moderate",
                "score_contribution": pts,
                "triggering_condition": "IntentGraph identified unconfirmed payment, auth, security, or integration prerequisites.",
                "affected_requirements": [p.get("label", "") for p in unresolved_prereqs[:5]],
                "supporting_evidence": [p.get("label", "") for p in unresolved_prereqs[:4]],
                "potential_consequences": "Mid-sprint integration blockers when external gateways, webhooks, or schemas remain undefined.",
                "recommended_mitigation": "Review IntentGraph dependencies and convert critical gaps into client questions.",
                "stakeholder": "Tech Lead",
            }
        )

    # 5. Feature Complexity vs Timeline & Budget Feasibility
    feature_hits = sum(
        1
        for kw in ("auth", "login", "product", "catalog", "payment", "stripe", "razorpay", "delivery", "tracking", "admin", "dashboard")
        if re.search(rf"(?i)\b{kw}\b", combined_text)
    )
    durations = normalize_durations_days(combined_text)
    budgets = normalize_budget_values(combined_text)

    if durations and min(d for d, _ in durations) <= 35 and feature_hits >= 3:
        min_d, raw_d = min(durations, key=lambda x: x[0])
        factors.append(
            {
                "title": f"Compressed Delivery Window ({raw_d}) for {feature_hits}-Module Scope",
                "category": "Unrealistic Deadlines",
                "severity": "critical" if min_d <= 21 else "high",
                "score_contribution": 12.0 if min_d <= 21 else 9.0,
                "triggering_condition": f"Deadline {raw_d} paired with complex multi-module scope (auth, catalog, payments, or tracking).",
                "affected_requirements": ["timeline", "functional_requirements"],
                "supporting_evidence": [f"Duration: {raw_d}", f"Detected scope modules: {feature_hits}"],
                "potential_consequences": "Insufficient buffer for payment gateway verification, security testing, and client UAT.",
                "recommended_mitigation": "Simulate phased MVP delivery in IntentTwin or extend deadline before sign-off.",
                "stakeholder": "Project Manager & Client",
            }
        )

    if budgets:
        curr, min_b, raw_b = min(budgets, key=lambda x: x[1])
        is_tight_inr = curr == "INR" and min_b <= 75000 and feature_hits >= 3
        is_tight_usd = curr == "USD" and min_b <= 1500 and feature_hits >= 3
        if is_tight_inr or is_tight_usd:
            factors.append(
                {
                    "title": f"Tight Budget Constraint ({raw_b}) vs Multi-Integration Scope",
                    "category": "Insufficient Budgets",
                    "severity": "high",
                    "score_contribution": 10.0,
                    "triggering_condition": f"Stated budget {raw_b} requires balancing against {feature_hits} complex functional areas.",
                    "affected_requirements": ["budget", "functional_requirements"],
                    "supporting_evidence": [f"Budget stated: {raw_b}", f"Complexity modules: {feature_hits}"],
                    "potential_consequences": "High risk of margin overrun or dropping security/testing coverage under cost pressure.",
                    "recommended_mitigation": "Run IntentTwin budget simulation and lock Phase 1 MVP boundaries via Scope Shield.",
                    "stakeholder": "Project Owner & Client",
                }
            )

    # 6. Missing Acceptance Criteria & Security Gaps
    if "acceptance_criteria" not in covered_slots:
        factors.append(
            {
                "title": "Missing Measurable Acceptance Criteria",
                "category": "Missing Acceptance Criteria",
                "severity": "high",
                "score_contribution": 8.0,
                "triggering_condition": "No objective pass/fail threshold or Definition of Done confirmed.",
                "affected_requirements": ["acceptance_criteria", "definition_of_done"],
                "supporting_evidence": ["Slot 'acceptance_criteria' is unconfirmed."],
                "potential_consequences": "Delivery sign-off can stall indefinitely without objective verification checks.",
                "recommended_mitigation": "Generate Given-When-Then criteria in ProofChain and obtain client approval.",
                "stakeholder": "QA Lead & Client",
            }
        )

    if feature_hits >= 2 and "security" not in covered_slots:
        factors.append(
            {
                "title": "Security & Data Privacy Controls Undefined for Auth/Payments",
                "category": "Security Vulnerabilities",
                "severity": "high",
                "score_contribution": 8.0,
                "triggering_condition": "Authentication/payment features requested without explicit security, encryption, or webhook-verification criteria.",
                "affected_requirements": ["security", "integrations"],
                "supporting_evidence": ["No verified security slot alongside payment/auth requirements."],
                "potential_consequences": "Exposure of customer PII, payment callbacks, or session tokens.",
                "recommended_mitigation": "Confirm OAuth/session policy, HTTPS, and gateway webhook verification requirements.",
                "stakeholder": "Security / Backend Lead",
            }
        )

    # 7. Unapproved Scope Clauses / Baseline Governance
    has_baseline = bool(project.get("active_baseline_version_id") or project.get("active_baseline_label"))
    if not has_baseline:
        factors.append(
            {
                "title": "Unfrozen Draft Scope — No Client-Approved Immutable Baseline",
                "category": "Scope Creep",
                "severity": "moderate",
                "score_contribution": 5.0,
                "triggering_condition": "Project has no signed immutable v1.0 baseline or approved Scope Shield clauses yet.",
                "affected_requirements": ["scope_exclusions"],
                "supporting_evidence": ["active_baseline_label is empty."],
                "potential_consequences": "Informal client additions can bypass formal change control.",
                "recommended_mitigation": "Issue scoped Client Portal link and obtain formal v1.0 sign-off.",
                "stakeholder": "Project Owner",
            }
        )

    if "content_ownership" not in covered_slots:
        factors.append(
            {
                "title": "Undefined Client-Provided Assets & Credential Ownership",
                "category": "Client-Side Delays",
                "severity": "moderate",
                "score_contribution": 5.0,
                "triggering_condition": "No owner or cutoff date specified for product data, branding copy, or sandbox keys.",
                "affected_requirements": ["content_ownership"],
                "supporting_evidence": ["Slot 'content_ownership' unconfirmed."],
                "potential_consequences": "Testing and launch stall waiting on third-party keys or final assets.",
                "recommended_mitigation": "Lock client asset delivery milestone inside the Client Sign-Off Portal.",
                "stakeholder": "Client",
            }
        )

    # Deterministic Normalized Risk Score (0-100)
    raw_sum = sum(float(f["score_contribution"]) for f in factors)
    risk_score = max(0, min(100, round(raw_sum)))

    t = thresholds or {}
    low_max = int(t.get("low_max", 25))
    mod_max = int(t.get("moderate_max", 50))
    high_max = int(t.get("high_max", 75))

    if risk_score <= low_max:
        band = "Low Risk"
    elif risk_score <= mod_max:
        band = "Moderate Risk"
    elif risk_score <= high_max:
        band = "High Risk"
    else:
        band = "Critical Risk"

    if len(insufficient_inputs) >= 3 or len(confirmed) <= 1:
        confidence = "Low — Insufficient Inputs"
    elif len(insufficient_inputs) >= 1:
        confidence = "Moderate"
    else:
        confidence = "High"

    # Heatmap grouped by pillar
    heatmap: Dict[str, Dict[str, Any]] = {
        "Requirements & Scope": {"count": 0, "score": 0.0},
        "Dependencies & Architecture": {"count": 0, "score": 0.0},
        "Timeline & Budget": {"count": 0, "score": 0.0},
        "Security & Acceptance": {"count": 0, "score": 0.0},
    }
    for f in factors:
        cat = f["category"]
        if cat in ("Incomplete Requirements", "Ambiguous Client Expectations", "Scope Creep", "Client-Side Delays"):
            bucket = "Requirements & Scope"
        elif cat in ("Unresolved Contradictions", "Missing Dependencies"):
            bucket = "Dependencies & Architecture"
        elif cat in ("Unrealistic Deadlines", "Insufficient Budgets"):
            bucket = "Timeline & Budget"
        else:
            bucket = "Security & Acceptance"
        heatmap[bucket]["count"] += 1
        heatmap[bucket]["score"] = round(heatmap[bucket]["score"] + float(f["score_contribution"]), 1)

    top_factors = [f["title"] for f in sorted(factors, key=lambda x: x["score_contribution"], reverse=True)[:4]]
    readiness_snapshot = int(project.get("readiness_score") or 0)
    summary = (
        f"FailureLens Score {risk_score}/100 ({band}, Confidence: {confidence}). "
        f"Evaluated independently of Readiness Score ({readiness_snapshot}/100), measuring implementation, "
        f"dependency, timeline, budget, contradiction, and security exposure."
    )

    return {
        "brief_version_label": project.get("active_baseline_label") or "draft",
        "risk_score": risk_score,
        "risk_band": band,
        "assessment_confidence": confidence,
        "insufficient_inputs": insufficient_inputs,
        "top_factors": top_factors,
        "heatmap": heatmap,
        "readiness_score_snapshot": readiness_snapshot,
        "explanation_summary": summary,
        "factors": factors,
        "disclaimer": (
            "Risk score and severity bands use configurable deterministic heuristics—not probabilistic failure predictions."
        ),
    }
