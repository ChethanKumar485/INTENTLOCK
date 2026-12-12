"""Multi-signal Intelligent Project Matcher with ambiguity confirmation guardrails."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Set


@dataclass
class MatchCandidate:
    project_id: str
    project_name: str
    score: float
    reasons: List[str] = field(default_factory=list)


@dataclass
class ProjectMatchDecision:
    match_status: str  # "matched" | "needs_confirmation" | "unmatched"
    matched_project_id: Optional[str] = None
    confidence: float = 0.0
    reason: str = ""
    candidates: List[MatchCandidate] = field(default_factory=list)


_STOPWORDS: Set[str] = {
    "the", "and", "for", "with", "that", "this", "from", "have", "need", "want",
    "would", "like", "please", "build", "project", "update", "email", "hello", "thanks",
    "team", "regarding", "our", "your", "into", "about", "there", "will", "should",
}


def _keywords(text: str) -> Set[str]:
    tokens = re.findall(r"[a-z0-9]{3,}", (text or "").lower())
    return {t for t in tokens if t not in _STOPWORDS}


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
) -> ProjectMatchDecision:
    """Match an email against user's existing projects; never auto-merge when ambiguous."""
    if not existing_projects:
        return ProjectMatchDecision(
            match_status="unmatched",
            matched_project_id=None,
            confidence=0.0,
            reason="No existing projects belong to this workspace user yet.",
        )

    email_kw = _keywords(f"{subject} {body_text}") | extracted_keywords
    norm_sender = (sender_email or "").lower().strip()
    norm_subj = re.sub(r"(?i)^(re|fwd?)\s*:\s*", "", subject or "").strip().lower()

    scored: List[MatchCandidate] = []
    for proj in existing_projects:
        score = 0.0
        reasons: List[str] = []
        pid = proj["id"]
        pname = (proj.get("name") or "").strip()

        if thread_matched_project_id and pid == thread_matched_project_id:
            score += 0.58
            reasons.append("Same email thread already linked to this project")

        p_client = (proj.get("client_email") or "").lower().strip()
        if norm_sender and p_client and norm_sender == p_client:
            score += 0.25
            reasons.append(f"Matching client email ({norm_sender})")

        pname_low = pname.lower()
        if pname_low and len(pname_low) >= 4 and (pname_low in norm_subj or pname_low in (body_text or "").lower()):
            score += 0.26
            reasons.append(f"Project name '{pname}' referenced in email")

        proj_kw = _keywords(f"{pname} {proj.get('requirements_text', '')}")
        if email_kw and proj_kw:
            overlap = email_kw & proj_kw
            if overlap:
                sim = min(0.24, (len(overlap) / max(3, min(len(email_kw), len(proj_kw)))) * 0.24)
                if sim >= 0.05:
                    score += sim
                    reasons.append(f"Shared requirement terms: {', '.join(sorted(overlap)[:4])}")

        if score >= 0.22:
            scored.append(
                MatchCandidate(
                    project_id=pid,
                    project_name=pname or pid,
                    score=round(min(0.99, score), 2),
                    reasons=reasons,
                )
            )

    scored.sort(key=lambda c: c.score, reverse=True)

    if not scored:
        return ProjectMatchDecision(
            match_status="unmatched",
            matched_project_id=None,
            confidence=0.0,
            reason="No strong thread, client, name, or semantic match to existing projects.",
        )

    top = scored[0]
    runner_up = scored[1] if len(scored) > 1 else None

    # If multiple plausible projects are close in score, always demand human confirmation
    if runner_up and runner_up.score >= 0.35 and (top.score - runner_up.score) < 0.16:
        return ProjectMatchDecision(
            match_status="needs_confirmation",
            matched_project_id=None,
            confidence=top.score,
            reason=(
                f"Multiple projects matched closely ('{top.project_name}'={top.score:.2f} vs "
                f"'{runner_up.project_name}'={runner_up.score:.2f}); manual confirmation required."
            ),
            candidates=scored[:5],
        )

    # New Project Request colliding with an existing project from the same client (no thread link) needs confirmation
    if classification == "New Project Request" and top.score >= 0.30 and not (
        thread_matched_project_id and top.project_id == thread_matched_project_id
    ):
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
            )

    if top.score >= 0.54:
        return ProjectMatchDecision(
            match_status="matched",
            matched_project_id=top.project_id,
            confidence=top.score,
            reason="; ".join(top.reasons),
            candidates=scored[:3],
        )

    return ProjectMatchDecision(
        match_status="needs_confirmation",
        matched_project_id=None,
        confidence=top.score,
        reason=f"Partial match with '{top.project_name}' ({top.score:.2f}); user confirmation required.",
        candidates=scored[:4],
    )
