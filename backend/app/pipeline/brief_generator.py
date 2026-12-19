"""Stage 5 — Ontology Assessment, Brief, Deliverables Checklist & Prioritized Questionnaire."""

from __future__ import annotations

from typing import Dict, List, Optional

from app.models.schemas import (
    AmbiguityFinding,
    BriefSection,
    ClarificationQuestion,
    ClarifyItem,
    ConfirmedRequirement,
    ContradictionAlert,
    DeliverableItem,
    IngestedRequest,
    MissingRequirement,
    OntologySlotAssessment,
    ProjectBrief,
    ProjectType,
    ProvenanceSource,
    QuestionPriority,
    RequirementState,
    ScopeShieldClause,
    UnclearRequirement,
)
from app.pipeline.ontology import ONTOLOGY_SLOTS, get_slot_applicability
from app.pipeline.readiness import compute_readiness
from app.pipeline.scope_shield import generate_scope_shield


def assess_ontology_slots(
    project_type: ProjectType,
    confirmed: List[ConfirmedRequirement],
    unclear: List[UnclearRequirement],
    clarifications: Optional[List[ClarifyItem]] = None,
) -> tuple[List[OntologySlotAssessment], List[MissingRequirement]]:
    """Evaluate all 18 ontology slots and generate Red Missing requirements for absent ones."""
    applicability = get_slot_applicability(project_type)
    clar_map: Dict[str, ClarifyItem] = {c.linked_slot: c for c in (clarifications or []) if c.answer.strip()}

    assessments: List[OntologySlotAssessment] = []
    missing_list: List[MissingRequirement] = []

    for slot_key, spec in ONTOLOGY_SLOTS.items():
        app_level = applicability.get(slot_key, "recommended")

        # Check if user recorded a direct client clarification answer for this slot
        if slot_key in clar_map:
            c_item = clar_map[slot_key]
            assessments.append(
                OntologySlotAssessment(
                    slot_key=slot_key,
                    slot_label=spec.label,
                    applicability=app_level,
                    status=RequirementState.CONFIRMED,
                    summary=f"{c_item.answer.strip()}",
                    evidence_quote=f"[Client Clarification] {c_item.answer.strip()}",
                    provenance=ProvenanceSource.CLIENT_CLARIFICATION,
                    reason_needed=spec.reason_needed,
                    dependency_note=spec.dependency_note,
                )
            )
            continue

        # Special rule: project_type is inferred explicitly when project_type != GENERAL_SOFTWARE
        if slot_key == "project_type" and project_type != ProjectType.GENERAL_SOFTWARE:
            matching_conf = [c for c in confirmed if c.ontology_slot == "project_type"]
            if matching_conf:
                c0 = matching_conf[0]
                assessments.append(
                    OntologySlotAssessment(
                        slot_key=slot_key,
                        slot_label=spec.label,
                        applicability=app_level,
                        status=RequirementState.CONFIRMED,
                        summary=f"{project_type.value.replace('_', ' ').title()} ({c0.evidence_quote})",
                        evidence_quote=c0.evidence_quote,
                        start=c0.start,
                        end=c0.end,
                        provenance=ProvenanceSource.CLIENT_CONFIRMED,
                        reason_needed=spec.reason_needed,
                        dependency_note=spec.dependency_note,
                    )
                )
                continue

        conf_hits = [c for c in confirmed if c.ontology_slot == slot_key]
        unc_hits = [u for u in unclear if u.ontology_slot == slot_key]

        if conf_hits and not unc_hits:
            first = conf_hits[0]
            summary_txt = "; ".join(c.evidence_quote for c in conf_hits[:3])
            assessments.append(
                OntologySlotAssessment(
                    slot_key=slot_key,
                    slot_label=spec.label,
                    applicability=app_level,
                    status=RequirementState.CONFIRMED,
                    summary=summary_txt,
                    evidence_quote=first.evidence_quote,
                    start=first.start,
                    end=first.end,
                    provenance=ProvenanceSource.CLIENT_CONFIRMED,
                    reason_needed=spec.reason_needed,
                    dependency_note=spec.dependency_note,
                )
            )
        elif unc_hits:
            first_u = unc_hits[0]
            combined_prefix = f"Confirmed aspects: {'; '.join(c.evidence_quote for c in conf_hits[:2])}. " if conf_hits else ""
            assessments.append(
                OntologySlotAssessment(
                    slot_key=slot_key,
                    slot_label=spec.label,
                    applicability=app_level,
                    status=RequirementState.UNCLEAR,
                    summary=f"{combined_prefix}Needs clarification on: \"{first_u.original_evidence}\"",
                    evidence_quote=first_u.original_evidence,
                    start=first_u.start,
                    end=first_u.end,
                    provenance=ProvenanceSource.AMBIGUITY_FLAGGED,
                    reason_needed=spec.reason_needed,
                    dependency_note=spec.dependency_note,
                    clarification_question=first_u.clarification_question,
                    priority=QuestionPriority.BLOCKING if app_level == "mandatory" else QuestionPriority.IMPORTANT,
                )
            )
        elif conf_hits:
            first = conf_hits[0]
            assessments.append(
                OntologySlotAssessment(
                    slot_key=slot_key,
                    slot_label=spec.label,
                    applicability=app_level,
                    status=RequirementState.CONFIRMED,
                    summary="; ".join(c.evidence_quote for c in conf_hits[:3]),
                    evidence_quote=first.evidence_quote,
                    start=first.start,
                    end=first.end,
                    provenance=ProvenanceSource.CLIENT_CONFIRMED,
                    reason_needed=spec.reason_needed,
                    dependency_note=spec.dependency_note,
                )
            )
        else:
            # Slot absent from client message
            if app_level == "not_applicable":
                assessments.append(
                    OntologySlotAssessment(
                        slot_key=slot_key,
                        slot_label=spec.label,
                        applicability="not_applicable",
                        status=RequirementState.MISSING,
                        summary="Not applicable for detected project type (optional if client requests later).",
                        provenance=ProvenanceSource.MISSING_TBC,
                        reason_needed=spec.reason_needed,
                        dependency_note=spec.dependency_note,
                        priority=QuestionPriority.OPTIONAL,
                    )
                )
                continue

            prio = QuestionPriority.BLOCKING if app_level == "mandatory" else QuestionPriority.OPTIONAL
            assessments.append(
                OntologySlotAssessment(
                    slot_key=slot_key,
                    slot_label=spec.label,
                    applicability=app_level,
                    status=RequirementState.MISSING,
                    summary="[To be confirmed]",
                    provenance=ProvenanceSource.MISSING_TBC,
                    reason_needed=spec.reason_needed,
                    dependency_note=spec.dependency_note,
                    clarification_question=spec.default_question,
                    priority=prio,
                )
            )
            missing_list.append(
                MissingRequirement(
                    id=f"MISS-{len(missing_list) + 1:03d}",
                    ontology_slot=slot_key,
                    missing_requirement=spec.label,
                    reason_needed=spec.reason_needed,
                    project_dependency=spec.dependency_note,
                    priority=prio,
                    clarification_question=spec.default_question,
                    status="[To be confirmed]",
                    provenance=ProvenanceSource.MISSING_TBC,
                )
            )

    return assessments, missing_list


