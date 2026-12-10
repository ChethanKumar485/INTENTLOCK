"""Dynamic Scope Readiness Intelligence (0–100 Score with Transparent Deductions)."""

from __future__ import annotations

from typing import Dict, List, Optional

from app.config import settings
from app.models.schemas import (
    OntologySlotAssessment,
    ReadinessAssessment,
    ReadinessDeduction,
    RequirementState,
)


def compute_readiness(
    ontology_assessments: List[OntologySlotAssessment],
    ambiguity_count: int,
    contradiction_count: int,
    blocking_questions_count: int,
    thresholds: Optional[Dict[str, int]] = None,
) -> ReadinessAssessment:
    """Compute transparent, weighted 0-100 Scope Readiness Score."""
    applicable = [a for a in ontology_assessments if a.applicability != "not_applicable"]
    mandatory = [a for a in applicable if a.applicability == "mandatory"]
    recommended = [a for a in applicable if a.applicability == "recommended"]

    confirmed_mandatory = sum(1 for a in mandatory if a.status == RequirementState.CONFIRMED)
    unclear_mandatory = sum(1 for a in mandatory if a.status == RequirementState.UNCLEAR)
    missing_mandatory = sum(1 for a in mandatory if a.status == RequirementState.MISSING)

    confirmed_rec = sum(1 for a in recommended if a.status == RequirementState.CONFIRMED)
    unclear_rec = sum(1 for a in recommended if a.status == RequirementState.UNCLEAR)

    # Weight allocation (total 100 max):
    # - Mandatory ontology slots: 65 pts (full credit for Confirmed, 40% partial for Unclear)
    # - Recommended ontology slots: 20 pts (full credit for Confirmed, 40% partial for Unclear)
    # - Acceptance & DoD bonus / gate: 15 pts
    m_total = max(len(mandatory), 1)
    r_total = max(len(recommended), 1)

    mandatory_pts = ((confirmed_mandatory + 0.40 * unclear_mandatory) / m_total) * 65.0
    recommended_pts = ((confirmed_rec + 0.40 * unclear_rec) / r_total) * 20.0

    acc_slot = next((a for a in ontology_assessments if a.slot_key == "acceptance_criteria"), None)
    dod_slot = next((a for a in ontology_assessments if a.slot_key == "definition_of_done"), None)
    acc_pts = 7.5 if (acc_slot and acc_slot.status == RequirementState.CONFIRMED) else (2.5 if (acc_slot and acc_slot.status == RequirementState.UNCLEAR) else 0.0)
    dod_pts = 7.5 if (dod_slot and dod_slot.status == RequirementState.CONFIRMED) else (2.5 if (dod_slot and dod_slot.status == RequirementState.UNCLEAR) else 0.0)

    base_score = mandatory_pts + recommended_pts + acc_pts + dod_pts

    deductions: List[ReadinessDeduction] = []
    improvement_actions: List[str] = []

    if missing_mandatory > 0:
        pen = round(min(30.0, missing_mandatory * 3.5), 1)
        base_score -= pen * 0.15  # already reflected in missing mandatory pts; show explicit loss too
        deductions.append(
            ReadinessDeduction(
                reason=f"{missing_mandatory} mandatory scope decision(s) are missing ([To be confirmed]).",
                points_deducted=round((missing_mandatory / m_total) * 65.0, 1),
                remediation_action="Answer the Blocking Client Questions for missing mandatory slots (timeline, budget, deliverables, content owner, DoD).",
            )
        )
        improvement_actions.append("Confirm missing mandatory decisions with the client before issuing a fixed quote.")

    if ambiguity_count > 0:
        amb_pen = round(min(18.0, ambiguity_count * 3.0), 1)
        base_score -= amb_pen
        deductions.append(
            ReadinessDeduction(
                reason=f"{ambiguity_count} ambiguous or subjective phrase(s) detected in client text.",
                points_deducted=amb_pen,
                remediation_action="Replace vague adjectives/timing ('modern', 'quickly', 'a few') with concrete examples, counts, and dates.",
            )
        )
        improvement_actions.append(f"Clarify {ambiguity_count} ambiguous phrasing indicator(s) via targeted client questions.")

    if contradiction_count > 0:
        con_pen = round(min(28.0, contradiction_count * 14.0), 1)
        base_score -= con_pen
        deductions.append(
            ReadinessDeduction(
                reason=f"{contradiction_count} cross-sentence contradiction or dependency conflict(s) detected.",
                points_deducted=con_pen,
                remediation_action="Resolve conflicting technical/commercial constraints with the client before architecture lock.",
            )
        )
        improvement_actions.append("Resolve flagged contradictions/dependencies prior to kickoff.")

    if not acc_slot or acc_slot.status != RequirementState.CONFIRMED:
        improvement_actions.append("Define measurable Acceptance Criteria with numeric thresholds or pass/fail checks.")
    if not dod_slot or dod_slot.status != RequirementState.CONFIRMED:
        improvement_actions.append("Confirm a named handover approver and Definition of Done.")

    final_score = max(0, min(100, round(base_score)))

    t = thresholds or {}
    not_ready_max = int(t.get("not_ready_max", settings.thresholds.not_ready_max))
    clar_max = int(t.get("clarification_required_max", settings.thresholds.clarification_required_max))
    nearly_max = int(t.get("nearly_ready_max", settings.thresholds.nearly_ready_max))

    if final_score <= not_ready_max:
        band = "Not Ready"
        summary = "Critical scope gaps or conflicts exist. Do not quote fixed pricing or begin coding yet."
    elif final_score <= clar_max:
        band = "Clarification Required"
        summary = "Core intent is visible, but key deliverables, timelines, or acceptance criteria need client confirmation."
    elif final_score <= nearly_max:
        band = "Nearly Ready"
        summary = "Most mandatory slots are grounded; resolve remaining minor ambiguities before final sign-off."
    else:
        band = "Ready for Human Review"
        summary = "High scope clarity achieved across applicable ontology dimensions. Proceed to human contract review."

    return ReadinessAssessment(
        score=final_score,
        band=band,
        summary=summary,
        breakdown={
            "mandatory_coverage_pts": round(mandatory_pts, 1),
            "recommended_coverage_pts": round(recommended_pts, 1),
            "acceptance_and_dod_pts": round(acc_pts + dod_pts, 1),
            "ambiguity_penalty": round(min(18.0, ambiguity_count * 3.0), 1),
            "contradiction_penalty": round(min(28.0, contradiction_count * 14.0), 1),
        },
        deductions=deductions,
        improvement_actions=improvement_actions or ["Review all confirmed quotes and proceed to client sign-off."],
    )


