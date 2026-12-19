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
  mode: 'hosted_llm' | 'ollama' | 'deterministic_fallback';
  model_name: string;
  nlp_engine: string;
  fallback_reason?: string | null;
  processing_ms: number;
  provider?: string;
  provider_state?:
    | 'hosted_ai_active'
    | 'local_ollama_active'
    | 'deterministic_fallback'
    | 'provider_unavailable'
    | 'configuration_required';
  prompt_tokens?: number;
  completion_tokens?: number;
  extracted_at?: string | null;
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
    provider?: string;
    provider_state?: string;
  };
  provider?: string;
  provider_state?: string;
  active_model?: string;
  configured_model?: string;
  embedding?: {
    provider: string;
    model: string;
    configured: boolean;
    mode: string;
  };
  nlp_engine: string;
  fallback_available: boolean;
  default_inference_mode: 'hosted_llm' | 'ollama' | 'deterministic_fallback' | string;
}

export type EmailProvider = 'google' | 'microsoft';

export interface EmailProviderStatus {
  provider: EmailProvider;
  display_name: string;
  configured: boolean;
  scopes: string[];
  missing_env_vars: string[];
  redirect_uri: string;
}

export interface EmailProvidersResponse {
  session_initialized: boolean;
  workspace_user_id: string;
  encryption_ready: boolean;
  database_mode: 'sqlite' | 'postgresql';
  database_ephemeral: boolean;
  system_status?: {
    encryption: {
      configured: boolean;
      source: string;
      algorithm: string;
      key_fingerprint?: string | null;
      previous_keys_configured?: number;
      session_secret_configured?: boolean;
      error?: string | null;
    };
    database: {
      dialect: 'sqlite' | 'postgresql';
      connected: boolean;
      persistent: boolean;
      ephemeral: boolean;
      source_env_var?: string | null;
      error?: string | null;
    };
  };
  confidence_threshold: number;
  providers: EmailProviderStatus[];
}

export interface ConnectedEmailAccount {
  id: string;
  provider: EmailProvider;
  email_address: string;
  display_name: string;
  scopes: string[];
  can_send?: boolean;
  status: 'connected' | 'expired' | 'revoked' | 'error';
  last_error?: string | null;
  last_synced_at?: string | null;
  token_expires_at?: string | null;
  filter_date_from?: string | null;
  filter_date_to?: string | null;
  filter_senders: string[];
}

export interface SyncJobSummary {
  id: string;
  account_id: string;
  idempotency_key: string;
  status: 'queued' | 'running' | 'completed' | 'partial' | 'failed';
  total_scanned: number;
  relevant_count: number;
  ignored_count: number;
  new_projects_count: number;
  updates_count: number;
  failed_items_count: number;
  checkpoint: Record<string, unknown>;
  error_message?: string | null;
  started_at: string;
  finished_at?: string | null;
}

export interface EmailDashboardMetrics {
  connected_accounts: ConnectedEmailAccount[];
  total_emails_scanned: number;
  relevant_emails_identified: number;
  ignored_emails: number;
  new_project_requests: number;
  existing_project_updates: number;
  pending_approvals: number;
  requirement_conflicts: number;
  failed_sync_jobs: number;
  projects_count: number;
  last_successful_sync?: string | null;
  latest_job?: SyncJobSummary | null;
  database_mode: 'sqlite' | 'postgresql';
  database_ephemeral: boolean;
}

export interface RequirementConflictItem {
  id?: string;
  existing_requirement_id?: string | null;
  ontology_slot: string;
  title: string;
  description: string;
  existing_quote: string;
  new_quote: string;
  resolution_status?: 'open' | 'resolved_keep_existing' | 'resolved_accept_new' | 'resolved_merged';
  resolution_note?: string;
}

