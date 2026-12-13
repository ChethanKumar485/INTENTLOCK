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
  match_status: 'matched' | 'needs_confirmation' | 'unmatched' | 'ignored';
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
