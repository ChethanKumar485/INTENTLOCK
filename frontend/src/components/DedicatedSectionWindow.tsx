import React, { Suspense, lazy } from 'react';
import {
  ArrowLeft,
  CheckCircle2,
  CheckSquare,
  Copy,
  Download,
  FileJson,
  FileText,
  HelpCircle,
  LayoutGrid,
  Lock,
  Mail,
  MessageSquareText,
  Printer,
  Send,
  Shield,
  ShieldCheck,
  Sparkles,
} from 'lucide-react';
import {
  AnalysisResponse,
  BriefSection,
  ClarificationQuestion,
  DeliverableItem,
  EmailSourceContext,
  EvidenceHighlightTarget,
  ScopeShieldClause,
} from '../types';
import {
  buildDeliverablesText,
  buildMarkdownBrief,
  buildQuestionnaireText,
  buildScopedMarkdownReport,
  downloadFile,
} from '../utils/exporters';
import { downloadStandardReport, printStandardReport } from '../utils/reportGenerator';

const BriefEditorTab = lazy(() =>
  import('./BriefEditorTab').then((m) => ({ default: m.BriefEditorTab }))
);
const DeliverablesTab = lazy(() =>
  import('./DeliverablesTab').then((m) => ({ default: m.DeliverablesTab }))
);
const QuestionnaireTab = lazy(() =>
  import('./QuestionnaireTab').then((m) => ({ default: m.QuestionnaireTab }))
);
const ScopeShieldReadinessTab = lazy(() =>
  import('./ScopeShieldReadinessTab').then((m) => ({ default: m.ScopeShieldReadinessTab }))
);

export type DedicatedWindowKind = 'brief' | 'deliverables' | 'questions' | 'scope_shield';

interface DedicatedSectionWindowProps {
  kind: DedicatedWindowKind;
  analysis: AnalysisResponse | null;
  editedSections: BriefSection[];
  deliverables: DeliverableItem[];
  questions: ClarificationQuestion[];
  scopeShield: ScopeShieldClause[];
  thresholds: {
    not_ready_max: number;
    clarification_required_max: number;
    nearly_ready_max: number;
  };
  searchQuery: string;
  isLoading: boolean;
  includeScopeShieldInExport: boolean;
  emailContext?: EmailSourceContext | null;
  onChangeSection: (key: string, content: string, provenance: string) => void;
  onResetSections: () => void;
  onChangeDeliverables: (items: DeliverableItem[]) => void;
  onChangeQuestions: (items: ClarificationQuestion[]) => void;
  onApplyClarifications: () => void;
  onChangeScopeShield: (clauses: ScopeShieldClause[]) => void;
  onResetScopeShield: () => void;
  onRecomputeWithThresholds: (t: {
    not_ready_max: number;
    clarification_required_max: number;
    nearly_ready_max: number;
  }) => void;
  onViewEvidence: (target: EvidenceHighlightTarget) => void;
  onCopyText: (label: string, text: string) => void;
  onBackToAnalyzer: () => void;
  onOpenTemplates: () => void;
  onAnalyzeDemo: () => void;
  onOpenSendQuestionsModal?: () => void;
}

const WINDOW_META: Record<
  DedicatedWindowKind,
  {
    title: string;
    subtitle: string;
    badge: string;
    icon: React.ReactNode;
    accentCls: string;
  }
