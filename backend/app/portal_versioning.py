"""Client Sign-Off Portal, Immutable Versioned Baselines & Scope Change Diff Ledger (Improvement 3)."""

from __future__ import annotations

import hashlib
import json
import re
from typing import Any, Dict, List, Optional, Tuple

from app.db.repository import WorkspaceRepository
from app.models.schemas import ProjectType
from app.pipeline.scope_shield import generate_scope_shield


def compute_document_sha256(snapshot: Dict[str, Any]) -> str:
    """Compute canonical SHA-256 hash over an immutable approved baseline snapshot."""
    canonical = json.dumps(snapshot, sort_keys=True, ensure_ascii=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _stable_req_key(req: Dict[str, Any], idx: int) -> str:
    """Derive a stable cross-version requirement key to match edited items cleanly."""
    if req.get("stable_key"):
        return str(req["stable_key"])
    slot = str(req.get("ontology_slot") or "general").strip().lower()
    if req.get("id"):
        return f"{slot}::{req['id']}"
    title_slug = re.sub(r"[^a-z0-9]+", "_", str(req.get("title") or f"item_{idx}").lower()).strip("_")[:48]
    return f"{slot}::{title_slug or idx}"


def _norm_req(req: Dict[str, Any], idx: int) -> Dict[str, Any]:
    return {
        "key": _stable_req_key(req, idx),
        "id": req.get("id") or f"req_{idx + 1}",
        "ontology_slot": str(req.get("ontology_slot") or "general"),
        "title": str(req.get("title") or "").strip(),
        "description": str(req.get("description") or "").strip(),
        "state": str(req.get("state") or "confirmed"),
        "evidence_quote": str(req.get("evidence_quote") or "").strip(),
        "source_reference": str(req.get("source_reference") or "").strip(),
    }


def compute_requirement_diff(
    previous_snapshot: Dict[str, Any],
    proposed_snapshot: Dict[str, Any],
) -> Dict[str, Any]:
    """Compare two brief snapshots at requirement, deliverable, exclusion, and commercial metadata granularity."""
    prev_reqs = [_norm_req(r, i) for i, r in enumerate(previous_snapshot.get("requirements") or [])]
    next_reqs = [_norm_req(r, i) for i, r in enumerate(proposed_snapshot.get("requirements") or [])]

    prev_map: Dict[str, Dict[str, Any]] = {r["key"]: r for r in prev_reqs}
    next_map: Dict[str, Dict[str, Any]] = {r["key"]: r for r in next_reqs}

    # Secondary match by (ontology_slot + title) when IDs changed between draft & email revisions
    prev_by_slot_title: Dict[Tuple[str, str], str] = {
        (r["ontology_slot"], r["title"].lower()): r["key"] for r in prev_reqs
    }
    remapped_next: Dict[str, Dict[str, Any]] = {}
    for k, nr in next_map.items():
        if k not in prev_map:
            alt_k = prev_by_slot_title.get((nr["ontology_slot"], nr["title"].lower()))
            if alt_k and alt_k not in remapped_next:
                remapped_next[alt_k] = nr
                continue
        remapped_next[k] = nr

    items: List[Dict[str, Any]] = []
    counts = {"added": 0, "removed": 0, "modified": 0, "unchanged": 0}

    all_keys = list(dict.fromkeys(list(prev_map.keys()) + list(remapped_next.keys())))
    for k in all_keys:
        old_r = prev_map.get(k)
        new_r = remapped_next.get(k)
        if old_r is None and new_r is not None:
            counts["added"] += 1
            items.append(
                {
                    "item_key": k,
                    "change_type": "Added",
                    "color_token": "green",
                    "badge_label": "ADDED",
                    "category": new_r["ontology_slot"],
                    "title": new_r["title"],
                    "previous_value": None,
                    "proposed_value": new_r["description"],
                    "original_evidence": "",
                    "new_evidence": new_r["evidence_quote"],
                    "potential_impact": "Expands committed scope; requires timeline and effort review.",
                }
            )
        elif old_r is not None and new_r is None:
            counts["removed"] += 1
            items.append(
                {
                    "item_key": k,
                    "change_type": "Removed",
                    "color_token": "red",
                    "badge_label": "REMOVED",
                    "category": old_r["ontology_slot"],
                    "title": old_r["title"],
                    "previous_value": old_r["description"],
                    "proposed_value": None,
                    "original_evidence": old_r["evidence_quote"],
                    "new_evidence": "",
                    "potential_impact": "Reduces scope or removes previously agreed deliverable.",
                }
            )
        elif old_r is not None and new_r is not None:
            changed = (
                old_r["description"] != new_r["description"]
                or old_r["evidence_quote"] != new_r["evidence_quote"]
                or old_r["title"] != new_r["title"]
                or old_r["state"] != new_r["state"]
            )
            if changed:
                counts["modified"] += 1
                items.append(
                    {
                        "item_key": k,
                        "change_type": "Modified",
                        "color_token": "amber",
                        "badge_label": "MODIFIED",
                        "category": new_r["ontology_slot"],
                        "title": new_r["title"],
                        "previous_value": old_r["description"],
                        "proposed_value": new_r["description"],
                        "original_evidence": old_r["evidence_quote"],
                        "new_evidence": new_r["evidence_quote"],
                        "potential_impact": f"Updates committed {new_r['ontology_slot'].replace('_', ' ')} baseline.",
                    }
                )
            else:
                counts["unchanged"] += 1
                items.append(
                    {
                        "item_key": k,
                        "change_type": "Unchanged",
                        "color_token": "blue",
                        "badge_label": "UNCHANGED",
                        "category": old_r["ontology_slot"],
                        "title": old_r["title"],
                        "previous_value": old_r["description"],
                        "proposed_value": new_r["description"],
                        "original_evidence": old_r["evidence_quote"],
                        "new_evidence": new_r["evidence_quote"],
                        "potential_impact": "Baseline preserved without change.",
                    }
                )

    # Compare brief fields explicitly (timeline, budget, project_objective, overview)
    prev_brief = previous_snapshot.get("brief") or {}
    next_brief = proposed_snapshot.get("brief") or {}
    for field_key, label in (
        ("timeline_expectation", "Timeline"),
        ("budget_expectation", "Budget"),
        ("project_objective", "Project Objective"),
        ("acceptance_criteria_summary", "Acceptance Criteria"),
    ):
        ov = str(prev_brief.get(field_key) or "").strip()
        nv = str(next_brief.get(field_key) or "").strip()
        if ov != nv and (ov or nv):
            change_t = "Modified" if (ov and nv) else ("Added" if nv else "Removed")
            tok = "amber" if change_t == "Modified" else ("green" if change_t == "Added" else "red")
            counts[change_t.lower()] += 1
            items.append(
                {
                    "item_key": f"brief::{field_key}",
                    "change_type": change_t,
                    "color_token": tok,
                    "badge_label": change_t.upper(),
                    "category": field_key,
                    "title": label,
                    "previous_value": ov or "[Not specified]",
                    "proposed_value": nv or "[Removed]",
                    "original_evidence": ov,
                    "new_evidence": nv,
                    "potential_impact": f"Commercial or delivery baseline field '{label}' changed.",
                }
            )

    # Compare deliverables
    prev_deliv = {str(d.get("name") or d.get("id") or i): d for i, d in enumerate(previous_snapshot.get("deliverables") or [])}
    next_deliv = {str(d.get("name") or d.get("id") or i): d for i, d in enumerate(proposed_snapshot.get("deliverables") or [])}
    for dname in list(dict.fromkeys(list(prev_deliv.keys()) + list(next_deliv.keys()))):
        od = prev_deliv.get(dname)
        nd = next_deliv.get(dname)
        if od is None and nd is not None:
            counts["added"] += 1
            items.append(
                {
                    "item_key": f"deliv::{dname}",
                    "change_type": "Added",
                    "color_token": "green",
                    "badge_label": "ADDED",
                    "category": "deliverables",
                    "title": f"Deliverable: {dname}",
                    "previous_value": None,
                    "proposed_value": str(nd.get("description") or dname),
                    "original_evidence": "",
                    "new_evidence": str(nd.get("source") or "Proposed deliverable"),
                    "potential_impact": "New deliverable artifact added to scope.",
                }
            )
        elif od is not None and nd is None:
            counts["removed"] += 1
            items.append(
                {
                    "item_key": f"deliv::{dname}",
                    "change_type": "Removed",
                    "color_token": "red",
                    "badge_label": "REMOVED",
                    "category": "deliverables",
                    "title": f"Deliverable: {dname}",
                    "previous_value": str(od.get("description") or dname),
                    "proposed_value": None,
                    "original_evidence": str(od.get("source") or "Baseline deliverable"),
                    "new_evidence": "",
                    "potential_impact": "Deliverable removed from baseline.",
                }
            )
        elif od is not None and nd is not None and od.get("description") != nd.get("description"):
            counts["modified"] += 1
            items.append(
                {
                    "item_key": f"deliv::{dname}",
                    "change_type": "Modified",
                    "color_token": "amber",
                    "badge_label": "MODIFIED",
                    "category": "deliverables",
                    "title": f"Deliverable: {dname}",
                    "previous_value": str(od.get("description") or ""),
                    "proposed_value": str(nd.get("description") or ""),
                    "original_evidence": str(od.get("source") or ""),
                    "new_evidence": str(nd.get("source") or ""),
                    "potential_impact": "Deliverable definition changed.",
                }
            )

    return {
        "counts": counts,
        "has_changes": (counts["added"] + counts["removed"] + counts["modified"]) > 0,
        "items": items,
    }


def analyze_scope_change_impact(diff: Dict[str, Any]) -> Dict[str, Any]:
    """Generate structured impact assessment explicitly marked as an unconfirmed engineering estimate."""
    items = diff.get("items") or []
    changed = [i for i in items if i["change_type"] != "Unchanged"]
    categories = {i["category"] for i in changed}
    added_cnt = sum(1 for i in changed if i["change_type"] == "Added")
    modified_cnt = sum(1 for i in changed if i["change_type"] == "Modified")

    complexity = "High" if (added_cnt >= 3 or "security" in categories or "integrations" in categories) else (
        "Medium" if changed else "Minimal"
    )
    scope_creep_risk = "High" if (added_cnt >= 2 and "budget" not in categories and "budget_expectation" not in categories) else (
        "Moderate" if added_cnt >= 1 else "Low"
    )

    return {
        "is_estimate": True,
        "estimate_notice": "Suggested Impact Estimate — Requires Project Owner & Client Approval (not a binding commitment).",
        "development_effort": f"Estimated +{added_cnt * 8 + modified_cnt * 4} engineering hours for {len(changed)} modified scope element(s).",
        "timeline_implications": (
            "Schedule compressed or delivery window modified — re-baseline sprint milestones before sign-off."
            if ("timeline" in categories or "timeline_expectation" in categories)
            else ("Likely +3 to +7 business days needed for net-new requirements." if added_cnt > 0 else "No direct schedule extension detected.")
        ),
        "budget_implications": (
            "Commercial budget line changed — confirm revised milestone billing before incorporating."
            if ("budget" in categories or "budget_expectation" in categories)
            else ("Potential unbudgeted scope expansion if commercial fee stays unchanged." if added_cnt > 0 else "Budget baseline unaffected.")
        ),
        "technical_complexity": complexity,
        "dependency_changes": (
            "New external API / hosting / auth dependencies introduced."
            if (categories & {"integrations", "hosting", "functional_requirements"})
            else "No net-new external technical dependencies detected."
        ),
        "testing_requirements": (
            f"Regression + new UAT test cases required across {', '.join(sorted(categories)) or 'updated scope'}."
        ),
        "security_implications": (
            "Review authentication, OAuth, payment, or data privacy controls for added scope."
            if (categories & {"security", "integrations", "functional_requirements"})
            else "No elevated security surface identified in diff."
        ),
        "scope_creep_risk": scope_creep_risk,
    }


def next_version_label(existing_versions: List[Dict[str, Any]], bump: str = "minor") -> str:
    if not existing_versions:
        return "v1.0"
    latest = existing_versions[-1]["version_label"].lstrip("v")
    parts = latest.split(".")
    try:
        major = int(parts[0])
        minor = int(parts[1]) if len(parts) > 1 else 0
    except ValueError:
        return f"v{len(existing_versions) + 1}.0"
    if bump == "major":
        return f"v{major + 1}.0"
    return f"v{major}.{minor + 1}"


def evaluate_signoff_readiness(
    project: Dict[str, Any],
    clauses: List[Dict[str, Any]],
    clause_decisions: List[Dict[str, Any]],
) -> Tuple[bool, List[str], List[Dict[str, Any]]]:
    """Block formal sign-off if mandatory blocking questions or unresolved contradictions remain."""
    blockers: List[str] = []
    questions = list(project.get("questions") or [])
    conflicts = [c for c in (project.get("conflicts") or []) if c.get("resolution_status") == "open"]

    blocking_open = [
        q
        for q in questions
        if str(q.get("priority") or "").lower() == "blocking"
        and str(q.get("reconciliation_status") or ("Resolved" if q.get("answer") else "Open"))
        not in ("Answered — Verified", "Resolved")
        and not q.get("answer")
    ]
    if blocking_open:
        blockers.append(f"{len(blocking_open)} mandatory blocking question(s) remain unanswered.")

    if conflicts:
        blockers.append(f"{len(conflicts)} unresolved requirement contradiction(s) require resolution before baseline lock.")

    optional_deferred = [
        q
        for q in questions
        if str(q.get("priority") or "").lower() != "blocking"
        and not q.get("answer")
        and str(q.get("reconciliation_status") or "Open") not in ("Answered — Verified", "Resolved")
    ]

    # Latest decision per clause_id
    latest_by_clause: Dict[str, Dict[str, Any]] = {}
    for dec in reversed(clause_decisions):
        latest_by_clause[dec["clause_id"]] = dec

    return len(blockers) == 0, blockers, optional_deferred


def build_client_portal_view(repo: WorkspaceRepository, token_row: Dict[str, Any]) -> Dict[str, Any]:
    """Assemble strictly client-scoped portal state without leaking internal notes, raw inbox emails, or other tenants."""
    user_id = token_row["user_id"]
    project_id = token_row["project_id"]
    proj = repo.get_project_detail(user_id, project_id)
    if not proj:
        raise ValueError("Associated project no longer exists.")

    brief = proj.get("brief") or {}
    reqs = [r for r in (proj.get("requirements") or []) if r.get("status", "active") == "active"]
    confirmed = [r for r in reqs if r.get("state") == "confirmed"]
    unclear = [r for r in reqs if r.get("state") == "unclear"]

    raw_clauses = brief.get("suggested_scope_exclusions") or brief.get("scope_shield_clauses") or []
    if not raw_clauses:
        try:
            ptype = ProjectType(proj.get("project_type") or "general_software")
        except ValueError:
            ptype = ProjectType.GENERAL_SOFTWARE
        raw_clauses = [c.model_dump() for c in generate_scope_shield(ptype, [])]
    clauses: List[Dict[str, Any]] = []
    for i, c in enumerate(raw_clauses):
        if isinstance(c, str):
            clauses.append(
                {
                    "clause_id": f"clause_{i + 1}",
                    "topic": f"Scope Boundary {i + 1}",
                    "clause_text": c,
                    "status": "Suggested — Requires Client Approval",
                }
            )
        elif isinstance(c, dict):
            clauses.append(
                {
                    "clause_id": str(c.get("clause_id") or c.get("id") or f"clause_{i + 1}"),
                    "topic": str(c.get("topic") or c.get("category") or f"Scope Boundary {i + 1}"),
                    "clause_text": str(c.get("clause") or c.get("clause_text") or c.get("text") or ""),
                    "status": "Suggested — Requires Client Approval",
                }
            )

    clause_decisions = repo.list_clause_approvals(user_id, project_id)
    latest_decisions: Dict[str, Dict[str, Any]] = {}
    for dec in reversed(clause_decisions):
        latest_decisions[dec["clause_id"]] = dec

    enriched_clauses = []
    for cl in clauses:
        dec = latest_decisions.get(cl["clause_id"])
        status_label = cl["status"]
        if dec:
            if dec["decision"] == "approved":
                status_label = "Approved"
            elif dec["decision"] == "rejected":
                status_label = "Rejected"
            else:
                status_label = "Requires Clarification"
        enriched_clauses.append(
            {
                **cl,
                "portal_status": status_label,
                "latest_decision": dec,
            }
        )

    can_sign_off, blockers, optional_deferred = evaluate_signoff_readiness(proj, clauses, clause_decisions)
    portal_responses = repo.list_portal_clarification_responses(user_id, project_id)
    versions = repo.list_brief_versions(user_id, project_id)
    change_requests = [
        cr
        for cr in repo.list_scope_change_requests(user_id, project_id)
        if cr["lifecycle_status"] in ("Awaiting Client Approval", "Approved", "Rejected", "Incorporated into New Baseline")
    ]

    otp_required = bool(token_row.get("require_otp"))
    otp_verified = bool(token_row.get("otp_verified_at"))

    return {
        "project_id": project_id,
        "project_name": proj["name"],
        "project_type": proj["project_type"],
        "client_name": token_row.get("client_name") or proj.get("client_name") or "",
        "client_email": token_row.get("client_email") or proj.get("client_email") or "",
        "target_version_label": token_row.get("target_version_label") or (proj.get("active_baseline_label") or "draft"),
        "active_baseline_label": proj.get("active_baseline_label") or "",
        "otp_required": otp_required,
        "otp_verified": otp_verified,
        "readiness_score": proj["readiness_score"],
        "readiness_band": proj["readiness_band"],
        "overview": {
            "project_title": brief.get("project_title") or proj["name"],
            "project_objective": brief.get("project_objective") or "",
            "overview_text": brief.get("overview") or brief.get("executive_summary") or "",
            "timeline": brief.get("timeline_expectation") or "",
            "budget": brief.get("budget_expectation") or "",
            "acceptance_criteria": brief.get("acceptance_criteria") or brief.get("acceptance_criteria_summary") or "",
        },
        "confirmed_requirements": [
            {
                "id": r["id"],
                "ontology_slot": r["ontology_slot"],
                "title": r["title"],
                "description": r["description"],
                "evidence_quote": r["evidence_quote"],
                "source_reference": r["source_reference"],
                "sent_at": r["sent_at"],
                "visual_status": "Confirmed",
            }
            for r in confirmed
        ],
        "unclear_requirements": [
            {
                "id": r["id"],
                "ontology_slot": r["ontology_slot"],
                "title": r["title"],
                "description": r["description"],
                "evidence_quote": r["evidence_quote"],
                "visual_status": "Requires Clarification",
            }
            for r in unclear
        ],
        "missing_decisions": brief.get("missing_decisions") or [],
        "deliverables": proj.get("deliverables") or [],
        "questions": [
            {
                "id": q.get("id") or f"q_{idx + 1}",
                "priority": q.get("priority") or "important",
                "linked_slot": q.get("linked_slot") or "functional_requirements",
                "question": q.get("question") or "",
                "answer": q.get("answer") or "",
                "evidence_quote": q.get("evidence_quote") or "",
                "reconciliation_status": q.get("reconciliation_status") or ("Resolved" if q.get("answer") else "Open"),
                "visual_status": (
                    "Contradicted"
                    if q.get("reconciliation_status") == "Contradicted"
                    else ("Confirmed" if q.get("reconciliation_status") in ("Answered — Verified", "Resolved") else "Requires Clarification")
                ),
            }
            for idx, q in enumerate(proj.get("questions") or [])
        ],
        "conflicts": [
            {
                "id": c["id"],
                "ontology_slot": c["ontology_slot"],
                "title": c["title"],
                "description": c["description"],
                "existing_quote": c["existing_quote"],
                "new_quote": c["new_quote"],
                "resolution_status": c["resolution_status"],
                "visual_status": "Contradicted" if c["resolution_status"] == "open" else "Confirmed",
            }
            for c in (proj.get("conflicts") or [])
        ],
        "scope_shield_clauses": enriched_clauses,
        "portal_responses": portal_responses,
        "brief_versions": versions,
        "change_requests": change_requests,
        "can_sign_off": can_sign_off,
        "sign_off_blockers": blockers,
        "optional_deferred_items": optional_deferred,
    }
