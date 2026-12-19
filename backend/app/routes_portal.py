"""FastAPI router for Client Sign-Off Portal, Immutable Baselines & Scope Change Diff Ledger (Improvement 3)."""

from __future__ import annotations

import secrets
from datetime import datetime, timezone
from typing import Any, Dict, List, Literal, Optional

from fastapi import APIRouter, HTTPException, Request, Response, status
from pydantic import BaseModel, Field

from app.config import settings
from app.db.database import get_db
from app.db.repository import WorkspaceRepository
from app.email.reconciler import reconcile_reply_with_project
from app.portal_versioning import (
    analyze_scope_change_impact,
    build_client_portal_view,
    compute_document_sha256,
    compute_requirement_diff,
    evaluate_signoff_readiness,
    next_version_label,
)
from app.routes_email import _require_existing_session

portal_router = APIRouter(tags=["Client Portal & Versioning"])


def _repo() -> WorkspaceRepository:
    return WorkspaceRepository(get_db())


# ------------------------------------------------------------------
# Request Schemas
# ------------------------------------------------------------------
class CreatePortalLinkRequest(BaseModel):
    client_email: str = Field(min_length=3, max_length=254)
    client_name: str = Field(default="", max_length=140)
    target_version_label: str = Field(default="draft", max_length=40)
    expires_in_hours: int = Field(default=168, ge=1, le=720)
    require_otp: bool = False


class PortalOtpVerifyRequest(BaseModel):
    otp_code: str = Field(min_length=4, max_length=16)


class ClauseDecisionRequest(BaseModel):
    decision: Literal["approved", "rejected", "modification_requested"]
    clause_topic: str = Field(default="", max_length=140)
    clause_text: str = Field(default="", max_length=2000)
    alternative_wording: str = Field(default="", max_length=2000)
    client_comment: str = Field(default="", max_length=1000)


class PortalClarificationRequest(BaseModel):
    question_id: str = Field(min_length=1, max_length=80)
    linked_slot: str = Field(default="functional_requirements", max_length=80)
    response_type: Literal["text", "long_text", "multiple_choice", "date", "number", "approval"] = "text"
    response_value: str = Field(min_length=1, max_length=4000)
    comment: str = Field(default="", max_length=1000)


class BaselineSignoffRequest(BaseModel):
    approver_name: str = Field(min_length=1, max_length=140)
    approver_email: str = Field(default="", max_length=254)
    acknowledged_version_label: str = Field(min_length=1, max_length=40)
    approval_statement: str = Field(min_length=5, max_length=1000)
    bump: Literal["minor", "major"] = "major"
    deferred_acknowledged: bool = False


class CreateChangeRequestPayload(BaseModel):
    title: str = Field(min_length=2, max_length=160)
    description: str = Field(default="", max_length=3000)
    base_version_label: str = Field(default="", max_length=40)
    source_type: Literal["manual", "inbound_email"] = "manual"
    source_email_id: Optional[str] = None
    proposed_brief: Optional[Dict[str, Any]] = None
    proposed_requirements: Optional[List[Dict[str, Any]]] = None
    proposed_deliverables: Optional[List[Dict[str, Any]]] = None
    proposed_clauses: Optional[List[Dict[str, Any]]] = None


class TransitionChangeRequestPayload(BaseModel):
    next_status: Literal[
        "Draft",
        "Under Review",
        "Awaiting Client Approval",
        "Approved",
        "Rejected",
        "Incorporated into New Baseline",
    ]
    developer_comment: Optional[str] = Field(default=None, max_length=2000)
    client_comment: Optional[str] = Field(default=None, max_length=2000)
    note: str = Field(default="", max_length=500)
    bump: Literal["minor", "major"] = "minor"


class PortalChangeDecisionPayload(BaseModel):
    decision: Literal["Approved", "Rejected", "Under Review"]
    client_comment: str = Field(default="", max_length=2000)


# ------------------------------------------------------------------
# Helpers
# ------------------------------------------------------------------
def _validate_portal_or_raise(token: str) -> Dict[str, Any]:
    repo = _repo()
    try:
        return repo.validate_portal_token(token)
    except PermissionError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc


def _require_otp_if_enabled(tok: Dict[str, Any]) -> None:
    if bool(tok.get("require_otp")) and not tok.get("otp_verified_at"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="One-time verification code required before formal client approval actions.",
        )


