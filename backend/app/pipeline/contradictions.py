"""Cross-Sentence Contradiction & Dependency Risk Detection Module."""

from __future__ import annotations

import re
from typing import Dict, List

from app.models.schemas import ContradictionAlert, IngestedRequest


def _find_quotes(raw_text: str, patterns: List[str]) -> tuple[List[str], List[Dict[str, int]]]:
    quotes: List[str] = []
    spans: List[Dict[str, int]] = []
    for pat in patterns:
        m = re.search(pat, raw_text, re.IGNORECASE)
        if m:
            quotes.append(raw_text[m.start() : m.end()])
            spans.append({"start": m.start(), "end": m.end()})
    return quotes, spans


def detect_contradictions_and_dependencies(ingested: IngestedRequest) -> List[ContradictionAlert]:
    """Identify conflicting constraints and unresolved external/client dependencies."""
    raw = ingested.raw_text
    alerts: List[ContradictionAlert] = []

    # 1. Strictly static website vs. dynamic server/auth/payment requirements
    static_re = re.compile(r"\b(strictly\s+static|static\s+(?:html\s+)?(?:website|site)|no\s+backend)\b", re.IGNORECASE)
    dynamic_re = re.compile(r"\b(authentication|login|user\s+accounts?|payment\s+processing|stripe|checkout|admin\s+dashboard|database|cms)\b", re.IGNORECASE)
    if static_re.search(raw) and dynamic_re.search(raw):
        quotes, spans = _find_quotes(raw, [static_re.pattern, dynamic_re.pattern])
        alerts.append(
            ContradictionAlert(
                id=f"CONF-{len(alerts) + 1:03d}",
                kind="contradiction",
                title="Static Website Constraint vs. Dynamic Backend Features",
                description="The message requests a static/no-backend website while also requiring dynamic features (authentication, payments, or database state) that need server/API infrastructure.",
                involved_quotes=quotes,
                spans=spans,
                clarification_question="You mentioned a static site alongside login/payments—should we include a serverless/backend stack (and hosting/security scope) or move auth/payments out of Phase 1?",
            )
        )

    # 2. Greenfield rebuild vs. exact existing database / zero downtime
    rebuild_re = re.compile(r"\b(from\s+scratch|complete\s+rebuild|rebuild\s+[^.!?\n,;]+)\b", re.IGNORECASE)
    legacy_re = re.compile(r"\b(exact\s+existing\s+database|zero\s+downtime|keep\s+the\s+current\s+(?:db|database|schema))\b", re.IGNORECASE)
    if rebuild_re.search(raw) and legacy_re.search(raw):
        quotes, spans = _find_quotes(raw, [rebuild_re.pattern, legacy_re.pattern])
        alerts.append(
            ContradictionAlert(
                id=f"CONF-{len(alerts) + 1:03d}",
                kind="contradiction",
                title="Greenfield Rebuild vs. Legacy Database & Zero-Downtime Constraint",
                description="Rebuilding from scratch with new modules conflicts with preserving an exact existing database schema and zero-downtime cutover without schema inspection.",
                involved_quotes=quotes,
                spans=spans,
                clarification_question="Can we audit the existing database schema and agree on a staged migration/cutover plan before locking timeline and zero-downtime guarantees?",
            )
        )

    # 3. Heavy multi-module scope vs. tight deadline or low fixed budget
    heavy_re = re.compile(r"\b(custom\s+cms|e-?commerce|b2b\s+portal|20-?page|stripe\s+billing|client\s+dashboard|inventory\s+management|multi-tenant)\b", re.IGNORECASE)
    tight_time_re = re.compile(r"\b(next\s+(?:tuesday|friday|monday)|tomorrow|in\s+[1-3]\s+days?|asap|quickly)\b", re.IGNORECASE)
    low_budget_m = re.search(r"[\$€£]\s*(\d[\d,]*)", raw)
    is_low_budget = False
    if low_budget_m:
        try:
            amt = int(low_budget_m.group(1).replace(",", ""))
            if amt <= 1000:
                is_low_budget = True
        except ValueError:
            pass

    if heavy_re.search(raw) and (tight_time_re.search(raw) or is_low_budget):
        pats = [heavy_re.pattern]
        if tight_time_re.search(raw):
            pats.append(tight_time_re.pattern)
        if is_low_budget and low_budget_m:
            pats.append(re.escape(low_budget_m.group(0)))
        quotes, spans = _find_quotes(raw, pats)
        alerts.append(
            ContradictionAlert(
                id=f"CONF-{len(alerts) + 1:03d}",
                kind="feasibility_warning",
                title="High-Complexity Scope vs. Compressed Timeline / Budget",
                description="Multi-module features (portal, custom CMS, billing, or large page count) conflict with a very short delivery window or low fixed budget.",
                involved_quotes=quotes,
                spans=spans,
                clarification_question="Given the stated timeline/budget and feature breadth, which capabilities are mandatory for Phase 1 MVP versus Phase 2?",
            )
        )

    # 4. Contradictory or missing copy/content ownership
    missing_copy_re = re.compile(r"\b(don'?t\s+have\s+the\s+copy|copy\s+(?:is\s+)?not\s+ready|no\s+content\s+yet|missing\s+photos?)\b", re.IGNORECASE)
    conflicting_copy_re = re.compile(r"\b(use\s+final\s+copy\s+from\s+our\s+old\s+site|write\s+something\s+better)\b", re.IGNORECASE)
    if missing_copy_re.search(raw) or conflicting_copy_re.search(raw):
        pats = [p for p in [missing_copy_re.pattern, conflicting_copy_re.pattern] if re.search(p, raw, re.IGNORECASE)]
        quotes, spans = _find_quotes(raw, pats)
        alerts.append(
            ContradictionAlert(
                id=f"CONF-{len(alerts) + 1:03d}",
                kind="dependency_risk",
                title="Unresolved Content & Copywriting Dependency",
                description="Content readiness is incomplete or contradictory (reusing old copy vs. authoring new copy), risking launch delays or unbilled copywriting work.",
                involved_quotes=quotes,
                spans=spans,
                clarification_question="Will you supply finalized copy and images by a fixed date, migrate old copy verbatim, or should copywriting be scoped separately?",
            )
        )

    # 5. AI accuracy improvement without numeric threshold or evaluation dataset
    ai_acc_re = re.compile(r"\b(improve\s+accuracy|high\s+accuracy|ai\s+(?:extraction|pipeline|automation))\b", re.IGNORECASE)
    has_eval_set = bool(re.search(r"\b(eval(?:uation)?\s+set|labelled\s+set|labeled\s+set|ground\s+truth|\d+\s+sample)\b", raw, re.IGNORECASE))
    has_threshold = bool(re.search(r"\b\d+(?:\.\d+)?\s*%", raw))
    if ai_acc_re.search(raw) and (not has_eval_set or not has_threshold):
        quotes, spans = _find_quotes(raw, [ai_acc_re.pattern])
        alerts.append(
            ContradictionAlert(
                id=f"CONF-{len(alerts) + 1:03d}",
                kind="dependency_risk",
                title="AI Acceptance Target Missing Evaluation Set / Numeric Threshold",
                description="AI accuracy or extraction quality is requested without a pre-agreed labeled evaluation dataset and minimum pass/fail numeric accuracy threshold.",
                involved_quotes=quotes,
                spans=spans,
                clarification_question="What labeled evaluation dataset and minimum numeric accuracy percentage (e.g., >=97% on 200 samples) will determine acceptance?",
            )
        )

    # 6. Third-party integration dependency risk (no credential/API readiness mentioned)
    ext_int_re = re.compile(r"\b(stripe|razorpay|paypal|shopify|salesforce|hubspot|azure|aws|erp|crm|oauth)\b", re.IGNORECASE)
    cred_re = re.compile(r"\b(sandbox|api\s+keys?|credentials?|tenancy\s+access|webhook\s+docs?)\b", re.IGNORECASE)
    if ext_int_re.search(raw) and not cred_re.search(raw):
        quotes, spans = _find_quotes(raw, [ext_int_re.pattern])
        alerts.append(
            ContradictionAlert(
                id=f"CONF-{len(alerts) + 1:03d}",
                kind="dependency_risk",
                title="Undefined Third-Party Access & Credential Dependency",
                description="External platform or API integration is requested without specifying who provides sandbox keys, tenancy access, or API documentation.",
                involved_quotes=quotes,
                spans=spans,
                clarification_question="Who will provide sandbox credentials, account access, and API documentation for the requested third-party services, and when?",
            )
        )

    return alerts