def build_deliverables(
    confirmed: List[ConfirmedRequirement],
    unclear: List[UnclearRequirement],
    ontology_assessments: List[OntologySlotAssessment],
) -> List[DeliverableItem]:
    """Generate interactive Deliverables Checklist strictly grounded in stated requests."""
    items: List[DeliverableItem] = []
    seen_quotes: set[str] = set()

    acc_slot = next((a for a in ontology_assessments if a.slot_key == "acceptance_criteria"), None)
    acc_text = (
        acc_slot.summary
        if acc_slot and acc_slot.status == RequirementState.CONFIRMED
        else "Pending Clarification"
    )
    content_slot = next((a for a in ontology_assessments if a.slot_key == "content_ownership"), None)
    dep_text = (
        "Pending client content/assets"
        if not content_slot or content_slot.status != RequirementState.CONFIRMED
        else f"Content: {content_slot.summary}"
    )

    # Prioritize explicit deliverables, functional requirements, and project objective/type
    for c in confirmed:
        if c.ontology_slot not in ("deliverables", "functional_requirements", "project_type", "project_objective"):
            continue
        if c.category_tag == "explicit_exclusion":
            continue
        q_norm = c.evidence_quote.lower().strip()
        if q_norm in seen_quotes:
            continue
        seen_quotes.add(q_norm)
        items.append(
            DeliverableItem(
                id=f"DEL-{len(items) + 1:03d}",
                name=c.title,
                description=c.description,
                requirement_source=f"Confirmed ({c.sentence_id})",
                evidence_quote=c.evidence_quote,
                start=c.start,
                end=c.end,
                acceptance_criteria=acc_text,
                dependencies=dep_text,
                completed=False,
                provenance=ProvenanceSource.CLIENT_CONFIRMED,
            )
        )

    # Also include Unclear deliverables/features explicitly flagged as pending clarification
    for u in unclear:
        if u.ontology_slot not in ("deliverables", "functional_requirements", "non_functional_requirements"):
            continue
        q_norm = u.original_evidence.lower().strip()
        if q_norm in seen_quotes:
            continue
        seen_quotes.add(q_norm)
        items.append(
            DeliverableItem(
                id=f"DEL-{len(items) + 1:03d}",
                name=f"Clarify: {u.original_evidence[:54]}",
                description=f"Mentioned with ambiguity ({u.reason_for_ambiguity})",
                requirement_source=f"Unclear ({u.sentence_id})",
                evidence_quote=u.original_evidence,
                start=u.start,
                end=u.end,
                acceptance_criteria="Pending Clarification",
                dependencies=dep_text,
                completed=False,
                provenance=ProvenanceSource.AMBIGUITY_FLAGGED,
            )
        )

    return items


