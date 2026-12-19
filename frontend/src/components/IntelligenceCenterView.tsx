import React, { useCallback, useEffect, useState } from 'react';
import {
  Activity,
  BrainCircuit,
  CheckCircle2,
  ClipboardCheck,
  Download,
  FileCheck2,
  FolderKanban,
  GitFork,
  Layers,
  Plus,
  RefreshCw,
  Scale,
  ShieldAlert,
} from 'lucide-react';
import {
  IntelligenceOverviewResponse,
  SyncedProjectSummary,
} from '../types';
import { downloadFile } from '../utils/exporters';
import { VersionDiffLedgerView } from './VersionDiffLedgerView';
import { ConflictDnaPanel } from './intelligence/ConflictDnaPanel';
import { FailureLensPanel } from './intelligence/FailureLensPanel';
import { IntentGraphPanel } from './intelligence/IntentGraphPanel';
import { IntentTwinPanel } from './intelligence/IntentTwinPanel';
import { ProofChainPanel } from './intelligence/ProofChainPanel';

const API_BASE = (import.meta.env.VITE_API_BASE_URL || '').replace(/\/$/, '');

async function intelFetch(path: string, init?: RequestInit): Promise<Response> {
  const isForm = init?.body instanceof FormData;
  return fetch(`${API_BASE}${path}`, {
    ...init,
    credentials: 'include',
    headers: isForm
      ? init?.headers
      : { 'Content-Type': 'application/json', ...(init?.headers || {}) },
  });
}

interface IntelligenceCenterViewProps {
  initialRawText?: string;
  onNotify: (msg: string) => void;
}

type IntelTab = 'overview' | 'intentgraph' | 'conflictdna' | 'failurelens' | 'intenttwin' | 'governance' | 'proofchain';

const ECOMMERCE_EXAMPLE =
  'Build an e-commerce website with user authentication, product management, online payments, and delivery tracking, with a fixed budget of ₹50,000 and a deadline of 30 days.';

