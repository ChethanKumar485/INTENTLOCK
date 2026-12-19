import React, { useCallback, useEffect, useState } from 'react';
import {
  Activity,
  AlertTriangle,
  CheckCircle2,
  Copy,
  Download,
  ExternalLink,
  FileCheck2,
  GitCompare,
  Link2,
  Lock,
  Plus,
  RefreshCw,
  ShieldAlert,
  Trash2,
} from 'lucide-react';
import {
  ClientPortalLinkSummary,
  DiffItem,
  ImpactAnalysis,
  ReadinessHistoryEntry,
  ReconciliationRecord,
  ScopeChangeRequest,
  SyncedProjectDetail,
} from '../types';
import { downloadFile } from '../utils/exporters';

const API_BASE = (import.meta.env.VITE_API_BASE_URL || '').replace(/\/$/, '');

interface VersionDiffLedgerViewProps {
  project: SyncedProjectDetail;
  onRefreshProject: () => Promise<void>;
  onNotify: (msg: string) => void;
}

const DIFF_STYLE: Record<string, string> = {
  green: 'border-emerald-500/40 bg-emerald-500/10 text-emerald-700 dark:text-emerald-200',
  red: 'border-red-500/40 bg-red-500/10 text-red-700 dark:text-red-200',
  amber: 'border-amber-500/40 bg-amber-500/10 text-amber-700 dark:text-amber-200',
  blue: 'border-sky-500/30 bg-sky-500/5 text-sky-700 dark:text-sky-200',
};

const BADGE_STYLE: Record<string, string> = {
  ADDED: 'bg-emerald-600 text-white',
  REMOVED: 'bg-red-600 text-white',
  MODIFIED: 'bg-amber-600 text-white',
  UNCHANGED: 'bg-sky-600 text-white',
};

