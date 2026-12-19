import React, { useState } from 'react';
import {
  CheckCircle2,
  ClipboardCheck,
  Download,
  FileCheck2,
  GitBranch,
  PlayCircle,
  Plus,
  RefreshCw,
} from 'lucide-react';
import { ProofCoverageMetric, ProofTraceabilityRow } from '../../types';
import { downloadFile } from '../../utils/exporters';

interface ProofChainPanelProps {
  matrix: ProofTraceabilityRow[];
  metrics: ProofCoverageMetric[];
  githubLink?: { repo_full_name: string; default_branch: string; commit_refs: Array<{ sha: string; message: string; url: string }> } | null;
  busy: boolean;
  onGenerateArtifacts: () => Promise<void>;
  onUpdateTaskStatus: (taskId: string, completionStatus: string, approvalStatus?: string) => Promise<void>;
  onReviewCriterion: (criterionId: string, approvalStatus: string, metStatus: string) => Promise<void>;
  onExecuteTest: (
    testId: string,
    executionStatus: 'Passed' | 'Failed' | 'Blocked',
    actualResult: string,
    evidenceVerification: 'automated_verification' | 'manual_verification'
  ) => Promise<void>;
  onAddEvidence: (reqId: string, title: string, artifactRef: string, evidenceKind: string) => Promise<void>;
  onRecordAcceptance: (
    reqId: string,
    decision: 'Accepted' | 'Rejected' | 'Corrections Requested',
    reviewerName: string,
    comments: string,
    introducesNewScope?: boolean
  ) => Promise<void>;
  onLinkGithub: (repoFullName: string) => Promise<void>;
}