def compute_readiness_from_counts(
    confirmed_count: int,
    unclear_count: int,
    missing_mandatory_count: int,
    missing_recommended_count: int,
    contradiction_count: int,
    has_acceptance_criteria: bool,
    has_client_dependencies_resolved: bool,
    blocking_questions_count: int,
    thresholds: Optional[Dict[str, int]] = None,
) -> ReadinessAssessment:
    """Compute readiness score directly from aggregate counts for POST /api/readiness."""
    total_slots = max(confirmed_count + unclear_count + missing_mandatory_count + missing_recommended_count, 1)
    coverage = ((confirmed_count + 0.4 * unclear_count) / total_slots) * 80.0
    acc_pts = 10.0 if has_acceptance_criteria else 0.0
    dep_pts = 10.0 if has_client_dependencies_resolved else 0.0
    penalties = min(20.0, unclear_count * 2.5) + min(28.0, contradiction_count * 14.0) + min(15.0, blocking_questions_count * 2.0)
    score = max(0, min(100, round(coverage + acc_pts + dep_pts - penalties)))

    t = thresholds or {}
    not_ready_max = int(t.get("not_ready_max", settings.thresholds.not_ready_max))
    clar_max = int(t.get("clarification_required_max", settings.thresholds.clarification_required_max))
    nearly_max = int(t.get("nearly_ready_max", settings.thresholds.nearly_ready_max))

    if score <= not_ready_max:
        band = "Not Ready"
    elif score <= clar_max:
        band = "Clarification Required"
    elif score <= nearly_max:
        band = "Nearly Ready"
    else:
        band = "Ready for Human Review"

    deductions = []
    if missing_mandatory_count > 0:
        deductions.append(ReadinessDeduction(reason=f"{missing_mandatory_count} mandatory slot(s) missing.", points_deducted=round(missing_mandatory_count * 4.0, 1), remediation_action="Confirm missing mandatory items."))
    if contradiction_count > 0:
        deductions.append(ReadinessDeduction(reason=f"{contradiction_count} contradiction(s) unresolved.", points_deducted=round(contradiction_count * 14.0, 1), remediation_action="Resolve conflicting requirements."))

    return ReadinessAssessment(
        score=score,
        band=band,
        summary=f"Calculated score {score}/100 ({band}) across {total_slots} evaluated scope dimensions.",
        breakdown={"coverage_pts": round(coverage, 1), "acceptance_pts": acc_pts, "dependency_pts": dep_pts, "penalties": round(penalties, 1)},
        deductions=deductions,
        improvement_actions=["Confirm missing mandatory slots and clear blocking questions."],
    )