export interface SyncedEmailSummary {
  id: string;
  account_id: string;
  provider_thread_id: string;
  provider_message_id: string;
  internet_message_id?: string;
  sender_email: string;
  sender_name: string;
  recipients: string[];
  subject: string;
  sent_at: string;
  classification: string;
  classification_confidence: number;
  classification_evidence: string[];
  classification_rationale: string;
  needs_manual_review: boolean;
  injection_alerts: InjectionAlert[];
  matched_project_id?: string | null;
  candidate_project_ids: string[];
  match_confidence: number;
  match_reason: string;
  match_status: 'matched' | 'needs_confirmation' | 'unmatched' | 'unassigned' | 'ignored';
  processing_status: 'queued' | 'processed' | 'failed' | 'ignored';
  approval_status: 'pending' | 'approved' | 'rejected' | 'auto_ignored';
  conflicts: RequirementConflictItem[];
  scope_change_report: {
    classification?: string;
    impacted_slots?: string[];
    new_confirmed_count?: number;
    unclear_count?: number;
    proposed_deliverables_count?: number;
    conflicts_detected?: number;
    requires_client_reapproval?: boolean;
    summary?: string;
  };
  processed_at?: string | null;
}

export interface SyncedEmailDetail extends SyncedEmailSummary {
  sanitized_body_text: string;
  analysis?: AnalysisResponse;
  thread_siblings: Array<{
    id: string;
    subject: string;
    sender_email: string;
    sender_name: string;
    sent_at: string;
    classification: string;
    processing_status: string;
  }>;
  stored_conflicts: RequirementConflictItem[];
  matching_record?: {
    suggested_project_id?: string | null;
    confidence: number;
    explanations: string[];
    signals: Record<string, unknown>;
    candidates: Array<{
      project_id: string;
      project_name: string;
      score: number;
      semantic_score?: number;
      reasons: string[];
      signals?: Record<string, unknown>;
    }>;
    decision_status: string;
    reviewed_at?: string | null;
  };
}

export interface SyncedProjectSummary {
  id: string;
  name: string;
  client_name: string;
  client_email: string;
  project_type: string;
  status: string;
  readiness_score: number;
  readiness_band: string;
  version: number;
  updated_at: string;
}

export interface SyncedProjectDetail extends SyncedProjectSummary {
  active_baseline_version_id?: string | null;
  active_baseline_label?: string;
  brief: ProjectBrief;
  deliverables: DeliverableItem[];
  questions: ClarificationQuestion[];
  scope_changes: Array<Record<string, unknown>>;
  requirements: Array<{
    id: string;
    ontology_slot: string;
    state: RequirementState;
    title: string;
    description: string;
    evidence_quote: string;
    sender_email: string;
    sent_at: string;
    source_reference: string;
    status: string;
    version: number;
  }>;
  conflicts: RequirementConflictItem[];
  versions: Array<{
    id: string;
    version_number: number;
    source_email_id?: string | null;
    change_summary: string;
    created_by: string;
    created_at: string;
  }>;
  brief_versions?: BriefVersionSummary[];
  change_requests?: ScopeChangeRequest[];
  readiness_history?: ReadinessHistoryEntry[];
}

export interface WebhookSubscriptionSummary {
  id: string;
  account_id: string;
  email_address?: string;
  provider: EmailProvider;
  external_subscription_id: string;
  resource_topic: string;
  history_id: string;
  status: string;
  expires_at: string;
  last_notification_at?: string | null;
  last_error?: string | null;
}

export interface WebhookEventSummary {
  id: string;
  account_id: string;
  provider: EmailProvider;
  history_id: string;
  external_event_id: string;
  status: string;
  retry_count: number;
  error_message?: string | null;
  received_at: string;
  processed_at?: string | null;
}

export interface WebhookStatusResponse {
  subscriptions: WebhookSubscriptionSummary[];
  events: WebhookEventSummary[];
  pending_events: number;
  failed_events: number;
  gmail_pubsub_configured: boolean;
  gmail_webhook_auth_configured: boolean;
  microsoft_webhook_configured: boolean;
  public_webhook_urls: { gmail: string; microsoft: string };
}

export interface ReconciliationRecord {
  id: string;
  project_id: string;
  synced_email_id?: string | null;
  question_id: string;
  question_text: string;
  linked_slot: string;
  previous_status: string;
  new_status: string;
  extracted_answer: string;
  evidence_quote: string;
  verified_by_gate: number | boolean;
  contradiction_id?: string | null;
  readiness_before: number;
  readiness_after: number;
  reason: string;
  created_at: string;
}

export interface ReadinessHistoryEntry {
  id: string;
  score_before: number;
  score_after: number;
  band_before: string;
  band_after: string;
  reason: string;
  source_type: string;
  source_id: string;
  created_at: string;
}

