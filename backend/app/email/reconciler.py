"""Client Clarification Evidence Reconciliation & Dynamic Readiness Engine (Improvement 2).

Strictly enforces Stage 4 verification_gate rules: never marks a question resolved
simply because an email arrived, and never silently overwrites confirmed requirements
or approved immutable baselines when contradictions occur.
"""

from __future__ import annotations

import re
import uuid
from typing import Any, Dict, List, Optional, Tuple

from app.db.repository import WorkspaceRepository
from app.models.schemas import CandidateRequirement, RequirementState
from app.pipeline.ingestion import ingest_request
from app.pipeline.nlp_scanner import scan_ambiguities
from app.pipeline.contradictions import detect_contradictions_and_dependencies
from app.pipeline.readiness import compute_readiness_from_counts
from app.pipeline.verification_gate import run_verification_gate


_SLOT_HINTS: Dict[str, Tuple[str, ...]] = {
    "budget": ("budget", "$", "usd", "eur", "inr", "cost", "price", "quote", "cap", "maximum"),
    "timeline": ("deadline", "timeline", "launch", "deliver", "delivery", "days", "weeks", "months", "date", "by "),
    "pages": ("pages", "screens", "views", "sections"),
    "functional_requirements": ("feature", "login", "payment", "auth", "checkout", "dashboard", "search", "cart", "portal"),
    "deliverables": ("deliverable", "figma", "repo", "code", "source", "deployment", "handover"),
    "content_ownership": ("content", "copy", "text", "photos", "images", "assets", "branding", "logo"),
    "hosting": ("host", "vercel", "aws", "azure", "cloud", "server", "domain", "netlify"),
    "revision_limits": ("revision", "rounds", "iterations", "changes"),
    "acceptance_criteria": ("acceptance", "criteria", "performance", "load", "pass", "wcag", "uptime", "lighthouse"),
    "definition_of_done": ("done", "handover", "sign-off", "approve", "approval", "launch"),
    "security": ("security", "ssl", "gdpr", "oauth", "auth", "encryption", "2fa"),
    "integrations": ("api", "stripe", "razorpay", "webhook", "crm", "erp", "gmail", "outlook"),
    "maintenance": ("maintenance", "support", "warranty", "sla", "retainer"),
}

_PARTIAL_HEDGE_RE = re.compile(
    r"(?i)\b(maybe|probably|approx(?:imately)?|around|rough(?:ly)?|tentative|roughly|tbd|to be decided|unsure|check with|not sure)\b"
)


def _find_best_quote_for_slot(
    slot: str,
    question_text: str,
    reply_text: str,
    confirmed_items: List[Dict[str, Any]],
) -> Tuple[Optional[str], int, int, bool]:
    """Return (quote, start, end, from_confirmed_stage4) from reply text."""
    for item in confirmed_items:
        if item.get("ontology_slot") == slot and item.get("evidence_quote"):
            q = str(item["evidence_quote"]).strip()
            idx = reply_text.find(q)
            if idx != -1:
                return q, idx, idx + len(q), True

    hints = _SLOT_HINTS.get(slot, ())
    q_words = [w.lower() for w in re.findall(r"[a-zA-Z]{4,}", question_text) if w.lower() not in {"what", "does", "mean", "which", "when", "will", "have", "your", "this", "that"}]

    ingested = ingest_request(reply_text)
    best_sent = None
    best_score = 0
    for s in ingested.sentences:
        low = s.text.lower()
        score = sum(2 for h in hints if h in low) + sum(1 for w in q_words if w in low)
        if score > best_score:
            best_score = score
            best_sent = s

    if best_sent and best_score >= 2:
        return best_sent.text, best_sent.start, best_sent.end, False
    return None, 0, 0, False


