"""FastAPI router for Unified Predictive Intelligence Center:
IntentGraph, ConflictDNA, FailureLens, IntentTwin, and ProofChain.
"""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Literal, Optional

from fastapi import APIRouter, File, Form, HTTPException, Request, Response, UploadFile, status
from pydantic import BaseModel, Field

from app.db.database import get_db
from app.db.repository import WorkspaceRepository
from app.intelligence.conflict_dna import (
    AUTHORITY_LEVELS,
    parse_uploaded_document,
    run_cross_document_conflict_scan,
)
from app.intelligence.failure_lens import evaluate_project_risk
from app.intelligence.intent_graph import build_project_intent_graph, compute_graph_analytics
from app.intelligence.intent_twin import (
    build_digital_twin_snapshot,
    compare_scenarios,
    execute_simulation,
)
from app.intelligence.proof_chain import (
    build_traceability_matrix_and_metrics,
    fetch_github_repo_metadata,
    generate_proofchain_proposals,
)
from app.portal_versioning import analyze_scope_change_impact, compute_requirement_diff
from app.pipeline.brief_generator import run_full_pipeline
from app.routes_email import _require_existing_session, _resolve_or_create_session

intelligence_router = APIRouter(tags=["Predictive Intelligence Center"])


def _repo() -> WorkspaceRepository:
    return WorkspaceRepository(get_db())


def _require_project(repo: WorkspaceRepository, user_id: str, project_id: str) -> Dict[str, Any]:
    proj = repo.get_project_detail(user_id, project_id)
    if not proj:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found for current workspace.")
    return proj


# ------------------------------------------------------------------
# Request Schemas
# ------------------------------------------------------------------
class CreateProjectFromTextRequest(BaseModel):
    name: str = Field(min_length=2, max_length=140)
    client_name: str = Field(default="", max_length=120)
    client_email: str = Field(default="", max_length=254)
    raw_text: str = Field(min_length=10, max_length=25000)
    prefer_llm: bool = True


class GraphEdgeReviewRequest(BaseModel):
    decision: Literal["approved", "rejected", "converted_to_question", "pending_review"]
    create_question: bool = False
    question_text: str = Field(default="", max_length=500)
    linked_slot: str = Field(default="functional_requirements", max_length=80)


class DocumentTextUploadRequest(BaseModel):
    title: str = Field(min_length=2, max_length=160)
    doc_type: Literal["proposal", "contract", "meeting_transcript", "notes", "approved_baseline"] = "proposal"
    source_author: str = Field(default="", max_length=120)
    doc_date: str = Field(default="", max_length=40)
    doc_version: str = Field(default="1.0", max_length=30)
    content_text: str = Field(min_length=5, max_length=25000)


class CrossConflictResolutionRequest(BaseModel):
    resolution_status: Literal["confirmed", "false_positive", "clarification_requested", "superseded", "scr_created", "resolved"]
    note: str = Field(default="", max_length=1000)
    superseded_source: str = Field(default="", max_length=200)
    attached_evidence: List[str] = Field(default_factory=list)
    create_change_request: bool = False


class RiskFactorUpdateRequest(BaseModel):
    resolution_status: Literal["open", "mitigating", "resolved_with_evidence", "residual_accepted"]
    stakeholder: Optional[str] = Field(default=None, max_length=120)
    mitigation_note: str = Field(default="", max_length=1000)
    evidence_ref: str = Field(default="", max_length=400)
    residual_risk_accepted: bool = False


