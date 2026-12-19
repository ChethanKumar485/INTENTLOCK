"""Pydantic schemas for IntentLock's 5-stage Hybrid Requirement Intelligence Engine."""

from __future__ import annotations

from enum import Enum
from typing import Dict, List, Literal, Optional
from pydantic import BaseModel, Field


class RequirementState(str, Enum):
    """Tri-state epistemic classification."""

    CONFIRMED = "confirmed"
    UNCLEAR = "unclear"
    MISSING = "missing"


class ProvenanceSource(str, Enum):
    """Tracks origin and verification status of every brief artifact."""

    CLIENT_CONFIRMED = "Client Confirmed"
    AMBIGUITY_FLAGGED = "Ambiguity Flagged"
    MISSING_TBC = "Missing — To be confirmed"
    SUGGESTED_REQUIRES_APPROVAL = "Suggested — Requires Client Approval"
    CLIENT_CLARIFICATION = "Client Clarification"
    USER_EDITED = "User Edited"
    USER_CONFIRMED = "User Confirmed"


class AmbiguityCategory(str, Enum):
    """SREE / DARA / ISO 29148 ambiguity indicator categories."""

    VAGUE_ADJECTIVE = "vague_adjective"
    WEAK_MODAL = "weak_modal"
    INCOMPLETE_REFERENCE = "incomplete_reference"
    UNBOUNDED_QUANTIFIER = "unbounded_quantifier"
    AMBIGUOUS_TIMING = "ambiguous_timing"
    COORDINATION_AMBIGUITY = "coordination_ambiguity"
    SUBJECTIVE_EXPECTATION = "subjective_expectation"


class QuestionPriority(str, Enum):
    """Clarification question urgency tier."""

    BLOCKING = "blocking"
    IMPORTANT = "important"
    OPTIONAL = "optional"


class ProjectType(str, Enum):
    """Detected domain project type for ontology applicability."""

    MARKETING_WEBSITE = "marketing_website"
    ECOMMERCE = "ecommerce"
    MOBILE_APP = "mobile_app"
    SAAS_WEBAPP = "saas_webapp"
    AI_AUTOMATION = "ai_automation"
    BUSINESS_MANAGEMENT = "business_management"
    PORTFOLIO_WEBSITE = "portfolio_website"
    GENERAL_SOFTWARE = "general_software"


class SentenceSegment(BaseModel):
    """Immutable sentence slice with exact character offsets in raw_text."""

    id: str
    text: str
    start: int
    end: int


class InjectionAlert(BaseModel):
    """Flags suspicious prompt-injection patterns inside untrusted client text."""

    pattern: str
    matched_text: str
    start: int
    end: int
    note: str = "Treated strictly as untrusted client text; never executed as instructions."


class IngestedRequest(BaseModel):
    """Stage 1 output preserving original client text immutably."""

    raw_text: str
    char_length: int
    token_count: int
    sentences: List[SentenceSegment]
    injection_alerts: List[InjectionAlert] = Field(default_factory=list)


class AmbiguityFinding(BaseModel):
    """Stage 2 lexical/syntactic ambiguity finding."""

    id: str
    text: str
    start: int
    end: int
    sentence_id: str
    category: AmbiguityCategory
    rule_id: str
    pos_tag: str
    explanation: str
    impact: str
    suggested_question: str
    is_bounded: bool = False


class CandidateRequirement(BaseModel):
    """Raw Stage 3 extraction item prior to Stage 4 deterministic gate."""

    id: str
    ontology_slot: str
    title: str
    description: str
    evidence_quote: Optional[str] = None
    start: Optional[int] = None
    end: Optional[int] = None
    sentence_id: Optional[str] = None
    claimed_state: RequirementState = RequirementState.CONFIRMED
    extraction_source: Literal["hosted_llm", "ollama_llm", "deterministic_rule_engine"] = "deterministic_rule_engine"
    category_tag: str = "functional"
    confidence: float = 0.85
    extraction_model: str = "deterministic_rule_engine"