export const IntelligenceCenterView: React.FC<IntelligenceCenterViewProps> = ({
  initialRawText,
  onNotify,
}) => {
  const [projects, setProjects] = useState<SyncedProjectSummary[]>([]);
  const [selectedProjectId, setSelectedProjectId] = useState<string>('');
  const [overview, setOverview] = useState<IntelligenceOverviewResponse | null>(null);
  const [activeTab, setActiveTab] = useState<IntelTab>('overview');
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Quick Project Creation Form
  const [newProjName, setNewProjName] = useState('E-Commerce Platform MVP');
  const [newClientEmail, setNewClientEmail] = useState('client@retailshop.in');
  const [newRawText, setNewRawText] = useState(initialRawText?.trim() || ECOMMERCE_EXAMPLE);

  useEffect(() => {
    if (initialRawText?.trim()) {
      setNewRawText(initialRawText.trim());
    }
  }, [initialRawText]);

  const loadProjects = useCallback(async () => {
    try {
      await intelFetch('/api/email/providers');
      const res = await intelFetch('/api/projects');
      if (res.ok) {
        const data = await res.json();
        const list: SyncedProjectSummary[] = data.projects || [];
        setProjects(list);
        setSelectedProjectId((prev) => (prev && list.some((p) => p.id === prev) ? prev : list[0]?.id || ''));
      }
    } finally {
      setLoading(false);
    }
  }, []);

  const loadOverview = useCallback(async (pid: string) => {
    if (!pid) {
      setOverview(null);
      return;
    }
    setError(null);
    const res = await intelFetch(`/api/intelligence/projects/${pid}/overview`);
    if (res.ok) {
      setOverview(await res.json());
    } else {
      const d = await res.json().catch(() => ({}));
      setError(d.detail || 'Could not load Intelligence Center overview.');
    }
  }, []);

  useEffect(() => {
    loadProjects();
  }, [loadProjects]);

  useEffect(() => {
    if (selectedProjectId) loadOverview(selectedProjectId);
  }, [selectedProjectId, loadOverview]);

  const runWithReload = async (fn: () => Promise<void>, successMsg?: string) => {
    setBusy(true);
    setError(null);
    try {
      await fn();
      if (selectedProjectId) await loadOverview(selectedProjectId);
      if (successMsg) onNotify(successMsg);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Operation failed.');
    } finally {
      setBusy(false);
    }
  };

  const handleCreateFromAnalysis = async () => {
    if (!newRawText.trim()) return;
    setBusy(true);
    setError(null);
    try {
      const res = await intelFetch('/api/intelligence/projects/from-analysis', {
        method: 'POST',
        body: JSON.stringify({
          name: newProjName.trim() || 'Analyzed Project',
          client_email: newClientEmail.trim(),
          raw_text: newRawText.trim(),
        }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || 'Could not create project workspace.');
      await loadProjects();
      setSelectedProjectId(data.project.id);
      await loadOverview(data.project.id);
      onNotify(`Created Project "${data.project.name}" in Intelligence Center.`);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Project creation failed.');
    } finally {
      setBusy(false);
    }
  };

  const runFullSuiteScan = async () => {
    if (!selectedProjectId) return;
    await runWithReload(async () => {
      await intelFetch(`/api/intelligence/projects/${selectedProjectId}/conflicts/analyze`, { method: 'POST' });
      await intelFetch(`/api/intelligence/projects/${selectedProjectId}/graph/analyze`, { method: 'POST' });
      await intelFetch(`/api/intelligence/projects/${selectedProjectId}/risk/assess`, { method: 'POST' });
      await intelFetch(`/api/intelligence/projects/${selectedProjectId}/twin/snapshot`, { method: 'POST' });
    }, 'Completed IntentGraph, ConflictDNA, FailureLens & IntentTwin scan.');
  };

  const exportIntelligenceMarkdown = () => {
    if (!overview) return;
    const p = overview.project;
    const lines: string[] = [
      `# IntentLock Predictive Intelligence Report — ${p.name}`,
      `- **Project ID:** ${p.id} | **Client:** ${p.client_email || 'Unspecified'} | **Baseline:** ${p.active_baseline_label || `Draft v${p.version}`}`,
      `- **Readiness Score:** ${overview.summary.readiness_score}/100 (${p.readiness_band})`,
      `- **FailureLens Risk Score:** ${overview.summary.risk_score ?? 'Unscanned'}/100 (${overview.summary.risk_band})`,
      '',
      '## 1. IntentGraph Dependency Analytics',
      `- Total Nodes: ${overview.graph.nodes.length} | Edges: ${overview.graph.edges.length} | Circular Dependencies: ${overview.graph.analytics.has_circular_dependency ? 'YES' : 'None'}`,
      ...overview.graph.analytics.critical_prerequisites.slice(0, 8).map(
        (cp) => `  - **${cp.label}** (${cp.verification_status}) — ${cp.dependent_count} dependent requirement(s)`
      ),
      '',
      '## 2. ConflictDNA Cross-Document Conflicts',
      ...(overview.cross_conflicts.length === 0
        ? ['- No cross-document conflicts flagged.']
        : overview.cross_conflicts.map(
            (c) => `- **[${c.conflict_category} · ${c.resolution_status}]** "${c.source_a_quote}" vs "${c.source_b_quote}"`
          )),
      '',
      '## 3. IntentTwin Scenarios',
      ...(overview.scenarios.length === 0
        ? ['- No simulations saved yet.']
        : overview.scenarios.map(
            (s) =>
              `- **${s.name}**: ${s.results.total_effort_hours}h effort · ${s.results.expected_duration_days} days · Simulated Risk ${s.results.simulated_risk_score}/100`
          )),
      '',
      '## 4. ProofChain Coverage Metrics',
      ...overview.proofchain.metrics.map((m) => `- **${m.metric}:** ${m.display} _(${m.method})_`),
    ];
    downloadFile(`intentlock-intelligence-${p.id}.md`, lines.join('\n'), 'text/markdown');
    onNotify('Downloaded Predictive Intelligence Markdown report.');
  };

  return (
    <div className="max-w-[1440px] mx-auto px-4 sm:px-6 py-5 space-y-5">
      {/* Header Banner */}
      <div className="rounded-2xl border border-indigo-500/30 bg-gradient-to-r from-navy-900 via-indigo-950 to-slate-900 text-white p-5 flex flex-col lg:flex-row lg:items-center justify-between gap-4">
        <div>
          <div className="inline-flex items-center gap-2 text-[11px] font-mono uppercase tracking-wider text-cyan-300">
            <BrainCircuit className="w-4 h-4" />
            IntentLock Predictive Requirement Intelligence
          </div>
          <h1 className="text-xl font-black mt-1">Unified Intelligence Center</h1>
          <p className="text-xs text-indigo-200/85 mt-0.5">
            AI proposes. Evidence verifies. Intelligence anticipates. Humans approve. Delivery proves.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          {projects.length > 0 && (
            <div className="flex items-center gap-2">
              <FolderKanban className="w-4 h-4 text-cyan-300" />
              <select
                value={selectedProjectId}
                onChange={(e) => setSelectedProjectId(e.target.value)}
                aria-label="Select Project for Intelligence Center"
                className="rounded-xl border border-indigo-400/40 bg-slate-900/90 text-white px-3 py-1.5 text-xs"
              >
                {projects.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.name} (Readiness {p.readiness_score}/100 · v{p.version})
                  </option>
                ))}
              </select>
            </div>
          )}
          {selectedProjectId && (
            <button
              type="button"
              disabled={busy}
              onClick={runFullSuiteScan}
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl text-xs font-bold bg-cyan-500 hover:bg-cyan-400 text-slate-950 disabled:opacity-50"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${busy ? 'animate-spin' : ''}`} />
              Run Full Predictive Scan
            </button>
          )}
          {overview && (
            <button
              type="button"
              onClick={exportIntelligenceMarkdown}
              className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl text-xs font-semibold border border-indigo-400/40 bg-slate-900/70 hover:bg-slate-800 text-white"
            >
              <Download className="w-3.5 h-3.5 text-cyan-300" />
              Export Report (.md)
            </button>
          )}
        </div>
      </div>

      {error && (
        <div className="rounded-xl border border-red-500/40 bg-red-500/10 px-4 py-3 text-xs text-red-600 dark:text-red-300">
          {error}
        </div>
      )}

      {/* Quick Create / Import Project Workspace */}
      <details
        open={projects.length === 0}
        className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-navy-900 p-4 text-xs"
      >
        <summary className="font-bold cursor-pointer flex items-center gap-2">
          <Plus className="w-4 h-4 text-cyan-500" />
          Analyze &amp; Save New Project Brief into Intelligence Center (or select synced project above)
        </summary>
        <div className="mt-3 space-y-2.5">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
            <input
              type="text"
              value={newProjName}
              onChange={(e) => setNewProjName(e.target.value)}
              placeholder="Project Name"
              className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-navy-950 px-3 py-1.5"
            />
            <input
              type="email"
              value={newClientEmail}
              onChange={(e) => setNewClientEmail(e.target.value)}
              placeholder="Client Email"
              className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-navy-950 px-3 py-1.5"
            />
          </div>
          <textarea
            rows={2}
            value={newRawText}
            onChange={(e) => setNewRawText(e.target.value)}
            className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-navy-950 px-3 py-2"
          />
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              disabled={busy}
              onClick={handleCreateFromAnalysis}
              className="px-4 py-1.5 rounded-lg bg-cyan-600 hover:bg-cyan-500 text-white font-semibold"
            >
              Create Project &amp; Analyze Evidence
            </button>
            <button
              type="button"
              onClick={() => {
                setNewProjName('E-Commerce Website (₹50k / 30d)');
                setNewRawText(ECOMMERCE_EXAMPLE);
              }}
              className="px-3 py-1.5 rounded-lg border border-slate-300 dark:border-slate-700"
            >
              Load ₹50,000 E-Commerce Demo
            </button>
          </div>
        </div>
      </details>

      {loading || !overview ? (
        <div className="rounded-2xl border border-dashed border-slate-300 dark:border-slate-700 p-10 text-center text-xs text-slate-500">
          {loading ? 'Loading Intelligence Center...' : 'Create or select a project above to inspect IntentGraph, ConflictDNA, FailureLens, IntentTwin, and ProofChain.'}
        </div>
      ) : (
        <>
          {/* 6-Stage End-to-End Guided Workflow Stepper */}
          <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white/80 dark:bg-navy-900/80 px-4 py-3 text-[11px]">
            <div className="text-[10px] font-mono uppercase tracking-wider text-slate-500 mb-2">
              End-to-End Predictive Governance Workflow (Click any step)
            </div>
            <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-2">
              {[
                { label: '1. Verified Brief', done: overview.summary.verified_requirements > 0, tab: 'overview' as IntelTab },
                { label: '2. IntentGraph', done: overview.graph.nodes.length > 0, tab: 'intentgraph' as IntelTab },
                { label: '3. ConflictDNA', done: overview.documents.length > 0, tab: 'conflictdna' as IntelTab },
                { label: '4. Risk & Twin', done: overview.risk !== null && overview.scenarios.length > 0, tab: 'failurelens' as IntelTab },
                { label: '5. Client Sign-Off', done: Boolean(overview.project.active_baseline_label), tab: 'governance' as IntelTab },
                { label: '6. ProofChain', done: overview.proofchain.matrix.length > 0, tab: 'proofchain' as IntelTab },
              ].map((st) => (
                <button
                  key={st.label}
                  type="button"
                  onClick={() => setActiveTab(st.tab)}
                  className={`flex items-center gap-1.5 rounded-xl border px-2.5 py-1.5 font-semibold text-left transition ${
                    activeTab === st.tab
                      ? 'border-cyan-500 bg-cyan-500/15 text-cyan-700 dark:text-cyan-300'
                      : st.done
                      ? 'border-emerald-500/35 bg-emerald-500/10 text-emerald-700 dark:text-emerald-300'
                      : 'border-slate-200 dark:border-slate-800 text-slate-600 dark:text-slate-400 hover:border-cyan-500/40'
                  }`}
                >
                  <CheckCircle2 className={`w-3.5 h-3.5 shrink-0 ${st.done ? 'text-emerald-500' : 'text-slate-400'}`} />
                  <span className="truncate">{st.label}</span>
                </button>
              ))}
            </div>
          </div>

          {/* Module Navigation Bar */}
          <div className="flex flex-wrap gap-2">
            {[
              { id: 'overview', label: 'Intelligence Overview', icon: <Activity className="w-3.5 h-3.5" /> },
              { id: 'intentgraph', label: `IntentGraph (${overview.graph.nodes.length})`, icon: <GitFork className="w-3.5 h-3.5" /> },
              { id: 'conflictdna', label: `ConflictDNA (${overview.cross_conflicts.length})`, icon: <Scale className="w-3.5 h-3.5" /> },
              { id: 'failurelens', label: `FailureLens (${overview.summary.risk_score ?? '—'})`, icon: <ShieldAlert className="w-3.5 h-3.5" /> },
              { id: 'intenttwin', label: `IntentTwin (${overview.scenarios.length})`, icon: <Layers className="w-3.5 h-3.5" /> },
              { id: 'governance', label: `Client Portal & Diffs (${(overview.project.brief_versions || []).length})`, icon: <FileCheck2 className="w-3.5 h-3.5" /> },
              { id: 'proofchain', label: `ProofChain (${overview.proofchain.matrix.length})`, icon: <ClipboardCheck className="w-3.5 h-3.5" /> },
            ].map((tab) => (
              <button
                key={tab.id}
                type="button"
                onClick={() => setActiveTab(tab.id as IntelTab)}
                className={`inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl text-xs font-semibold transition ${
                  activeTab === tab.id
                    ? 'bg-cyan-600 text-white shadow-sm'
                    : 'bg-white dark:bg-navy-900 border border-slate-200 dark:border-slate-800 hover:border-cyan-500/50'
                }`}
              >
                {tab.icon}
                {tab.label}
              </button>
            ))}
          </div>

          {/* Unified Overview Dashboard */}
          {activeTab === 'overview' && (
            <div className="space-y-4">
              <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-3 text-xs">
                <StatCard label="Verified Requirements" value={String(overview.summary.verified_requirements)} accent="text-emerald-500" />
                <StatCard label="Missing Prerequisites" value={String(overview.summary.missing_dependencies)} accent="text-cyan-500" />
                <StatCard label="Blocking Items" value={String(overview.summary.blocking_prerequisites)} accent="text-amber-500" />
                <StatCard label="Contradictions" value={String(overview.summary.detected_contradictions)} accent="text-red-500" />
                <StatCard label="FailureLens Risk" value={overview.summary.risk_score != null ? `${overview.summary.risk_score}/100` : 'Unscanned'} sub={overview.summary.risk_band} accent="text-rose-500" />
                <StatCard label="Readiness Score" value={`${overview.summary.readiness_score}/100`} sub="Completeness only" accent="text-indigo-500" />
                <StatCard label="Saved Simulations" value={String(overview.summary.saved_scenarios)} />
                <StatCard label="Uploaded Documents" value={String(overview.summary.documents_count)} />
                <StatCard label="Pending Change Req" value={String(overview.summary.pending_approvals)} />
                <StatCard
                  label="Evidence Delivery"
                  value={overview.summary.delivery_coverage.find((m) => m.metric.includes('Evidence-Backed'))?.display || 'N/A'}
                  accent="text-emerald-500"
                />
              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-xs">
                <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-navy-900 p-4 space-y-2">
                  <div className="font-bold">Top FailureLens Risks &amp; IntentGraph Blockers</div>
                  {(overview.risk?.top_factors || []).length === 0 ? (
                    <p className="text-slate-500">Click <strong>Run Full Predictive Scan</strong> above to analyze dependencies, cross-document conflicts, risk score, and digital twin baseline.</p>
                  ) : (
                    <ul className="list-disc pl-5 space-y-1 text-slate-600 dark:text-slate-300">
                      {(overview.risk?.top_factors || []).map((tf, i) => (
                        <li key={i}>{tf}</li>
                      ))}
                    </ul>
                  )}
                </div>
                <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-navy-900 p-4 space-y-2">
                  <div className="font-bold">ProofChain Coverage Breakdown</div>
                  {overview.proofchain.metrics.slice(0, 4).map((m) => (
                    <div key={m.metric} className="flex justify-between font-mono text-[11px] border-b border-slate-100 dark:border-slate-800 pb-1">
                      <span className="text-slate-500">{m.metric}</span>
                      <span className="font-bold text-emerald-500">{m.display}</span>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          )}

          {activeTab === 'intentgraph' && (
            <IntentGraphPanel
              nodes={overview.graph.nodes}
              edges={overview.graph.edges}
              analytics={overview.graph.analytics}
              busy={busy}
              onAnalyzeGraph={() =>
                runWithReload(async () => {
                  const res = await intelFetch(`/api/intelligence/projects/${selectedProjectId}/graph/analyze`, { method: 'POST' });
                  if (!res.ok) throw new Error('IntentGraph scan failed.');
                }, 'IntentGraph dependency intelligence updated.')
              }
              onReviewEdge={(edgeId, decision, createQ, qText, slot) =>
                runWithReload(async () => {
                  const res = await intelFetch(
                    `/api/intelligence/projects/${selectedProjectId}/graph/edges/${edgeId}/review`,
                    {
                      method: 'POST',
                      body: JSON.stringify({
                        decision,
                        create_question: Boolean(createQ),
                        question_text: qText || '',
                        linked_slot: slot || 'functional_requirements',
                      }),
                    }
                  );
                  if (!res.ok) throw new Error('Edge review failed.');
                }, createQ ? 'Converted dependency into clarification question.' : `Dependency marked ${decision}.`)
              }
            />
          )}

          {activeTab === 'conflictdna' && (
            <ConflictDnaPanel
              documents={overview.documents}
              conflicts={overview.cross_conflicts}
              busy={busy}
              onUploadFile={(file, docTitle, dType) =>
                runWithReload(async () => {
                  const fd = new FormData();
                  fd.append('file', file);
                  fd.append('title', docTitle);
                  fd.append('doc_type', dType);
                  const res = await intelFetch(`/api/intelligence/projects/${selectedProjectId}/documents/upload`, {
                    method: 'POST',
                    body: fd,
                  });
                  if (!res.ok) {
                    const err = await res.json().catch(() => ({}));
                    throw new Error(err.detail || 'Document upload failed.');
                  }
                }, `Document '${file.name}' processed cleanly.`)
              }
              onAddTextDoc={(docTitle, dType, content) =>
                runWithReload(async () => {
                  const res = await intelFetch(`/api/intelligence/projects/${selectedProjectId}/documents/text`, {
                    method: 'POST',
                    body: JSON.stringify({ title: docTitle, doc_type: dType, content_text: content }),
                  });
                  if (!res.ok) throw new Error('Adding document text failed.');
                }, 'Document added to ConflictDNA evidence corpus.')
              }
              onScanConflicts={() =>
                runWithReload(async () => {
                  const res = await intelFetch(`/api/intelligence/projects/${selectedProjectId}/conflicts/analyze`, { method: 'POST' });
                  if (!res.ok) throw new Error('ConflictDNA scan failed.');
                }, 'Cross-document conflict analysis completed.')
              }
              onResolveConflict={(cid, statusVal, note, supSrc, createScr) =>
                runWithReload(async () => {
                  const res = await intelFetch(`/api/intelligence/projects/${selectedProjectId}/conflicts/${cid}/resolve`, {
                    method: 'POST',
                    body: JSON.stringify({
                      resolution_status: statusVal,
                      note,
                      superseded_source: supSrc || '',
                      create_change_request: Boolean(createScr),
                    }),
                  });
                  if (!res.ok) throw new Error('Conflict resolution failed.');
                }, createScr ? 'Conflict routed to Draft Scope Change Request.' : `Conflict updated (${statusVal}).`)
              }
            />
          )}

          {activeTab === 'failurelens' && (
            <FailureLensPanel
              risk={overview.risk}
              readinessScore={overview.summary.readiness_score}
              history={overview.risk_history}
              busy={busy}
              onRunAssessment={() =>
                runWithReload(async () => {
                  const res = await intelFetch(`/api/intelligence/projects/${selectedProjectId}/risk/assess`, { method: 'POST' });
                  if (!res.ok) throw new Error('Risk assessment failed.');
                }, 'FailureLens pre-development risk assessment saved.')
              }
              onUpdateFactor={(fid, rStatus, note, evRef) =>
                runWithReload(async () => {
                  const res = await intelFetch(`/api/intelligence/projects/${selectedProjectId}/risk/factors/${fid}`, {
                    method: 'POST',
                    body: JSON.stringify({
                      resolution_status: rStatus,
                      mitigation_note: note,
                      evidence_ref: evRef,
                      residual_risk_accepted: rStatus === 'residual_accepted',
                    }),
                  });
                  if (!res.ok) {
                    const d = await res.json().catch(() => ({}));
                    throw new Error(d.detail || 'Risk update failed.');
                  }
                }, `Risk factor marked ${rStatus}.`)
              }
            />
          )}

          {activeTab === 'intenttwin' && (
            <IntentTwinPanel
              project={overview.project}
              scenarios={overview.scenarios}
              busy={busy}
              onCreateSnapshot={() =>
                runWithReload(async () => {
                  const res = await intelFetch(`/api/intelligence/projects/${selectedProjectId}/twin/snapshot`, { method: 'POST' });
                  if (!res.ok) throw new Error('Digital Twin snapshot failed.');
                }, 'Digital Twin baseline initialized.')
              }
              onSaveScenario={(scName, params) =>
                runWithReload(async () => {
                  const res = await intelFetch(`/api/intelligence/projects/${selectedProjectId}/twin/scenarios`, {
                    method: 'POST',
                    body: JSON.stringify({ name: scName, parameters: params }),
                  });
                  if (!res.ok) throw new Error('Scenario simulation failed.');
                }, `Simulated scenario '${scName}'.`)
              }
              onConvertToScr={(sid, title) =>
                runWithReload(async () => {
                  const res = await intelFetch(`/api/intelligence/projects/${selectedProjectId}/twin/scenarios/${sid}/convert-to-scr`, {
                    method: 'POST',
                    body: JSON.stringify({ title: title || '' }),
                  });
                  if (!res.ok) throw new Error('Scenario promotion failed.');
                }, 'Converted What-If scenario into Draft Scope Change Request.')
              }
            />
          )}

          {activeTab === 'governance' && (
            <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-navy-900 p-5">
              <VersionDiffLedgerView
                project={overview.project}
                onRefreshProject={async () => {
                  await loadOverview(selectedProjectId);
                  await loadProjects();
                }}
                onNotify={onNotify}
              />
            </div>
          )}

          {activeTab === 'proofchain' && (
            <ProofChainPanel
              matrix={overview.proofchain.matrix}
              metrics={overview.proofchain.metrics}
              githubLink={overview.proofchain.github_link}
              busy={busy}
              onGenerateArtifacts={() =>
                runWithReload(async () => {
                  const res = await intelFetch(`/api/intelligence/projects/${selectedProjectId}/proofchain/generate`, { method: 'POST' });
                  if (!res.ok) throw new Error('ProofChain generation failed.');
                }, 'Generated proposed tasks, criteria, and Not-Executed test cases.')
              }
              onUpdateTaskStatus={(tid, comp, appr) =>
                runWithReload(async () => {
                  const res = await intelFetch(`/api/intelligence/projects/${selectedProjectId}/proofchain/tasks/${tid}`, {
                    method: 'POST',
                    body: JSON.stringify({ completion_status: comp, approval_status: appr }),
                  });
                  if (!res.ok) throw new Error('Task update failed.');
                })
              }
              onReviewCriterion={(cid, appr, met) =>
                runWithReload(async () => {
                  const res = await intelFetch(`/api/intelligence/projects/${selectedProjectId}/proofchain/criteria/${cid}`, {
                    method: 'POST',
                    body: JSON.stringify({ approval_status: appr, met_status: met }),
                  });
                  if (!res.ok) throw new Error('Criterion update failed.');
                }, 'Acceptance criterion approved.')
              }
              onExecuteTest={(tid, exStat, actRes, verMode) =>
                runWithReload(async () => {
                  const res = await intelFetch(`/api/intelligence/projects/${selectedProjectId}/proofchain/tests/${tid}/execute`, {
                    method: 'POST',
                    body: JSON.stringify({
                      execution_status: exStat,
                      actual_result: actRes,
                      evidence_verification: verMode,
                    }),
                  });
                  if (!res.ok) throw new Error('Test execution record failed.');
                }, `Test case recorded as ${exStat}.`)
              }
              onAddEvidence={(rid, eTitle, refUrl, kind) =>
                runWithReload(async () => {
                  const res = await intelFetch(`/api/intelligence/projects/${selectedProjectId}/proofchain/evidence`, {
                    method: 'POST',
                    body: JSON.stringify({
                      requirement_id: rid,
                      title: eTitle,
                      artifact_ref: refUrl,
                      evidence_kind: kind,
                      verification_mode: 'automated_verification',
                    }),
                  });
                  if (!res.ok) throw new Error('Adding delivery evidence failed.');
                }, 'Delivery evidence attached.')
              }
              onRecordAcceptance={(rid, dec, rName, cmts, newScope) =>
                runWithReload(async () => {
                  const res = await intelFetch(`/api/intelligence/projects/${selectedProjectId}/proofchain/accept`, {
                    method: 'POST',
                    body: JSON.stringify({
                      requirement_id: rid,
                      decision: dec,
                      reviewer_name: rName,
                      comments: cmts,
                      introduces_new_scope: Boolean(newScope),
                      new_scope_description: cmts,
                    }),
                  });
                  if (!res.ok) {
                    const d = await res.json().catch(() => ({}));
                    throw new Error(d.detail || 'Delivery acceptance failed.');
                  }
                }, `Delivery decision '${dec}' recorded cleanly.`)
              }
              onLinkGithub={(repoFullName) =>
                runWithReload(async () => {
                  const res = await intelFetch(`/api/intelligence/projects/${selectedProjectId}/proofchain/github`, {
                    method: 'POST',
                    body: JSON.stringify({ repo_full_name: repoFullName, verify_live: false }),
                  });
                  if (!res.ok) throw new Error('GitHub repo link failed.');
                }, `Linked GitHub repository ${repoFullName}.`)
              }
            />
          )}
        </>
      )}
    </div>
  );
};

const StatCard: React.FC<{ label: string; value: string; sub?: string; accent?: string }> = ({
  label,
  value,
  sub,
  accent,
}) => (
  <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-navy-900 p-3">
    <div className="text-[10px] font-mono uppercase text-slate-500">{label}</div>
    <div className={`text-lg font-black font-mono mt-0.5 ${accent || ''}`}>{value}</div>
    {sub && <div className="text-[10px] text-slate-400">{sub}</div>}
  </div>
);