export interface ClientPortalLinkSummary {
  id: string;
  project_id: string;
  target_version_label: string;
  client_email: string;
  client_name: string;
  require_otp: boolean;
  otp_verified_at?: string | null;
  expires_at: string;
  revoked_at?: string | null;
  last_accessed_at?: string | null;
  access_count: number;
  created_at: string;
}

export interface BriefVersionSummary {
  id: string;
  project_id?: string;
  version_label: string;
  version_number: number;
  status: string;
  is_immutable: boolean;
  document_sha256: string;
  approver_email: string;
  approver_name: string;
  approval_statement?: string;
  approved_at_utc: string;
  created_at: string;
}

export interface DiffItem {
  item_key: string;
  change_type: 'Added' | 'Removed' | 'Modified' | 'Unchanged';
  color_token: 'green' | 'red' | 'amber' | 'blue';
  badge_label: string;
  category: string;
  title: string;
  previous_value?: string | null;
  proposed_value?: string | null;
  original_evidence?: string;
  new_evidence?: string;
  potential_impact?: string;
}

export interface ImpactAnalysis {
  is_estimate: boolean;
  estimate_notice: string;
  development_effort: string;
  timeline_implications: string;
  budget_implications: string;
  technical_complexity: string;
  dependency_changes: string;
  testing_requirements: string;
  security_implications: string;
  scope_creep_risk: string;
}

export interface ScopeChangeRequest {
  id: string;
  project_id: string;
  base_version_label: string;
  source_type: string;
  title: string;
  description: string;
  lifecycle_status:
    | 'Draft'
    | 'Under Review'
    | 'Awaiting Client Approval'
    | 'Approved'
    | 'Rejected'
    | 'Incorporated into New Baseline';
  diff?: { counts: Record<string, number>; has_changes: boolean; items: DiffItem[] };
  impact?: ImpactAnalysis;
  developer_comment?: string;
  client_comment?: string;
  resulting_version_id?: string | null;
  history?: Array<{ status: string; actor: string; note: string; at: string }>;
  created_at: string;
  updated_at: string;
}

export interface ClientPortalView {
  project_id: string;
  project_name: string;
  project_type: string;
  client_name: string;
  client_email: string;
  target_version_label: string;
  active_baseline_label: string;
  otp_required: boolean;
  otp_verified: boolean;
  readiness_score: number;
  readiness_band: string;
  overview: {
    project_title: string;
    project_objective: string;
    overview_text: string;
    timeline: string;
    budget: string;
    acceptance_criteria: string;
  };
  confirmed_requirements: Array<{
    id: string;
    ontology_slot: string;
    title: string;
    description: string;
    evidence_quote: string;
    source_reference: string;
    sent_at: string;
    visual_status: string;
  }>;
  unclear_requirements: Array<{
    id: string;
    ontology_slot: string;
    title: string;
    description: string;
    evidence_quote: string;
    visual_status: string;
  }>;
  missing_decisions: Array<Record<string, unknown>>;
  deliverables: DeliverableItem[];
  questions: Array<{
    id: string;
    priority: string;
    linked_slot: string;
    question: string;
    answer: string;
    evidence_quote: string;
    reconciliation_status: string;
    visual_status: string;
  }>;
  conflicts: Array<{
    id: string;
    ontology_slot: string;
    title: string;
    description: string;
    existing_quote: string;
    new_quote: string;
    resolution_status: string;
    visual_status: string;
  }>;
  scope_shield_clauses: Array<{
    clause_id: string;
    topic: string;
    clause_text: string;
    portal_status: string;
    latest_decision?: Record<string, unknown> | null;
  }>;
  brief_versions: BriefVersionSummary[];
  change_requests: ScopeChangeRequest[];
  can_sign_off: boolean;
  sign_off_blockers: string[];
  optional_deferred_items: Array<Record<string, unknown>>;
}

export interface EmailSourceContext {
  email_id?: string;
  account_id?: string;
  sender_email: string;
  sender_name?: string;
  subject?: string;
  provider_thread_id?: string;
  internet_message_id?: string;
  sent_at?: string;
}

export interface AuditLogEntry {
  id: string;
  actor: string;
  action: string;
  resource_type: string;
  resource_id: string;
  details: Record<string, unknown>;
  created_at: string;
}

export interface SavedWorkspaceItem {
  id: string;
  title: string;
  rawText: string;
  score: number;
  band: string;
  savedAt: string;
  analysis?: AnalysisResponse;
}