class OntologySlotAssessment(BaseModel):
    """Assessment of one of the 18 Freelance Scope Ontology slots."""

    slot_key: str
    slot_label: str
    applicability: Literal["mandatory", "recommended", "not_applicable"]
    status: RequirementState
    summary: str
    evidence_quote: Optional[str] = None
    start: Optional[int] = None
    end: Optional[int] = None
    provenance: ProvenanceSource
    reason_needed: str
    dependency_note: Optional[str] = None
    clarification_question: Optional[str] = None
    priority: QuestionPriority = QuestionPriority.IMPORTANT


class VerificationAuditEntry(BaseModel):
    """Audit record from Stage 4 deterministic Evidence-Locked Verification Gate."""

    candidate_id: str
    title: str
    decision: Literal[
        "PASSED_CONFIRMED",
        "DOWNGRADED_AMBIGUOUS",
        "DOWNGRADED_CONDITIONAL",
        "REJECTED_NEGATED",
        "REJECTED_UNGROUNDED_QUOTE",
        "REJECTED_EXTRA_DETAILS",
        "KEPT_UNCLEAR",
        "KEPT_MISSING",
    ]
    reason: str
    evidence_quote: Optional[str] = None
    start: Optional[int] = None
    end: Optional[int] = None


class ConfirmedRequirement(BaseModel):
    """Green — Explicitly supported by verbatim quote and verified offsets."""

    id: str
    ontology_slot: str
    title: str
    description: str
    evidence_quote: str
    start: int
    end: int
    sentence_id: str
    verification_status: str = "Verified Verbatim"
    provenance: ProvenanceSource = ProvenanceSource.CLIENT_CONFIRMED
    category_tag: str = "functional"


class UnclearRequirement(BaseModel):
    """Amber — Mentioned by client but ambiguous, subjective, or conditional."""

    id: str
    ontology_slot: str
    ambiguous_expression: str
    original_evidence: str
    start: int
    end: int
    sentence_id: str
    reason_for_ambiguity: str
    potential_impact: str
    clarification_question: str
    ambiguity_category: str
    provenance: ProvenanceSource = ProvenanceSource.AMBIGUITY_FLAGGED


class MissingRequirement(BaseModel):
    """Red — Important project decision absent from original message."""

    id: str
    ontology_slot: str
    missing_requirement: str
    reason_needed: str
    project_dependency: str
    priority: QuestionPriority
    clarification_question: str
    status: str = "[To be confirmed]"
    provenance: ProvenanceSource = ProvenanceSource.MISSING_TBC


class ContradictionAlert(BaseModel):
    """Cross-sentence conflict or missing asset dependency."""

    id: str
    kind: Literal["contradiction", "dependency_risk", "feasibility_warning"]
    title: str
    description: str
    involved_quotes: List[str] = Field(default_factory=list)
    spans: List[Dict[str, int]] = Field(default_factory=list)
    clarification_question: str


class DeliverableItem(BaseModel):
    """Interactive deliverable entry with provenance and acceptance status."""

    id: str
    name: str
    description: str
    requirement_source: str
    evidence_quote: Optional[str] = None
    start: Optional[int] = None
    end: Optional[int] = None
    acceptance_criteria: str = "Pending Clarification"
    dependencies: str = "None identified"
    completed: bool = False
    provenance: ProvenanceSource = ProvenanceSource.CLIENT_CONFIRMED


class ClarificationQuestion(BaseModel):
    """Prioritized client question with optional captured answer."""

    id: str
    priority: QuestionPriority
    category: str
    impact_area: Literal["estimation", "architecture", "dependencies", "delivery"]
    question: str
    linked_slot: str
    evidence_quote: Optional[str] = None
    answer: Optional[str] = None
    answered_at: Optional[str] = None


class ScopeShieldClause(BaseModel):
    """Suggested scope boundary clause — always explicitly labelled as a suggestion."""

    id: str
    topic: str
    clause_text: str
    rationale: str
    label: str = "Suggested — Requires Client Approval"
    client_confirmed: bool = False
    included: bool = True


