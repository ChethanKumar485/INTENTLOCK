"""Scope Shield — Suggested Scope Boundary & Out-of-Scope Clauses."""

from __future__ import annotations

from typing import List

from app.models.schemas import OntologySlotAssessment, ProjectType, RequirementState, ScopeShieldClause


def generate_scope_shield(
    project_type: ProjectType,
    ontology_assessments: List[OntologySlotAssessment],
) -> List[ScopeShieldClause]:
    """Generate explicitly labelled boundary clauses to prevent silent scope creep."""
    by_key = {a.slot_key: a for a in ontology_assessments}

    def is_confirmed(key: str) -> bool:
        return key in by_key and by_key[key].status == RequirementState.CONFIRMED

    clauses: List[ScopeShieldClause] = []

    if project_type in (ProjectType.MARKETING_WEBSITE, ProjectType.PORTFOLIO_WEBSITE, ProjectType.ECOMMERCE):
        clauses.append(
            ScopeShieldClause(
                id="SHIELD-01",
                topic="Additional Pages",
                clause_text="Any pages beyond the explicitly agreed Phase 1 page list require a separate Change Order.",
                rationale="Prevents 'just one more page' expansion when initial page count was vague or omitted.",
            )
        )

    clauses.append(
        ScopeShieldClause(
            id="SHIELD-02",
            topic="Extra Features",
            clause_text="Features not explicitly confirmed in the signed Phase 1 scope (such as payments, portals, or custom dashboards) are excluded from this phase.",
            rationale="Protects against unbilled feature additions discovered mid-build.",
        )
    )

    if not is_confirmed("revision_limits"):
        clauses.append(
            ScopeShieldClause(
                id="SHIELD-03",
                topic="Unlimited Revisions",
                clause_text="Includes up to 2 structured feedback rounds per milestone; additional revision cycles are billed via Change Order.",
                rationale="Eliminates open-ended subjective tweaking ('make it pop', 'try another direction').",
            )
        )

    if not is_confirmed("content_ownership"):
        clauses.append(
            ScopeShieldClause(
                id="SHIELD-04",
                topic="Content Creation",
                clause_text="Copywriting, brand photography, video editing, and data-entry population are excluded unless separately scoped; client supplies final assets.",
                rationale="Prevents developer hours being consumed by missing copy or media creation.",
            )
        )

    if project_type in (ProjectType.MARKETING_WEBSITE, ProjectType.PORTFOLIO_WEBSITE, ProjectType.ECOMMERCE, ProjectType.SAAS_WEBAPP):
        clauses.append(
            ScopeShieldClause(
                id="SHIELD-05",
                topic="SEO Services",
                clause_text="Ongoing SEO campaigns, keyword strategy, backlink outreach, and content marketing are excluded beyond basic semantic HTML metadata.",
                rationale="Clarifies the boundary between technical markup and ongoing SEO consulting.",
            )
        )

    if not is_confirmed("hosting"):
        clauses.append(
            ScopeShieldClause(
                id="SHIELD-06",
                topic="Hosting Expenses",
                clause_text="Domain registration, SSL certificates, cloud hosting fees, and infrastructure billing remain under client ownership and direct billing.",
                rationale="Avoids builder absorbing recurring cloud or domain charges.",
            )
        )

    clauses.append(
        ScopeShieldClause(
            id="SHIELD-07",
            topic="Third-Party Subscriptions",
            clause_text="Paid SaaS licenses, stock media fees, API usage quotas, and payment gateway fees are paid directly by the client.",
            rationale="Separates engineering labor from third-party recurring vendor subscriptions.",
        )
    )

    if not is_confirmed("maintenance"):
        clauses.append(
            ScopeShieldClause(
                id="SHIELD-08",
                topic="Maintenance & Post-Delivery Support",
                clause_text="Ongoing feature updates, third-party API breakages, OS/browser updates, and post-handover support require a separate retainer after initial handover.",
                rationale="Defines a clear termination point for fixed-scope delivery responsibility.",
            )
        )

    return clauses