export interface WorkspacePreferences {
  autoAnalyzeTemplate: boolean;
  compactMode: boolean;
  highContrastEvidence: boolean;
  defaultExportFormat: 'html' | 'md' | 'json';
  includeScopeShieldInExport: boolean;
  includeSourceInExport: boolean;
}

export const DEFAULT_PREFERENCES: WorkspacePreferences = {
  autoAnalyzeTemplate: false,
  compactMode: false,
  highContrastEvidence: false,
  defaultExportFormat: 'html',
  includeScopeShieldInExport: true,
  includeSourceInExport: true,
};

// ------------------------------------------------------------------
// Predictive Requirement Intelligence Types (IntentGraph, ConflictDNA,
// FailureLens, IntentTwin, ProofChain)
// ------------------------------------------------------------------
export interface IntentGraphNode {
  id?: string;
  node_key: string;
  node_type: string;
  label: string;
  description: string;
  ontology_slot: string;
  verification_status: string;
  provenance: string;
  source_ref: string;
  metadata?: Record<string, unknown>;
}

export interface IntentGraphEdge {
  id: string;
  source_node_key: string;
  target_node_key: string;
  relationship_type: string;
  dependency_category: string;
  derivation_type: 'explicitly_documented' | 'logically_derived' | 'ai_suggested' | string;
  explanation: string;
  evidence_quote: string;
  uncertainty: string;
  confidence: number;
  review_status: 'pending_review' | 'approved' | 'rejected' | 'converted_to_question' | string;
  recommended_action: string;
}

export interface IntentGraphAnalytics {
  node_count: number;
  edge_count: number;
  cycles: string[][];
  has_circular_dependency: boolean;
  critical_prerequisites: Array<{
    node_key: string;
    label: string;
    node_type: string;
    verification_status: string;
    dependent_count: number;
  }>;
  dependency_chains: Record<string, string[]>;
  summary_counts: Record<string, number>;
}

export interface ProjectDocumentItem {
  id: string;
  project_id: string;
  title: string;
  doc_type: string;
  filename: string;
  mime_type: string;
  source_authority: number;
  source_author: string;
  doc_date: string;
  doc_version: string;
  extraction_status: string;
  needs_ocr_or_manual: boolean;
  created_at: string;
}

export interface CrossDocumentConflict {
  id: string;
  conflict_category: string;
  classification: string;
  severity: string;
  source_a_type: string;
  source_a_name: string;
  source_a_quote: string;
  source_a_ref: string;
  source_a_authority: number;
  source_b_type: string;
  source_b_name: string;
  source_b_quote: string;
  source_b_ref: string;
  source_b_authority: number;
  affected_slot: string;
  normalized_a: string;
  normalized_b: string;
  description: string;
  suggested_resolution: string;
  is_verified_factual: boolean;
  resolution_status: string;
  resolution_note: string;
  superseded_source: string;
  created_at: string;
}

export interface RiskFactorItem {
  id: string;
  title: string;
  category: string;
  severity: 'low' | 'moderate' | 'high' | 'critical' | string;
  score_contribution: number;
  triggering_condition: string;
  affected_requirements: string[];
  supporting_evidence: string[];
  potential_consequences: string;
  recommended_mitigation: string;
  stakeholder: string;
  resolution_status: string;
  residual_risk_accepted: boolean;
  mitigation_note: string;
  evidence_ref: string;
}

export interface RiskAssessmentData {
  id: string;
  brief_version_label: string;
  risk_score: number;
  risk_band: 'Low Risk' | 'Moderate Risk' | 'High Risk' | 'Critical Risk' | string;
  assessment_confidence: string;
  insufficient_inputs: string[];
  top_factors: string[];
  heatmap: Record<string, { count: number; score: number }>;
  readiness_score_snapshot: number;
  explanation_summary: string;
  factors: RiskFactorItem[];
  created_at: string;
}