def build_questions(
    unclear: List[UnclearRequirement],
    missing: List[MissingRequirement],
    contradictions: List[ContradictionAlert],
    clarifications: Optional[List[ClarifyItem]] = None,
) -> List[ClarificationQuestion]:
    """Generate non-repetitive, prioritized client clarification questions."""
    questions: List[ClarificationQuestion] = []
    seen_q_norms: set[str] = set()
    clar_by_slot: Dict[str, ClarifyItem] = {c.linked_slot: c for c in (clarifications or []) if c.answer.strip()}

    def add_q(
        priority: QuestionPriority,
        category: str,
        impact_area: str,
        q_text: str,
        slot: str,
        quote: Optional[str] = None,
    ) -> None:
        norm = " ".join(q_text.lower().split())
        if norm in seen_q_norms:
            return
        seen_q_norms.add(norm)
        ans_item = clar_by_slot.get(slot)
        questions.append(
            ClarificationQuestion(
                id=f"Q-{len(questions) + 1:03d}",
                priority=priority,
                category=category,
                impact_area=impact_area,  # type: ignore[arg-type]
                question=q_text,
                linked_slot=slot,
                evidence_quote=quote,
                answer=ans_item.answer if ans_item else None,
            )
        )

    # 1. Contradictions are always Blocking
    for c in contradictions:
        add_q(QuestionPriority.BLOCKING, "Contradiction / Dependency", "architecture", c.clarification_question, "functional_requirements", c.involved_quotes[0] if c.involved_quotes else None)

    # 2. Mandatory Missing items -> Blocking
    for m in missing:
        spec = ONTOLOGY_SLOTS.get(m.ontology_slot)
        impact = spec.impact_area if spec else "estimation"
        add_q(m.priority, m.missing_requirement, impact, m.clarification_question, m.ontology_slot)

    # 3. Unclear ambiguities -> Important (or Blocking if timeline/budget/acceptance)
    for u in unclear:
        prio = (
            QuestionPriority.BLOCKING
            if u.ontology_slot in ("timeline", "budget", "acceptance_criteria", "deliverables")
            else QuestionPriority.IMPORTANT
        )
        spec = ONTOLOGY_SLOTS.get(u.ontology_slot)
        impact = spec.impact_area if spec else "estimation"
        add_q(prio, f"Clarify: {u.ambiguous_expression}", impact, u.clarification_question, u.ontology_slot, u.original_evidence)

    # Sort: blocking -> important -> optional
    rank = {QuestionPriority.BLOCKING: 0, QuestionPriority.IMPORTANT: 1, QuestionPriority.OPTIONAL: 2}
    questions.sort(key=lambda q: rank[q.priority])
    for idx, q in enumerate(questions, start=1):
        q.id = f"Q-{idx:03d}"

    return questions


