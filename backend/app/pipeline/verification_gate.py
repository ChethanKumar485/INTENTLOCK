"""Stage 4 — Deterministic Evidence-Locked Verification Gate."""

from __future__ import annotations

import re
from typing import Dict, List, Optional, Set, Tuple

from app.models.schemas import (
    AmbiguityFinding,
    CandidateRequirement,
    ConfirmedRequirement,
    ContradictionAlert,
    IngestedRequest,
    ProvenanceSource,
    RequirementState,
    UnclearRequirement,
    VerificationAuditEntry,
)

# High-risk scope tokens an AI must NEVER inject unless present in the verbatim quote
_HIGH_RISK_SCOPE_TOKENS: Set[str] = {
    "stripe", "paypal", "razorpay", "shopify", "wordpress", "woocommerce", "react",
    "nextjs", "next.js", "postgres", "postgresql", "mongodb", "aws", "azure", "gcp",
    "ordering", "checkout", "payment", "payments", "booking", "reservation", "seo",
    "hosting", "warranty", "maintenance", "revisions", "oauth", "login", "authentication",
    "cms", "analytics", "crm", "erp", "hipaa", "gdpr", "wcag", "dashboard", "mobile",
}

_NEGATION_RE = re.compile(
    r"\b(?:not|no|never|without|don'?t|do\s+not|doesn'?t|won'?t|cannot|can'?t|exclude[sd]?|excluding|instead\s+of|skip)\b",
    re.IGNORECASE,
)
_CONDITIONAL_RE = re.compile(
    r"\b(?:if|unless|depending\s+on|provided\s+that|in\s+case|maybe|might|could|possibly|eventually|phase\s*2|later|ideally|hopefully)\b",
    re.IGNORECASE,
)
_CURRENCY_RE = re.compile(r"[\$€£₹]\s*\d[\d,]*")
_STOPWORDS: Set[str] = {
    "the", "a", "an", "for", "of", "to", "in", "on", "with", "and", "or", "is", "are",
    "client", "stated", "request", "objective", "project", "requirement", "explicit",
    "primary", "feature", "capability", "deliverable", "mentioned", "build", "create",
    "make", "system", "user", "users", "their", "this", "that", "from", "into",
    "requested", "type", "term", "commercial", "budget", "timeline", "deadline",
    "design", "visual", "expectation", "hosting", "environment", "constraint",
    "security", "privacy", "accessibility", "maintenance", "support", "revision",
    "policy", "acceptance", "criterion", "handover", "approver", "target", "audience",
    "performance", "platform", "third", "party", "integration", "content", "asset", "data",
}


def _content_tokens(text: str) -> Set[str]:
    return {t for t in re.findall(r"[a-z0-9]+", text.lower()) if len(t) > 2 and t not in _STOPWORDS}


def _numbers_in(text: str) -> Set[str]:
    return set(re.findall(r"\b\d+(?:\.\d+)?%?\b", text))


def _check_extra_details(candidate: CandidateRequirement, quote: str) -> Optional[str]:
    """Detect if candidate title/description introduces numbers, currencies, or tech/features absent from quote."""
    claim_text = f"{candidate.title} {candidate.description}"
    quote_lower = quote.lower()

    # 1. Ungrounded numbers (e.g., claiming '5 pages' or '2 weeks' when quote has no number)
    claim_nums = _numbers_in(claim_text)
    quote_nums = _numbers_in(quote)
    extra_nums = claim_nums - quote_nums
    if extra_nums:
        return f"Claim introduces ungrounded numeric values {sorted(extra_nums)} absent from quote."

    # 2. Ungrounded currencies
    claim_curr = set(_CURRENCY_RE.findall(claim_text))
    quote_curr = set(_CURRENCY_RE.findall(quote))
    if claim_curr - quote_curr:
        return "Claim introduces ungrounded monetary value absent from quote."

    # 3. Ungrounded high-risk scope/tech/feature nouns
    claim_words = set(re.findall(r"[a-z0-9.]+", claim_text.lower()))
    quote_words = set(re.findall(r"[a-z0-9.]+", quote_lower))
    extra_risk = (claim_words & _HIGH_RISK_SCOPE_TOKENS) - quote_words
    if extra_risk:
        return f"Claim introduces ungrounded scope/technology terms {sorted(extra_risk)} absent from quote."

    # 4. Minimum semantic overlap when candidate is LLM-generated
    if candidate.extraction_source == "ollama_llm":
        c_toks = _content_tokens(candidate.description)
        q_toks = _content_tokens(quote)
        if c_toks and q_toks and len(c_toks & q_toks) == 0:
            return "Description shares zero grounded content tokens with the cited evidence quote."

    return None