def _snapshot_from_project(
    repo: WorkspaceRepository, user_id: str, project: Dict[str, Any]
) -> Dict[str, Any]:
    brief = project.get("brief") or {}
    reqs = [r for r in (project.get("requirements") or []) if r.get("status", "active") == "active"]
    raw_clauses = brief.get("suggested_scope_exclusions") or brief.get("scope_shield_clauses") or []
    decisions = repo.list_clause_approvals(user_id, project["id"])
    latest: Dict[str, Dict[str, Any]] = {}
    for d in reversed(decisions):
        latest[d["clause_id"]] = d

    approved_clauses: List[Dict[str, Any]] = []
    exclusions: List[str] = []
    for i, c in enumerate(raw_clauses):
        cid = c.get("clause_id") if isinstance(c, dict) else f"clause_{i + 1}"
        ctext = c.get("clause") or c.get("clause_text") or "" if isinstance(c, dict) else str(c)
        dec = latest.get(str(cid))
        approved = bool(dec and dec["decision"] == "approved")
        entry = {
            "clause_id": cid,
            "clause_text": dec["alternative_wording"] if (dec and dec.get("alternative_wording")) else ctext,
            "client_decision": dec["decision"] if dec else "Suggested — Requires Client Approval",
            "audit_ref": dec["audit_ref"] if dec else "",
        }
        approved_clauses.append(entry)
        if approved:
            exclusions.append(entry["clause_text"])

    return {
        "brief": brief,
        "requirements": reqs,
        "deliverables": project.get("deliverables") or [],
        "clauses": approved_clauses,
        "questions": project.get("questions") or [],
        "exclusions": exclusions,
    }


# ------------------------------------------------------------------
# Owner Endpoints: Portal Links, Baselines, Diff & Change Requests
# ------------------------------------------------------------------
@portal_router.post("/api/projects/{project_id}/portal-links")
async def create_client_portal_link(
    project_id: str,
    payload: CreatePortalLinkRequest,
    request: Request,
) -> Dict[str, Any]:
    user_id = _require_existing_session(request)
    if "@" not in payload.client_email:
        raise HTTPException(status_code=400, detail="Valid client email address is required.")
    repo = _repo()
    try:
        created = repo.create_portal_token(
            user_id=user_id,
            project_id=project_id,
            client_email=payload.client_email,
            client_name=payload.client_name,
            target_version_label=payload.target_version_label,
            expires_in_hours=payload.expires_in_hours,
            require_otp=payload.require_otp,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    base = settings.resolved_public_base_url.rstrip("/")
    raw = created.pop("raw_token")
    portal_url = f"{base}/?portal={raw}"
    return {
        **created,
        "portal_token": raw,
        "portal_url": portal_url,
        "referrer_policy_note": "Share directly with the client; only hashed token digests are stored on the server.",
    }


@portal_router.get("/api/projects/{project_id}/portal-links")
async def list_client_portal_links(project_id: str, request: Request) -> Dict[str, Any]:
    user_id = _require_existing_session(request)
    return {"links": _repo().list_portal_tokens(user_id, project_id)}


@portal_router.post("/api/projects/{project_id}/portal-links/{token_id}/revoke")
async def revoke_client_portal_link(project_id: str, token_id: str, request: Request) -> Dict[str, Any]:
    user_id = _require_existing_session(request)
    if not _repo().revoke_portal_token(user_id, project_id, token_id):
        raise HTTPException(status_code=404, detail="Client portal link not found.")
    return {"status": "revoked", "token_id": token_id}


@portal_router.get("/api/projects/{project_id}/versions")
async def list_project_brief_versions(project_id: str, request: Request) -> Dict[str, Any]:
    user_id = _require_existing_session(request)
    repo = _repo()
    proj = repo.get_project_detail(user_id, project_id)
    if not proj:
        raise HTTPException(status_code=404, detail="Project not found.")
    return {"versions": repo.list_brief_versions(user_id, project_id)}


@portal_router.post("/api/projects/{project_id}/versions/approve")
async def owner_approve_immutable_baseline(
    project_id: str,
    payload: BaselineSignoffRequest,
    request: Request,
) -> Dict[str, Any]:
    user_id = _require_existing_session(request)
    repo = _repo()
    proj = repo.get_project_detail(user_id, project_id)
    if not proj:
        raise HTTPException(status_code=404, detail="Project not found.")

    versions = repo.list_brief_versions(user_id, project_id)
    snapshot = _snapshot_from_project(repo, user_id, proj)
    can_approve, blockers, optional_deferred = evaluate_signoff_readiness(
        proj, snapshot["clauses"], repo.list_clause_approvals(user_id, project_id)
    )
    if not can_approve:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"message": "Sign-off blocked by unresolved mandatory items.", "blockers": blockers},
        )
    if optional_deferred and not payload.deferred_acknowledged:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"{len(optional_deferred)} optional/deferred item(s) must be acknowledged before baseline lock.",
        )

    v_label = next_version_label(versions, bump="major" if not versions else payload.bump)
    doc_hash = compute_document_sha256(snapshot)
    created = repo.create_immutable_brief_version(
        user_id=user_id,
        project_id=project_id,
        version_label=v_label,
        brief_snapshot=snapshot["brief"],
        requirements_snapshot=snapshot["requirements"],
        deliverables_snapshot=snapshot["deliverables"],
        clauses_snapshot=snapshot["clauses"],
        questions_snapshot=snapshot["questions"],
        exclusions=snapshot["exclusions"],
        document_sha256=doc_hash,
        approver_email=payload.approver_email or proj.get("client_email") or user_id,
        approver_name=payload.approver_name,
        approval_statement=payload.approval_statement,
        parent_version_id=versions[-1]["id"] if versions else None,
    )
    return {"status": "approved", "version": created}


