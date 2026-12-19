"""Feature 5: ProofChain — End-to-End Requirement-to-Delivery Traceability & Coverage Engine."""

from __future__ import annotations

import os
import re
import uuid
from typing import Any, Dict, List, Optional

import httpx


def _pid(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:12]}"


def generate_proofchain_proposals(
    *,
    project: Dict[str, Any],
    brief_versions: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """Propose dev tasks, Given-When-Then criteria, and Not-Executed test cases from verified/approved requirements."""
    if brief_versions:
        latest_bv = brief_versions[-1]
        v_label = latest_bv["version_label"]
        reqs = [r for r in (latest_bv.get("requirements") or []) if r.get("state") == "confirmed"]
    else:
        v_label = project.get("active_baseline_label") or f"draft-v{project.get('version', 1)}"
        reqs = [r for r in (project.get("requirements") or []) if r.get("status", "active") == "active" and r.get("state") == "confirmed"]

    tasks: List[Dict[str, Any]] = []
    criteria: List[Dict[str, Any]] = []
    tests: List[Dict[str, Any]] = []

    for r in reqs:
        rid = str(r.get("id") or _pid("req"))
        title = str(r.get("title") or "Requirement").strip()
        desc = str(r.get("description") or r.get("evidence_quote") or title).strip()
        slot = str(r.get("ontology_slot") or "general")
        low = f"{title} {desc} {slot}".lower()

        task_id = _pid("tsk")
        tasks.append(
            {
                "id": task_id,
                "brief_version_label": v_label,
                "requirement_id": rid,
                "title": f"Implement: {title[:110]}",
                "description": f"Deliver requirement '{title}' grounded in evidence: {r.get('evidence_quote', desc)}",
                "expected_outcome": f"Verified feature satisfying {title} according to approved criteria.",
                "dependencies": [],
                "priority": "high" if slot in ("functional_requirements", "security", "integrations", "project_objective") else "medium",
                "estimated_hours": None,  # Never fabricate effort estimates automatically
                "assigned_stakeholder": "Engineering Lead (Proposed)",
            }
        )

        # Given-When-Then Acceptance Criterion (explicitly ai_suggested & pending_review)
        crit_id = _pid("acr")
        given_c = f"the {project.get('name', 'system')} environment is provisioned cleanly"
        when_c = f"an authorized user exercises '{title[:90]}'"
        then_c = f"the behavior matches '{(r.get('evidence_quote') or desc)[:120]}' without errors"
        criteria.append(
            {
                "id": crit_id,
                "requirement_id": rid,
                "task_id": task_id,
                "given_clause": given_c,
                "when_clause": when_c,
                "then_clause": then_c,
                "criteria_source": "ai_suggested" if slot != "acceptance_criteria" else "client_approved",
                "approval_status": "client_approved" if slot == "acceptance_criteria" else "pending_review",
            }
        )

        # Always propose Functional + Negative/Validation test cases strictly marked 'Not Executed'
        tests.append(
            {
                "id": _pid("tst"),
                "requirement_id": rid,
                "task_id": task_id,
                "criterion_id": crit_id,
                "title": f"Functional Test — {title[:90]}",
                "category": "functional",
                "preconditions": f"Configured test environment for {v_label}.",
                "steps": [
                    f"Prepare valid test inputs for '{title}'.",
                    "Execute primary workflow and inspect response payload / UI state.",
                ],
                "expected_result": f"Successfully satisfies: {(r.get('evidence_quote') or desc)[:120]}",
            }
        )
        tests.append(
            {
                "id": _pid("tst"),
                "requirement_id": rid,
                "task_id": task_id,
                "criterion_id": crit_id,
                "title": f"Negative / Boundary Validation — {title[:80]}",
                "category": "negative_validation",
                "preconditions": "System running with strict input validation enabled.",
                "steps": [
                    f"Submit malformed, empty, or out-of-bounds input to '{title}'.",
                    "Verify clean error response and zero state corruption.",
                ],
                "expected_result": "Rejects invalid input safely with HTTP 4xx and explicit validation message.",
            }
        )
        if re.search(r"\b(auth|login|payment|stripe|razorpay|checkout|oauth|security)\b", low):
            tests.append(
                {
                    "id": _pid("tst"),
                    "requirement_id": rid,
                    "task_id": task_id,
                    "criterion_id": crit_id,
                    "title": f"Security & Authorization Check — {title[:80]}",
                    "category": "security",
                    "preconditions": "Unauthenticated & cross-tenant credentials prepared.",
                    "steps": [
                        f"Attempt unauthorized / cross-tenant / tampered callback access on '{title}'.",
                        "Verify access rejection and cryptographic check.",
                    ],
                    "expected_result": "Strictly enforces auth/signature check with 401/403 rejection.",
                }
            )

    return {"tasks": tasks, "criteria": criteria, "tests": tests}


def _coverage_metric(name: str, num: int, den: int, method: str) -> Dict[str, Any]:
    if den <= 0:
        return {
            "metric": name,
            "numerator": 0,
            "denominator": 0,
            "percentage": None,
            "display": "Not Applicable",
            "applicable": False,
            "method": method,
        }
    pct = round((num / den) * 100.0, 1)
    return {
        "metric": name,
        "numerator": num,
        "denominator": den,
        "percentage": pct,
        "display": f"{pct}% ({num}/{den})",
        "applicable": True,
        "method": method,
    }


def build_traceability_matrix_and_metrics(
    *,
    project: Dict[str, Any],
    proof_state: Dict[str, Any],
    brief_versions: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """Assemble full Requirement Traceability Matrix + strict numerator/denominator coverage metrics."""
    v_label = brief_versions[-1]["version_label"] if brief_versions else (project.get("active_baseline_label") or f"draft-v{project.get('version', 1)}")
    reqs = [r for r in (project.get("requirements") or []) if r.get("status", "active") == "active" and r.get("state") == "confirmed"]
    tasks = proof_state.get("tasks") or []
    criteria = proof_state.get("criteria") or []
    tests = proof_state.get("tests") or []
    evidence = proof_state.get("evidence") or []
    acceptances = proof_state.get("acceptances") or []

    rows: List[Dict[str, Any]] = []
    req_impl_ok = 0
    ac_approved_ok = 0
    tc_cov_ok = 0
    ev_cov_ok = 0
    cli_acc_ok = 0

    for r in reqs:
        rid = r["id"]
        r_tasks = [t for t in tasks if t.get("requirement_id") == rid]
        r_crit = [c for c in criteria if c.get("requirement_id") == rid]
        r_tests = [tc for tc in tests if tc.get("requirement_id") == rid]
        r_evid = [e for e in evidence if e.get("requirement_id") == rid]
        r_acc = [a for a in acceptances if a.get("requirement_id") == rid]

        has_completed_task = bool(r_tasks) and all(t.get("completion_status") == "done" for t in r_tasks)
        has_approved_ac = any(c.get("approval_status") in ("client_approved", "developer_approved") for c in r_crit)
        has_tests = len(r_tests) > 0
        passed_tests = [tc for tc in r_tests if tc.get("execution_status") == "Passed"]
        failed_tests = [tc for tc in r_tests if tc.get("execution_status") == "Failed"]
        executed_tests = [tc for tc in r_tests if tc.get("execution_status") != "Not Executed"]

        has_verified_evidence = any(
            e.get("verified_status") in ("verified_automated", "verified_manual") for e in r_evid
        ) or any(
            tc.get("execution_status") == "Passed" and tc.get("evidence_verification") in ("automated_verification", "manual_verification")
            for tc in r_tests
        )

        latest_acc = r_acc[0] if r_acc else None
        is_accepted = bool(latest_acc and latest_acc.get("decision") == "Accepted")

        if has_completed_task:
            req_impl_ok += 1
        if has_approved_ac:
            ac_approved_ok += 1
        if has_tests:
            tc_cov_ok += 1
        if has_verified_evidence and len(passed_tests) > 0 and len(failed_tests) == 0:
            ev_cov_ok += 1
        if is_accepted:
            cli_acc_ok += 1

        if failed_tests:
            v_status = "Failed Test"
        elif is_accepted and has_verified_evidence:
            v_status = "Client Accepted & Proven"
        elif has_verified_evidence and passed_tests:
            v_status = "Evidence Verified — Awaiting Acceptance"
        elif executed_tests:
            v_status = "Partially Tested"
        else:
            v_status = "Pending Execution"

        rows.append(
            {
                "requirement_id": rid,
                "title": r.get("title", ""),
                "description": r.get("description", ""),
                "ontology_slot": r.get("ontology_slot", "general"),
                "evidence_quote": r.get("evidence_quote", ""),
                "source_reference": r.get("source_reference", ""),
                "brief_version_label": v_label,
                "tasks": r_tasks,
                "acceptance_criteria": r_crit,
                "test_cases": r_tests,
                "delivery_evidence": r_evid,
                "acceptances": r_acc,
                "verification_status": v_status,
                "client_acceptance_status": latest_acc["decision"] if latest_acc else "Pending Client Review",
                "indicators": {
                    "unimplemented": not has_completed_task,
                    "missing_tests": not has_tests,
                    "has_failed_test": len(failed_tests) > 0,
                    "missing_evidence": not has_verified_evidence,
                },
            }
        )

    total_reqs = len(reqs)
    total_tests = len(tests)
    executed_total = sum(1 for tc in tests if tc.get("execution_status") != "Not Executed")
    passed_total = sum(1 for tc in tests if tc.get("execution_status") == "Passed")

    metrics = [
        _coverage_metric("Requirement Implementation Coverage", req_impl_ok, total_reqs, "Requirements whose linked development tasks are all marked done"),
        _coverage_metric("Acceptance Criteria Coverage", ac_approved_ok, total_reqs, "Requirements with at least one reviewed/approved Given-When-Then criterion"),
        _coverage_metric("Test Case Coverage", tc_cov_ok, total_reqs, "Requirements with one or more linked test cases"),
        _coverage_metric("Test Execution Coverage", executed_total, total_tests, "Test cases with status other than Not Executed"),
        _coverage_metric("Test Pass Rate", passed_total, executed_total, "Passed test cases divided by executed test cases"),
        _coverage_metric("Evidence-Backed Delivery Coverage", ev_cov_ok, total_reqs, "Requirements backed by verified delivery evidence + passing test + zero failures"),
        _coverage_metric("Client Acceptance Coverage", cli_acc_ok, total_reqs, "Requirements formally Accepted by client reviewer"),
    ]

    return {
        "brief_version_label": v_label,
        "matrix": rows,
        "metrics": metrics,
        "summary": {
            "total_requirements": total_reqs,
            "total_tasks": len(tasks),
            "total_criteria": len(criteria),
            "total_tests": total_tests,
            "executed_tests": executed_total,
            "passed_tests": passed_total,
            "evidence_count": len(evidence),
            "github_linked": bool(proof_state.get("github_link")),
        },
    }


async def fetch_github_repo_metadata(
    *,
    repo_full_name: str,
    transport: Optional[httpx.AsyncBaseTransport] = None,
) -> Dict[str, Any]:
    """Optional GitHub REST inspection using GITHUB_TOKEN if configured; merged PR never counts as delivery proof."""
    clean = repo_full_name.strip().strip("/")
    if "/" not in clean or len(clean.split("/")) != 2:
        raise ValueError("Repository must use 'owner/repo' format.")
    token = os.getenv("GITHUB_TOKEN", "").strip()
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "IntentLock-ProofChain"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    async with httpx.AsyncClient(timeout=8.0, transport=transport) as client:
        repo_resp = await client.get(f"https://api.github.com/repos/{clean}", headers=headers)
        if repo_resp.status_code != 200:
            raise ValueError(f"GitHub API returned HTTP {repo_resp.status_code} for {clean}.")
        r_data = repo_resp.json()
        commits_resp = await client.get(f"https://api.github.com/repos/{clean}/commits", params={"per_page": 5}, headers=headers)
        commits = []
        if commits_resp.status_code == 200:
            for c in commits_resp.json()[:5]:
                commits.append(
                    {
                        "sha": str(c.get("sha") or "")[:8],
                        "message": str(((c.get("commit") or {}).get("message") or "").splitlines()[0])[:100],
                        "url": str(c.get("html_url") or ""),
                    }
                )
    return {
        "repo_full_name": r_data.get("full_name") or clean,
        "default_branch": r_data.get("default_branch") or "main",
        "commit_refs": commits,
        "note": "Linked commit/PR references are informational only and do not bypass test execution or delivery evidence.",
    }