def _resolve_offsets(raw_text: str, candidate: CandidateRequirement) -> Tuple[Optional[int], Optional[int]]:
    """Verify exact substring quote and character offsets."""
    quote = candidate.evidence_quote
    if not quote or not quote.strip():
        return None, None

    # Check if provided offsets match verbatim
    if (
        candidate.start is not None
        and candidate.end is not None
        and 0 <= candidate.start < candidate.end <= len(raw_text)
        and raw_text[candidate.start : candidate.end] == quote
    ):
        return candidate.start, candidate.end

    # Otherwise search for exact verbatim substring in raw_text
    idx = raw_text.find(quote)
    if idx != -1:
        return idx, idx + len(quote)
    return None, None


def _sentence_for_span(ingested: IngestedRequest, start: int) -> Tuple[str, str, int]:
    for s in ingested.sentences:
        if s.start <= start <= s.end:
            return s.id, s.text, s.start
    return "S1", ingested.raw_text, 0


def _clause_context_before(raw_text: str, start: int, sent_start: int) -> str:
    """Inspect up to 35 chars preceding the quote within the same sentence for negation/conditionals."""
    floor = max(sent_start, start - 35)
    # Stop at comma or semicolon to avoid bleeding across unrelated clauses
    prefix = raw_text[floor:start]
    for sep in [",", ";", "."]:
        if sep in prefix:
            prefix = prefix.split(sep)[-1]
    return prefix