@portal_router.put("/api/projects/{project_id}/versions/{version_id}")
@portal_router.delete("/api/projects/{project_id}/versions/{version_id}")
async def block_immutable_version_mutation(project_id: str, version_id: str, request: Request) -> None:
    user_id = _require_existing_session(request)
    try:
        _repo().update_brief_version_immutable_guard(user_id, version_id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    raise HTTPException(status_code=404, detail="Brief version not found.")


@portal_router.get("/api/projects/{project_id}/diff")
async def compare_project_versions(
    project_id: str,
    request: Request,
    from_version: str = "",
    to_version: str = "current_draft",
) -> Dict[str, Any]:
    user_id = _require_existing_session(request)
    repo = _repo()
    proj = repo.get_project_detail(user_id, project_id)
    if not proj:
        raise HTTPException(status_code=404, detail="Project not found.")

    versions = repo.list_brief_versions(user_id, project_id)
    if not from_version:
        base_ver = versions[-1] if versions else None
    else:
        base_ver = repo.get_brief_version(user_id, project_id, from_version)

    prev_snap = (
        {
            "brief": base_ver["brief"],
            "requirements": base_ver["requirements"],
            "deliverables": base_ver["deliverables"],
        }
        if base_ver
        else {"brief": {}, "requirements": [], "deliverables": []}
    )

    if to_version == "current_draft":
        next_snap = _snapshot_from_project(repo, user_id, proj)
        to_label = "Working Draft"
    else:
        target_ver = repo.get_brief_version(user_id, project_id, to_version)
        if not target_ver:
            raise HTTPException(status_code=404, detail=f"Target version '{to_version}' not found.")
        next_snap = {
            "brief": target_ver["brief"],
            "requirements": target_ver["requirements"],
            "deliverables": target_ver["deliverables"],
        }
        to_label = target_ver["version_label"]

    diff = compute_requirement_diff(prev_snap, next_snap)
    impact = analyze_scope_change_impact(diff)
    return {
        "project_id": project_id,
        "from_version": base_ver["version_label"] if base_ver else "Empty Initial State",
        "to_version": to_label,
        "diff": diff,
        "impact_analysis": impact,
    }


@portal_router.get("/api/projects/{project_id}/change-requests")
async def list_change_requests(project_id: str, request: Request) -> Dict[str, Any]:
    user_id = _require_existing_session(request)
    return {"change_requests": _repo().list_scope_change_requests(user_id, project_id)}


@portal_router.post("/api/projects/{project_id}/change-requests")
async def create_change_request(
    project_id: str,
    payload: CreateChangeRequestPayload,
    request: Request,
) -> Dict[str, Any]:
    user_id = _require_existing_session(request)
    repo = _repo()
    proj = repo.get_project_detail(user_id, project_id)
    if not proj:
        raise HTTPException(status_code=404, detail="Project not found.")

    versions = repo.list_brief_versions(user_id, project_id)
    base_ver = (
        repo.get_brief_version(user_id, project_id, payload.base_version_label)
        if payload.base_version_label
        else (versions[-1] if versions else None)
    )
    prev_snap = (
        {
            "brief": base_ver["brief"],
            "requirements": base_ver["requirements"],
            "deliverables": base_ver["deliverables"],
        }
        if base_ver
        else _snapshot_from_project(repo, user_id, proj)
    )
    current_snap = _snapshot_from_project(repo, user_id, proj)
    prop_brief = payload.proposed_brief if payload.proposed_brief is not None else current_snap["brief"]
    prop_reqs = payload.proposed_requirements if payload.proposed_requirements is not None else current_snap["requirements"]
    prop_deliv = payload.proposed_deliverables if payload.proposed_deliverables is not None else current_snap["deliverables"]
    prop_clauses = payload.proposed_clauses if payload.proposed_clauses is not None else current_snap["clauses"]

    diff = compute_requirement_diff(
        prev_snap,
        {"brief": prop_brief, "requirements": prop_reqs, "deliverables": prop_deliv},
    )
    impact = analyze_scope_change_impact(diff)

    created = repo.create_scope_change_request(
        user_id=user_id,
        project_id=project_id,
        base_version_id=base_ver["id"] if base_ver else None,
        base_version_label=base_ver["version_label"] if base_ver else "draft",
        source_type=payload.source_type,
        source_email_id=payload.source_email_id,
        title=payload.title,
        description=payload.description,
        diff_dict=diff,
        impact_dict=impact,
        proposed_brief=prop_brief,
        proposed_requirements=prop_reqs,
        proposed_deliverables=prop_deliv,
        proposed_clauses=prop_clauses,
        actor=user_id,
    )
    return {"change_request": created}


@portal_router.post("/api/projects/{project_id}/change-requests/{scr_id}/transition")
async def transition_change_request_endpoint(
    project_id: str,
    scr_id: str,
    payload: TransitionChangeRequestPayload,
    request: Request,
) -> Dict[str, Any]:
    user_id = _require_existing_session(request)
    repo = _repo()
    scr = repo.get_scope_change_request(user_id, project_id, scr_id)
    if not scr:
        raise HTTPException(status_code=404, detail="Scope change request not found.")

    resulting_version_id = None
    created_version = None
    if payload.next_status == "Incorporated into New Baseline":
        proj = repo.get_project_detail(user_id, project_id)
        if not proj:
            raise HTTPException(status_code=404, detail="Project not found.")
        versions = repo.list_brief_versions(user_id, project_id)
        v_label = next_version_label(versions, bump=payload.bump)
        snap = {
            "brief": scr.get("proposed_brief") or proj.get("brief") or {},
            "requirements": scr.get("proposed_requirements") or proj.get("requirements") or [],
            "deliverables": scr.get("proposed_deliverables") or proj.get("deliverables") or [],
            "clauses": scr.get("proposed_clauses") or [],
            "questions": proj.get("questions") or [],
            "exclusions": [
                c.get("clause_text", "")
                for c in (scr.get("proposed_clauses") or [])
                if c.get("client_decision") == "approved"
            ],
        }
        created_version = repo.create_immutable_brief_version(
            user_id=user_id,
            project_id=project_id,
            version_label=v_label,
            brief_snapshot=snap["brief"],
            requirements_snapshot=snap["requirements"],
            deliverables_snapshot=snap["deliverables"],
            clauses_snapshot=snap["clauses"],
            questions_snapshot=snap["questions"],
            exclusions=snap["exclusions"],
            document_sha256=compute_document_sha256(snap),
            approver_email=proj.get("client_email") or user_id,
            approver_name=proj.get("client_name") or "Client & Project Owner",
            approval_statement=f"Incorporated approved Scope Change Request '{scr['title']}' into baseline {v_label}.",
            parent_version_id=versions[-1]["id"] if versions else None,
        )
        resulting_version_id = created_version["id"]

    try:
        updated = repo.transition_scope_change_request(
            user_id=user_id,
            project_id=project_id,
            scr_id=scr_id,
            next_status=payload.next_status,
            actor=user_id,
            developer_comment=payload.developer_comment,
            client_comment=payload.client_comment,
            resulting_version_id=resulting_version_id,
            note=payload.note,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return {"change_request": updated, "created_version": created_version}


@portal_router.get("/api/projects/{project_id}/change-requests/{scr_id}/export")
async def export_change_request_markdown(project_id: str, scr_id: str, request: Request) -> Dict[str, Any]:
    user_id = _require_existing_session(request)
    scr = _repo().get_scope_change_request(user_id, project_id, scr_id)
    if not scr:
        raise HTTPException(status_code=404, detail="Scope change request not found.")
    diff_items = (scr.get("diff") or {}).get("items") or []
    impact = scr.get("impact") or {}
    lines = [
        f"# Scope Change Report — {scr['title']}",
        f"- **Base Version:** {scr['base_version_label']}",
        f"- **Lifecycle Status:** {scr['lifecycle_status']}",
        f"- **Updated At:** {scr['updated_at']}",
        "",
        "## Requirement & Baseline Diff",
    ]
    for it in diff_items:
        lines.append(
            f"- **[{it.get('badge_label')}] {it.get('title')}** ({it.get('category')}): "
            f"Previous=`{it.get('previous_value') or 'None'}` -> Proposed=`{it.get('proposed_value') or 'Removed'}`"
        )
    lines.extend(
        [
            "",
            f"## Impact Analysis ({impact.get('estimate_notice', 'Estimated')})",
            f"- **Development Effort:** {impact.get('development_effort', '')}",
            f"- **Timeline Implications:** {impact.get('timeline_implications', '')}",
            f"- **Budget Implications:** {impact.get('budget_implications', '')}",
            f"- **Technical Complexity:** {impact.get('technical_complexity', '')}",
            f"- **Scope Creep Risk:** {impact.get('scope_creep_risk', '')}",
        ]
    )
    return {"filename": f"scope_change_{scr_id}.md", "markdown": "\n".join(lines)}


# ------------------------------------------------------------------
# Public Scoped Client Portal Endpoints (?portal=<token>)
# ------------------------------------------------------------------
@portal_router.get("/api/portal/{token}")
async def get_client_portal(token: str, response: Response) -> Dict[str, Any]:
    """Read-only scoped client portal view; strips private tokens from headers & referrer."""
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Cache-Control"] = "no-store, private"
    tok = _validate_portal_or_raise(token)
    try:
        return build_client_portal_view(_repo(), tok)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@portal_router.post("/api/portal/{token}/otp/request")
async def request_portal_otp(token: str) -> Dict[str, Any]:
    """Generate a time-limited one-time code for formal client identity verification."""
    tok = _validate_portal_or_raise(token)
    repo = _repo()
    code = f"{secrets.randbelow(900000) + 100000}"
    expires = repo.set_portal_otp_challenge(tok["id"], code, ttl_minutes=15)
    repo.record_audit_event(
        user_id=tok["user_id"],
        actor=tok["client_email"],
        action="CLIENT_PORTAL_OTP_ISSUED",
        resource_type="client_access_token",
        resource_id=tok["id"],
        details={"project_id": tok["project_id"], "expires_at": expires},
    )
    # NOTE: Never log raw OTP in DB audit; return masked confirmation + dev hint only if email delivery unavailable.
    return {
        "status": "otp_issued",
        "client_email": tok["client_email"],
        "expires_at": expires,
        "delivery_note": (
            f"Verification challenge generated for {tok['client_email']}. "
            "Configure transactional email or use connected developer mailbox to relay OTP externally."
        ),
        "otp_preview_code": code if not settings.is_production else None,
    }


@portal_router.post("/api/portal/{token}/otp/verify")
async def verify_portal_otp_endpoint(token: str, payload: PortalOtpVerifyRequest) -> Dict[str, Any]:
    tok = _validate_portal_or_raise(token)
    repo = _repo()
    if not repo.verify_portal_otp(tok["id"], payload.otp_code):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired OTP code.")
    return {"status": "verified", "verified_at": datetime.now(timezone.utc).isoformat()}


@portal_router.post("/api/portal/{token}/clauses/{clause_id}/decide")
async def decide_scope_clause_in_portal(
    token: str,
    clause_id: str,
    payload: ClauseDecisionRequest,
) -> Dict[str, Any]:
    tok = _validate_portal_or_raise(token)
    _require_otp_if_enabled(tok)
    repo = _repo()
    dec = repo.record_clause_decision(
        user_id=tok["user_id"],
        project_id=tok["project_id"],
        brief_version_label=tok.get("target_version_label") or "draft",
        clause_id=clause_id,
        clause_topic=payload.clause_topic,
        clause_text=payload.clause_text,
        decision=payload.decision,
        alternative_wording=payload.alternative_wording,
        client_comment=payload.client_comment,
        actor_email=tok["client_email"],
        actor_type="client_portal",
    )
    return {"status": "recorded", "decision": dec, "portal": build_client_portal_view(repo, tok)}


@portal_router.post("/api/portal/{token}/clarify")
async def submit_portal_clarification(
    token: str,
    payload: PortalClarificationRequest,
) -> Dict[str, Any]:
    tok = _validate_portal_or_raise(token)
    repo = _repo()
    reconcile_res = reconcile_reply_with_project(
        repo=repo,
        user_id=tok["user_id"],
        project_id=tok["project_id"],
        synced_email_id=None,
        reply_text=payload.response_value,
        analysis_dict={"confirmed": [], "unclear": []},
        source_type="client_portal_clarification",
        target_question_id=payload.question_id,
    )
    contradicted = reconcile_res.get("contradictions_count", 0) > 0
    verified = reconcile_res.get("verified_count", 0) > 0
    rec = repo.record_portal_clarification_response(
        user_id=tok["user_id"],
        project_id=tok["project_id"],
        token_id=tok["id"],
        question_id=payload.question_id,
        linked_slot=payload.linked_slot,
        response_type=payload.response_type,
        response_value=payload.response_value,
        comment=payload.comment,
        verification_status="Contradicted" if contradicted else ("Answered — Verified" if verified else "Client Clarification"),
        contradiction_flagged=contradicted,
        actor_email=tok["client_email"],
    )
    return {
        "status": "submitted",
        "response_id": rec["id"],
        "reconciliation": reconcile_res,
        "portal": build_client_portal_view(repo, tok),
    }


@portal_router.post("/api/portal/{token}/approve-baseline")
async def approve_baseline_in_portal(
    token: str,
    payload: BaselineSignoffRequest,
) -> Dict[str, Any]:
    tok = _validate_portal_or_raise(token)
    _require_otp_if_enabled(tok)
    repo = _repo()
    proj = repo.get_project_detail(tok["user_id"], tok["project_id"])
    if not proj:
        raise HTTPException(status_code=404, detail="Project not found.")

    expected_ack = tok.get("target_version_label") or proj.get("active_baseline_label") or "draft"
    if payload.acknowledged_version_label.strip() != expected_ack:
        raise HTTPException(
            status_code=400,
            detail=f"You must acknowledge the exact reviewed brief version '{expected_ack}'.",
        )

    versions = repo.list_brief_versions(tok["user_id"], tok["project_id"])
    snapshot = _snapshot_from_project(repo, tok["user_id"], proj)
    can_sign_off, blockers, optional_deferred = evaluate_signoff_readiness(
        proj, snapshot["clauses"], repo.list_clause_approvals(tok["user_id"], tok["project_id"])
    )
    if not can_sign_off:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"message": "Formal baseline approval is blocked until mandatory items are resolved.", "blockers": blockers},
        )
    if optional_deferred and not payload.deferred_acknowledged:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Acknowledge {len(optional_deferred)} optional deferred item(s) before final sign-off.",
        )

    v_label = next_version_label(versions, bump="major" if not versions else payload.bump)
    doc_hash = compute_document_sha256(snapshot)
    created = repo.create_immutable_brief_version(
        user_id=tok["user_id"],
        project_id=tok["project_id"],
        version_label=v_label,
        brief_snapshot=snapshot["brief"],
        requirements_snapshot=snapshot["requirements"],
        deliverables_snapshot=snapshot["deliverables"],
        clauses_snapshot=snapshot["clauses"],
        questions_snapshot=snapshot["questions"],
        exclusions=snapshot["exclusions"],
        document_sha256=doc_hash,
        approver_email=tok["client_email"],
        approver_name=payload.approver_name,
        approval_statement=payload.approval_statement,
        parent_version_id=versions[-1]["id"] if versions else None,
    )
    return {"status": "approved", "version": created, "portal": build_client_portal_view(repo, tok)}


@portal_router.post("/api/portal/{token}/change-requests/{scr_id}/decide")
async def decide_change_request_in_portal(
    token: str,
    scr_id: str,
    payload: PortalChangeDecisionPayload,
) -> Dict[str, Any]:
    tok = _validate_portal_or_raise(token)
    _require_otp_if_enabled(tok)
    repo = _repo()
    try:
        updated = repo.transition_scope_change_request(
            user_id=tok["user_id"],
            project_id=tok["project_id"],
            scr_id=scr_id,
            next_status=payload.decision,
            actor=tok["client_email"],
            client_comment=payload.client_comment,
            note=f"Client decision via portal: {payload.decision}",
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"status": "updated", "change_request": updated, "portal": build_client_portal_view(repo, tok)}