def _find_contradiction_with_existing(
    *,
    slot: str,
    quote: str,
    desc: str,
    existing_reqs: List[Dict[str, Any]],
    detect_fn: Any,
) -> Optional[Dict[str, Any]]:
    """Use sync_engine conflict detection plus targeted numeric/slot comparison without overwriting."""
    synthetic_incoming = [
        {
            "ontology_slot": slot,
            "evidence_quote": quote,
            "description": desc,
        }
    ]
    conflicts = detect_fn(existing_reqs=existing_reqs, incoming_confirmed=synthetic_incoming)
    if conflicts:
        return conflicts[0]
    return None


def reconcile_reply_with_project(
    *,
    repo: WorkspaceRepository,
    user_id: str,
    project_id: str,
    synced_email_id: Optional[str],
    reply_text: str,
    analysis_dict: Dict[str, Any],
    source_type: str = "email_reconciliation",
    target_question_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Reconcile an inbound reply or client clarification against project questions, Stage 4 gate, conflicts & readiness.

    Preserves Stage 4 untouched: runs verification_gate.run_verification_gate(...) to verify
    candidate answer quotes before transitioning any question to 'Answered — Verified'.
    """
    from app.email.sync_engine import detect_requirement_conflicts

    project = repo.get_project_detail(user_id, project_id)
    if not project:
        raise ValueError(f"Project {project_id} not found for reconciliation.")

    questions: List[Dict[str, Any]] = list(project.get("questions") or [])
    existing_reqs: List[Dict[str, Any]] = list(project.get("requirements") or [])
    active_reqs = [r for r in existing_reqs if r.get("status", "active") == "active"]

    score_before = int(project.get("readiness_score") or 0)
    band_before = str(project.get("readiness_band") or "Not Ready")

    if not reply_text.strip() or not questions:
        return {
            "reconciled_count": 0,
            "contradictions_count": 0,
            "score_before": score_before,
            "score_after": score_before,
            "band_after": band_before,
            "entries": [],
        }

    ingested = ingest_request(reply_text)
    _, ambiguities = scan_ambiguities(ingested)
    internal_contradictions = detect_contradictions_and_dependencies(ingested)
    confirmed_items = list(analysis_dict.get("confirmed") or [])

    reconciliation_entries: List[Dict[str, Any]] = []
    new_conflicts: List[Dict[str, Any]] = []
    updated_questions: List[Dict[str, Any]] = []

    for idx, q in enumerate(questions):
        q_copy = dict(q)
        q_id = str(q_copy.get("id") or f"q_{idx + 1}")
        q_copy["id"] = q_id
        q_text = str(q_copy.get("question") or "")
        slot = str(q_copy.get("linked_slot") or "functional_requirements")
        prev_status = str(q_copy.get("reconciliation_status") or ("Resolved" if q_copy.get("answer") else "Open"))

        # When target_question_id is specified (direct portal clarification), ONLY reconcile that exact question!
        if target_question_id and q_id != target_question_id:
            updated_questions.append(q_copy)
            continue
        if target_question_id and q_id == target_question_id:
            quote = reply_text.strip()
            start_off = 0
            end_off = len(quote)
        else:
            quote, start_off, end_off, _ = _find_best_quote_for_slot(slot, q_text, reply_text, confirmed_items)
        if not quote:
            updated_questions.append(q_copy)
            continue

        # Run extracted answer through untouched Stage 4 Verification Gate!
        sent_match = next(
            (s.id for s in ingested.sentences if s.start <= start_off <= s.end),
            ingested.sentences[0].id if ingested.sentences else "S1",
        )
        candidate = CandidateRequirement(
            id=f"REC-{idx + 1:03d}",
            title=f"Clarification for {slot.replace('_', ' ').title()}",
            description=quote,
            ontology_slot=slot,
            evidence_quote=quote,
            start=start_off,
            end=end_off,
            sentence_id=sent_match,
            claimed_state=RequirementState.CONFIRMED,
            confidence=0.9,
            extraction_source="ollama_llm",
        )
        verified_list, downgraded_list, _ = run_verification_gate(
            ingested=ingested,
            ambiguities=ambiguities,
            candidates=[candidate],
            contradictions=internal_contradictions,
        )

        # Check conflict against previously confirmed project requirements
        conflict = _find_contradiction_with_existing(
            slot=slot,
            quote=quote,
            desc=quote,
            existing_reqs=active_reqs,
            detect_fn=detect_requirement_conflicts,
        )
        # Also check conflict against previously verified answer on this same question
        if not conflict and q_copy.get("answer") and str(q_copy.get("answer")).strip().lower() != quote.lower():
            synthetic_prev = [
                {
                    "id": None,
                    "state": "confirmed",
                    "ontology_slot": slot,
                    "description": str(q_copy.get("answer")),
                    "evidence_quote": str(q_copy.get("evidence_quote") or q_copy.get("answer")),
                }
            ]
            conflict = _find_contradiction_with_existing(
                slot=slot,
                quote=quote,
                desc=quote,
                existing_reqs=synthetic_prev,
                detect_fn=detect_requirement_conflicts,
            )

        is_partial_hedge = bool(_PARTIAL_HEDGE_RE.search(quote))

        if conflict:
            conflict_id = f"cnf_{uuid.uuid4().hex[:12]}"
            conflict["id"] = conflict_id
            new_conflicts.append(conflict)
            new_status = "Contradicted"
            verified_by_gate = False
            reason = f"Incoming statement '{quote[:90]}' conflicts with existing committed evidence '{conflict.get('existing_quote', '')[:90]}'."
            q_copy["reconciliation_status"] = new_status
            q_copy["candidate_conflicting_quote"] = quote
            q_copy["requires_manual_review"] = True
        elif verified_list and not is_partial_hedge:
            new_status = "Answered — Verified"
            verified_by_gate = True
            reason = "Quote verified verbatim by Stage 4 Verification Gate without negation or hedging."
            q_copy["reconciliation_status"] = new_status
            q_copy["answer"] = quote
            q_copy["evidence_quote"] = quote
            q_copy["requires_manual_review"] = False
        elif is_partial_hedge or downgraded_list:
            new_status = "Partially Answered" if is_partial_hedge else "Requires Manual Review"
            verified_by_gate = False
            reason = (
                "Client replied with tentative/ambiguous phrasing; partial answer recorded without confirming."
                if is_partial_hedge
                else (
                    downgraded_list[0].reason_for_ambiguity
                    if downgraded_list
                    else "Answer downgraded by Stage 4 Verification Gate for manual review."
                )
            )
            q_copy["reconciliation_status"] = new_status
            q_copy["partial_answer"] = quote
            q_copy["requires_manual_review"] = True
        else:
            new_status = "Requires Manual Review"
            verified_by_gate = False
            reason = "Reply could not be deterministically verified by Stage 4 gate."
            q_copy["reconciliation_status"] = new_status
            q_copy["requires_manual_review"] = True

        reconciliation_entries.append(
            {
                "question_id": q_id,
                "question_text": q_text,
                "linked_slot": slot,
                "previous_status": prev_status,
                "new_status": new_status,
                "extracted_answer": quote,
                "evidence_quote": quote,
                "verified_by_gate": verified_by_gate,
                "contradiction_id": conflict["id"] if conflict else None,
                "reason": reason,
            }
        )
        updated_questions.append(q_copy)

    # Also detect contradictions on ALREADY confirmed slots (skip unrelated hints when targeted to one portal question)
    if not target_question_id:
        covered_slots = {e["linked_slot"] for e in reconciliation_entries}
        for sent in ingested.sentences:
            sent_low = sent.text.lower()
            for slot, hints in _SLOT_HINTS.items():
                if any(h in sent_low for h in hints):
                    conflict = _find_contradiction_with_existing(
                        slot=slot,
                        quote=sent.text,
                        desc=sent.text,
                        existing_reqs=active_reqs,
                        detect_fn=detect_requirement_conflicts,
                    )
                    if conflict and not any(
                        c["existing_requirement_id"] == conflict["existing_requirement_id"]
                        and c["new_quote"] == conflict["new_quote"]
                        for c in new_conflicts
                    ):
                        conflict_id = f"cnf_{uuid.uuid4().hex[:12]}"
                        conflict["id"] = conflict_id
                        new_conflicts.append(conflict)
                        if slot not in covered_slots:
                            reconciliation_entries.append(
                                {
                                    "question_id": f"slot_{slot}",
                                    "question_text": f"Scope change / Contradiction check on {slot}",
                                    "linked_slot": slot,
                                    "previous_status": "Confirmed",
                                    "new_status": "Contradicted",
                                    "extracted_answer": sent.text,
                                    "evidence_quote": sent.text,
                                    "verified_by_gate": False,
                                    "contradiction_id": conflict_id,
                                    "reason": conflict["description"],
                                }
                            )

    # Recalculate Readiness dynamically using verified counts (not email count!)
    confirmed_slots = {r["ontology_slot"] for r in active_reqs if r.get("state") == "confirmed"}
    for e in reconciliation_entries:
        if e["verified_by_gate"]:
            confirmed_slots.add(e["linked_slot"])

    unresolved_blocking = sum(
        1
        for q in updated_questions
        if q.get("priority", "").lower() == "blocking"
        and q.get("reconciliation_status") not in ("Answered — Verified", "Resolved")
    )
    partial_or_review = sum(
        1
        for q in updated_questions
        if q.get("reconciliation_status") in ("Partially Answered", "Requires Manual Review", "Contradicted")
    )
    open_missing = max(
        0,
        sum(
            1
            for q in updated_questions
            if q.get("reconciliation_status") not in ("Answered — Verified", "Resolved")
        ),
    )
    open_conflicts_total = len([c for c in (project.get("conflicts") or []) if c.get("resolution_status") == "open"]) + len(new_conflicts)

    has_acc = "acceptance_criteria" in confirmed_slots or any(
        q.get("linked_slot") == "acceptance_criteria" and q.get("reconciliation_status") in ("Answered — Verified", "Resolved")
        for q in updated_questions
    )
    has_dep = "content_ownership" in confirmed_slots or any(
        q.get("linked_slot") == "content_ownership" and q.get("reconciliation_status") in ("Answered — Verified", "Resolved")
        for q in updated_questions
    )

    new_readiness = compute_readiness_from_counts(
        confirmed_count=max(len(confirmed_slots), 1),
        unclear_count=partial_or_review,
        missing_mandatory_count=open_missing,
        missing_recommended_count=0,
        contradiction_count=open_conflicts_total,
        has_acceptance_criteria=has_acc,
        has_client_dependencies_resolved=has_dep,
        blocking_questions_count=unresolved_blocking,
    )

    verified_hits = sum(1 for e in reconciliation_entries if e["verified_by_gate"])
    if new_conflicts:
        readiness_reason = (
            f"Detected {len(new_conflicts)} contradiction(s) and verified {verified_hits} answer(s) "
            f"(Score {score_before} -> {new_readiness.score})."
        )
    elif verified_hits > 0:
        readiness_reason = (
            f"Verified {verified_hits} client clarification answer(s) via Stage 4 gate "
            f"(Score {score_before} -> {new_readiness.score})."
        )
    else:
        readiness_reason = f"Reconciliation scan completed with {len(reconciliation_entries)} item(s) flagged for review."

    repo.record_reconciliation_and_readiness(
        user_id=user_id,
        project_id=project_id,
        synced_email_id=synced_email_id,
        entries=reconciliation_entries,
        updated_questions=updated_questions,
        new_conflicts=new_conflicts,
        score_before=score_before,
        score_after=new_readiness.score,
        band_before=band_before,
        band_after=new_readiness.band,
        readiness_reason=readiness_reason,
        source_type=source_type,
        source_id=synced_email_id or "",
    )

    return {
        "reconciled_count": len(reconciliation_entries),
        "verified_count": verified_hits,
        "contradictions_count": len(new_conflicts),
        "score_before": score_before,
        "score_after": new_readiness.score,
        "band_after": new_readiness.band,
        "readiness_reason": readiness_reason,
        "entries": reconciliation_entries,
        "conflicts": new_conflicts,
        "questions": updated_questions,
    }
