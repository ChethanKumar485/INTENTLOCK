import React, { useEffect, useState } from 'react';
import {
  AlertTriangle,
  ArrowUpRight,
  CheckCircle2,
  Copy,
  Download,
  Edit3,
  FileJson,
  FolderGit2,
  GitBranch,
  HelpCircle,
  Mail,
  Send,
  ShieldAlert,
  Sparkles,
  XCircle,
} from 'lucide-react';
import {
  AnalysisResponse,
  BriefSection,
  EmailSourceContext,
  SyncedEmailDetail,
  SyncedProjectSummary,
} from '../types';
import { buildMarkdownBrief, buildQuestionnaireText, downloadFile } from '../utils/exporters';
import { downloadStandardReport } from '../utils/reportGenerator';
import { SendQuestionsEmailModal } from './SendQuestionsEmailModal';

const EMAIL_CATEGORIES = [
  'New Project Request',
  'Existing Project Update',
  'Client Requirements',
  'Requirement Clarification',
  'Scope Change',
  'Client Approval',
  'Deadline Modification',
  'Client Feedback',
  'Irrelevant Email',
];

interface EmailProjectReviewPanelProps {
  detail: SyncedEmailDetail | null;
  projects: SyncedProjectSummary[];
  loading: boolean;
  onConfirmMatch: (
    emailId: string,
    action: 'confirm' | 'reject_match' | 'assign_existing' | 'create_new',
    projectId?: string,
    newProjectName?: string
  ) => Promise<void>;
  onApproveOrReject: (
    emailId: string,
    decision: 'approve' | 'reject',
    overrideCategory?: string,
    editedBrief?: Record<string, unknown>,
    projectName?: string
  ) => Promise<void>;
  onResolveConflict: (
    conflictId: string,
    resolution: 'resolved_keep_existing' | 'resolved_accept_new' | 'resolved_merged'
  ) => Promise<void>;
  onOpenInAnalyzer: (
    rawText: string,
    analysis?: AnalysisResponse,
    emailContext?: EmailSourceContext
  ) => void;
  onNotify: (msg: string) => void;
}