export const VersionDiffLedgerView: React.FC<VersionDiffLedgerViewProps> = ({
  project,
  onRefreshProject,
  onNotify,
}) => {
  const [subTab, setSubTab] = useState<'portal' | 'diff' | 'changes' | 'reconciliation'>('portal');
  const [links, setLinks] = useState<ClientPortalLinkSummary[]>([]);
  const [latestCreatedUrl, setLatestCreatedUrl] = useState('');
  const [clientEmail, setClientEmail] = useState(project.client_email || '');
  const [clientName, setClientName] = useState(project.client_name || '');
  const [requireOtp, setRequireOtp] = useState(false);

  const [fromVer, setFromVer] = useState('');
  const [toVer, setToVer] = useState('current_draft');
  const [diffItems, setDiffItems] = useState<DiffItem[]>([]);
  const [diffCounts, setDiffCounts] = useState<Record<string, number>>({});
  const [impact, setImpact] = useState<ImpactAnalysis | null>(null);

  const [changeRequests, setChangeRequests] = useState<ScopeChangeRequest[]>(project.change_requests || []);
  const [scrTitle, setScrTitle] = useState('');
  const [scrDesc, setScrDesc] = useState('');

  const [reconciliation, setReconciliation] = useState<ReconciliationRecord[]>([]);
  const [readinessHist, setReadinessHist] = useState<ReadinessHistoryEntry[]>(project.readiness_history || []);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadPortalLinks = useCallback(async () => {
    const res = await fetch(`${API_BASE}/api/projects/${project.id}/portal-links`, { credentials: 'include' });
    if (res.ok) {
      const data = await res.json();
      setLinks(data.links || []);
    }
  }, [project.id]);

  const loadDiff = useCallback(async () => {
    const params = new URLSearchParams({ from_version: fromVer, to_version: toVer });
    const res = await fetch(`${API_BASE}/api/projects/${project.id}/diff?${params.toString()}`, {
      credentials: 'include',
    });
    if (res.ok) {
      const data = await res.json();
      setDiffItems(data.diff?.items || []);
      setDiffCounts(data.diff?.counts || {});
      setImpact(data.impact_analysis || null);
    }
  }, [project.id, fromVer, toVer]);

  const loadChanges = useCallback(async () => {
    const res = await fetch(`${API_BASE}/api/projects/${project.id}/change-requests`, { credentials: 'include' });
    if (res.ok) {
      const data = await res.json();
      setChangeRequests(data.change_requests || []);
    }
  }, [project.id]);

  const loadReconciliation = useCallback(async () => {
    const res = await fetch(`${API_BASE}/api/projects/${project.id}/reconciliation`, { credentials: 'include' });
    if (res.ok) {
      const data = await res.json();
      setReconciliation(data.records || []);
      setReadinessHist(data.readiness_history || []);
    }
  }, [project.id]);

  useEffect(() => {
    setClientEmail(project.client_email || '');
    setClientName(project.client_name || '');
    loadPortalLinks();
    loadDiff();
    loadChanges();
    loadReconciliation();
  }, [project.id, project.client_email, project.client_name, loadPortalLinks, loadDiff, loadChanges, loadReconciliation]);

  const handleGeneratePortalLink = async () => {
    if (!clientEmail.trim()) {
      setError('Client email address is required to generate a scoped portal link.');
      return;
    }
    setBusy(true);
    setError(null);
    try {
      const res = await fetch(`${API_BASE}/api/projects/${project.id}/portal-links`, {
        method: 'POST',
        credentials: 'include',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          client_email: clientEmail.trim(),
          client_name: clientName.trim(),
          target_version_label: project.active_baseline_label || 'draft',
          expires_in_hours: 168,
          require_otp: requireOtp,
        }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || 'Could not create portal link.');
      const url = `${window.location.origin}/?portal=${data.portal_token}`;
      setLatestCreatedUrl(url);
      await loadPortalLinks();
      onNotify('Scoped Client Sign-Off Portal link created.');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to create portal link.');
    } finally {
      setBusy(false);
    }
  };

  const handleRevokeLink = async (tokenId: string) => {
    setBusy(true);
    try {
      const res = await fetch(`${API_BASE}/api/projects/${project.id}/portal-links/${tokenId}/revoke`, {
        method: 'POST',
        credentials: 'include',
      });
      if (res.ok) {
        await loadPortalLinks();
        onNotify('Client portal link revoked.');
      }
    } finally {
      setBusy(false);
    }
  };

  const handleCreateChangeRequest = async () => {
    if (!scrTitle.trim()) {
      setError('Enter a title for the Scope Change Request.');
      return;
    }
    setBusy(true);
    setError(null);
    try {
      const res = await fetch(`${API_BASE}/api/projects/${project.id}/change-requests`, {
        method: 'POST',
        credentials: 'include',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          title: scrTitle.trim(),
          description: scrDesc.trim() || 'Proposed update compared against previous baseline.',
          base_version_label: project.active_baseline_label || '',
          source_type: 'manual',
        }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || 'Could not create change request.');
      setScrTitle('');
      setScrDesc('');
      await loadChanges();
      onNotify('Draft Scope Change Request created with diff & impact analysis.');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Create SCR failed.');
    } finally {
      setBusy(false);
    }
  };

  const handleTransitionScr = async (scrId: string, nextStatus: ScopeChangeRequest['lifecycle_status']) => {
    setBusy(true);
    setError(null);
    try {
      const res = await fetch(
        `${API_BASE}/api/projects/${project.id}/change-requests/${scrId}/transition`,
        {
          method: 'POST',
          credentials: 'include',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ next_status: nextStatus, bump: 'minor' }),
        }
      );
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || 'Transition failed.');
      await loadChanges();
      await onRefreshProject();
      onNotify(`Change request moved to "${nextStatus}".`);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Transition failed.');
    } finally {
      setBusy(false);
    }
  };

  const handleExportScr = async (scrId: string) => {
    const res = await fetch(`${API_BASE}/api/projects/${project.id}/change-requests/${scrId}/export`, {
      credentials: 'include',
    });
    if (res.ok) {
      const data = await res.json();
      downloadFile(data.filename, data.markdown, 'text/markdown');
      onNotify('Scope change report exported (.md).');
    }
  };

  const versions = project.brief_versions || [];

  return (
    <div className="space-y-4 pt-3 border-t border-slate-200 dark:border-slate-800">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap gap-1.5">
          {[
            { id: 'portal', label: 'Client Sign-Off Portal & Baselines' },
            { id: 'diff', label: 'Scope Diff & Impact' },
            { id: 'changes', label: `Change Requests (${changeRequests.length})` },
            { id: 'reconciliation', label: 'Evidence Reconciliation & Readiness' },
          ].map((t) => (
            <button
              key={t.id}
              type="button"
              onClick={() => setSubTab(t.id as typeof subTab)}
              className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition ${
                subTab === t.id
                  ? 'bg-cyan-600 text-white'
                  : 'border border-slate-300 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800'
              }`}
            >
              {t.label}
            </button>
          ))}
        </div>
        {project.active_baseline_label && (
          <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg text-[11px] font-mono bg-emerald-500/15 text-emerald-600 dark:text-emerald-300">
            <Lock className="w-3 h-3" />
            Immutable Baseline: {project.active_baseline_label}
          </span>
        )}
      </div>

      {error && (
        <div className="rounded-lg border border-red-500/40 bg-red-500/10 px-3 py-2 text-xs text-red-600 dark:text-red-300">
          {error}
        </div>
      )}

      {/* TAB 1: Client Sign-Off Portal Links & Immutable Baselines */}
      {subTab === 'portal' && (
        <div className="space-y-4">
          <div className="rounded-xl border border-slate-200 dark:border-slate-800 p-3.5 space-y-3 bg-slate-50/70 dark:bg-navy-950/60">
            <div className="text-xs font-bold flex items-center gap-1.5">
              <Link2 className="w-4 h-4 text-cyan-500" />
              Generate Scoped Client Sign-Off Portal Link
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-2 text-xs">
              <input
                type="email"
                value={clientEmail}
                onChange={(e) => setClientEmail(e.target.value)}
                placeholder="Client email"
                className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-navy-900 px-2.5 py-1.5"
              />
              <input
                type="text"
                value={clientName}
                onChange={(e) => setClientName(e.target.value)}
                placeholder="Client name"
                className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-navy-900 px-2.5 py-1.5"
              />
              <label className="inline-flex items-center gap-1.5 px-2 text-xs">
                <input
                  type="checkbox"
                  checked={requireOtp}
                  onChange={(e) => setRequireOtp(e.target.checked)}
                  className="accent-cyan-500"
                />
                Require 6-digit OTP
              </label>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <button
                type="button"
                disabled={busy}
                onClick={handleGeneratePortalLink}
                className="px-3 py-1.5 rounded-lg text-xs font-semibold bg-cyan-600 hover:bg-cyan-500 text-white"
              >
                Create Scoped Portal Link
              </button>
              {latestCreatedUrl && (
                <div className="flex items-center gap-1.5 bg-white dark:bg-navy-900 border border-cyan-500/40 rounded-lg px-2.5 py-1 text-[11px] font-mono">
                  <span className="truncate max-w-[260px]">{latestCreatedUrl}</span>
                  <button
                    type="button"
                    onClick={() => {
                      navigator.clipboard.writeText(latestCreatedUrl);
                      onNotify('Portal URL copied.');
                    }}
                    className="text-cyan-500 hover:underline inline-flex items-center gap-0.5"
                  >
                    <Copy className="w-3 h-3" /> Copy
                  </button>
                  <a
                    href={latestCreatedUrl}
                    target="_blank"
                    rel="noreferrer"
                    className="text-emerald-500 hover:underline inline-flex items-center gap-0.5"
                  >
                    Open <ExternalLink className="w-3 h-3" />
                  </a>
                </div>
              )}
            </div>

            {links.length > 0 && (
              <div className="space-y-1.5 pt-2">
                {links.map((lk) => (
                  <div
                    key={lk.id}
                    className="flex flex-wrap items-center justify-between gap-2 text-[11px] rounded-lg border border-slate-200 dark:border-slate-800 px-2.5 py-1.5"
                  >
                    <span>
                      <strong>{lk.client_email}</strong> · {lk.target_version_label}{' '}
                      {lk.require_otp ? '· OTP Enabled' : ''} · Views: {lk.access_count}
                    </span>
                    <div className="flex items-center gap-2">
                      <span className="font-mono text-slate-500">
                        {lk.revoked_at ? 'Revoked' : `Expires ${new Date(lk.expires_at).toLocaleDateString()}`}
                      </span>
                      {!lk.revoked_at && (
                        <button
                          type="button"
                          onClick={() => handleRevokeLink(lk.id)}
                          className="text-red-500 hover:underline inline-flex items-center gap-0.5"
                        >
                          <Trash2 className="w-3 h-3" /> Revoke
                        </button>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>

          <div className="space-y-2">
            <div className="text-xs font-bold flex items-center gap-1.5">
              <FileCheck2 className="w-4 h-4 text-emerald-500" />
              Immutable Brief Baselines ({versions.length})
            </div>
            {versions.length === 0 ? (
              <p className="text-xs text-slate-500">
                No formal approved baseline yet. Share the Client Portal link above to review and lock v1.0.
              </p>
            ) : (
              versions.map((v) => (
                <div
                  key={v.id}
                  className="rounded-xl border border-emerald-500/30 bg-emerald-500/5 px-3 py-2 text-xs flex flex-wrap justify-between gap-2"
                >
                  <div>
                    <strong className="font-mono text-emerald-600 dark:text-emerald-300">{v.version_label}</strong>{' '}
                    · Approved by {v.approver_name} ({v.approver_email})
                    <div className="text-[11px] font-mono text-slate-500">SHA-256: {v.document_sha256}</div>
                  </div>
                  <span className="font-mono text-[11px] text-slate-500">
                    {new Date(v.approved_at_utc).toLocaleString()}
                  </span>
                </div>
              ))
            )}
          </div>
        </div>
      )}

      {/* TAB 2: Side-by-Side Requirement Diff Ledger & Impact Analysis */}
      {subTab === 'diff' && (
        <div className="space-y-3">
          <div className="flex flex-wrap items-center gap-2 text-xs">
            <GitCompare className="w-4 h-4 text-cyan-500" />
            <select
              value={fromVer}
              onChange={(e) => setFromVer(e.target.value)}
              className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-navy-900 px-2.5 py-1.5"
            >
              <option value="">Latest Approved Baseline</option>
              {versions.map((v) => (
                <option key={v.id} value={v.version_label}>
                  {v.version_label}
                </option>
              ))}
            </select>
            <span className="font-mono text-slate-500">vs</span>
            <select
              value={toVer}
              onChange={(e) => setToVer(e.target.value)}
              className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-navy-900 px-2.5 py-1.5"
            >
              <option value="current_draft">Working Draft</option>
              {versions.map((v) => (
                <option key={v.id} value={v.version_label}>
                  {v.version_label}
                </option>
              ))}
            </select>
            <button
              type="button"
              onClick={loadDiff}
              className="px-2.5 py-1.5 rounded-lg border border-slate-300 dark:border-slate-700 inline-flex items-center gap-1"
            >
              <RefreshCw className="w-3.5 h-3.5" /> Compare
            </button>
            <span className="text-[11px] font-mono text-slate-500 ml-auto">
              +{diffCounts.added || 0} Added · ~{diffCounts.modified || 0} Modified · -{diffCounts.removed || 0} Removed
            </span>
          </div>

          <div className="space-y-2 max-h-72 overflow-y-auto">
            {diffItems.map((it) => (
              <div key={it.item_key} className={`rounded-xl border p-3 text-xs space-y-1.5 ${DIFF_STYLE[it.color_token] || ''}`}>
                <div className="flex items-center justify-between gap-2">
                  <span className="font-semibold">
                    {it.title} <span className="text-[11px] font-mono opacity-75">({it.category})</span>
                  </span>
                  <span className={`text-[10px] font-mono px-2 py-0.5 rounded font-bold ${BADGE_STYLE[it.badge_label] || ''}`}>
                    {it.badge_label}
                  </span>
                </div>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-2 text-[11px]">
                  <div className="rounded bg-white/60 dark:bg-slate-950/60 p-2">
                    <div className="font-mono text-[10px] uppercase opacity-70">Previous Approved</div>
                    <div>{it.previous_value || '—'}</div>
                    {it.original_evidence && <div className="font-mono opacity-70 mt-0.5">Quote: "{it.original_evidence}"</div>}
                  </div>
                  <div className="rounded bg-white/60 dark:bg-slate-950/60 p-2">
                    <div className="font-mono text-[10px] uppercase opacity-70">Proposed Version</div>
                    <div>{it.proposed_value || '—'}</div>
                    {it.new_evidence && <div className="font-mono opacity-70 mt-0.5">Quote: "{it.new_evidence}"</div>}
                  </div>
                </div>
              </div>
            ))}
          </div>

          {impact && (
            <div className="rounded-xl border border-cyan-500/30 bg-cyan-500/5 p-3 text-xs space-y-1">
              <div className="font-bold text-cyan-600 dark:text-cyan-300 flex items-center gap-1.5">
                <ShieldAlert className="w-4 h-4" />
                {impact.estimate_notice}
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 pt-1 text-[11px]">
                <div><strong>Effort:</strong> {impact.development_effort}</div>
                <div><strong>Timeline:</strong> {impact.timeline_implications}</div>
                <div><strong>Budget:</strong> {impact.budget_implications}</div>
                <div><strong>Complexity / Risk:</strong> {impact.technical_complexity} / {impact.scope_creep_risk} Scope Creep</div>
              </div>
            </div>
          )}
        </div>
      )}

      {/* TAB 3: Scope Change Request Lifecycle */}
      {subTab === 'changes' && (
        <div className="space-y-3">
          <div className="rounded-xl border border-slate-200 dark:border-slate-800 p-3 space-y-2 text-xs">
            <div className="font-semibold">Create Scope Change Request from Working Draft</div>
            <div className="flex flex-wrap gap-2">
              <input
                type="text"
                value={scrTitle}
                onChange={(e) => setScrTitle(e.target.value)}
                placeholder="Change title (e.g., Add Stripe checkout & rush 15-day launch)"
                className="flex-1 min-w-[200px] rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-navy-900 px-2.5 py-1.5"
              />
              <input
                type="text"
                value={scrDesc}
                onChange={(e) => setScrDesc(e.target.value)}
                placeholder="Rationale / trigger"
                className="flex-1 min-w-[160px] rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-navy-900 px-2.5 py-1.5"
              />
              <button
                type="button"
                disabled={busy}
                onClick={handleCreateChangeRequest}
                className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-cyan-600 text-white font-semibold"
              >
                <Plus className="w-3.5 h-3.5" /> Create SCR
              </button>
            </div>
          </div>

          <div className="space-y-2">
            {changeRequests.map((scr) => (
              <div key={scr.id} className="rounded-xl border border-slate-200 dark:border-slate-800 p-3 text-xs space-y-2">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <span className="font-bold">{scr.title}</span>{' '}
                    <span className="text-[11px] font-mono text-slate-500">Base: {scr.base_version_label}</span>
                  </div>
                  <span className="font-mono text-[11px] px-2 py-0.5 rounded bg-cyan-500/15 text-cyan-600 dark:text-cyan-300">
                    {scr.lifecycle_status}
                  </span>
                </div>
                <p className="text-slate-500">{scr.description}</p>
                <div className="flex flex-wrap gap-1.5">
                  {scr.lifecycle_status === 'Draft' && (
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() => handleTransitionScr(scr.id, 'Under Review')}
                      className="px-2.5 py-1 rounded border border-cyan-500/40 text-cyan-600 dark:text-cyan-300"
                    >
                      Submit for Review
                    </button>
                  )}
                  {(scr.lifecycle_status === 'Draft' || scr.lifecycle_status === 'Under Review') && (
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() => handleTransitionScr(scr.id, 'Awaiting Client Approval')}
                      className="px-2.5 py-1 rounded bg-amber-600 text-white"
                    >
                      Send to Client Portal
                    </button>
                  )}
                  {scr.lifecycle_status === 'Awaiting Client Approval' && (
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() => handleTransitionScr(scr.id, 'Approved')}
                      className="px-2.5 py-1 rounded bg-emerald-600 text-white"
                    >
                      Mark Client Approved
                    </button>
                  )}
                  {scr.lifecycle_status === 'Approved' && (
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() => handleTransitionScr(scr.id, 'Incorporated into New Baseline')}
                      className="px-2.5 py-1 rounded bg-emerald-700 text-white font-semibold"
                    >
                      Incorporate into New Immutable Baseline
                    </button>
                  )}
                  <button
                    type="button"
                    onClick={() => handleExportScr(scr.id)}
                    className="px-2.5 py-1 rounded border border-slate-300 dark:border-slate-700 inline-flex items-center gap-1 ml-auto"
                  >
                    <Download className="w-3 h-3" /> Export Diff Report
                  </button>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* TAB 4: Evidence Reconciliation & Dynamic Readiness Timeline */}
      {subTab === 'reconciliation' && (
        <div className="space-y-3 text-xs">
          <div className="space-y-2">
            <div className="font-bold flex items-center gap-1.5">
              <Activity className="w-4 h-4 text-cyan-500" />
              Readiness Score History ({readinessHist.length})
            </div>
            {readinessHist.length === 0 ? (
              <p className="text-slate-500">No automated email/portal score transitions recorded yet.</p>
            ) : (
              readinessHist.map((h) => (
                <div key={h.id} className="rounded-lg border border-slate-200 dark:border-slate-800 px-3 py-2 flex flex-wrap justify-between gap-2">
                  <span>
                    <strong className="font-mono text-cyan-500">{h.score_before} → {h.score_after}</strong> ({h.band_after}) — {h.reason}
                  </span>
                  <span className="font-mono text-[11px] text-slate-400">{new Date(h.created_at).toLocaleString()}</span>
                </div>
              ))
            )}
          </div>

          <div className="space-y-2">
            <div className="font-bold flex items-center gap-1.5">
              <CheckCircle2 className="w-4 h-4 text-emerald-500" />
              Clarification Evidence Reconciliation Timeline ({reconciliation.length})
            </div>
            {reconciliation.length === 0 ? (
              <p className="text-slate-500">No client reply reconciliation events recorded yet.</p>
            ) : (
              reconciliation.map((rec) => (
                <div key={rec.id} className="rounded-xl border border-slate-200 dark:border-slate-800 p-3 space-y-1">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-semibold">{rec.question_text}</span>
                    <span className="font-mono text-[10px] px-2 py-0.5 rounded bg-slate-200 dark:bg-slate-800">
                      {rec.previous_status} → {rec.new_status}
                    </span>
                  </div>
                  {rec.evidence_quote && (
                    <div className="font-mono text-[11px] text-slate-500">Quote: "{rec.evidence_quote}"</div>
                  )}
                  <div className="text-[11px] flex items-center gap-1.5 text-slate-500">
                    {rec.contradiction_id ? (
                      <AlertTriangle className="w-3.5 h-3.5 text-red-500" />
                    ) : rec.verified_by_gate ? (
                      <CheckCircle2 className="w-3.5 h-3.5 text-emerald-500" />
                    ) : null}
                    {rec.reason}
                  </div>
                </div>
              ))
            )}
          </div>
        </div>
      )}
    </div>
  );
};