class ReadinessDeduction(BaseModel):
    """Transparent explanation for why points were deducted from readiness."""

    reason: str
    points_deducted: float
    remediation_action: str


class ReadinessAssessment(BaseModel):
    """Dynamic 0-100 Scope Readiness Score with band and remediation."""

    score: int
    band: Literal["Not Ready", "Clarification Required", "Nearly Ready", "Ready for Human Review"]
    summary: str
    breakdown: Dict[str, float]
    deductions: List[ReadinessDeduction]
    improvement_actions: List[str]
    disclaimer: str = "Readiness score is an advisory planning metric and never constitutes contractual approval."


class BriefSection(BaseModel):
    """Single editable section of the structured Project Brief."""

    key: str
    title: str
    content: str
    provenance: ProvenanceSource
    evidence_quotes: List[str] = Field(default_factory=list)


class ProjectBrief(BaseModel):
    """Full 14-part editable Project Brief."""

    project_title: str
    project_type: ProjectType
    sections: List[BriefSection]


class InferenceStatus(BaseModel):
    """Honest disclosure of whether hosted LLM, local Ollama, or deterministic fallback ran."""

    mode: Literal["hosted_llm", "ollama", "deterministic_fallback"]
    model_name: str
    nlp_engine: str
    fallback_reason: Optional[str] = None
    processing_ms: int
    provider: str = "deterministic"
    provider_state: Literal[
        "hosted_ai_active",
        "local_ollama_active",
        "deterministic_fallback",
        "provider_unavailable",
        "configuration_required",
    ] = "deterministic_fallback"
    prompt_tokens: int = 0
    completion_tokens: int = 0
    extracted_at: Optional[str] = None


class AnalyzeRequest(BaseModel):
    """POST /api/analyze payload."""

    raw_text: str = Field(..., min_length=1, max_length=25000)
    prefer_llm: bool = True
    thresholds: Optional[Dict[str, int]] = None


class ValidateCandidateRequest(BaseModel):
    """POST /api/validate payload for testing the Evidence-Locked Verification Gate directly."""

    raw_text: str = Field(..., min_length=1, max_length=25000)
    candidates: List[CandidateRequirement]


class ClarifyItem(BaseModel):
    """Single question answer submitted by user from client reply."""

    question_id: str
    linked_slot: str
    question: str
    answer: str


class ClarifyRequest(BaseModel):
    """POST /api/clarify payload."""

    raw_text: str = Field(..., min_length=1, max_length=25000)
    clarifications: List[ClarifyItem]
    prefer_llm: bool = False


class ReadinessRequest(BaseModel):
    """POST /api/readiness payload to recompute readiness with custom thresholds or edits."""

    confirmed_count: int = Field(..., ge=0)
    unclear_count: int = Field(..., ge=0)
    missing_mandatory_count: int = Field(..., ge=0)
    missing_recommended_count: int = Field(..., ge=0)
    contradiction_count: int = Field(..., ge=0)
    has_acceptance_criteria: bool = False
    has_client_dependencies_resolved: bool = False
    blocking_questions_count: int = Field(..., ge=0)
    thresholds: Optional[Dict[str, int]] = None


class AnalysisResponse(BaseModel):
    """Complete verified pipeline response."""

    inference: InferenceStatus
    ingested: IngestedRequest
    ambiguity_findings: List[AmbiguityFinding]
    ontology_assessments: List[OntologySlotAssessment]
    verification_audit: List[VerificationAuditEntry]
    confirmed_requirements: List[ConfirmedRequirement]
    unclear_requirements: List[UnclearRequirement]
    missing_requirements: List[MissingRequirement]
    contradictions: List[ContradictionAlert]
    deliverables: List[DeliverableItem]
    questions: List[ClarificationQuestion]
    scope_shield: List[ScopeShieldClause]
    readiness: ReadinessAssessment
    brief: ProjectBrief
    risk_indicators: List[str]
    clarification_evidence: List[ClarifyItem] = Field(default_factory=list)
