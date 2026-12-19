"""Hybrid Multi-Signal Email-to-Project Matcher with Semantic Embeddings & Confirmation Guardrails."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Set

from app.config import settings
from app.email.embeddings import cosine_similarity


@dataclass
class MatchCandidate:
    project_id: str
    project_name: str
    score: float
    reasons: List[str] = field(default_factory=list)
    signals: Dict[str, float] = field(default_factory=dict)


@dataclass
class ProjectMatchDecision:
    match_status: str  # "matched" | "needs_confirmation" | "unmatched"
    matched_project_id: Optional[str] = None
    confidence: float = 0.0
    reason: str = ""
    candidates: List[MatchCandidate] = field(default_factory=list)
    signals: Dict[str, float] = field(default_factory=dict)


_STOPWORDS: Set[str] = {
    "the", "and", "for", "with", "that", "this", "from", "have", "need", "want",
    "would", "like", "please", "build", "project", "update", "email", "hello", "thanks",
    "team", "regarding", "our", "your", "into", "about", "there", "will", "should",
}


def _keywords(text: str) -> Set[str]:
    tokens = re.findall(r"[a-z0-9]{3,}", (text or "").lower())
    return {t for t in tokens if t not in _STOPWORDS}


def _subject_tokens(subj: str) -> Set[str]:
    cleaned = re.sub(r"(?i)^(re|fwd?)\s*:\s*", "", subj or "").strip().lower()
    return _keywords(cleaned)


def match_email_to_project(
    *,
    classification: str,
    sender_email: str,
    subject: str,
    body_text: str,
    provider_thread_id: str,
    thread_matched_project_id: Optional[str],
    extracted_keywords: Set[str],
    existing_projects: List[Dict[str, Any]],
    header_matched_project_id: Optional[str] = None,
    email_embedding: Optional[List[float]] = None,
    project_embeddings: Optional[Dict[str, List[float]]] = None,
    high_threshold: Optional[float] = None,
    medium_threshold: Optional[float] = None,
) -> ProjectMatchDecision:
    """Match an email against user's existing projects using thread, headers, sender, lexical & semantic signals."""
    if not existing_projects:
        return ProjectMatchDecision(
            match_status="unmatched",
            matched_project_id=None,
            confidence=0.0,
            reason="No existing projects belong to this workspace user yet.",
        )

    hi_thresh = high_threshold if high_threshold is not None else settings.match_high_threshold
    med_thresh = medium_threshold if medium_threshold is not None else settings.match_medium_threshold

    email_kw = _keywords(f"{subject} {body_text}") | extracted_keywords
    subj_kw = _subject_tokens(subject)
    norm_sender = (sender_email or "").lower().strip()
    norm_subj = re.sub(r"(?i)^(re|fwd?)\s*:\s*", "", subject or "").strip().lower()
    body_low = (body_text or "").lower()

    scored: List[MatchCandidate] = []
    for proj in existing_projects:
        signals: Dict[str, float] = {}
        reasons: List[str] = []
        pid = proj["id"]
        pname = (proj.get("name") or "").strip()

        # 1. Exact Gmail threadId / Microsoft conversationId
        if thread_matched_project_id and pid == thread_matched_project_id:
            signals["thread_id"] = 0.56
            reasons.append("Same email thread/conversation already linked to this project")

        # 2. RFC In-Reply-To / References header link
        if header_matched_project_id and pid == header_matched_project_id and pid != thread_matched_project_id:
            signals["rfc_headers"] = 0.48
            reasons.append("In-Reply-To / References header links directly to project email")

        # 3. Client sender email relationship
        p_client = (proj.get("client_email") or "").lower().strip()
        if norm_sender and p_client and norm_sender == p_client:
            signals["sender_match"] = 0.36
            reasons.append(f"Matching client email ({norm_sender})")

        # 4. Explicit project name or project ID reference + normalized subject similarity
        pname_low = pname.lower()
        if pid.lower() in f"{norm_subj} {body_low}":
            signals["project_id_ref"] = 0.32
            reasons.append(f"Explicit project ID '{pid}' referenced in email")
        elif pname_low and len(pname_low) >= 4 and (pname_low in norm_subj or pname_low in body_low):
            signals["project_name_ref"] = 0.25
            reasons.append(f"Project name '{pname}' referenced in email")
        else:
            p_name_kw = _keywords(pname)
            if subj_kw and p_name_kw:
                overlap_s = subj_kw & p_name_kw
                if overlap_s:
                    s_sim = round(min(0.18, (len(overlap_s) / max(1, len(p_name_kw))) * 0.18), 3)
                    if s_sim >= 0.06:
                        signals["subject_similarity"] = s_sim
                        reasons.append(f"Normalized subject matches project terms: {', '.join(sorted(overlap_s))}")

        # 5. Requirement terminology keyword overlap
        proj_kw = _keywords(f"{pname} {proj.get('requirements_text', '')}")
        if email_kw and proj_kw:
            overlap = email_kw & proj_kw
            if overlap:
                kw_sim = round(min(0.18, (len(overlap) / max(3, min(len(email_kw), len(proj_kw)))) * 0.18), 3)
                if kw_sim >= 0.04:
                    signals["terminology_overlap"] = kw_sim
                    reasons.append(f"Shared terminology: {', '.join(sorted(overlap)[:4])}")

        # 6. Semantic embedding similarity (corroborating signal, never sufficient by itself alone)
        if email_embedding and project_embeddings and pid in project_embeddings:
            cos = cosine_similarity(email_embedding, project_embeddings[pid])
            if cos >= 0.35:
                emb_boost = round(min(0.24, cos * 0.24), 3)
                signals["semantic_embedding"] = emb_boost
                reasons.append(f"Semantic similarity {cos:.2f}")

        total_score = sum(signals.values())
        # Safety guardrail: Never match solely on semantic_embedding without sender/thread/header/terminology corroboration
        corroborating = {k: v for k, v in signals.items() if k != "semantic_embedding"}
        if not corroborating and total_score > med_thresh:
            total_score = min(total_score, hi_thresh - 0.05)

        if total_score >= 0.20:
            scored.append(
                MatchCandidate(
                    project_id=pid,
                    project_name=pname or pid,
                    score=round(min(0.99, total_score), 2),
                    reasons=reasons,
                    signals=signals,
                )
            )

    scored.sort(key=lambda c: c.score, reverse=True)

    if not scored:
        return ProjectMatchDecision(
            match_status="unmatched",
            matched_project_id=None,
            confidence=0.0,
            reason="No strong thread, header, client, name, or semantic match to existing projects.",
        )

    top = scored[0]
    runner_up = scored[1] if len(scored) > 1 else None

    # Close ambiguity guard: ask human owner instead of guessing
    sender_multi = sum(1 for c in scored if "sender_match" in c.signals) >= 2
    direct_thread_or_hdr = (
        (thread_matched_project_id and top.project_id == thread_matched_project_id)
        or (header_matched_project_id and top.project_id == header_matched_project_id)
    )
    if (runner_up and runner_up.score >= 0.35 and (top.score - runner_up.score) < 0.16) or (
        sender_multi and not direct_thread_or_hdr
    ):
        return ProjectMatchDecision(
            match_status="needs_confirmation",
            matched_project_id=None,
            confidence=top.score,
            reason=(
                f"Multiple projects matched closely ('{top.project_name}'={top.score:.2f} vs "
                f"'{runner_up.project_name}'={runner_up.score:.2f}); manual confirmation required."
                if runner_up
                else f"Multiple projects matched '{top.project_name}'; manual confirmation required."
            ),
            candidates=scored[:5],
            signals=top.signals,
        )

    # New Project Request colliding with an existing project from the same client (without direct thread/header link)
    if classification == "New Project Request" and top.score >= 0.30 and not direct_thread_or_hdr:
        if top.score < 0.72:
            return ProjectMatchDecision(
                match_status="needs_confirmation",
                matched_project_id=None,
                confidence=top.score,
                reason=(
                    f"Classified as New Project Request, but overlaps with existing project "
                    f"'{top.project_name}'; confirm whether to update it or create a new project."
                ),
                candidates=scored[:5],
                signals=top.signals,
            )

    # Medium-confidence band requires confirmation; high-confidence auto-associates
    if top.score >= hi_thresh or (top.score >= 0.54 and direct_thread_or_hdr):
        return ProjectMatchDecision(
            match_status="matched",
            matched_project_id=top.project_id,
            confidence=top.score,
            reason="; ".join(top.reasons),
            candidates=scored[:4],
            signals=top.signals,
        )

    if top.score >= med_thresh:
        return ProjectMatchDecision(
            match_status="needs_confirmation",
            matched_project_id=None,
            confidence=top.score,
            reason=f"Medium-confidence match with '{top.project_name}' ({top.score:.2f}); confirmation recommended.",
            candidates=scored[:4],
            signals=top.signals,
        )

    return ProjectMatchDecision(
        match_status="unmatched",
        matched_project_id=None,
        confidence=top.score,
        reason=f"Low-confidence similarity with '{top.project_name}' ({top.score:.2f}); placed in review queue.",
        candidates=scored[:4],
        signals=top.signals,
    )