export interface SimulationScenarioItem {
  id: string;
  name: string;
  is_baseline: boolean;
  parameters: Record<string, unknown>;
  results: {
    is_estimate_notice?: string;
    included_feature_count?: number;
    excluded_feature_count?: number;
    dev_effort_hours?: number;
    testing_effort_hours?: number;
    total_effort_hours?: number;
    optimistic_effort_hours?: number;
    pessimistic_effort_hours?: number;
    critical_path_hours?: number;
    critical_path_tasks?: string[];
    expected_duration_days?: number;
    optimistic_duration_days?: number;
    pessimistic_duration_days?: number;
    target_deadline_days?: number | null;
    timeline_feasible?: boolean | null;
    team_size?: number;
    resource_utilization_pct?: number;
    currency?: string;
    hourly_rate?: number | null;
    estimated_cost?: number | null;
    estimated_cost_range?: [number, number] | null;
    target_budget?: number | null;
    budget_feasible?: boolean | null;
    simulated_risk_score?: number;
    schedule?: Array<{
      id: string;
      title: string;
      expected_hours: number;
      early_start_h: number;
      early_finish_h: number;
      slack_h: number;
      is_critical_path: boolean;
    }>;
  };
  assumptions: string[];
  linked_change_request_id?: string | null;
  created_at: string;
}

export interface ProofCoverageMetric {
  metric: string;
  numerator: number;
  denominator: number;
  percentage: number | null;
  display: string;
  applicable: boolean;
  method: string;
}

export interface ProofTaskItem {
  id: string;
  requirement_id: string;
  title: string;
  description: string;
  priority: string;
  assigned_stakeholder: string;
  completion_status: 'todo' | 'in_progress' | 'done' | 'blocked' | string;
  approval_status: string;
  github_issue_ref: string;
}

export interface ProofCriterionItem {
  id: string;
  requirement_id: string;
  given_clause: string;
  when_clause: string;
  then_clause: string;
  criteria_source: string;
  approval_status: string;
  met_status: string;
}

export interface ProofTestCaseItem {
  id: string;
  requirement_id: string;
  title: string;
  category: string;
  preconditions: string;
  steps: string[];
  expected_result: string;
  actual_result: string;
  execution_status: 'Not Executed' | 'Passed' | 'Failed' | 'Blocked' | string;
  executed_at?: string | null;
  environment: string;
  evidence_summary: string;
  evidence_verification: string;
  tester_identity: string;
}

export interface ProofTraceabilityRow {
  requirement_id: string;
  title: string;
  description: string;
  ontology_slot: string;
  evidence_quote: string;
  source_reference: string;
  brief_version_label: string;
  tasks: ProofTaskItem[];
  acceptance_criteria: ProofCriterionItem[];
  test_cases: ProofTestCaseItem[];
  delivery_evidence: Array<Record<string, unknown>>;
  acceptances: Array<Record<string, unknown>>;
  verification_status: string;
  client_acceptance_status: string;
  indicators: {
    unimplemented: boolean;
    missing_tests: boolean;
    has_failed_test: boolean;
    missing_evidence: boolean;
  };
}

export interface IntelligenceOverviewResponse {
  project: SyncedProjectDetail;
  summary: {
    verified_requirements: number;
    missing_dependencies: number;
    blocking_prerequisites: number;
    detected_contradictions: number;
    risk_score: number | null;
    risk_band: string;
    readiness_score: number;
    saved_scenarios: number;
    documents_count: number;
    pending_approvals: number;
    delivery_coverage: ProofCoverageMetric[];
  };
  graph: {
    nodes: IntentGraphNode[];
    edges: IntentGraphEdge[];
    analytics: IntentGraphAnalytics;
  };
  documents: ProjectDocumentItem[];
  cross_conflicts: CrossDocumentConflict[];
  risk: RiskAssessmentData | null;
  risk_history: Array<{
    id: string;
    brief_version_label: string;
    risk_score: number;
    risk_band: string;
    assessment_confidence: string;
    readiness_score_snapshot: number;
    created_at: string;
  }>;
  scenarios: SimulationScenarioItem[];
  proofchain: {
    tasks: ProofTaskItem[];
    criteria: ProofCriterionItem[];
    tests: ProofTestCaseItem[];
    evidence: Array<Record<string, unknown>>;
    acceptances: Array<Record<string, unknown>>;
    github_link?: { repo_full_name: string; default_branch: string; commit_refs: Array<{ sha: string; message: string; url: string }> } | null;
    brief_version_label: string;
    matrix: ProofTraceabilityRow[];
    metrics: ProofCoverageMetric[];
    summary: Record<string, unknown>;
  };
}