> = {
  brief: {
    title: 'Project Brief Window',
    subtitle: 'Full-width 14-section editable brief with strict provenance tracking and export tools.',
    badge: 'Evidence-Locked Brief',
    icon: <FileText className="w-5 h-5 text-indigo-600 dark:text-cyan-400" />,
    accentCls: 'from-indigo-600/15 via-violet-500/10 to-cyan-500/10 border-indigo-300/60 dark:border-indigo-500/30',
  },
  deliverables: {
    title: 'Deliverables Checklist Window',
    subtitle: 'Manage phase deliverables, acceptance criteria, client dependencies, and sign-off status.',
    badge: 'Deliverable Traceability',
    icon: <CheckSquare className="w-5 h-5 text-emerald-600 dark:text-emerald-400" />,
    accentCls: 'from-emerald-500/15 via-teal-500/10 to-cyan-500/10 border-emerald-300/60 dark:border-emerald-500/30',
  },
  questions: {
    title: 'Client Questions Window',
    subtitle: 'Prioritized blocking & clarification questions with live readiness recalculation.',
    badge: 'Clarification Engine',
    icon: <MessageSquareText className="w-5 h-5 text-amber-600 dark:text-amber-400" />,
    accentCls: 'from-amber-500/15 via-orange-500/10 to-indigo-500/10 border-amber-300/60 dark:border-amber-500/30',
  },
  scope_shield: {
    title: 'Scope Shield & Boundaries Window',
    subtitle: 'Protect delivery against unbilled revisions, hidden hosting fees, and unconfirmed scope creep.',
    badge: 'Zero-Assumption Guard',
    icon: <ShieldCheck className="w-5 h-5 text-teal-600 dark:text-teal-400" />,
    accentCls: 'from-teal-500/15 via-cyan-500/10 to-indigo-500/10 border-teal-300/60 dark:border-teal-500/30',
  },
};