export const EmailProjectReviewPanel: React.FC<EmailProjectReviewPanelProps> = ({
  detail,
  projects,
  loading,
  onConfirmMatch,
  onApproveOrReject,
  onResolveConflict,
  onOpenInAnalyzer,
  onNotify,
}) => {
  const [overrideCategory, setOverrideCategory] = useState('');
  const [newProjName, setNewProjName] = useState('');
  const [selectedCandidateId, setSelectedCandidateId] = useState('');
  const [editingBrief, setEditingBrief] = useState(false);
  const [briefSections, setBriefSections] = useState<BriefSection[]>([]);
  const [subTab, setSubTab] = useState<'overview' | 'brief' | 'body'>('overview');
  const [busy, setBusy] = useState(false);
  const [sendModalOpen, setSendModalOpen] = useState(false);

  useEffect(() => {
    if (!detail) return;
    setOverrideCategory(detail.classification);
    setNewProjName(detail.analysis?.brief?.project_title || detail.subject || '');
    setSelectedCandidateId(detail.candidate_project_ids[0] || projects[0]?.id || '');
    setBriefSections(detail.analysis?.brief?.sections || []);
    setEditingBrief(false);
  }, [detail, projects]);

  if (loading) {
    return (
      <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white/80 dark:bg-navy-900/80 p-8 text-center text-sm text-slate-500">
        Loading verified email intelligence...
      </div>
    );
  }

  if (!detail) {
    return (
      <div className="rounded-2xl border border-dashed border-slate-300 dark:border-slate-700 bg-white/60 dark:bg-navy-900/50 p-10 text-center">
        <Mail className="w-10 h-10 text-cyan-500/70 mx-auto mb-3" />
        <h3 className="text-sm font-semibold">Select a Synchronized Email</h3>
        <p className="text-xs text-slate-500 dark:text-slate-400 max-w-md mx-auto mt-1">
          Inspect email classification evidence, verify quoted requirements, resolve conflicts, confirm project matches, or approve updates into versioned project briefs.
        </p>
      </div>
    );
  }

  const analysis = detail.analysis;
  const conflictsToShow = detail.stored_conflicts?.length ? detail.stored_conflicts : detail.conflicts || [];
  const candidateObjects = detail.candidate_project_ids
    .map((cid) => projects.find((p) => p.id === cid))
    .filter((p): p is SyncedProjectSummary => Boolean(p));

  const copyBrief = async () => {
    if (!analysis) return;
    const activeSections = briefSections.length ? briefSections : analysis.brief.sections;
    const md = buildMarkdownBrief(
      analysis,
      activeSections,
      analysis.deliverables,
      analysis.questions,
      analysis.scope_shield
    );
    await navigator.clipboard.writeText(md);
    onNotify('Email-derived brief copied to clipboard.');
  };

  const copyQuestions = async () => {
    if (!analysis) return;
    await navigator.clipboard.writeText(buildQuestionnaireText(analysis.questions));
    onNotify('Client clarification questions copied.');
  };

  const exportStandardReport = async () => {
    if (!analysis) return;
    const activeSections = briefSections.length ? briefSections : analysis.brief.sections;
    await downloadStandardReport({
      analysis,
      sections: activeSections,
      deliverables: analysis.deliverables,
      questions: analysis.questions,
      scopeShield: analysis.scope_shield,
      emailContext: emailSourceContext,
      filenamePrefix: `intentlock-email-report`,
      reportSubtitle: 'Synchronized Client Email — Standard Brief Report',
    });
    onNotify('Downloaded Standard Branded Report (.html with IntentLock logo).');
  };

  const exportMarkdown = () => {
    if (!analysis) return;
    const activeSections = briefSections.length ? briefSections : analysis.brief.sections;
    const md = buildMarkdownBrief(
      analysis,
      activeSections,
      analysis.deliverables,
      analysis.questions,
      analysis.scope_shield
    );
    downloadFile(`intentlock-email-${detail.id}.md`, md, 'text/markdown');
    onNotify('Exported email brief as Markdown.');
  };

  const exportJson = () => {
    downloadFile(`intentlock-email-${detail.id}.json`, JSON.stringify(detail, null, 2), 'application/json');
    onNotify('Exported email analysis & traceability JSON.');
  };

  const runAction = async (fn: () => Promise<void>) => {
    setBusy(true);
    try {
      await fn();
    } finally {
      setBusy(false);
    }
  };

  const emailSourceContext: EmailSourceContext = {
    email_id: detail.id,
    account_id: detail.account_id,
    sender_email: detail.sender_email,
    sender_name: detail.sender_name,
    subject: detail.subject,
    provider_thread_id: detail.provider_thread_id,
    internet_message_id: detail.internet_message_id,
    sent_at: detail.sent_at,
  };

  return (
    <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white/90 dark:bg-navy-900/90 shadow-lg overflow-hidden flex flex-col">
      {/* Header */}
      <div className="p-4 border-b border-slate-200 dark:border-slate-800 space-y-2">
        <div className="flex flex-wrap items-start justify-between gap-2">
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-[11px] font-mono px-2 py-0.5 rounded-full bg-cyan-500/15 text-cyan-700 dark:text-cyan-300 border border-cyan-500/30">
                {detail.classification} · {Math.round(detail.classification_confidence * 100)}%
              </span>
              {detail.needs_manual_review && (
                <span className="text-[11px] font-mono px-2 py-0.5 rounded-full bg-amber-500/15 text-amber-700 dark:text-amber-300 border border-amber-500/30">
                  Low Confidence — Manual Review
                </span>
              )}
              <span
                className={`text-[11px] font-mono px-2 py-0.5 rounded-full border ${
                  detail.approval_status === 'approved'
                    ? 'bg-emerald-500/15 text-emerald-700 dark:text-emerald-300 border-emerald-500/30'
                    : detail.approval_status === 'rejected'
                    ? 'bg-red-500/15 text-red-700 dark:text-red-300 border-red-500/30'
                    : 'bg-slate-500/15 text-slate-600 dark:text-slate-300 border-slate-500/30'
                }`}
              >
                {detail.approval_status}
              </span>
            </div>
            <h3 className="text-base font-bold mt-1.5 break-words">{detail.subject}</h3>
            <p className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">
              From <span className="font-medium text-slate-700 dark:text-slate-200">{detail.sender_name || detail.sender_email}</span> ({detail.sender_email}) ·{' '}
              <span className="font-mono">{new Date(detail.sent_at).toLocaleString()}</span> · Ref:{' '}
              <span className="font-mono">{detail.provider_message_id}</span>
            </p>
          </div>

          <div className="flex flex-wrap gap-1.5">
            {analysis && (
              <button
                type="button"
                onClick={() => onOpenInAnalyzer(detail.sanitized_body_text, analysis, emailSourceContext)}
                className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg text-xs font-medium bg-cyan-500/15 text-cyan-700 dark:text-cyan-300 border border-cyan-500/30 hover:bg-cyan-500/25 transition"
              >
                <ArrowUpRight className="w-3.5 h-3.5" />
                Open in Analyzer
              </button>
            )}
            {analysis && analysis.questions.length > 0 && (
              <button
                type="button"
                onClick={() => setSendModalOpen(true)}
                className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg text-xs font-semibold bg-gradient-to-r from-indigo-600 to-cyan-600 hover:opacity-95 text-white shadow-sm transition"
                title={`Send clarification questions directly to ${detail.sender_email}`}
              >
                <Send className="w-3.5 h-3.5" />
                Send Questions ({analysis.questions.length})
              </button>
            )}
            <button
              type="button"
              onClick={copyBrief}
              disabled={!analysis}
              className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg text-xs font-medium border border-slate-300 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800 disabled:opacity-40"
            >
              <Copy className="w-3.5 h-3.5" />
              Copy Brief
            </button>
            <button
              type="button"
              onClick={exportStandardReport}
              disabled={!analysis}
              className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg text-xs font-semibold border border-indigo-400/50 bg-indigo-50 dark:bg-indigo-500/15 text-indigo-700 dark:text-cyan-300 hover:opacity-90 disabled:opacity-40"
            >
              <Download className="w-3.5 h-3.5" />
              Report
            </button>
            <button
              type="button"
              onClick={exportMarkdown}
              disabled={!analysis}
              className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg text-xs font-medium border border-slate-300 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800 disabled:opacity-40"
            >
              <Download className="w-3.5 h-3.5" />
              .MD
            </button>
            <button
              type="button"
              onClick={exportJson}
              className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg text-xs font-medium border border-slate-300 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800"
            >
              <FileJson className="w-3.5 h-3.5" />
              .JSON
            </button>
          </div>
        </div>

        {/* Sub-tabs */}
        <div className="flex gap-2 pt-2">
          {(['overview', 'brief', 'body'] as const).map((t) => (
            <button
              key={t}
              type="button"
              onClick={() => setSubTab(t)}
              className={`px-3 py-1.5 rounded-lg text-xs font-medium transition ${
                subTab === t
                  ? 'bg-cyan-600 text-white'
                  : 'bg-slate-100 dark:bg-navy-950 text-slate-600 dark:text-slate-300 hover:bg-slate-200 dark:hover:bg-slate-800'
              }`}
            >
              {t === 'overview'
                ? 'Classification, Match & Conflicts'
                : t === 'brief'
                ? 'Proposed Brief & Questions'
                : `Sanitized Email & Thread (${detail.thread_siblings.length || 1})`}
            </button>
          ))}
        </div>
      </div>

      {/* Body */}
      <div className="p-4 space-y-4 overflow-y-auto max-h-[760px]">
        {detail.injection_alerts.length > 0 && (
          <div className="rounded-xl border border-red-500/40 bg-red-500/10 p-3 text-xs text-red-700 dark:text-red-300 flex items-start gap-2">
            <ShieldAlert className="w-4 h-4 shrink-0 mt-0.5" />
            <div>
              <div className="font-semibold">Prompt-Injection Guard Triggered ({detail.injection_alerts.length} alert)</div>
              <p className="mt-0.5 opacity-90">
                Suspicious directive(s) matched inside untrusted email content:{' '}
                {detail.injection_alerts.map((a) => `"${a.matched_text}"`).join(', ')}. Treated strictly as text; never executed.
              </p>
            </div>
          </div>
        )}

        {/* Hybrid Semantic & Thread Project Match Card */}
        {(detail.match_status === 'needs_confirmation' || detail.matching_record) && (
          <div
            className={`rounded-xl border p-3.5 space-y-2.5 ${
              detail.match_status === 'needs_confirmation'
                ? 'border-amber-500/40 bg-amber-500/10'
                : 'border-cyan-500/30 bg-cyan-500/5'
            }`}
          >
            <div className="flex flex-wrap items-start justify-between gap-2">
              <div className="flex items-start gap-2">
                <GitBranch className="w-4 h-4 text-cyan-500 shrink-0 mt-0.5" />
                <div>
                  <h4 className="text-xs font-semibold">
                    {detail.match_status === 'needs_confirmation'
                      ? 'User Confirmation Required — Hybrid Project Match'
                      : `Smart Project Matching (${Math.round(detail.match_confidence * 100)}% confidence)`}
                  </h4>
                  <p className="text-xs text-slate-600 dark:text-slate-300 mt-0.5">{detail.match_reason}</p>
                </div>
              </div>
              {detail.matching_record && (
                <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-slate-200 dark:bg-slate-800">
                  {detail.matching_record.decision_status}
                </span>
              )}
            </div>

            {detail.matching_record && Object.keys(detail.matching_record.signals || {}).length > 0 && (
              <div className="flex flex-wrap gap-1.5 text-[10px] font-mono">
                {Object.entries(detail.matching_record.signals).map(([sig, val]) => (
                  <span key={sig} className="px-2 py-0.5 rounded bg-white/70 dark:bg-navy-950/80 border border-slate-200 dark:border-slate-800">
                    {sig}: +{Number(val).toFixed(2)}
                  </span>
                ))}
              </div>
            )}

            {detail.matching_record && detail.matching_record.candidates.length > 0 && (
              <div className="text-[11px] space-y-1">
                <div className="font-mono text-[10px] uppercase text-slate-500">Top Candidate Matches:</div>
                {detail.matching_record.candidates.slice(0, 3).map((cand) => (
                  <div key={cand.project_id} className="flex flex-wrap justify-between gap-2 text-slate-600 dark:text-slate-300">
                    <span>
                      <strong>{cand.project_name}</strong> ({Math.round(cand.score * 100)}%) — {cand.reasons.join('; ')}
                    </span>
                  </div>
                ))}
              </div>
            )}

            {detail.approval_status === 'pending' && (
              <div className="flex flex-wrap gap-2 items-center pt-1">
                {detail.matching_record?.suggested_project_id && (
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() =>
                      runAction(() =>
                        onConfirmMatch(detail.id, 'confirm', detail.matching_record?.suggested_project_id || undefined)
                      )
                    }
                    className="px-3 py-1.5 rounded-lg text-xs font-semibold bg-emerald-600 hover:bg-emerald-500 text-white disabled:opacity-50"
                  >
                    Confirm Match
                  </button>
                )}
                {detail.match_status !== 'unassigned' && (
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() => runAction(() => onConfirmMatch(detail.id, 'reject_match'))}
                    className="px-2.5 py-1.5 rounded-lg text-xs border border-red-500/40 text-red-600 dark:text-red-300 hover:bg-red-500/10 disabled:opacity-50"
                  >
                    Reject Match
                  </button>
                )}
                {(candidateObjects.length > 0 ? candidateObjects : projects).length > 0 && (
                  <>
                    <select
                      value={selectedCandidateId}
                      onChange={(e) => setSelectedCandidateId(e.target.value)}
                      className="flex-1 min-w-[160px] rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-navy-950 px-2.5 py-1.5 text-xs"
                    >
                      {(candidateObjects.length > 0 ? candidateObjects : projects).map((p) => (
                        <option key={p.id} value={p.id}>
                          {p.name} ({p.client_email || 'No client email'})
                        </option>
                      ))}
                    </select>
                    <button
                      type="button"
                      disabled={busy || !selectedCandidateId}
                      onClick={() => runAction(() => onConfirmMatch(detail.id, 'assign_existing', selectedCandidateId))}
                      className="px-3 py-1.5 rounded-lg text-xs font-semibold bg-amber-600 hover:bg-amber-500 text-white disabled:opacity-50"
                    >
                      Assign Manually
                    </button>
                  </>
                )}
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => runAction(() => onConfirmMatch(detail.id, 'create_new', undefined, newProjName))}
                  className="px-3 py-1.5 rounded-lg text-xs font-semibold border border-cyan-500/40 bg-cyan-500/10 text-cyan-700 dark:text-cyan-300 hover:bg-cyan-500/20 disabled:opacity-50"
                >
                  Create Separate Project
                </button>
              </div>
            )}
          </div>
        )}

        {subTab === 'overview' && (
          <>
            {/* Classification & Evidence */}
            <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50/70 dark:bg-navy-950/60 p-3.5 space-y-2">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                  AI Email Classification & Evidence
                </h4>
                {detail.approval_status === 'pending' && (
                  <select
                    value={overrideCategory}
                    onChange={(e) => setOverrideCategory(e.target.value)}
                    aria-label="Classification Category"
                    className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-navy-900 px-2 py-1 text-xs"
                  >
                    {EMAIL_CATEGORIES.map((c) => (
                      <option key={c} value={c}>
                        {c}
                      </option>
                    ))}
                  </select>
                )}
              </div>
              <p className="text-xs text-slate-600 dark:text-slate-300">{detail.classification_rationale}</p>
              {detail.classification_evidence.length > 0 && (
                <div className="flex flex-wrap gap-1.5 pt-1">
                  {detail.classification_evidence.map((q, idx) => (
                    <span
                      key={idx}
                      className="text-[11px] font-mono px-2 py-0.5 rounded bg-cyan-500/10 border border-cyan-500/25 text-cyan-700 dark:text-cyan-300"
                    >
                      "{q}"
                    </span>
                  ))}
                </div>
              )}
              <div className="pt-1 text-xs text-slate-500 dark:text-slate-400 flex items-center gap-1.5">
                <FolderGit2 className="w-3.5 h-3.5 text-cyan-500" />
                Match Status: <strong className="text-slate-700 dark:text-slate-200">{detail.match_status}</strong> — {detail.match_reason}
              </div>
            </div>

            {/* Scope Change Report */}
            {detail.scope_change_report?.summary && (
              <div className="rounded-xl border border-cyan-500/25 bg-cyan-500/5 p-3 text-xs space-y-1">
                <div className="font-semibold text-cyan-700 dark:text-cyan-300 flex items-center gap-1.5">
                  <Sparkles className="w-3.5 h-3.5" />
                  Scope Change & Impact Report
                </div>
                <p className="text-slate-600 dark:text-slate-300">{detail.scope_change_report.summary}</p>
              </div>
            )}

            {/* Conflicts */}
            {conflictsToShow.length > 0 && (
              <div className="rounded-xl border border-red-500/35 bg-red-500/5 p-3.5 space-y-2.5">
                <h4 className="text-xs font-semibold text-red-700 dark:text-red-300 flex items-center gap-1.5">
                  <AlertTriangle className="w-4 h-4" />
                  Requirement Conflicts Detected ({conflictsToShow.length})
                </h4>
                {conflictsToShow.map((c, idx) => (
                  <div
                    key={c.id || idx}
                    className="rounded-lg border border-red-500/25 bg-white/80 dark:bg-navy-950/80 p-3 text-xs space-y-2"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="font-semibold">{c.title}</span>
                      <span className="text-[11px] font-mono px-2 py-0.5 rounded bg-red-500/15 text-red-600 dark:text-red-300">
                        {c.resolution_status || 'open'}
                      </span>
                    </div>
                    <p className="text-slate-600 dark:text-slate-300">{c.description}</p>
                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 text-[11px]">
                      <div className="rounded p-2 bg-slate-100 dark:bg-navy-900 border border-slate-200 dark:border-slate-800">
                        <div className="font-mono text-slate-500">Existing Confirmed</div>
                        <div className="mt-0.5">"{c.existing_quote}"</div>
                      </div>
                      <div className="rounded p-2 bg-amber-500/10 border border-amber-500/25">
                        <div className="font-mono text-amber-600 dark:text-amber-300">Incoming Email</div>
                        <div className="mt-0.5">"{c.new_quote}"</div>
                      </div>
                    </div>
                    {c.id && (!c.resolution_status || c.resolution_status === 'open') && (
                      <div className="flex flex-wrap gap-1.5 pt-1">
                        <button
                          type="button"
                          disabled={busy}
                          onClick={() => runAction(() => onResolveConflict(c.id!, 'resolved_keep_existing'))}
                          className="px-2.5 py-1 rounded bg-slate-200 dark:bg-slate-800 hover:bg-slate-300 dark:hover:bg-slate-700 font-medium"
                        >
                          Keep Existing
                        </button>
                        <button
                          type="button"
                          disabled={busy}
                          onClick={() => runAction(() => onResolveConflict(c.id!, 'resolved_accept_new'))}
                          className="px-2.5 py-1 rounded bg-cyan-600 hover:bg-cyan-500 text-white font-medium"
                        >
                          Accept Incoming
                        </button>
                        <button
                          type="button"
                          disabled={busy}
                          onClick={() => runAction(() => onResolveConflict(c.id!, 'resolved_merged'))}
                          className="px-2.5 py-1 rounded border border-cyan-500/40 text-cyan-600 dark:text-cyan-300 font-medium"
                        >
                          Keep Both / Merge
                        </button>
                      </div>
                    )}
                  </div>
                ))}
              </div>
            )}

            {/* Tri-State Extracted Requirements */}
            {analysis && (
              <div className="space-y-3">
                <div>
                  <h4 className="text-xs font-semibold text-emerald-600 dark:text-emerald-400 flex items-center gap-1.5 mb-2">
                    <CheckCircle2 className="w-3.5 h-3.5" />
                    Confirmed Requirements ({analysis.confirmed_requirements.length})
                  </h4>
                  <div className="space-y-2">
                    {analysis.confirmed_requirements.map((req) => (
                      <div
                        key={req.id}
                        className="rounded-lg border border-emerald-500/25 bg-emerald-500/5 p-2.5 text-xs"
                      >
                        <div className="flex justify-between gap-2">
                          <span className="font-semibold">{req.title}</span>
                          <span className="font-mono text-[10px] text-emerald-600 dark:text-emerald-400">
                            {req.ontology_slot} · [{req.start}:{req.end}]
                          </span>
                        </div>
                        <div className="mt-1 font-mono text-[11px] text-slate-600 dark:text-slate-300">
                          Quote: "{req.evidence_quote}"
                        </div>
                        <div className="mt-1 text-[10px] text-slate-500">
                          Sender: {detail.sender_email} · {new Date(detail.sent_at).toLocaleString()} · Source: {detail.provider_message_id}
                        </div>
                      </div>
                    ))}
                  </div>
                </div>

                {analysis.unclear_requirements.length > 0 && (
                  <div>
                    <h4 className="text-xs font-semibold text-amber-600 dark:text-amber-400 flex items-center gap-1.5 mb-2">
                      <HelpCircle className="w-3.5 h-3.5" />
                      Unclear / Ambiguous ({analysis.unclear_requirements.length})
                    </h4>
                    <div className="space-y-1.5">
                      {analysis.unclear_requirements.map((u) => (
                        <div key={u.id} className="rounded-lg border border-amber-500/25 bg-amber-500/5 p-2.5 text-xs">
                          <span className="font-semibold">"{u.ambiguous_expression}"</span> — {u.reason_for_ambiguity}
                          <div className="text-[11px] text-amber-700 dark:text-amber-300 mt-0.5">
                            Ask client: {u.clarification_question}
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                {analysis.missing_requirements.length > 0 && (
                  <div>
                    <h4 className="text-xs font-semibold text-red-600 dark:text-red-400 flex items-center gap-1.5 mb-1.5">
                      <XCircle className="w-3.5 h-3.5" />
                      Missing Information ({analysis.missing_requirements.length}) — Never Invented
                    </h4>
                    <div className="flex flex-wrap gap-1.5">
                      {analysis.missing_requirements.map((m) => (
                        <span
                          key={m.id}
                          className="text-[11px] px-2 py-0.5 rounded border border-red-500/25 bg-red-500/5 text-red-700 dark:text-red-300"
                        >
                          {m.missing_requirement} [TBC]
                        </span>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            )}
          </>
        )}

        {subTab === 'brief' && analysis && (
          <div className="space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="text-xs">
                Readiness Assessment:{' '}
                <strong className="font-mono text-cyan-500">
                  {analysis.readiness.score}/100 ({analysis.readiness.band})
                </strong>
              </div>
              <div className="flex flex-wrap gap-2">
                {analysis.questions.length > 0 && (
                  <button
                    type="button"
                    onClick={() => setSendModalOpen(true)}
                    className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg text-xs font-semibold bg-indigo-600 hover:bg-indigo-500 text-white"
                  >
                    <Send className="w-3 h-3" />
                    Send to {detail.sender_email}
                  </button>
                )}
                <button
                  type="button"
                  onClick={copyQuestions}
                  className="px-2.5 py-1 rounded-lg text-xs border border-slate-300 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800"
                >
                  Copy {analysis.questions.length} Questions
                </button>
                <button
                  type="button"
                  onClick={() => setEditingBrief((v) => !v)}
                  className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg text-xs border border-cyan-500/40 text-cyan-600 dark:text-cyan-300"
                >
                  <Edit3 className="w-3 h-3" />
                  {editingBrief ? 'Done Editing' : 'Edit Brief Before Approval'}
                </button>
              </div>
            </div>

            {briefSections.map((sec, idx) => (
              <div key={sec.key} className="rounded-lg border border-slate-200 dark:border-slate-800 p-3 text-xs space-y-1">
                <div className="flex justify-between gap-2">
                  <span className="font-semibold">{sec.title}</span>
                  <span className="text-[10px] font-mono text-slate-400">{sec.provenance}</span>
                </div>
                {editingBrief ? (
                  <textarea
                    rows={3}
                    value={sec.content}
                    onChange={(e) => {
                      const val = e.target.value;
                      setBriefSections((prev) =>
                        prev.map((item, i) =>
                          i === idx ? { ...item, content: val, provenance: 'User Edited' } : item
                        )
                      );
                    }}
                    className="w-full rounded border border-slate-300 dark:border-slate-700 bg-white dark:bg-navy-950 p-2 text-xs font-mono"
                  />
                ) : (
                  <p className="whitespace-pre-wrap text-slate-600 dark:text-slate-300">{sec.content}</p>
                )}
              </div>
            ))}
          </div>
        )}

        {subTab === 'body' && (
          <div className="space-y-3">
            {detail.thread_siblings.length > 1 && (
              <div className="rounded-xl border border-slate-200 dark:border-slate-800 p-3 space-y-1.5">
                <div className="text-xs font-semibold text-slate-500 uppercase">
                  Conversation History ({detail.thread_siblings.length} messages in thread)
                </div>
                {detail.thread_siblings.map((m) => (
                  <div
                    key={m.id}
                    className={`text-xs p-2 rounded border ${
                      m.id === detail.id
                        ? 'border-cyan-500/40 bg-cyan-500/10'
                        : 'border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-navy-950'
                    }`}
                  >
                    <span className="font-medium">{m.sender_email}</span> ·{' '}
                    <span className="font-mono text-[11px]">{new Date(m.sent_at).toLocaleString()}</span> ·{' '}
                    <span className="text-cyan-500">{m.classification}</span>
                  </div>
                ))}
              </div>
            )}
            <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-navy-950 p-3.5">
              <div className="text-[11px] font-mono text-slate-500 mb-2">
                Sanitized Plain Text (HTML scripts & hidden elements stripped; untrusted client text)
              </div>
              <pre className="whitespace-pre-wrap font-sans text-xs leading-relaxed text-slate-700 dark:text-slate-200">
                {detail.sanitized_body_text}
              </pre>
            </div>
          </div>
        )}
      </div>

      {/* Footer Approval Actions */}
      {detail.approval_status === 'pending' && (
        <div className="p-3.5 border-t border-slate-200 dark:border-slate-800 bg-slate-50/80 dark:bg-navy-950/70 flex flex-wrap items-center justify-between gap-2">
          {!detail.matched_project_id && (
            <input
              type="text"
              value={newProjName}
              onChange={(e) => setNewProjName(e.target.value)}
              placeholder="New project title..."
              className="flex-1 min-w-[180px] rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-navy-900 px-3 py-1.5 text-xs"
            />
          )}
          <div className="flex flex-wrap gap-2 ml-auto">
            <button
              type="button"
              disabled={busy}
              onClick={() => runAction(() => onApproveOrReject(detail.id, 'reject'))}
              className="px-3.5 py-1.5 rounded-lg text-xs font-semibold border border-red-500/40 text-red-600 dark:text-red-300 hover:bg-red-500/10 disabled:opacity-50"
            >
              Reject Email Update
            </button>
            <button
              type="button"
              disabled={busy || (detail.match_status === 'needs_confirmation' && !detail.matched_project_id)}
              onClick={() =>
                runAction(() =>
                  onApproveOrReject(
                    detail.id,
                    'approve',
                    overrideCategory,
                    analysis
                      ? {
                          ...analysis.brief,
                          sections: briefSections.length ? briefSections : analysis.brief.sections,
                        }
                      : undefined,
                    newProjName
                  )
                )
              }
              className="px-4 py-1.5 rounded-lg text-xs font-semibold bg-emerald-600 hover:bg-emerald-500 text-white disabled:opacity-50"
            >
              Approve & Sync Project Brief
            </button>
          </div>
        </div>
      )}
      <SendQuestionsEmailModal
        open={sendModalOpen}
        onClose={() => setSendModalOpen(false)}
        questions={analysis?.questions || []}
        projectTitle={analysis?.brief?.project_title || detail.subject}
        emailContext={emailSourceContext}
        onNotify={onNotify}
      />
    </div>
  );
};
