"""Stage 3A — 18-Slot Freelance Scope Ontology & Project-Type Applicability Rules."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Dict, Literal

from app.models.schemas import ProjectType


@dataclass(frozen=True)
class OntologySlotSpec:
    """Definition of a canonical Freelance Scope Ontology slot."""

    key: str
    label: str
    reason_needed: str
    dependency_note: str
    default_question: str
    impact_area: Literal["estimation", "architecture", "dependencies", "delivery"]


ONTOLOGY_SLOTS: Dict[str, OntologySlotSpec] = {
    "project_objective": OntologySlotSpec(
        "project_objective", "Project Objective",
        "Defines the core business outcome so technical choices align with real goals.",
        "Foundational alignment across all deliverables.",
        "What is the primary business goal or user problem this project must solve?",
        "estimation",
    ),
    "project_type": OntologySlotSpec(
        "project_type", "Project Type",
        "Determines architecture patterns, platform constraints, and relevant scope slots.",
        "Governs downstream stack and effort baseline.",
        "What exact type of product is this (e.g., marketing website, web app, mobile app, e-commerce, internal tool)?",
        "architecture",
    ),
    "target_audience": OntologySlotSpec(
        "target_audience", "Target Audience",
        "UX, device priorities, language, and accessibility depend on who uses the product.",
        "Shapes UI flows and onboarding assumptions.",
        "Who are the primary end users (e.g., retail customers, internal staff, B2B buyers)?",
        "architecture",
    ),
    "functional_requirements": OntologySlotSpec(
        "functional_requirements", "Functional Requirements",
        "Explicit user actions and system behaviors prevent hidden feature assumptions.",
        "Directly drives engineering hours and sprint sizing.",
        "Which specific core features and user workflows are mandatory for Phase 1?",
        "estimation",
    ),
    "non_functional_requirements": OntologySlotSpec(
        "non_functional_requirements", "Non-Functional Requirements",
        "Performance, uptime, browser/device support, and scale targets cannot be guessed.",
        "Drives infrastructure and optimization effort.",
        "Are there specific performance, device/browser support, or reliability targets?",
        "architecture",
    ),
    "deliverables": OntologySlotSpec(
        "deliverables", "Deliverables",
        "Lists concrete artifacts handed over (pages, screens, APIs, source code, docs).",
        "Defines contractual boundary of work.",
        "Which exact deliverables (e.g., specific pages, screens, APIs, documentation) are expected?",
        "delivery",
    ),
    "design_expectations": OntologySlotSpec(
        "design_expectations", "Design Expectations",
        "Clarifies whether brand guidelines, Figma files, or custom UI design are needed.",
        "UI/UX design can represent 25–40% of project effort.",
        "Do you have existing brand guidelines/Figma mockups, or are UI design & visual direction in scope?",
        "estimation",
    ),
    "content_ownership": OntologySlotSpec(
        "content_ownership", "Content Ownership",
        "Unassigned copywriting, photography, or training data routinely stalls launches.",
        "Client asset delivery gates frontend/AI build completion.",
        "Who will supply the text copy, images, product data, or sample datasets—and by what date?",
        "dependencies",
    ),
    "budget": OntologySlotSpec(
        "budget", "Budget",
        "Scope depth and build approach (custom vs. template) depend on budget ceiling.",
        "Prevents mismatched proposals and pricing friction.",
        "What is the target budget range or commercial model (fixed price vs. milestone-based)?",
        "estimation",
    ),
    "timeline": OntologySlotSpec(
        "timeline", "Timeline",
        "Requires an actual calendar deadline or milestone schedule rather than 'ASAP'.",
        "Governs feasibility, staffing, and rush trade-offs.",
        "What is the target calendar launch date or key milestone deadline?",
        "delivery",
    ),
    "integrations": OntologySlotSpec(
        "integrations", "Integrations",
        "Third-party APIs (payments, CRM, auth, email, ERP) introduce external risks and keys.",
        "Requires client sandbox credentials and API documentation.",
        "Which third-party services or APIs (e.g., payments, auth, CRM, analytics) must integrate in Phase 1?",
        "architecture",
    ),
    "hosting": OntologySlotSpec(
        "hosting", "Hosting & Deployment",
        "Clarifies who owns cloud accounts, domains, SSL, and ongoing hosting costs.",
        "Deployment target must be accessible before launch.",
        "Where should the product be hosted, and who owns the domain and cloud/hosting account?",
        "dependencies",
    ),
    "security": OntologySlotSpec(
        "security", "Security & Compliance",
        "Authentication, data protection, PII handling, or compliance requirements affect architecture.",
        "Impacts auth design, storage, and compliance review.",
        "Are there specific authentication, data privacy, or compliance requirements (e.g., GDPR, HIPAA, RBAC)?",
        "architecture",
    ),
    "accessibility": OntologySlotSpec(
        "accessibility", "Accessibility",
        "Screen-reader, keyboard, and contrast standards (e.g., WCAG 2.1 AA) require explicit scoping.",
        "Affects UI components and QA testing.",
        "Is a specific accessibility standard (such as WCAG 2.1 AA) required for this build?",
        "architecture",
    ),
    "maintenance": OntologySlotSpec(
        "maintenance", "Maintenance & Support",
        "Separates initial build delivery from post-launch bug fixes, monitoring, or updates.",
        "Prevents unspoken lifetime support expectations.",
        "What post-launch warranty, monitoring, or ongoing maintenance period (if any) is expected?",
        "delivery",
    ),
    "revision_limits": OntologySlotSpec(
        "revision_limits", "Revision Limits",
        "Capping revision rounds prevents endless subjective tweaking.",
        "Protects fixed-scope profitability.",
        "How many rounds of design/feature revisions should be included before change-order billing?",
        "estimation",
    ),
    "acceptance_criteria": OntologySlotSpec(
        "acceptance_criteria", "Acceptance Criteria",
        "Objective pass/fail checks ensure both sides agree on quality before sign-off.",
        "Eliminates subjective handover disputes.",
        "What measurable criteria or test cases will verify that each deliverable works as expected?",
        "delivery",
    ),
    "definition_of_done": OntologySlotSpec(
        "definition_of_done", "Definition of Done",
        "Names the final handover owner, sign-off workflow, and deployment state that closes the project.",
        "Prevents projects lingering indefinitely in 'almost done' state.",
        "Who is the final approver, and what handover event officially marks the project Done?",
        "delivery",
    ),
}


def detect_project_type(raw_text: str) -> ProjectType:
    """Detect project type strictly from explicit domain keywords in raw_text."""
    t = raw_text.lower()
    if re.search(r"\b(e-?commerce|online store|shop|cart|checkout|catalog|shopify|woocommerce)\b", t):
        return ProjectType.ECOMMERCE
    if re.search(r"\b(mobile app|ios|android|flutter|react native|app store|play store)\b", t):
        return ProjectType.MOBILE_APP
    if re.search(r"\b(ai|ml|machine learning|llm|ocr|extraction pipeline|rag|chatbot|nlp)\b", t):
        return ProjectType.AI_AUTOMATION
    if re.search(r"\b(crm|erp|inventory|management system|hr portal|booking system|invoice system|admin portal)\b", t):
        return ProjectType.BUSINESS_MANAGEMENT
    if re.search(r"\b(portfolio|personal site|resume site|photography site|showcase site)\b", t):
        return ProjectType.PORTFOLIO_WEBSITE
    if re.search(r"\b(saas|web app|portal|dashboard|subscription|multi-tenant)\b", t):
        return ProjectType.SAAS_WEBAPP
    if re.search(r"\b(website|landing page|site|bakery|clinic|restaurant|brochure)\b", t):
        return ProjectType.MARKETING_WEBSITE
    return ProjectType.GENERAL_SOFTWARE


def get_slot_applicability(
    project_type: ProjectType,
) -> Dict[str, Literal["mandatory", "recommended", "not_applicable"]]:
    """Return project-type-specific applicability so irrelevant slots are not forced mandatory."""
    base: Dict[str, Literal["mandatory", "recommended", "not_applicable"]] = {
        "project_objective": "mandatory",
        "project_type": "mandatory",
        "target_audience": "recommended",
        "functional_requirements": "mandatory",
        "non_functional_requirements": "recommended",
        "deliverables": "mandatory",
        "design_expectations": "recommended",
        "content_ownership": "mandatory",
        "budget": "mandatory",
        "timeline": "mandatory",
        "integrations": "recommended",
        "hosting": "recommended",
        "security": "recommended",
        "accessibility": "recommended",
        "maintenance": "recommended",
        "revision_limits": "recommended",
        "acceptance_criteria": "mandatory",
        "definition_of_done": "mandatory",
    }

    if project_type == ProjectType.MARKETING_WEBSITE:
        base["integrations"] = "recommended"
        base["security"] = "not_applicable"
        base["design_expectations"] = "mandatory"
        base["content_ownership"] = "mandatory"
    elif project_type == ProjectType.PORTFOLIO_WEBSITE:
        base["integrations"] = "not_applicable"
        base["security"] = "not_applicable"
        base["design_expectations"] = "mandatory"
        base["content_ownership"] = "mandatory"
    elif project_type == ProjectType.ECOMMERCE:
        base["integrations"] = "mandatory"
        base["security"] = "mandatory"
        base["hosting"] = "mandatory"
        base["content_ownership"] = "mandatory"
    elif project_type == ProjectType.MOBILE_APP:
        base["non_functional_requirements"] = "mandatory"
        base["security"] = "mandatory"
        base["hosting"] = "mandatory"  # App Store / backend hosting
        base["content_ownership"] = "recommended"
    elif project_type == ProjectType.AI_AUTOMATION:
        base["design_expectations"] = "not_applicable"
        base["accessibility"] = "not_applicable"
        base["content_ownership"] = "mandatory"  # Evaluation datasets / samples
        base["security"] = "mandatory"
        base["non_functional_requirements"] = "mandatory"
    elif project_type in (ProjectType.SAAS_WEBAPP, ProjectType.BUSINESS_MANAGEMENT):
        base["integrations"] = "mandatory"
        base["security"] = "mandatory"
        base["non_functional_requirements"] = "mandatory"
        base["hosting"] = "mandatory"

    return base