class SimulationScenarioRequest(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    scenario_id: Optional[str] = None
    parameters: Dict[str, Any] = Field(default_factory=dict)


class ConvertScenarioSCRRequest(BaseModel):
    title: str = Field(default="", max_length=160)
    description: str = Field(default="", max_length=2000)


class ProofTaskUpdateRequest(BaseModel):
    completion_status: Optional[Literal["todo", "in_progress", "done", "blocked"]] = None
    approval_status: Optional[Literal["proposed", "approved", "rejected"]] = None
    assigned_stakeholder: Optional[str] = Field(default=None, max_length=120)
    github_issue_ref: Optional[str] = Field(default=None, max_length=200)


class CriterionReviewRequest(BaseModel):
    approval_status: Literal["pending_review", "developer_approved", "client_approved", "rejected"]
    met_status: Optional[Literal["unverified", "met", "unmet"]] = None


class TestExecutionRequest(BaseModel):
    execution_status: Literal["Not Executed", "Passed", "Failed", "Blocked"]
    actual_result: str = Field(default="", max_length=2000)
    environment: str = Field(default="staging", max_length=80)
    tester_identity: str = Field(default="", max_length=120)
    evidence_summary: str = Field(default="", max_length=1000)
    evidence_type: str = Field(default="automated_test_report", max_length=80)
    evidence_verification: Literal["automated_verification", "manual_verification", "unverified"] = "manual_verification"


class DeliveryEvidenceRequest(BaseModel):
    requirement_id: str = Field(min_length=1, max_length=80)
    test_case_id: Optional[str] = None
    evidence_kind: Literal["automated_test_report", "screenshot", "demo_recording", "api_response", "deployment_ref", "developer_verification", "uat_record"] = "automated_test_report"
    title: str = Field(min_length=2, max_length=160)
    artifact_ref: str = Field(min_length=2, max_length=400)
    summary: str = Field(default="", max_length=1000)
    verification_mode: Literal["automated_verification", "manual_verification", "unverified"] = "manual_verification"


class DeliveryAcceptanceRequest(BaseModel):
    requirement_id: str = Field(min_length=1, max_length=80)
    decision: Literal["Accepted", "Rejected", "Corrections Requested"]
    reviewer_name: str = Field(min_length=1, max_length=120)
    reviewer_email: str = Field(default="", max_length=254)
    comments: str = Field(default="", max_length=2000)
    unmet_criteria: List[str] = Field(default_factory=list)
    introduces_new_scope: bool = False
    new_scope_description: str = Field(default="", max_length=1500)


class GitHubLinkRequest(BaseModel):
    repo_full_name: str = Field(min_length=3, max_length=180)
    verify_live: bool = False


# ------------------------------------------------------------------
# Helper: Create Project Workspace directly from Pasted Analysis
# ------------------------------------------------------------------
@intelligence_router.post("/api/intelligence/projects/from-analysis")
async def create_project_from_analysis(
    payload: CreateProjectFromTextRequest,
    request: Request,
    response: Response,
) -> Dict[str, Any]:
    """Run 5-stage analysis on raw_text and persist as an active Project workspace for Intelligence Center."""
    user_id, _ = _resolve_or_create_session(request, response)
    repo = _repo()
    analysis = await run_full_pipeline(raw_text=payload.raw_text, prefer_llm=payload.prefer_llm)
    a_dict = json.loads(analysis.model_dump_json())
    now = datetime.now(timezone.utc).isoformat()
    proj_id = f"prj-{uuid.uuid4().hex[:12]}"

    with repo.db.transaction() as tx:
        tx.execute(
            "INSERT INTO projects (id, user_id, name, client_name, client_email, project_type, status, "
            "current_brief_json, deliverables_json, questions_json, scope_changes_json, readiness_score, readiness_band, "
            "version, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, 'active', ?, ?, ?, '[]', ?, ?, 1, ?, ?)",
            (
                proj_id,
                user_id,
                payload.name.strip()[:140],
                payload.client_name.strip(),
                payload.client_email.strip(),
                (a_dict.get("brief") or {}).get("project_type") or "general_software",
                json.dumps(a_dict.get("brief") or {}),
                json.dumps(a_dict.get("deliverables") or []),
                json.dumps(a_dict.get("questions") or []),
                int((a_dict.get("readiness") or {}).get("score") or 0),
                (a_dict.get("readiness") or {}).get("band") or "Not Ready",
                now,
                now,
            ),
        )
        for item in a_dict.get("confirmed_requirements") or []:
            tx.execute(
                "INSERT INTO project_requirements (id, project_id, user_id, ontology_slot, state, title, "
                "description, evidence_quote, sender_email, sent_at, source_reference, start_offset, end_offset, status, version, created_at) "
                "VALUES (?, ?, ?, ?, 'confirmed', ?, ?, ?, ?, ?, ?, ?, ?, 'active', 1, ?)",
                (
                    f"req-{uuid.uuid4().hex[:12]}",
                    proj_id,
                    user_id,
                    item.get("ontology_slot", "general"),
                    item.get("title", "Requirement"),
                    item.get("description", ""),
                    item.get("evidence_quote", ""),
                    payload.client_email.strip() or "direct_input",
                    now,
                    f"manual_input:{item.get('sentence_id', 'S1')}",
                    int(item.get("start") or 0),
                    int(item.get("end") or 0),
                    now,
                ),
            )
        for item in a_dict.get("unclear_requirements") or []:
            tx.execute(
                "INSERT INTO project_requirements (id, project_id, user_id, ontology_slot, state, title, "
                "description, evidence_quote, sender_email, sent_at, source_reference, start_offset, end_offset, status, version, created_at) "
                "VALUES (?, ?, ?, ?, 'unclear', ?, ?, ?, ?, ?, ?, ?, ?, 'active', 1, ?)",
                (
                    f"req-{uuid.uuid4().hex[:12]}",
                    proj_id,
                    user_id,
                    item.get("ontology_slot", "general"),
                    f"Ambiguous: {item.get('ambiguous_expression', '')}",
                    item.get("reason_for_ambiguity", ""),
                    item.get("original_evidence", ""),
                    payload.client_email.strip() or "direct_input",
                    now,
                    f"manual_input:{item.get('sentence_id', 'S1')}",
                    int(item.get("start") or 0),
                    int(item.get("end") or 0),
                    now,
                ),
            )
    return {"project": repo.get_project_detail(user_id, proj_id)}


# ------------------------------------------------------------------
# Unified Intelligence Center Overview Endpoint
# ------------------------------------------------------------------
@intelligence_router.get("/api/intelligence/projects/{project_id}/overview")
async def get_intelligence_overview(project_id: str, request: Request) -> Dict[str, Any]:
    user_id = _require_existing_session(request)
    repo = _repo()
    proj = _require_project(repo, user_id, project_id)
    graph = repo.get_project_graph(user_id, project_id)
    analytics = compute_graph_analytics(graph["nodes"], graph["edges"])
    docs = repo.list_project_documents(user_id, project_id, include_text=False)
    cross_conflicts = repo.list_cross_conflicts(user_id, project_id)
    risk = repo.get_latest_risk_assessment(user_id, project_id)
    risk_hist = repo.list_risk_history(user_id, project_id)
    scenarios = repo.list_simulation_scenarios(user_id, project_id)
    proof_state = repo.get_proofchain_state(user_id, project_id)
    brief_versions = repo.list_brief_versions(user_id, project_id)
    trace = build_traceability_matrix_and_metrics(project=proj, proof_state=proof_state, brief_versions=brief_versions)

    open_local_c = [c for c in (proj.get("conflicts") or []) if c.get("resolution_status") == "open"]
    open_cross_c = [c for c in cross_conflicts if c.get("resolution_status") == "open"]

    return {
        "project": proj,
        "summary": {
            "verified_requirements": len([r for r in (proj.get("requirements") or []) if r.get("state") == "confirmed" and r.get("status") == "active"]),
            "missing_dependencies": len(analytics["critical_prerequisites"]),
            "blocking_prerequisites": len([n for n in graph["nodes"] if n["node_type"] == "blocking_question" and n["verification_status"] != "confirmed"]),
            "detected_contradictions": len(open_local_c) + len(open_cross_c),
            "risk_score": risk["risk_score"] if risk else None,
            "risk_band": risk["risk_band"] if risk else "Not Assessed",
            "readiness_score": proj["readiness_score"],
            "saved_scenarios": len(scenarios),
            "documents_count": len(docs),
            "pending_approvals": len([cr for cr in (proj.get("change_requests") or []) if cr.get("lifecycle_status") in ("Draft", "Under Review", "Awaiting Client Approval")]),
            "delivery_coverage": trace["metrics"],
        },
        "graph": {**graph, "analytics": analytics},
        "documents": docs,
        "cross_conflicts": cross_conflicts,
        "risk": risk,
        "risk_history": risk_hist,
        "scenarios": scenarios,
        "proofchain": {**proof_state, **trace},
    }


# ------------------------------------------------------------------
# Feature 1: IntentGraph APIs
# ------------------------------------------------------------------
@intelligence_router.post("/api/intelligence/projects/{project_id}/graph/analyze")
async def analyze_project_graph(
    project_id: str,
    request: Request,
    use_ai: bool = True,
) -> Dict[str, Any]:
    user_id = _require_existing_session(request)
    repo = _repo()
    proj = _require_project(repo, user_id, project_id)
    cross_conflicts = repo.list_cross_conflicts(user_id, project_id)
    built = await build_project_intent_graph(project=proj, cross_conflicts=cross_conflicts, use_ai=use_ai)
    saved = repo.replace_project_graph(
        user_id=user_id,
        project_id=project_id,
        nodes=built["nodes"],
        edges=built["edges"],
    )
    analytics = compute_graph_analytics(saved["nodes"], saved["edges"])
    return {**saved, "analytics": analytics}


@intelligence_router.get("/api/intelligence/projects/{project_id}/graph")
async def get_project_graph_endpoint(project_id: str, request: Request) -> Dict[str, Any]:
    user_id = _require_existing_session(request)
    repo = _repo()
    _require_project(repo, user_id, project_id)
    saved = repo.get_project_graph(user_id, project_id)
    analytics = compute_graph_analytics(saved["nodes"], saved["edges"])
    return {**saved, "analytics": analytics}


@intelligence_router.post("/api/intelligence/projects/{project_id}/graph/edges/{edge_id}/review")
async def review_graph_edge_endpoint(
    project_id: str,
    edge_id: str,
    payload: GraphEdgeReviewRequest,
    request: Request,
) -> Dict[str, Any]:
    user_id = _require_existing_session(request)
    repo = _repo()
    proj = _require_project(repo, user_id, project_id)
    updated = repo.review_graph_edge(
        user_id=user_id,
        project_id=project_id,
        edge_id=edge_id,
        decision=payload.decision,
    )
    if not updated:
        raise HTTPException(status_code=404, detail="Graph dependency edge not found.")

    created_question = None
    if payload.create_question or payload.decision == "converted_to_question":
        q_list = list(proj.get("questions") or [])
        q_text = payload.question_text.strip() or f"Please clarify dependency: {updated.get('explanation', edge_id)}"
        q_id = f"Q-DEP-{len(q_list) + 1:03d}"
        new_q = {
            "id": q_id,
            "priority": "important",
            "category": "IntentGraph Dependency",
            "impact_area": "architecture",
            "question": q_text,
            "linked_slot": payload.linked_slot or updated.get("dependency_category") or "functional_requirements",
            "reconciliation_status": "Open",
        }
        q_list.append(new_q)
        with repo.db.transaction() as tx:
            tx.execute(
                "UPDATE projects SET questions_json = ?, updated_at = ? WHERE id = ? AND user_id = ?",
                (json.dumps(q_list), datetime.now(timezone.utc).isoformat(), project_id, user_id),
            )
        created_question = new_q

    saved = repo.get_project_graph(user_id, project_id)
    return {"edge": updated, "created_question": created_question, "analytics": compute_graph_analytics(saved["nodes"], saved["edges"])}


# ------------------------------------------------------------------
# Feature 4: ConflictDNA APIs
# ------------------------------------------------------------------
@intelligence_router.post("/api/intelligence/projects/{project_id}/documents/text")
async def add_project_text_document(
    project_id: str,
    payload: DocumentTextUploadRequest,
    request: Request,
) -> Dict[str, Any]:
    user_id = _require_existing_session(request)
    repo = _repo()
    _require_project(repo, user_id, project_id)
    parsed = parse_uploaded_document(filename=f"{payload.title}.txt", raw_bytes=payload.content_text.encode("utf-8"), mime_type="text/plain")
    doc = repo.save_project_document(
        user_id=user_id,
        project_id=project_id,
        title=payload.title,
        doc_type=payload.doc_type,
        filename=f"{payload.title[:40]}.txt",
        mime_type="text/plain",
        content_sha256=parsed["content_sha256"],
        source_authority=AUTHORITY_LEVELS.get(payload.doc_type, 50),
        source_author=payload.source_author,
        doc_date=payload.doc_date,
        doc_version=payload.doc_version,
        extraction_status=parsed["extraction_status"],
        needs_ocr_or_manual=parsed["needs_ocr_or_manual"],
        sanitized_text=parsed["sanitized_text"],
        metadata={"injection_alerts": parsed["injection_alerts"], "paragraph_count": parsed["paragraph_count"]},
    )
    return {"document": doc}


@intelligence_router.post("/api/intelligence/projects/{project_id}/documents/upload")
async def upload_project_document_file(
    project_id: str,
    request: Request,
    file: UploadFile = File(...),
    title: str = Form(default=""),
    doc_type: str = Form(default="proposal"),
    source_author: str = Form(default=""),
    doc_version: str = Form(default="1.0"),
) -> Dict[str, Any]:
    user_id = _require_existing_session(request)
    repo = _repo()
    _require_project(repo, user_id, project_id)
    raw = await file.read()
    try:
        parsed = parse_uploaded_document(
            filename=file.filename or "upload.txt",
            raw_bytes=raw,
            mime_type=file.content_type or "",
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    clean_type = doc_type if doc_type in AUTHORITY_LEVELS else "proposal"
    doc = repo.save_project_document(
        user_id=user_id,
        project_id=project_id,
        title=(title.strip() or file.filename or "Uploaded Document"),
        doc_type=clean_type,
        filename=file.filename or "upload.txt",
        mime_type=file.content_type or "application/octet-stream",
        content_sha256=parsed["content_sha256"],
        source_authority=AUTHORITY_LEVELS.get(clean_type, 50),
        source_author=source_author,
        doc_date=datetime.now(timezone.utc).date().isoformat(),
        doc_version=doc_version,
        extraction_status=parsed["extraction_status"],
        needs_ocr_or_manual=parsed["needs_ocr_or_manual"],
        sanitized_text=parsed["sanitized_text"],
        metadata={"injection_alerts": parsed["injection_alerts"], "paragraph_count": parsed["paragraph_count"]},
    )
    return {"document": doc}


@intelligence_router.post("/api/intelligence/projects/{project_id}/conflicts/analyze")
async def analyze_cross_document_conflicts(project_id: str, request: Request) -> Dict[str, Any]:
    user_id = _require_existing_session(request)
    repo = _repo()
    proj = _require_project(repo, user_id, project_id)
    docs = repo.list_project_documents(user_id, project_id, include_text=True)
    brief_versions = repo.list_brief_versions(user_id, project_id)
    portal_resps = repo.list_portal_clarification_responses(user_id, project_id)

    # Pull synced emails matched to this project (with decrypted sanitized body)
    matched_emails_summary = repo.list_synced_emails(user_id=user_id, page=1, page_size=50).get("items") or []
    project_emails = []
    for em in matched_emails_summary:
        if em.get("matched_project_id") == project_id:
            det = repo.get_synced_email_detail(user_id, em["id"])
            if det:
                project_emails.append(det)

    detected = run_cross_document_conflict_scan(
        project=proj,
        documents=docs,
        synced_emails=project_emails,
        portal_responses=portal_resps,
        brief_versions=brief_versions,
    )
    stored = repo.replace_open_cross_conflicts(user_id=user_id, project_id=project_id, conflicts=detected)
    return {"conflicts": stored, "open_count": sum(1 for c in stored if c["resolution_status"] == "open")}


@intelligence_router.get("/api/intelligence/projects/{project_id}/conflicts")
async def list_cross_conflicts_endpoint(project_id: str, request: Request) -> Dict[str, Any]:
    user_id = _require_existing_session(request)
    repo = _repo()
    _require_project(repo, user_id, project_id)
    return {
        "documents": repo.list_project_documents(user_id, project_id, include_text=False),
        "conflicts": repo.list_cross_conflicts(user_id, project_id),
    }


@intelligence_router.post("/api/intelligence/projects/{project_id}/conflicts/{conflict_id}/resolve")
async def resolve_cross_conflict_endpoint(
    project_id: str,
    conflict_id: str,
    payload: CrossConflictResolutionRequest,
    request: Request,
) -> Dict[str, Any]:
    user_id = _require_existing_session(request)
    repo = _repo()
    proj = _require_project(repo, user_id, project_id)
    try:
        updated = repo.resolve_cross_conflict(
            user_id=user_id,
            project_id=project_id,
            conflict_id=conflict_id,
            resolution_status=payload.resolution_status,
            note=payload.note,
            superseded_source=payload.superseded_source,
            attached_evidence=payload.attached_evidence,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if not updated:
        raise HTTPException(status_code=404, detail="Cross-document conflict not found.")

    created_scr = None
    if payload.create_change_request or payload.resolution_status == "scr_created":
        diff = {"counts": {"added": 0, "removed": 0, "modified": 1, "unchanged": 0}, "has_changes": True, "items": [{
            "item_key": f"conflict::{conflict_id}",
            "change_type": "Modified",
            "color_token": "amber",
            "badge_label": "MODIFIED",
            "category": updated.get("affected_slot", "general"),
            "title": updated.get("classification", "Conflict Resolution"),
            "previous_value": updated.get("source_a_quote", ""),
            "proposed_value": updated.get("source_b_quote", ""),
            "original_evidence": updated.get("source_a_ref", ""),
            "new_evidence": updated.get("source_b_ref", ""),
            "potential_impact": updated.get("description", ""),
        }]}
        impact = analyze_scope_change_impact(diff)
        created_scr = repo.create_scope_change_request(
            user_id=user_id,
            project_id=project_id,
            base_version_id=proj.get("active_baseline_version_id"),
            base_version_label=proj.get("active_baseline_label") or "draft",
            source_type="manual",
            source_email_id=None,
            title=f"Reconcile Conflict: {updated.get('conflict_category')}",
            description=f"{updated.get('description')} Resolution note: {payload.note}",
            diff_dict=diff,
            impact_dict=impact,
            proposed_brief=proj.get("brief") or {},
            proposed_requirements=proj.get("requirements") or [],
            proposed_deliverables=proj.get("deliverables") or [],
            proposed_clauses=[],
            actor=user_id,
        )
    return {"conflict": updated, "change_request": created_scr}


# ------------------------------------------------------------------
# Feature 2: FailureLens APIs
# ------------------------------------------------------------------
@intelligence_router.post("/api/intelligence/projects/{project_id}/risk/assess")
async def run_risk_assessment(project_id: str, request: Request) -> Dict[str, Any]:
    user_id = _require_existing_session(request)
    repo = _repo()
    proj = _require_project(repo, user_id, project_id)
    graph = repo.get_project_graph(user_id, project_id)
    if not graph["nodes"]:
        built_g = await build_project_intent_graph(project=proj, cross_conflicts=repo.list_cross_conflicts(user_id, project_id), use_ai=False)
        graph = repo.replace_project_graph(user_id=user_id, project_id=project_id, nodes=built_g["nodes"], edges=built_g["edges"])
    analytics = compute_graph_analytics(graph["nodes"], graph["edges"])
    cross_conflicts = repo.list_cross_conflicts(user_id, project_id)
    proof_state = repo.get_proofchain_state(user_id, project_id)

    evaluated = evaluate_project_risk(
        project=proj,
        graph_data={**graph, "analytics": analytics},
        cross_conflicts=cross_conflicts,
        proof_state=proof_state,
    )
    saved = repo.save_risk_assessment(
        user_id=user_id,
        project_id=project_id,
        brief_version_label=evaluated["brief_version_label"],
        risk_score=evaluated["risk_score"],
        risk_band=evaluated["risk_band"],
        assessment_confidence=evaluated["assessment_confidence"],
        insufficient_inputs=evaluated["insufficient_inputs"],
        top_factors=evaluated["top_factors"],
        heatmap=evaluated["heatmap"],
        readiness_score_snapshot=evaluated["readiness_score_snapshot"],
        explanation_summary=evaluated["explanation_summary"],
        factors=evaluated["factors"],
    )
    return {**saved, "history": repo.list_risk_history(user_id, project_id), "disclaimer": evaluated["disclaimer"]}


@intelligence_router.get("/api/intelligence/projects/{project_id}/risk")
async def get_risk_assessment_endpoint(project_id: str, request: Request) -> Dict[str, Any]:
    user_id = _require_existing_session(request)
    repo = _repo()
    _require_project(repo, user_id, project_id)
    return {
        "latest": repo.get_latest_risk_assessment(user_id, project_id),
        "history": repo.list_risk_history(user_id, project_id),
    }


@intelligence_router.post("/api/intelligence/projects/{project_id}/risk/factors/{factor_id}")
async def update_risk_factor_endpoint(
    project_id: str,
    factor_id: str,
    payload: RiskFactorUpdateRequest,
    request: Request,
) -> Dict[str, Any]:
    user_id = _require_existing_session(request)
    repo = _repo()
    _require_project(repo, user_id, project_id)
    try:
        updated = repo.update_risk_factor(
            user_id=user_id,
            project_id=project_id,
            factor_id=factor_id,
            resolution_status=payload.resolution_status,
            stakeholder=payload.stakeholder,
            mitigation_note=payload.mitigation_note,
            evidence_ref=payload.evidence_ref,
            residual_risk_accepted=payload.residual_risk_accepted,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if not updated:
        raise HTTPException(status_code=404, detail="Risk factor not found.")
    return {"factor": updated, "latest": repo.get_latest_risk_assessment(user_id, project_id)}


# ------------------------------------------------------------------
# Feature 3: IntentTwin APIs
# ------------------------------------------------------------------
@intelligence_router.post("/api/intelligence/projects/{project_id}/twin/snapshot")
async def create_twin_snapshot_endpoint(project_id: str, request: Request) -> Dict[str, Any]:
    user_id = _require_existing_session(request)
    repo = _repo()
    proj = _require_project(repo, user_id, project_id)
    graph = repo.get_project_graph(user_id, project_id)
    analytics = compute_graph_analytics(graph["nodes"], graph["edges"])
    risk = repo.get_latest_risk_assessment(user_id, project_id)

    snap_payload = build_digital_twin_snapshot(project=proj, graph_data={**graph, "analytics": analytics}, risk_data=risk)
    snap = repo.create_simulation_snapshot(
        user_id=user_id,
        project_id=project_id,
        source_version_label=snap_payload["source_version_label"],
        snapshot=snap_payload,
    )
    # Create baseline scenario automatically when none exists yet
    scenarios = repo.list_simulation_scenarios(user_id, project_id)
    if not any(s.get("is_baseline") for s in scenarios):
        base_params = {
            "team_size": 2,
            "productive_hours_per_day": 6.0,
            "testing_overhead_ratio": 0.25,
            "client_approval_delay_days": 0,
            "deadline_days": snap_payload["target_deadline_days"],
            "budget": snap_payload["target_budget"],
            "currency": snap_payload["currency"],
            "hourly_rate": None,
            "excluded_feature_ids": [],
            "added_features": [],
            "added_integrations": [],
        }
        base_res = execute_simulation(snapshot=snap_payload, parameters=base_params)
        repo.save_simulation_scenario(
            user_id=user_id,
            project_id=project_id,
            snapshot_id=snap["id"],
            name="Current Baseline",
            is_baseline=True,
            parameters=base_params,
            results=base_res,
            assumptions=base_res["assumptions"],
        )
    scenarios = repo.list_simulation_scenarios(user_id, project_id)
    return {"snapshot": snap, "scenarios": scenarios, "comparison": compare_scenarios(scenarios)}


@intelligence_router.post("/api/intelligence/projects/{project_id}/twin/scenarios")
async def save_and_run_scenario(
    project_id: str,
    payload: SimulationScenarioRequest,
    request: Request,
) -> Dict[str, Any]:
    user_id = _require_existing_session(request)
    repo = _repo()
    proj = _require_project(repo, user_id, project_id)
    snap_row = repo.get_latest_simulation_snapshot(user_id, project_id)
    if not snap_row:
        snap_payload = build_digital_twin_snapshot(project=proj, risk_data=repo.get_latest_risk_assessment(user_id, project_id))
        snap_row = repo.create_simulation_snapshot(
            user_id=user_id,
            project_id=project_id,
            source_version_label=snap_payload["source_version_label"],
            snapshot=snap_payload,
        )
    results = execute_simulation(snapshot=snap_row["snapshot"], parameters=payload.parameters)
    try:
        saved = repo.save_simulation_scenario(
            user_id=user_id,
            project_id=project_id,
            snapshot_id=snap_row["id"],
            name=payload.name,
            is_baseline=False,
            parameters=payload.parameters,
            results=results,
            assumptions=results["assumptions"],
            scenario_id=payload.scenario_id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    scenarios = repo.list_simulation_scenarios(user_id, project_id)
    return {"scenario": saved, "scenarios": scenarios, "comparison": compare_scenarios(scenarios)}


@intelligence_router.get("/api/intelligence/projects/{project_id}/twin/compare")
async def compare_twin_scenarios(project_id: str, request: Request) -> Dict[str, Any]:
    user_id = _require_existing_session(request)
    repo = _repo()
    _require_project(repo, user_id, project_id)
    snap = repo.get_latest_simulation_snapshot(user_id, project_id)
    scenarios = repo.list_simulation_scenarios(user_id, project_id)
    return {"snapshot": snap, "scenarios": scenarios, "comparison": compare_scenarios(scenarios)}


@intelligence_router.post("/api/intelligence/projects/{project_id}/twin/scenarios/{scenario_id}/convert-to-scr")
async def convert_scenario_to_change_request(
    project_id: str,
    scenario_id: str,
    payload: ConvertScenarioSCRRequest,
    request: Request,
) -> Dict[str, Any]:
    """Promote an isolated What-If simulation into a Draft Scope Change Request only (never edits baseline)."""
    user_id = _require_existing_session(request)
    repo = _repo()
    proj = _require_project(repo, user_id, project_id)
    scenarios = repo.list_simulation_scenarios(user_id, project_id)
    sc = next((s for s in scenarios if s["id"] == scenario_id), None)
    if not sc:
        raise HTTPException(status_code=404, detail="Simulation scenario not found.")

    params = sc["parameters"]
    res = sc["results"]
    reqs = list(proj.get("requirements") or [])
    excluded = set(params.get("excluded_feature_ids") or [])
    proposed_reqs = [r for r in reqs if r["id"] not in excluded]
    for idx, af in enumerate(params.get("added_features") or []):
        title = af.get("title") if isinstance(af, dict) else str(af)
        proposed_reqs.append(
            {
                "id": f"scr_sim_add_{idx+1}",
                "ontology_slot": "functional_requirements",
                "title": title,
                "description": f"Proposed via IntentTwin scenario '{sc['name']}'.",
                "state": "proposed",
                "evidence_quote": "",
            }
        )

    proposed_brief = dict(proj.get("brief") or {})
    if params.get("deadline_days"):
        proposed_brief["timeline_expectation"] = f"{params['deadline_days']} days (simulated in '{sc['name']}')"
    if params.get("budget"):
        proposed_brief["budget_expectation"] = f"{params.get('currency', 'USD')} {params['budget']}"

    diff = compute_requirement_diff(
        {"brief": proj.get("brief") or {}, "requirements": reqs, "deliverables": proj.get("deliverables") or []},
        {"brief": proposed_brief, "requirements": proposed_reqs, "deliverables": proj.get("deliverables") or []},
    )
    impact = analyze_scope_change_impact(diff)
    impact["simulation_summary"] = (
        f"IntentTwin Scenario '{sc['name']}': {res.get('total_effort_hours')}h effort, "
        f"{res.get('expected_duration_days')} days, risk {res.get('simulated_risk_score')}/100."
    )

    scr = repo.create_scope_change_request(
        user_id=user_id,
        project_id=project_id,
        base_version_id=proj.get("active_baseline_version_id"),
        base_version_label=proj.get("active_baseline_label") or "draft",
        source_type="manual",
        source_email_id=None,
        title=payload.title.strip() or f"Adopt Simulation: {sc['name']}",
        description=payload.description.strip() or impact["simulation_summary"],
        diff_dict=diff,
        impact_dict=impact,
        proposed_brief=proposed_brief,
        proposed_requirements=proposed_reqs,
        proposed_deliverables=proj.get("deliverables") or [],
        proposed_clauses=[],
        actor=user_id,
    )
    repo.link_scenario_change_request(user_id, project_id, scenario_id, scr["id"])
    return {"change_request": scr}


# ------------------------------------------------------------------
# Feature 5: ProofChain APIs
# ------------------------------------------------------------------
@intelligence_router.post("/api/intelligence/projects/{project_id}/proofchain/generate")
async def generate_proofchain_artifacts(project_id: str, request: Request) -> Dict[str, Any]:
    user_id = _require_existing_session(request)
    repo = _repo()
    proj = _require_project(repo, user_id, project_id)
    brief_versions = repo.list_brief_versions(user_id, project_id)
    proposals = generate_proofchain_proposals(project=proj, brief_versions=brief_versions)
    state = repo.save_proofchain_bundle(
        user_id=user_id,
        project_id=project_id,
        tasks=proposals["tasks"],
        criteria=proposals["criteria"],
        tests=proposals["tests"],
    )
    trace = build_traceability_matrix_and_metrics(project=proj, proof_state=state, brief_versions=brief_versions)
    return {**state, **trace}


@intelligence_router.get("/api/intelligence/projects/{project_id}/proofchain")
async def get_proofchain_matrix(project_id: str, request: Request) -> Dict[str, Any]:
    user_id = _require_existing_session(request)
    repo = _repo()
    proj = _require_project(repo, user_id, project_id)
    brief_versions = repo.list_brief_versions(user_id, project_id)
    state = repo.get_proofchain_state(user_id, project_id)
    trace = build_traceability_matrix_and_metrics(project=proj, proof_state=state, brief_versions=brief_versions)
    return {**state, **trace}


@intelligence_router.post("/api/intelligence/projects/{project_id}/proofchain/tasks/{task_id}")
async def update_proof_task_endpoint(
    project_id: str,
    task_id: str,
    payload: ProofTaskUpdateRequest,
    request: Request,
) -> Dict[str, Any]:
    user_id = _require_existing_session(request)
    repo = _repo()
    _require_project(repo, user_id, project_id)
    updated = repo.update_proof_task(
        user_id=user_id,
        project_id=project_id,
        task_id=task_id,
        completion_status=payload.completion_status,
        approval_status=payload.approval_status,
        assigned_stakeholder=payload.assigned_stakeholder,
        github_issue_ref=payload.github_issue_ref,
    )
    if not updated:
        raise HTTPException(status_code=404, detail="ProofChain task not found.")
    return {"task": updated}


@intelligence_router.post("/api/intelligence/projects/{project_id}/proofchain/criteria/{criterion_id}")
async def review_proof_criterion_endpoint(
    project_id: str,
    criterion_id: str,
    payload: CriterionReviewRequest,
    request: Request,
) -> Dict[str, Any]:
    user_id = _require_existing_session(request)
    repo = _repo()
    _require_project(repo, user_id, project_id)
    updated = repo.review_acceptance_criterion(
        user_id=user_id,
        project_id=project_id,
        criterion_id=criterion_id,
        approval_status=payload.approval_status,
        met_status=payload.met_status,
    )
    if not updated:
        raise HTTPException(status_code=404, detail="Acceptance criterion not found.")
    return {"criterion": updated}


@intelligence_router.post("/api/intelligence/projects/{project_id}/proofchain/tests/{test_id}/execute")
async def record_test_execution_endpoint(
    project_id: str,
    test_id: str,
    payload: TestExecutionRequest,
    request: Request,
) -> Dict[str, Any]:
    user_id = _require_existing_session(request)
    repo = _repo()
    proj = _require_project(repo, user_id, project_id)
    try:
        updated = repo.record_test_execution(
            user_id=user_id,
            project_id=project_id,
            test_case_id=test_id,
            execution_status=payload.execution_status,
            actual_result=payload.actual_result,
            environment=payload.environment,
            tester_identity=payload.tester_identity or user_id,
            evidence_summary=payload.evidence_summary,
            evidence_type=payload.evidence_type,
            evidence_verification=payload.evidence_verification,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if not updated:
        raise HTTPException(status_code=404, detail="Test case not found.")
    state = repo.get_proofchain_state(user_id, project_id)
    trace = build_traceability_matrix_and_metrics(project=proj, proof_state=state, brief_versions=repo.list_brief_versions(user_id, project_id))
    return {"test_case": updated, "metrics": trace["metrics"]}


@intelligence_router.post("/api/intelligence/projects/{project_id}/proofchain/evidence")
async def add_delivery_evidence_endpoint(
    project_id: str,
    payload: DeliveryEvidenceRequest,
    request: Request,
) -> Dict[str, Any]:
    user_id = _require_existing_session(request)
    repo = _repo()
    proj = _require_project(repo, user_id, project_id)
    if not any(r["id"] == payload.requirement_id for r in (proj.get("requirements") or [])):
        raise HTTPException(status_code=404, detail="Referenced requirement not found in this project.")
    ev = repo.add_delivery_evidence(
        user_id=user_id,
        project_id=project_id,
        requirement_id=payload.requirement_id,
        test_case_id=payload.test_case_id,
        evidence_kind=payload.evidence_kind,
        title=payload.title,
        artifact_ref=payload.artifact_ref,
        summary=payload.summary,
        verification_mode=payload.verification_mode,
        submitted_by=user_id,
    )
    state = repo.get_proofchain_state(user_id, project_id)
    trace = build_traceability_matrix_and_metrics(project=proj, proof_state=state, brief_versions=repo.list_brief_versions(user_id, project_id))
    return {"evidence": ev, "metrics": trace["metrics"]}


@intelligence_router.post("/api/intelligence/projects/{project_id}/proofchain/accept")
async def record_delivery_acceptance_endpoint(
    project_id: str,
    payload: DeliveryAcceptanceRequest,
    request: Request,
) -> Dict[str, Any]:
    user_id = _require_existing_session(request)
    repo = _repo()
    proj = _require_project(repo, user_id, project_id)
    state = repo.get_proofchain_state(user_id, project_id)
    trace = build_traceability_matrix_and_metrics(project=proj, proof_state=state, brief_versions=repo.list_brief_versions(user_id, project_id))

    row_match = next((m for m in trace["matrix"] if m["requirement_id"] == payload.requirement_id), None)
    if not row_match:
        raise HTTPException(status_code=404, detail="Requirement not found in project traceability matrix.")
    if payload.decision == "Accepted" and row_match["indicators"]["missing_evidence"]:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cannot formally Accept delivery without at least one verified passing test and delivery evidence artifact.",
        )

    created_scr = None
    if payload.decision == "Corrections Requested" and payload.introduces_new_scope:
        diff = {
            "counts": {"added": 1, "removed": 0, "modified": 0, "unchanged": 0},
            "has_changes": True,
            "items": [{
                "item_key": f"deliv_corr::{payload.requirement_id}",
                "change_type": "Added",
                "color_token": "green",
                "badge_label": "ADDED",
                "category": "functional_requirements",
                "title": f"Post-Delivery Scope Addition ({row_match['title']})",
                "previous_value": None,
                "proposed_value": payload.new_scope_description or payload.comments,
                "original_evidence": row_match["evidence_quote"],
                "new_evidence": payload.comments,
                "potential_impact": "Additional scope requested during delivery review; approved baseline preserved.",
            }],
        }
        created_scr = repo.create_scope_change_request(
            user_id=user_id,
            project_id=project_id,
            base_version_id=proj.get("active_baseline_version_id"),
            base_version_label=proj.get("active_baseline_label") or "draft",
            source_type="manual",
            source_email_id=None,
            title=f"Delivery Review Scope Change: {row_match['title'][:80]}",
            description=payload.new_scope_description or payload.comments,
            diff_dict=diff,
            impact_dict=analyze_scope_change_impact(diff),
            proposed_brief=proj.get("brief") or {},
            proposed_requirements=proj.get("requirements") or [],
            proposed_deliverables=proj.get("deliverables") or [],
            proposed_clauses=[],
            actor=payload.reviewer_email or user_id,
        )

    rec = repo.record_delivery_acceptance(
        user_id=user_id,
        project_id=project_id,
        requirement_id=payload.requirement_id,
        brief_version_label=trace["brief_version_label"],
        decision=payload.decision,
        reviewer_email=payload.reviewer_email or proj.get("client_email") or user_id,
        reviewer_name=payload.reviewer_name,
        comments=payload.comments,
        unmet_criteria=payload.unmet_criteria,
        scope_change_request_id=created_scr["id"] if created_scr else None,
    )
    updated_state = repo.get_proofchain_state(user_id, project_id)
    updated_trace = build_traceability_matrix_and_metrics(project=proj, proof_state=updated_state, brief_versions=repo.list_brief_versions(user_id, project_id))
    return {"acceptance": rec, "change_request": created_scr, "metrics": updated_trace["metrics"], "matrix": updated_trace["matrix"]}


@intelligence_router.post("/api/intelligence/projects/{project_id}/proofchain/github")
async def link_github_repository(
    project_id: str,
    payload: GitHubLinkRequest,
    request: Request,
) -> Dict[str, Any]:
    user_id = _require_existing_session(request)
    repo = _repo()
    _require_project(repo, user_id, project_id)
    meta = {"repo_full_name": payload.repo_full_name.strip(), "default_branch": "main", "commit_refs": []}
    if payload.verify_live:
        try:
            meta = await fetch_github_repo_metadata(repo_full_name=payload.repo_full_name)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
    saved = repo.save_github_link(
        user_id=user_id,
        project_id=project_id,
        repo_full_name=meta["repo_full_name"],
        default_branch=meta["default_branch"],
        commit_refs=meta["commit_refs"],
    )
    return {"github_link": saved}
