export type RequirementState = 'confirmed' | 'unclear' | 'missing';
export type QuestionPriority = 'blocking' | 'important' | 'optional';

export interface SentenceSegment {
  id: string;
  text: string;
  start: number;
  end: number;
}

export interface InjectionAlert {
  pattern: string;
  matched_text: string;
  start: number;
  end: number;
  note: string;
}

export interface IngestedRequest {
  raw_text: string;
  char_length: number;
  token_count: number;
  sentences: SentenceSegment[];
  injection_alerts: InjectionAlert[];
}

export interface AmbiguityFinding {
  id: string;
  text: string;
  start: number;
  end: number;
  sentence_id: string;
  category: string;
  rule_id: string;
  pos_tag: string;
  explanation: string;
  impact: string;
  suggested_question: string;
  is_bounded: boolean;
}

export interface VerificationAuditEntry {
  candidate_id: string;
  title: string;
  decision: string;
  reason: string;
  evidence_quote?: string | null;
  start?: number | null;
  end?: number | null;
}

export interface ConfirmedRequirement {
  id: string;
  ontology_slot: string;
  title: string;
  description: string;
  evidence_quote: string;
  start: number;
  end: number;
  sentence_id: string;
  verification_status: string;
  provenance: string;
  category_tag: string;
}

export interface UnclearRequirement {
  id: string;
  ontology_slot: string;
  ambiguous_expression: string;
  original_evidence: string;
  start: number;
  end: number;
  sentence_id: string;
  reason_for_ambiguity: string;
  potential_impact: string;
  clarification_question: string;
  ambiguity_category: string;
  provenance: string;
}

export interface MissingRequirement {
  id: string;
  ontology_slot: string;
  missing_requirement: string;
  reason_needed: string;
  project_dependency: string;
  priority: QuestionPriority;
  clarification_question: string;
  status: string;
  provenance: string;
}

export interface ContradictionAlert {
  id: string;
  kind: 'contradiction' | 'dependency_risk' | 'feasibility_warning';
  title: string;
  description: string;
  involved_quotes: string[];
  spans: Array<{ start: number; end: number }>;
  clarification_question: string;
}

export interface DeliverableItem {
  id: string;
  name: string;
  description: string;
  requirement_source: string;
  evidence_quote?: string | null;
  start?: number | null;
  end?: number | null;
  acceptance_criteria: string;
  dependencies: string;
  completed: boolean;
  provenance: string;
}

export interface ClarificationQuestion {
  id: string;
  priority: QuestionPriority;
  category: string;
  impact_area: 'estimation' | 'architecture' | 'dependencies' | 'delivery';
  question: string;
  linked_slot: string;
  evidence_quote?: string | null;
  answer?: string | null;
  answered_at?: string | null;
}

export interface ScopeShieldClause {
  id: string;
  topic: string;
  clause_text: string;
  rationale: string;
  label: string;
  client_confirmed: boolean;
  included: boolean;
}

export interface ReadinessDeduction {
  reason: string;
  points_deducted: number;
  remediation_action: string;
}

export interface ReadinessAssessment {
  score: number;
  band: 'Not Ready' | 'Clarification Required' | 'Nearly Ready' | 'Ready for Human Review';
  summary: string;
  breakdown: Record<string, number>;
  deductions: ReadinessDeduction[];
  improvement_actions: string[];
  disclaimer: string;
}

export interface BriefSection {
  key: string;
  title: string;
  content: string;
  provenance: string;
  evidence_quotes: string[];
}

export interface ProjectBrief {
  project_title: string;
  project_type: string;
  sections: BriefSection[];
}

export interface InferenceStatus {
  mode: 'ollama' | 'deterministic_fallback';
  model_name: string;
  nlp_engine: string;
  fallback_reason?: string | null;
  processing_ms: number;
}

export interface AnalysisResponse {
  inference: InferenceStatus;
  ingested: IngestedRequest;
  ambiguity_findings: AmbiguityFinding[];
  verification_audit: VerificationAuditEntry[];
  confirmed_requirements: ConfirmedRequirement[];
  unclear_requirements: UnclearRequirement[];
  missing_requirements: MissingRequirement[];
  contradictions: ContradictionAlert[];
  deliverables: DeliverableItem[];
  questions: ClarificationQuestion[];
  scope_shield: ScopeShieldClause[];
  readiness: ReadinessAssessment;
  brief: ProjectBrief;
  risk_indicators: string[];
}

export interface EvidenceHighlightTarget {
  start: number;
  end: number;
  kind: 'confirmed' | 'unclear' | 'contradiction';
  itemId: string;
  label: string;
}

export interface ModelStatusResponse {
  ollama: {
    available: boolean;
    base_url: string;
    configured_model: string;
    active_model: string;
    installed_models: string[];
    reason?: string;
  };
  nlp_engine: string;
  fallback_available: boolean;
  default_inference_mode: 'ollama' | 'deterministic_fallback';
}