export const ProofChainPanel: React.FC<ProofChainPanelProps> = ({
  matrix,
  metrics,
  githubLink,
  busy,
  onGenerateArtifacts,
  onUpdateTaskStatus,
  onReviewCriterion,
  onExecuteTest,
  onAddEvidence,
  onRecordAcceptance,
  onLinkGithub,
}) => {
  const [filterText, setFilterText] = useState('');
  const [testResultsInput, setTestResultsInput] = useState<Record<string, string>>({});
  const [evTitleByReq, setEvTitleByReq] = useState<Record<string, string>>({});
  const [evRefByReq, setEvRefByReq] = useState<Record<string, string>>({});
  const [accName, setAccName] = useState('Client Stakeholder');
  const [accCommentByReq, setAccCommentByReq] = useState<Record<string, string>>({});
  const [ghRepoInput, setGhRepoInput] = useState(githubLink?.repo_full_name || '');

  const visibleRows = matrix.filter(
    (r) =>
      !filterText.trim() ||
      r.title.toLowerCase().includes(filterText.toLowerCase()) ||
      r.verification_status.toLowerCase().includes(filterText.toLowerCase())
  );

  const exportRtm = () => {
    const md = [
      '# ProofChain Requirement Traceability Matrix',
      '',
      '## Delivery Coverage Metrics',
      ...metrics.map((m) => `- **${m.metric}:** ${m.display} (${m.method})`),
      '',
      '## Traceability Rows',
      ...matrix.map(
        (r) =>
          `### ${r.title} [${r.brief_version_label}]\n` +
          `- Status: **${r.verification_status}** | Client Acceptance: **${r.client_acceptance_status}**\n` +
          `- Original Evidence: "${r.evidence_quote}"\n` +
          `- Tasks: ${r.tasks.length} | Tests: ${r.test_cases.length} | Evidence Artifacts: ${r.delivery_evidence.length}\n`
      ),
    ].join('\n');
    downloadFile('intentlock-proofchain-rtm.md', md, 'text/markdown');
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h3 className="text-sm font-bold flex items-center gap-2">
            <ClipboardCheck className="w-4 h-4 text-emerald-500" />
            ProofChain — Requirement-to-Delivery Traceability
          </h3>
          <p className="text-xs text-slate-500">
            Evidence → Verified Requirement → Task → Acceptance Criterion → Test Execution (default Not Executed) → Delivery Proof → Client Acceptance.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          {matrix.length > 0 && (
            <button
              type="button"
              onClick={exportRtm}
              className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg text-xs border border-slate-300 dark:border-slate-700"
            >
              <Download className="w-3.5 h-3.5" /> Export RTM (.md)
            </button>
          )}
          <button
            type="button"
            disabled={busy}
            onClick={onGenerateArtifacts}
            className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg text-xs font-semibold bg-emerald-600 hover:bg-emerald-500 text-white disabled:opacity-50"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${busy ? 'animate-spin' : ''}`} />
            Generate Proposed Tasks, Criteria &amp; Tests
          </button>
        </div>
      </div>

      {/* 7 Separate Numerator/Denominator Coverage Metrics (Zero-Div Reports Not Applicable) */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-2.5">
        {metrics.map((m) => (
          <div
            key={m.metric}
            title={m.method}
            className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-navy-900 p-3 text-xs"
          >
            <div className="text-[11px] text-slate-500 truncate">{m.metric}</div>
            <div className="text-base font-bold font-mono text-emerald-500 mt-1">{m.display}</div>
            <div className="text-[10px] text-slate-400 truncate mt-0.5">{m.method}</div>
          </div>
        ))}
      </div>

      {/* Optional GitHub Repository Linking */}
      <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-navy-900 px-3.5 py-2.5 flex flex-wrap items-center gap-2 text-xs">
        <GitBranch className="w-4 h-4 text-slate-500" />
        <span className="font-semibold">Optional GitHub Link:</span>
        <input
          type="text"
          value={ghRepoInput}
          onChange={(e) => setGhRepoInput(e.target.value)}
          placeholder="owner/repository"
          className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-navy-950 px-2.5 py-1 text-xs w-56"
        />
        <button
          type="button"
          disabled={busy || !ghRepoInput.includes('/')}
          onClick={() => onLinkGithub(ghRepoInput)}
          className="px-3 py-1 rounded-lg border border-slate-300 dark:border-slate-700 font-semibold disabled:opacity-40"
        >
          Link Repository
        </button>
        {githubLink && (
          <span className="text-[11px] font-mono text-cyan-500">
            Linked: {githubLink.repo_full_name} ({githubLink.default_branch}) — informational only
          </span>
        )}
      </div>

      {/* Filter */}
      <div className="flex flex-wrap items-center gap-2">
        <input
          type="text"
          value={filterText}
          onChange={(e) => setFilterText(e.target.value)}
          placeholder="Search Requirement Traceability Matrix..."
          className="flex-1 min-w-[220px] rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-navy-950 px-3 py-1.5 text-xs"
        />
        <input
          type="text"
          value={accName}
          onChange={(e) => setAccName(e.target.value)}
          placeholder="Client Reviewer Name"
          className="w-48 rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-navy-950 px-3 py-1.5 text-xs"
        />
      </div>

      {/* Traceability Rows */}
      <div className="space-y-3">
        {visibleRows.map((row) => (
          <div key={row.requirement_id} className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-navy-900 p-4 space-y-3 text-xs">
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 dark:border-slate-800 pb-2.5">
              <div>
                <div className="font-bold text-sm">{row.title}</div>
                <div className="font-mono text-[11px] text-slate-500">
                  Quote: "{row.evidence_quote}" · Version: {row.brief_version_label}
                </div>
              </div>
              <div className="flex flex-wrap gap-1.5 font-mono text-[10px]">
                <span className="px-2 py-0.5 rounded bg-cyan-500/15 text-cyan-600 dark:text-cyan-300">
                  {row.verification_status}
                </span>
                <span className="px-2 py-0.5 rounded bg-emerald-500/15 text-emerald-600 dark:text-emerald-300">
                  {row.client_acceptance_status}
                </span>
              </div>
            </div>

            {/* Tasks & Acceptance Criteria */}
            <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
              <div className="space-y-1.5">
                <div className="font-semibold text-slate-500 uppercase text-[10px]">Development Tasks ({row.tasks.length})</div>
                {row.tasks.map((t) => (
                  <div key={t.id} className="rounded-lg border border-slate-200 dark:border-slate-800 p-2 flex items-center justify-between gap-2">
                    <span className="truncate font-medium">{t.title}</span>
                    <div className="flex items-center gap-1 shrink-0">
                      <select
                        value={t.completion_status}
                        onChange={(e) => onUpdateTaskStatus(t.id, e.target.value, 'approved')}
                        aria-label="Task completion status"
                        className="rounded border border-slate-300 dark:border-slate-700 bg-white dark:bg-navy-950 px-1.5 py-0.5 text-[11px]"
                      >
                        <option value="todo">todo</option>
                        <option value="in_progress">in_progress</option>
                        <option value="done">done</option>
                        <option value="blocked">blocked</option>
                      </select>
                    </div>
                  </div>
                ))}
              </div>

              <div className="space-y-1.5">
                <div className="font-semibold text-slate-500 uppercase text-[10px]">Acceptance Criteria ({row.acceptance_criteria.length})</div>
                {row.acceptance_criteria.map((ac) => (
                  <div key={ac.id} className="rounded-lg border border-slate-200 dark:border-slate-800 p-2 space-y-1">
                    <div className="text-[11px]">
                      <strong>Given</strong> {ac.given_clause}, <strong>When</strong> {ac.when_clause}, <strong>Then</strong> {ac.then_clause}
                    </div>
                    <div className="flex items-center justify-between text-[10px] font-mono">
                      <span>{ac.criteria_source} · {ac.approval_status}</span>
                      {ac.approval_status === 'pending_review' && (
                        <button
                          type="button"
                          disabled={busy}
                          onClick={() => onReviewCriterion(ac.id, 'client_approved', 'met')}
                          className="text-emerald-500 hover:underline font-semibold"
                        >
                          Approve Criterion
                        </button>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            </div>

            {/* Test Cases */}
            <div className="space-y-1.5">
              <div className="font-semibold text-slate-500 uppercase text-[10px]">Test Cases ({row.test_cases.length})</div>
              {row.test_cases.map((tc) => (
                <div key={tc.id} className="rounded-lg border border-slate-200 dark:border-slate-800 p-2.5 flex flex-col lg:flex-row lg:items-center justify-between gap-2">
                  <div>
                    <div className="font-semibold">
                      [{tc.category}] {tc.title}{' '}
                      <span
                        className={`font-mono text-[10px] px-1.5 py-0.5 rounded ml-1 ${
                          tc.execution_status === 'Passed'
                            ? 'bg-emerald-500/15 text-emerald-500'
                            : tc.execution_status === 'Failed'
                            ? 'bg-red-500/15 text-red-500'
                            : 'bg-slate-200 dark:bg-slate-800'
                        }`}
                      >
                        {tc.execution_status}
                      </span>
                    </div>
                    {tc.actual_result && <div className="text-[11px] font-mono text-slate-500 mt-0.5">Actual: {tc.actual_result}</div>}
                  </div>
                  <div className="flex flex-wrap items-center gap-1.5">
                    <input
                      type="text"
                      value={testResultsInput[tc.id] || ''}
                      onChange={(e) => setTestResultsInput((p) => ({ ...p, [tc.id]: e.target.value }))}
                      placeholder="Observed test output..."
                      className="rounded border border-slate-300 dark:border-slate-700 bg-white dark:bg-navy-950 px-2 py-1 text-[11px] w-44"
                    />
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() =>
                        onExecuteTest(tc.id, 'Passed', testResultsInput[tc.id] || 'Verified HTTP 200 & expected state', 'automated_verification')
                      }
                      className="inline-flex items-center gap-1 px-2 py-1 rounded bg-emerald-600 text-white text-[11px] font-semibold"
                    >
                      <PlayCircle className="w-3 h-3" /> Mark Passed
                    </button>
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() =>
                        onExecuteTest(tc.id, 'Failed', testResultsInput[tc.id] || 'Assertion mismatch observed', 'manual_verification')
                      }
                      className="px-2 py-1 rounded border border-red-500/40 text-red-500 text-[11px]"
                    >
                      Mark Failed
                    </button>
                  </div>
                </div>
              ))}
            </div>

            {/* Attach Evidence & Client Delivery Acceptance */}
            <div className="grid grid-cols-1 md:grid-cols-2 gap-3 pt-2 border-t border-slate-100 dark:border-slate-800">
              <div className="flex flex-wrap items-center gap-1.5">
                <FileCheck2 className="w-4 h-4 text-cyan-500" />
                <input
                  type="text"
                  value={evTitleByReq[row.requirement_id] || ''}
                  onChange={(e) => setEvTitleByReq((p) => ({ ...p, [row.requirement_id]: e.target.value }))}
                  placeholder="Evidence title (e.g., CI Playwright Report)"
                  className="flex-1 min-w-[140px] rounded border border-slate-300 dark:border-slate-700 bg-white dark:bg-navy-950 px-2 py-1 text-[11px]"
                />
                <input
                  type="text"
                  value={evRefByReq[row.requirement_id] || ''}
                  onChange={(e) => setEvRefByReq((p) => ({ ...p, [row.requirement_id]: e.target.value }))}
                  placeholder="URL / Build ID"
                  className="w-32 rounded border border-slate-300 dark:border-slate-700 bg-white dark:bg-navy-950 px-2 py-1 text-[11px]"
                />
                <button
                  type="button"
                  disabled={busy}
                  onClick={() =>
                    onAddEvidence(
                      row.requirement_id,
                      evTitleByReq[row.requirement_id] || 'Automated Test Execution Report',
                      evRefByReq[row.requirement_id] || 'ci-run://verified',
                      'automated_test_report'
                    )
                  }
                  className="inline-flex items-center gap-1 px-2.5 py-1 rounded bg-cyan-600 text-white text-[11px] font-semibold"
                >
                  <Plus className="w-3 h-3" /> Attach Proof ({row.delivery_evidence.length})
                </button>
              </div>

              <div className="flex flex-wrap items-center justify-end gap-1.5">
                <input
                  type="text"
                  value={accCommentByReq[row.requirement_id] || ''}
                  onChange={(e) => setAccCommentByReq((p) => ({ ...p, [row.requirement_id]: e.target.value }))}
                  placeholder="Delivery review comments..."
                  className="flex-1 min-w-[140px] rounded border border-slate-300 dark:border-slate-700 bg-white dark:bg-navy-950 px-2 py-1 text-[11px]"
                />
                <button
                  type="button"
                  disabled={busy}
                  onClick={() =>
                    onRecordAcceptance(
                      row.requirement_id,
                      'Accepted',
                      accName,
                      accCommentByReq[row.requirement_id] || 'Verified deliverable accepted cleanly.'
                    )
                  }
                  className="inline-flex items-center gap-1 px-2.5 py-1 rounded bg-emerald-600 text-white text-[11px] font-semibold"
                >
                  <CheckCircle2 className="w-3 h-3" /> Accept Delivery
                </button>
                <button
                  type="button"
                  disabled={busy}
                  onClick={() =>
                    onRecordAcceptance(
                      row.requirement_id,
                      'Corrections Requested',
                      accName,
                      accCommentByReq[row.requirement_id] || 'Requesting additional delivery correction / new scope.',
                      true
                    )
                  }
                  className="px-2.5 py-1 rounded border border-amber-500/40 text-amber-600 dark:text-amber-300 text-[11px]"
                >
                  Request Corrections / New Scope
                </button>
              </div>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
};