export const DedicatedSectionWindow: React.FC<DedicatedSectionWindowProps> = ({
  kind,
  analysis,
  editedSections,
  deliverables,
  questions,
  scopeShield,
  thresholds,
  searchQuery,
  isLoading,
  includeScopeShieldInExport,
  emailContext,
  onChangeSection,
  onResetSections,
  onChangeDeliverables,
  onChangeQuestions,
  onApplyClarifications,
  onChangeScopeShield,
  onResetScopeShield,
  onRecomputeWithThresholds,
  onViewEvidence,
  onCopyText,
  onBackToAnalyzer,
  onOpenTemplates,
  onAnalyzeDemo,
  onOpenSendQuestionsModal,
}) => {
  const meta = WINDOW_META[kind];

  const completedDeliv = deliverables.filter((d) => d.completed).length;
  const definedAcCount = deliverables.filter(
    (d) => d.acceptance_criteria && !d.acceptance_criteria.toLowerCase().includes('pending')
  ).length;
  const blockingQs = questions.filter((q) => q.priority === 'blocking');
  const answeredQs = questions.filter((q) => q.answer && q.answer.trim().length > 0);
  const includedShield = scopeShield.filter((c) => c.included);
  const confirmedShield = includedShield.filter((c) => c.client_confirmed);

  const exportBriefList = includeScopeShieldInExport ? scopeShield : [];

  return (
    <div className="max-w-[1440px] w-full mx-auto px-4 sm:px-6 py-4 space-y-4">
      {/* Branded Studio Window Header with IntentLock Logo & Theme */}
      <section
        className={`no-print rounded-2xl border bg-gradient-to-r ${meta.accentCls} bg-white/90 dark:bg-navy-900/90 px-5 py-4 shadow-sm`}
      >
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-3.5 min-w-0">
            <img
              src="/logo-mark.png"
              alt="IntentLock Logo"
              className="w-12 h-12 rounded-2xl object-cover border border-cyan-400/50 shadow-md shrink-0"
            />
            <div className="min-w-0">
              <div className="flex flex-wrap items-center gap-2">
                <span className="inline-flex items-center gap-1.5 text-[11px] font-mono font-semibold px-2 py-0.5 rounded-full bg-white/80 dark:bg-navy-950/80 border border-indigo-300/50 dark:border-cyan-500/30 text-indigo-700 dark:text-cyan-300">
                  IntentLock · {meta.badge}
                </span>
                {analysis && (
                  <span className="text-[11px] font-mono text-slate-600 dark:text-slate-300 truncate">
                    {analysis.brief.project_title} · Readiness {analysis.readiness.score}/100
                  </span>
                )}
              </div>
              <h1 className="text-lg sm:text-xl font-extrabold tracking-tight text-slate-900 dark:text-white flex items-center gap-2 mt-1">
                {meta.icon}
                {meta.title}
              </h1>
              <p className="text-xs text-slate-600 dark:text-slate-300 mt-0.5">{meta.subtitle}</p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={onBackToAnalyzer}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-semibold border border-slate-300 dark:border-slate-700 bg-white/90 dark:bg-navy-950 hover:bg-slate-100 dark:hover:bg-slate-800 transition"
            >
              <ArrowLeft className="w-3.5 h-3.5" />
              Request Analyzer
            </button>

            {analysis && (
              <>
                <button
                  type="button"
                  onClick={() => {
                    if (kind === 'brief') {
                      onCopyText(
                        'Project Brief',
                        buildMarkdownBrief(analysis, editedSections, deliverables, questions, exportBriefList)
                      );
                    } else if (kind === 'deliverables') {
                      onCopyText('Deliverables Checklist', buildDeliverablesText(deliverables));
                    } else if (kind === 'questions') {
                      onCopyText('Client Questionnaire', buildQuestionnaireText(questions));
                    } else {
                      const txt = includedShield
                        .map(
                          (c) =>
                            `- ${c.topic} [${c.client_confirmed ? 'Client Confirmed' : c.label}]: ${c.clause_text}`
                        )
                        .join('\n');
                      onCopyText('Scope Shield Clauses', txt);
                    }
                  }}
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-semibold border border-slate-300 dark:border-slate-700 bg-white/90 dark:bg-navy-950 hover:bg-slate-100 dark:hover:bg-slate-800 transition"
                >
                  <Copy className="w-3.5 h-3.5" />
                  Copy {kind === 'scope_shield' ? 'Clauses' : kind === 'questions' ? 'Questions' : kind === 'deliverables' ? 'Checklist' : 'Brief'}
                </button>
                <button
                  type="button"
                  onClick={() => {
                    downloadStandardReport({
                      analysis,
                      sections: editedSections,
                      deliverables,
                      questions,
                      scopeShield,
                      reportScope: kind,
                      includeScopeShield: includeScopeShieldInExport,
                      emailContext,
                      filenamePrefix: `intentlock-${kind}-report`,
                      reportSubtitle: meta.title,
                    });
                    onCopyText('Window Report', `Downloaded ${meta.title} report with IntentLock logo.`);
                  }}
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-semibold bg-gradient-to-r from-cyan-600 to-indigo-600 hover:opacity-95 text-white shadow-sm transition"
                >
                  <Download className="w-3.5 h-3.5" />
                  {kind === 'brief'
                    ? 'Brief Report'
                    : kind === 'deliverables'
                    ? 'Deliverables Report'
                    : kind === 'questions'
                    ? 'Questions Report'
                    : 'Scope Shield Report'}
                </button>
                <button
                  type="button"
                  onClick={() =>
                    downloadFile(
                      `intentlock-${kind}-report.md`,
                      buildScopedMarkdownReport(kind, analysis, editedSections, deliverables, questions, scopeShield),
                      'text/markdown'
                    )
                  }
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-semibold border border-slate-300 dark:border-slate-700 bg-white/90 dark:bg-navy-950 hover:bg-slate-100 dark:hover:bg-slate-800 transition"
                >
                  <FileText className="w-3.5 h-3.5" />
                  .MD
                </button>
                <button
                  type="button"
                  onClick={() =>
                    downloadFile(
                      `intentlock-${kind}.json`,
                      JSON.stringify(
                        kind === 'brief'
                          ? { brief: { ...analysis.brief, sections: editedSections } }
                          : kind === 'deliverables'
                          ? { deliverables }
                          : kind === 'questions'
                          ? { questions }
                          : { scope_shield: scopeShield, readiness: analysis.readiness },
                        null,
                        2
                      ),
                      'application/json'
                    )
                  }
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-semibold border border-slate-300 dark:border-slate-700 bg-white/90 dark:bg-navy-950 hover:bg-slate-100 dark:hover:bg-slate-800 transition"
                >
                  <FileJson className="w-3.5 h-3.5" />
                  .JSON
                </button>
                <button
                  type="button"
                  onClick={() =>
                    printStandardReport({
                      analysis,
                      sections: editedSections,
                      deliverables,
                      questions,
                      scopeShield,
                      reportScope: kind,
                      includeScopeShield: includeScopeShieldInExport,
                      emailContext,
                      reportSubtitle: meta.title,
                    })
                  }
                  className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-xl text-xs font-semibold bg-gradient-to-r from-indigo-600 to-violet-600 hover:from-indigo-500 hover:to-violet-500 text-white shadow-sm"
                >
                  <Printer className="w-3.5 h-3.5" />
                  Print / PDF
                </button>
              </>
            )}
          </div>
        </div>
      </section>

      {/* Empty State when no request has been analyzed yet */}
      {!analysis ? (
        <section className="rounded-2xl border border-dashed border-indigo-300 dark:border-slate-700 bg-white/90 dark:bg-navy-900/90 p-10 text-center space-y-4 shadow-sm">
          <img
            src="/logo-mark.png"
            alt="IntentLock"
            className="w-16 h-16 rounded-2xl mx-auto object-cover border border-cyan-400/50 shadow"
          />
          <div className="space-y-1">
            <h2 className="text-base font-bold">No Analyzed Client Request Yet</h2>
            <p className="text-xs text-slate-500 dark:text-slate-400 max-w-md mx-auto">
              Run an analysis first to populate the <strong>{meta.title}</strong> with verified quotes, exact offsets, and zero silent assumptions.
            </p>
          </div>
          <div className="flex flex-wrap justify-center gap-2.5">
            <button
              type="button"
              disabled={isLoading}
              onClick={onAnalyzeDemo}
              className="inline-flex items-center gap-2 px-4 py-2 rounded-xl text-xs font-semibold text-white bg-gradient-to-r from-violet-600 via-indigo-600 to-purple-600 hover:from-violet-500 hover:to-purple-500 shadow-md disabled:opacity-50"
            >
              <Sparkles className="w-4 h-4" />
              {isLoading ? 'Analyzing...' : 'Analyze Current Request'}
            </button>
            <button
              type="button"
              onClick={onOpenTemplates}
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl text-xs font-semibold border border-slate-300 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800"
            >
              <LayoutGrid className="w-4 h-4 text-indigo-500" />
              Browse 108 Templates
            </button>
            <button
              type="button"
              onClick={onBackToAnalyzer}
              className="px-4 py-2 rounded-xl text-xs font-semibold border border-slate-300 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800"
            >
              Go to Request Intake
            </button>
          </div>
        </section>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-start">
          {/* Primary Dedicated Workspace */}
          <section className="lg:col-span-8 rounded-2xl border border-slate-200/90 dark:border-slate-800 bg-white dark:bg-navy-900/90 p-5 shadow-sm">
            {kind === 'brief' && (
              <Suspense fallback={<div className="p-6 text-xs text-slate-500">Loading Project Brief Editor...</div>}>
                <BriefEditorTab
                  sections={editedSections}
                  searchQuery={searchQuery}
                  onChangeSection={onChangeSection}
                  onResetSections={onResetSections}
                />
              </Suspense>
            )}

            {kind === 'deliverables' && (
              <Suspense fallback={<div className="p-6 text-xs text-slate-500">Loading Deliverables Checklist...</div>}>
                <DeliverablesTab
                  deliverables={deliverables}
                  searchQuery={searchQuery}
                  onChange={onChangeDeliverables}
                  onViewEvidence={(t) => {
                    onViewEvidence(t);
                    onBackToAnalyzer();
                  }}
                  onCopyDeliverables={() =>
                    onCopyText('Deliverables Checklist', buildDeliverablesText(deliverables))
                  }
                />
              </Suspense>
            )}

            {kind === 'questions' && (
              <Suspense fallback={<div className="p-6 text-xs text-slate-500">Loading Client Questionnaire...</div>}>
                <QuestionnaireTab
                  questions={questions}
                  searchQuery={searchQuery}
                  emailContext={emailContext}
                  onChangeQuestions={onChangeQuestions}
                  onApplyClarifications={onApplyClarifications}
                  isApplying={isLoading}
                  onCopyQuestions={() =>
                    onCopyText('Client Questionnaire', buildQuestionnaireText(questions))
                  }
                  onOpenSendModal={onOpenSendQuestionsModal}
                />
              </Suspense>
            )}

            {kind === 'scope_shield' && (
              <Suspense fallback={<div className="p-6 text-xs text-slate-500">Loading Scope Shield...</div>}>
                <ScopeShieldReadinessTab
                  readiness={analysis.readiness}
                  scopeShield={scopeShield}
                  auditLog={analysis.verification_audit}
                  riskIndicators={analysis.risk_indicators}
                  sourceText={analysis.ingested.raw_text}
                  thresholds={thresholds}
                  searchQuery={searchQuery}
                  focusSection="scope_shield"
                  onChangeScopeShield={onChangeScopeShield}
                  onResetScopeShield={onResetScopeShield}
                  onCopyScopeShield={(txt) => onCopyText('Scope Shield Clauses', txt)}
                  onRecomputeWithThresholds={onRecomputeWithThresholds}
                />
              </Suspense>
            )}
          </section>

          {/* Related Window Companion Sidebar */}
          <aside className="no-print lg:col-span-4 space-y-4">
            {/* Immutable Source Reference Card */}
            <div className="rounded-2xl border border-slate-200/90 dark:border-slate-800 bg-white dark:bg-navy-900/90 p-4 space-y-2 shadow-sm">
              <div className="text-xs font-bold flex items-center gap-1.5 text-indigo-700 dark:text-cyan-400">
                <Lock className="w-3.5 h-3.5" />
                Immutable Source Request Reference
              </div>
              <p className="text-xs rounded-xl bg-slate-50 dark:bg-navy-950 border border-slate-200 dark:border-slate-800 p-3 font-sans leading-relaxed text-slate-700 dark:text-slate-200 whitespace-pre-wrap max-h-44 overflow-y-auto">
                {analysis.ingested.raw_text}
              </p>
              <div className="flex items-center justify-between text-[11px] font-mono text-slate-500">
                <span>{analysis.confirmed_requirements.length} confirmed quotes</span>
                <span>{analysis.readiness.score}/100 readiness</span>
              </div>
            </div>

            {/* Context-Specific Window Summary Card */}
            {kind === 'brief' && (
              <div className="rounded-2xl border border-indigo-200 dark:border-indigo-500/30 bg-white dark:bg-navy-900/90 p-4 space-y-3 shadow-sm text-xs">
                <h3 className="font-bold flex items-center gap-1.5">
                  <CheckCircle2 className="w-4 h-4 text-emerald-500" />
                  Brief Provenance Summary
                </h3>
                <div className="space-y-1.5">
                  <StatRow label="Total Brief Sections" value={`${editedSections.length}`} />
                  <StatRow
                    label="Client Confirmed"
                    value={`${editedSections.filter((s) => s.provenance === 'Client Confirmed').length}`}
                  />
                  <StatRow
                    label="User Edited / Confirmed"
                    value={`${editedSections.filter((s) => s.provenance.startsWith('User')).length}`}
                  />
                  <StatRow
                    label="Pending Client Input (Missing)"
                    value={`${editedSections.filter((s) => s.provenance.includes('Missing')).length}`}
                  />
                </div>
                <p className="text-[11px] text-slate-500">
                  Any inline edits mark sections as <code className="font-mono">User Edited</code> so manual notes are never misattributed as client quotes.
                </p>
              </div>
            )}

            {kind === 'deliverables' && (
              <div className="rounded-2xl border border-emerald-200 dark:border-emerald-500/30 bg-white dark:bg-navy-900/90 p-4 space-y-3 shadow-sm text-xs">
                <h3 className="font-bold flex items-center gap-1.5">
                  <CheckSquare className="w-4 h-4 text-emerald-500" />
                  Deliverables Readiness Metrics
                </h3>
                <div className="space-y-1.5">
                  <StatRow label="Total Deliverables" value={`${deliverables.length}`} />
                  <StatRow label="Completed" value={`${completedDeliv} / ${deliverables.length}`} />
                  <StatRow label="Acceptance Criteria Defined" value={`${definedAcCount} / ${deliverables.length}`} />
                  <StatRow
                    label="Pending Acceptance Criteria"
                    value={`${deliverables.length - definedAcCount}`}
                  />
                </div>
                <p className="text-[11px] text-slate-500">
                  Click <strong>Locate Evidence</strong> on any deliverable to jump back and highlight the exact phrase in the client message.
                </p>
              </div>
            )}

            {kind === 'questions' && (
              <div className="rounded-2xl border border-amber-200 dark:border-amber-500/30 bg-white dark:bg-navy-900/90 p-4 space-y-3 shadow-sm text-xs">
                <h3 className="font-bold flex items-center gap-1.5">
                  <HelpCircle className="w-4 h-4 text-amber-500" />
                  Clarification Impact Tracker
                </h3>
                <div className="space-y-1.5">
                  <StatRow label="Total Questions" value={`${questions.length}`} />
                  <StatRow label="Blocking (Must Quote)" value={`${blockingQs.length}`} />
                  <StatRow label="Answered in Session" value={`${answeredQs.length}`} />
                  <StatRow
                    label="Remaining Open"
                    value={`${questions.length - answeredQs.length}`}
                  />
                </div>
                <p className="text-[11px] text-slate-500">
                  Recording client replies preserves the original message and appends answers separately as <code className="font-mono">Client Clarification</code> evidence before recalculating Readiness.
                </p>
                {onOpenSendQuestionsModal && (
                  <div className="pt-2 border-t border-slate-200 dark:border-slate-800 space-y-2">
                    <div className="flex items-center gap-1.5 font-semibold text-indigo-700 dark:text-cyan-300">
                      <Mail className="w-3.5 h-3.5" />
                      {emailContext?.sender_email
                        ? `Source Client: ${emailContext.sender_email}`
                        : 'Direct Client Email Dispatch'}
                    </div>
                    <button
                      type="button"
                      disabled={questions.length === 0}
                      onClick={onOpenSendQuestionsModal}
                      className="w-full inline-flex items-center justify-center gap-1.5 px-3 py-2 rounded-xl text-xs font-semibold bg-gradient-to-r from-indigo-600 via-violet-600 to-cyan-600 hover:opacity-95 disabled:opacity-40 text-white shadow-sm transition"
                    >
                      <Send className="w-3.5 h-3.5" />
                      {emailContext?.sender_email
                        ? `Send Questions to ${emailContext.sender_email}`
                        : 'Send Questions via Connected Mail'}
                    </button>
                  </div>
                )}
              </div>
            )}

            {kind === 'scope_shield' && (
              <div className="rounded-2xl border border-teal-200 dark:border-teal-500/30 bg-white dark:bg-navy-900/90 p-4 space-y-3 shadow-sm text-xs">
                <h3 className="font-bold flex items-center gap-1.5">
                  <Shield className="w-4 h-4 text-teal-500" />
                  Scope Boundary Coverage
                </h3>
                <div className="space-y-1.5">
                  <StatRow label="Active Clauses in Export" value={`${includedShield.length} / ${scopeShield.length}`} />
                  <StatRow label="Client Confirmed Exclusions" value={`${confirmedShield.length}`} />
                  <StatRow
                    label="Pending Client Approval"
                    value={`${includedShield.length - confirmedShield.length}`}
                  />
                  <StatRow label="Active Risk Indicators" value={`${analysis.risk_indicators.length}`} />
                </div>
                <p className="text-[11px] text-slate-500">
                  Boundary clauses default to <strong>Suggested — Requires Client Approval</strong> and are never represented as prior client commitments until confirmed.
                </p>
              </div>
            )}
          </aside>
        </div>
      )}
    </div>
  );
};

const StatRow: React.FC<{ label: string; value: string }> = ({ label, value }) => (
  <div className="flex items-center justify-between px-2.5 py-1.5 rounded-lg bg-slate-50 dark:bg-navy-950 border border-slate-200/80 dark:border-slate-800">
    <span className="text-slate-600 dark:text-slate-300">{label}</span>
    <span className="font-mono font-bold text-slate-900 dark:text-white">{value}</span>
  </div>
);