def build_project_brief(
    ingested: IngestedRequest,
    project_type: ProjectType,
    confirmed: List[ConfirmedRequirement],
    unclear: List[UnclearRequirement],
    missing: List[MissingRequirement],
    ontology_assessments: List[OntologySlotAssessment],
    deliverables: List[DeliverableItem],
    questions: List[ClarificationQuestion],
    scope_shield: List[ScopeShieldClause],
    readiness_summary: str,
    readiness_score: int,
    readiness_band: str,
) -> ProjectBrief:
    """Assemble the 14-section editable Project Brief preserving provenance."""
    by_slot = {a.slot_key: a for a in ontology_assessments}

    obj_slot = by_slot.get("project_objective")
    type_label = project_type.value.replace("_", " ").title()
    title = f"{type_label} — Evidence-Locked Project Brief"

    func_lines = [f"- {c.title} (Quote: \"{c.evidence_quote}\")" for c in confirmed if c.ontology_slot in ("functional_requirements", "deliverables", "integrations")]
    nfr_lines = [f"- {c.title} (Quote: \"{c.evidence_quote}\")" for c in confirmed if c.ontology_slot in ("non_functional_requirements", "security", "accessibility", "hosting")]

    sections: List[BriefSection] = [
        BriefSection(
            key="project_title",
            title="1. Project Title",
            content=title,
            provenance=ProvenanceSource.CLIENT_CONFIRMED if confirmed else ProvenanceSource.MISSING_TBC,
        ),
        BriefSection(
            key="project_objective",
            title="2. Project Objective",
            content=obj_slot.summary if obj_slot else "[To be confirmed]",
            provenance=obj_slot.provenance if obj_slot else ProvenanceSource.MISSING_TBC,
            evidence_quotes=[obj_slot.evidence_quote] if obj_slot and obj_slot.evidence_quote else [],
        ),
        BriefSection(
            key="project_overview",
            title="3. Project Overview",
            content=(
                f"Detected Project Type: {type_label}. "
                f"Analyzed {ingested.token_count} words across {len(ingested.sentences)} sentence(s). "
                f"Verified {len(confirmed)} confirmed item(s), flagged {len(unclear)} unclear phrase(s), and isolated {len(missing)} missing decision(s) as [To be confirmed]."
            ),
            provenance=ProvenanceSource.CLIENT_CONFIRMED,
        ),
        BriefSection(
            key="confirmed_scope",
            title="4. Confirmed Scope",
            content="\n".join(f"- {c.description} [Quote: \"{c.evidence_quote}\"]" for c in confirmed) or "No fully unambiguous confirmed scope items yet.",
            provenance=ProvenanceSource.CLIENT_CONFIRMED if confirmed else ProvenanceSource.MISSING_TBC,
            evidence_quotes=[c.evidence_quote for c in confirmed],
        ),
        BriefSection(
            key="functional_requirements",
            title="5. Functional Requirements",
            content="\n".join(func_lines) or "[To be confirmed — no unambiguous functional details locked yet]",
            provenance=ProvenanceSource.CLIENT_CONFIRMED if func_lines else ProvenanceSource.MISSING_TBC,
        ),
        BriefSection(
            key="non_functional_requirements",
            title="6. Non-Functional Requirements",
            content="\n".join(nfr_lines) or "[To be confirmed — performance, hosting, security, and accessibility targets absent]",
            provenance=ProvenanceSource.CLIENT_CONFIRMED if nfr_lines else ProvenanceSource.MISSING_TBC,
        ),
        BriefSection(
            key="deliverables",
            title="7. Deliverables",
            content="\n".join(f"- {d.name} ({d.requirement_source} | Acceptance: {d.acceptance_criteria})" for d in deliverables) or "[To be confirmed]",
            provenance=ProvenanceSource.CLIENT_CONFIRMED if deliverables else ProvenanceSource.MISSING_TBC,
        ),
        BriefSection(
            key="dependencies",
            title="8. Dependencies",
            content=(
                f"- Content Ownership: {by_slot['content_ownership'].summary}\n"
                f"- Hosting & Access: {by_slot['hosting'].summary}\n"
                f"- Third-Party Integrations: {by_slot['integrations'].summary}"
            ),
            provenance=ProvenanceSource.MISSING_TBC,
        ),
        BriefSection(
            key="unclear_decisions",
            title="9. Unclear Decisions",
            content="\n".join(f"- \"{u.original_evidence}\" — {u.reason_for_ambiguity}" for u in unclear) or "No ambiguous wording detected.",
            provenance=ProvenanceSource.AMBIGUITY_FLAGGED,
            evidence_quotes=[u.original_evidence for u in unclear],
        ),
        BriefSection(
            key="missing_decisions",
            title="10. Missing Decisions",
            content="\n".join(f"- {m.missing_requirement}: [To be confirmed] ({m.reason_needed})" for m in missing) or "All applicable ontology slots are covered.",
            provenance=ProvenanceSource.MISSING_TBC,
        ),
        BriefSection(
            key="suggested_exclusions",
            title="11. Suggested Scope Exclusions",
            content="\n".join(f"- [{s.label}] {s.topic}: {s.clause_text}" for s in scope_shield),
            provenance=ProvenanceSource.SUGGESTED_REQUIRES_APPROVAL,
        ),
        BriefSection(
            key="acceptance_criteria",
            title="12. Acceptance Criteria & Definition of Done",
            content=(
                f"- Acceptance Criteria: {by_slot['acceptance_criteria'].summary}\n"
                f"- Definition of Done: {by_slot['definition_of_done'].summary}"
            ),
            provenance=by_slot["acceptance_criteria"].provenance,
        ),
        BriefSection(
            key="client_questions",
            title="13. Prioritized Client Questions",
            content="\n".join(f"{idx}. [{q.priority.value.upper()}] {q.question}" for idx, q in enumerate(questions[:8], 1)) or "No open client questions.",
            provenance=ProvenanceSource.MISSING_TBC,
        ),
        BriefSection(
            key="readiness_assessment",
            title="14. Readiness Assessment",
            content=f"Score: {readiness_score}/100 ({readiness_band}). {readiness_summary} (Advisory planning score; never constitutes contractual approval.)",
            provenance=ProvenanceSource.CLIENT_CONFIRMED,
        ),
    ]

    return ProjectBrief(project_title=title, project_type=project_type, sections=sections)