def run_verification_gate(
    ingested: IngestedRequest,
    ambiguities: List[AmbiguityFinding],
    candidates: List[CandidateRequirement],
    contradictions: List[ContradictionAlert],
) -> Tuple[
    List[ConfirmedRequirement],
    List[UnclearRequirement],
    List[VerificationAuditEntry],
]:
    """Enforce deterministic quote-lock, negation/conditional guard, and ambiguity downgrade."""
    raw_text = ingested.raw_text
    confirmed: List[ConfirmedRequirement] = []
    unclear: List[UnclearRequirement] = []
    audit: List[VerificationAuditEntry] = []

    contradiction_quotes = {q.lower() for c in contradictions for q in c.involved_quotes}
    seen_confirmed_spans: Set[Tuple[str, int, int]] = set()
    seen_unclear_spans: Set[Tuple[int, int]] = set()

    for cand in candidates:
        # 1 & 2. Exact verbatim substring and offset verification
        s_off, e_off = _resolve_offsets(raw_text, cand)
        if s_off is None or e_off is None or not cand.evidence_quote:
            audit.append(
                VerificationAuditEntry(
                    candidate_id=cand.id,
                    title=cand.title,
                    decision="REJECTED_UNGROUNDED_QUOTE",
                    reason="Evidence quote is missing or not an exact verbatim substring of raw_text.",
                    evidence_quote=cand.evidence_quote,
                )
            )
            continue

        quote = raw_text[s_off:e_off]
        sent_id, sent_text, sent_start = _sentence_for_span(ingested, s_off)
        prefix_ctx = _clause_context_before(raw_text, s_off, sent_start)
        clause_window = f"{prefix_ctx} {quote}".strip()

        # 3. Extra-details / anti-invention check
        extra_err = _check_extra_details(cand, quote)
        if extra_err:
            audit.append(
                VerificationAuditEntry(
                    candidate_id=cand.id,
                    title=cand.title,
                    decision="REJECTED_EXTRA_DETAILS",
                    reason=extra_err,
                    evidence_quote=quote,
                    start=s_off,
                    end=e_off,
                )
            )
            continue

        # 4. Negation guard (unless explicitly categorized as explicit_exclusion)
        if cand.category_tag != "explicit_exclusion" and _NEGATION_RE.search(clause_window):
            audit.append(
                VerificationAuditEntry(
                    candidate_id=cand.id,
                    title=cand.title,
                    decision="REJECTED_NEGATED",
                    reason="Negated statement cannot be confirmed as an active deliverable or feature.",
                    evidence_quote=quote,
                    start=s_off,
                    end=e_off,
                )
            )
            if (s_off, e_off) not in seen_unclear_spans:
                seen_unclear_spans.add((s_off, e_off))
                unclear.append(
                    UnclearRequirement(
                        id=f"UNC-{len(unclear) + 1:03d}",
                        ontology_slot=cand.ontology_slot,
                        ambiguous_expression=quote,
                        original_evidence=quote,
                        start=s_off,
                        end=e_off,
                        sentence_id=sent_id,
                        reason_for_ambiguity="Statement contains negation or exclusion phrasing requiring boundary confirmation.",
                        potential_impact="Risk of building excluded functionality or omitting expected fallback behavior.",
                        clarification_question=f"To confirm boundaries around \"{quote}\", should this capability be explicitly listed as Out of Scope?",
                        ambiguity_category="negated_constraint",
                    )
                )
            continue

        # 5. Conditional / hypothetical guard
        if _CONDITIONAL_RE.search(clause_window):
            audit.append(
                VerificationAuditEntry(
                    candidate_id=cand.id,
                    title=cand.title,
                    decision="DOWNGRADED_CONDITIONAL",
                    reason="Conditional or hypothetical wording detected; downgraded from Confirmed to Unclear.",
                    evidence_quote=quote,
                    start=s_off,
                    end=e_off,
                )
            )
            if (s_off, e_off) not in seen_unclear_spans:
                seen_unclear_spans.add((s_off, e_off))
                unclear.append(
                    UnclearRequirement(
                        id=f"UNC-{len(unclear) + 1:03d}",
                        ontology_slot=cand.ontology_slot,
                        ambiguous_expression=quote,
                        original_evidence=quote,
                        start=s_off,
                        end=e_off,
                        sentence_id=sent_id,
                        reason_for_ambiguity="Requirement uses conditional or tentative phrasing (e.g., if/maybe/might/later).",
                        potential_impact="Unclear whether to include in Phase 1 effort estimate or defer.",
                        clarification_question=f"Regarding \"{quote}\", is this confirmed for Phase 1 or conditional/deferred?",
                        ambiguity_category="conditional_hypothetical",
                    )
                )
            continue

        # 6. Overlapping Stage 2 ambiguity findings OR unmeasured acceptance criteria
        overlapping_amb = [
            a for a in ambiguities if not (a.end <= s_off or a.start >= e_off)
        ]
        is_unmeasured_acceptance = (
            cand.ontology_slot == "acceptance_criteria"
            and not re.search(r"\d+%|\d+\s*(?:ms|s|sec|seconds|hours|days|pages|invoices)", quote, re.IGNORECASE)
        )
        # Note: for project_objective or project_type, even if a modifier like "modern" is inside the sentence,
        # keep the core objective/project_type confirmed ONLY if we strip or isolate the core noun phrase, OR
        # if the quote IS just a vague phrase (e.g., "quickly", "modern website"), classify accordingly!
        # Wait: for "Build a modern website quickly for my bakery." ->
        # Core confirmed: "website for my bakery" / "The client requires a website for a bakery."
        # While "modern" and "quickly" are Unclear!
        is_pure_ambiguous_slot = (
            cand.ontology_slot in ("design_expectations", "timeline", "budget", "non_functional_requirements", "acceptance_criteria")
            and (len(overlapping_amb) > 0 or is_unmeasured_acceptance)
        )
        touches_contradiction = any(
            cq in quote.lower() or quote.lower() in cq for cq in contradiction_quotes
        )

        if is_pure_ambiguous_slot or touches_contradiction or cand.claimed_state == RequirementState.UNCLEAR:
            reason_txt = (
                "Implicated in a cross-sentence contradiction or dependency warning."
                if touches_contradiction
                else (
                    "Acceptance criterion lacks an objective numeric threshold or evaluation dataset."
                    if is_unmeasured_acceptance
                    else f"Overlaps Stage 2 ambiguity indicator(s): {', '.join(a.text for a in overlapping_amb) or quote}."
                )
            )
            audit.append(
                VerificationAuditEntry(
                    candidate_id=cand.id,
                    title=cand.title,
                    decision="DOWNGRADED_AMBIGUOUS",
                    reason=reason_txt,
                    evidence_quote=quote,
                    start=s_off,
                    end=e_off,
                )
            )
            if (s_off, e_off) not in seen_unclear_spans:
                seen_unclear_spans.add((s_off, e_off))
                q_text = (
                    overlapping_amb[0].suggested_question
                    if overlapping_amb
                    else f"Please clarify the concrete criteria or resolution for \"{quote}\"."
                )
                unclear.append(
                    UnclearRequirement(
                        id=f"UNC-{len(unclear) + 1:03d}",
                        ontology_slot=cand.ontology_slot,
                        ambiguous_expression=", ".join(a.text for a in overlapping_amb) if overlapping_amb else quote,
                        original_evidence=quote,
                        start=s_off,
                        end=e_off,
                        sentence_id=sent_id,
                        reason_for_ambiguity=reason_txt,
                        potential_impact=(
                            overlapping_amb[0].impact
                            if overlapping_amb
                            else "Requires concrete client alignment before quoting or building."
                        ),
                        clarification_question=q_text,
                        ambiguity_category=(
                            overlapping_amb[0].category.value if overlapping_amb else "contradiction_or_unmeasured"
                        ),
                    )
                )
            continue

        # Passed all Stage 4 checks -> Verified Confirmed
        span_key = (cand.ontology_slot, s_off, e_off)
        if span_key in seen_confirmed_spans:
            continue
        seen_confirmed_spans.add(span_key)

        audit.append(
            VerificationAuditEntry(
                candidate_id=cand.id,
                title=cand.title,
                decision="PASSED_CONFIRMED",
                reason="Exact verbatim substring, offsets, semantic grounding, and non-negation checks passed.",
                evidence_quote=quote,
                start=s_off,
                end=e_off,
            )
        )
        confirmed.append(
            ConfirmedRequirement(
                id=f"CONF-{len(confirmed) + 1:03d}",
                ontology_slot=cand.ontology_slot,
                title=cand.title,
                description=cand.description,
                evidence_quote=quote,
                start=s_off,
                end=e_off,
                sentence_id=sent_id,
                verification_status="Verified Verbatim",
                provenance=ProvenanceSource.CLIENT_CONFIRMED,
                category_tag=cand.category_tag,
            )
        )

    # Ensure every Stage 2 ambiguity finding not already captured in `unclear` appears as an Unclear requirement
    for amb in ambiguities:
        already_covered = any(
            not (u.end <= amb.start or u.start >= amb.end) for u in unclear
        )
        if not already_covered:
            unclear.append(
                UnclearRequirement(
                    id=f"UNC-{len(unclear) + 1:03d}",
                    ontology_slot=_infer_slot_from_ambiguity(amb),
                    ambiguous_expression=amb.text,
                    original_evidence=amb.text,
                    start=amb.start,
                    end=amb.end,
                    sentence_id=amb.sentence_id,
                    reason_for_ambiguity=amb.explanation,
                    potential_impact=amb.impact,
                    clarification_question=amb.suggested_question,
                    ambiguity_category=amb.category.value,
                )
            )

    unclear.sort(key=lambda u: u.start)
    for idx, u in enumerate(unclear, start=1):
        u.id = f"UNC-{idx:03d}"

    return confirmed, unclear, audit


def _infer_slot_from_ambiguity(amb: AmbiguityFinding) -> str:
    if amb.category.value == "ambiguous_timing":
        return "timeline"
    if amb.text.lower() == "affordable":
        return "budget"
    if amb.text.lower() in ("modern", "clean", "sleek", "attractive", "trustworthy", "professional", "nice"):
        return "design_expectations"
    if amb.text.lower() in ("fast", "scalable", "robust", "high performance", "easy to use", "user-friendly", "user friendly", "intuitive"):
        return "non_functional_requirements"
    if amb.text.lower() in ("improve accuracy",):
        return "acceptance_criteria"
    return "functional_requirements"