async def run_full_pipeline(
    raw_text: str,
    prefer_llm: bool = True,
    thresholds: Optional[Dict[str, int]] = None,
    clarifications: Optional[List[ClarifyItem]] = None,
):
    """Execute the complete 5-stage Hybrid Requirement Intelligence Engine."""
    import time
    from app.models.schemas import AnalysisResponse, InferenceStatus
    from app.pipeline.contradictions import detect_contradictions_and_dependencies
    from app.pipeline.ingestion import ingest_request
    from app.pipeline.llm_extractor import extract_with_ollama, run_deterministic_extraction
    from app.pipeline.nlp_scanner import scan_ambiguities
    from app.pipeline.verification_gate import run_verification_gate

    t0 = time.perf_counter()

    # Stage 1: Ingestion
    ingested = ingest_request(raw_text)

    # Stage 2: Deterministic NLP Scan
    nlp_engine, ambiguities = scan_ambiguities(ingested)

    # Stage 3: Schema-Locked Hosted/Local LLM Extraction or Transparent Deterministic Fallback
    fallback_reason: Optional[str] = None
    inference_mode = "deterministic_fallback"
    model_name = "deterministic_rule_engine"
    llm_provider = "deterministic"
    provider_state = "deterministic_fallback"
    prompt_tokens = 0
    completion_tokens = 0
    extracted_at: Optional[str] = None

    from datetime import datetime, timezone
    from app.pipeline.llm_extractor import extract_with_hosted_or_local_llm

    if prefer_llm:
        try:
            candidates, project_type, model_name, llm_meta = await extract_with_hosted_or_local_llm(
                ingested, ambiguities
            )
            inference_mode = llm_meta.get("mode", "ollama")
            llm_provider = llm_meta.get("provider", "ollama")
            provider_state = llm_meta.get("provider_state", "local_ollama_active")
            prompt_tokens = int(llm_meta.get("prompt_tokens") or 0)
            completion_tokens = int(llm_meta.get("completion_tokens") or 0)
            extracted_at = llm_meta.get("extracted_at")
        except Exception as exc:
            fallback_reason = str(exc)
            candidates, project_type = run_deterministic_extraction(ingested, ambiguities)
            if "configuration" in fallback_reason.lower() or "missing" in fallback_reason.lower() or "unset" in fallback_reason.lower():
                provider_state = "configuration_required"
            elif "unreachable" in fallback_reason.lower() or "failed" in fallback_reason.lower():
                provider_state = "provider_unavailable"
    else:
        fallback_reason = "Deterministic mode requested by caller (prefer_llm=false)."
        candidates, project_type = run_deterministic_extraction(ingested, ambiguities)

    extracted_at = extracted_at or datetime.now(timezone.utc).isoformat()

    # Contradiction & Dependency Detection
    contradictions = detect_contradictions_and_dependencies(ingested)

    # Stage 4: Evidence-Locked Verification Gate
    confirmed, unclear, audit = run_verification_gate(ingested, ambiguities, candidates, contradictions)

    # Stage 5: Ontology Assessment, Deliverables, Questions, Scope Shield, Readiness & Brief
    ontology_assessments, missing = assess_ontology_slots(project_type, confirmed, unclear, clarifications)
    deliverables = build_deliverables(confirmed, unclear, ontology_assessments)
    questions = build_questions(unclear, missing, contradictions, clarifications)
    scope_shield = generate_scope_shield(project_type, ontology_assessments)

    blocking_count = sum(1 for q in questions if q.priority == QuestionPriority.BLOCKING and not q.answer)
    # Count remaining unresolved ambiguities (exclude ambiguities whose slot was explicitly clarified)
    clarified_slots = {c.linked_slot for c in (clarifications or []) if c.answer.strip()}
    unresolved_amb_count = sum(1 for u in unclear if u.ontology_slot not in clarified_slots)

    readiness = compute_readiness(
        ontology_assessments=ontology_assessments,
        ambiguity_count=unresolved_amb_count,
        contradiction_count=len(contradictions),
        blocking_questions_count=blocking_count,
        thresholds=thresholds,
    )

    brief = build_project_brief(
        ingested=ingested,
        project_type=project_type,
        confirmed=confirmed,
        unclear=unclear,
        missing=missing,
        ontology_assessments=ontology_assessments,
        deliverables=deliverables,
        questions=questions,
        scope_shield=scope_shield,
        readiness_summary=readiness.summary,
        readiness_score=readiness.score,
        readiness_band=readiness.band,
    )

    risk_indicators: List[str] = []
    if ingested.injection_alerts:
        risk_indicators.append(
            f"Prompt-injection pattern detected ({len(ingested.injection_alerts)}) — isolated as untrusted data."
        )
    for c in contradictions:
        risk_indicators.append(f"{c.title}: {c.description}")
    if blocking_count > 0:
        risk_indicators.append(f"{blocking_count} blocking client decision(s) must be confirmed before quoting.")

    elapsed_ms = int((time.perf_counter() - t0) * 1000)

    return AnalysisResponse(
        inference=InferenceStatus(
            mode=inference_mode,  # type: ignore[arg-type]
            model_name=model_name,
            nlp_engine=nlp_engine,
            fallback_reason=fallback_reason,
            processing_ms=elapsed_ms,
            provider=llm_provider,
            provider_state=provider_state,  # type: ignore[arg-type]
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            extracted_at=extracted_at,
        ),
        ingested=ingested,
        ambiguity_findings=ambiguities,
        ontology_assessments=ontology_assessments,
        verification_audit=audit,
        confirmed_requirements=confirmed,
        unclear_requirements=unclear,
        missing_requirements=missing,
        contradictions=contradictions,
        deliverables=deliverables,
        questions=questions,
        scope_shield=scope_shield,
        readiness=readiness,
        brief=brief,
        risk_indicators=risk_indicators,
        clarification_evidence=clarifications or [],
    )
