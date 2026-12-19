import React, { useCallback, useEffect, useState } from 'react';
import {
  Activity,
  AlertCircle,
  AlertTriangle,
  CheckCircle2,
  Cpu,
  Database,
  ExternalLink,
  FolderKanban,
  History,
  KeyRound,
  Link2,
  Loader2,
  Mail,
  Radio,
  RefreshCw,
  RotateCcw,
  Search,
  ShieldCheck,
  Trash2,
  Unplug,
} from 'lucide-react';
import {
  AnalysisResponse,
  AuditLogEntry,
  EmailDashboardMetrics,
  EmailProvider,
  EmailProvidersResponse,
  EmailSourceContext,
  ModelStatusResponse,
  SyncedEmailDetail,
  SyncedEmailSummary,
  SyncedProjectDetail,
  SyncedProjectSummary,
  WebhookStatusResponse,
} from '../types';
import { EmailProjectReviewPanel } from './EmailProjectReviewPanel';
import { VersionDiffLedgerView } from './VersionDiffLedgerView';

const API_BASE = (import.meta.env.VITE_API_BASE_URL || '').replace(/\/$/, '');

async function apiFetch(path: string, init?: RequestInit): Promise<Response> {
  return fetch(`${API_BASE}${path}`, {
    ...init,
    credentials: 'include',
    headers: {
      'Content-Type': 'application/json',
      ...(init?.headers || {}),
    },
  });
}

interface EmailIntegrationViewProps {
  onOpenInAnalyzer: (
    rawText: string,
    analysis?: AnalysisResponse,
    emailContext?: EmailSourceContext
  ) => void;
  onNotify: (msg: string) => void;
}

const ALL_CLASSIFICATIONS = [
  '',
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

export const EmailIntegrationView: React.FC<EmailIntegrationViewProps> = ({
  onOpenInAnalyzer,
  onNotify,
}) => {
  const [providersInfo, setProvidersInfo] = useState<EmailProvidersResponse | null>(null);
  const [dashboard, setDashboard] = useState<EmailDashboardMetrics | null>(null);
  const [emails, setEmails] = useState<SyncedEmailSummary[]>([]);
  const [totalEmails, setTotalEmails] = useState(0);
  const [projects, setProjects] = useState<SyncedProjectSummary[]>([]);
  const [auditLogs, setAuditLogs] = useState<AuditLogEntry[]>([]);

  const [selectedEmailId, setSelectedEmailId] = useState<string | null>(null);
  const [selectedEmailDetail, setSelectedEmailDetail] = useState<SyncedEmailDetail | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);

  const [selectedProjectId, setSelectedProjectId] = useState<string | null>(null);
  const [selectedProjectDetail, setSelectedProjectDetail] = useState<SyncedProjectDetail | null>(null);

  const [subView, setSubView] = useState<'inbox' | 'projects' | 'audit'>('inbox');
  const [emailHint, setEmailHint] = useState('');
  const [includeSendScope, setIncludeSendScope] = useState(true);
  const [dateFrom, setDateFrom] = useState('');
  const [dateTo, setDateTo] = useState('');
  const [senderFilter, setSenderFilter] = useState('');

  // Filters & Pagination
  const [search, setSearch] = useState('');
  const [classificationFilter, setClassificationFilter] = useState('');
  const [approvalFilter, setApprovalFilter] = useState('');
  const [lowConfOnly, setLowConfOnly] = useState(false);
  const [page, setPage] = useState(1);
  const pageSize = 15;

  const [loading, setLoading] = useState(true);
  const [syncingAccountId, setSyncingAccountId] = useState<string | null>(null);
  const [errorBanner, setErrorBanner] = useState<string | null>(null);
  const [showSetupGuide, setShowSetupGuide] = useState(false);
  const [autoCheckedSetup, setAutoCheckedSetup] = useState(false);
  const [webhookStatus, setWebhookStatus] = useState<WebhookStatusResponse | null>(null);
  const [modelStatus, setModelStatus] = useState<ModelStatusResponse | null>(null);

  const refreshAll = useCallback(async () => {
    setErrorBanner(null);
    try {
      const [pRes, dRes, prRes, whRes, msRes] = await Promise.all([
        apiFetch('/api/email/providers'),
        apiFetch('/api/email/dashboard'),
        apiFetch('/api/projects'),
        apiFetch('/api/email/webhooks/status'),
        fetch(`${API_BASE}/api/model-status`),
      ]);
      if (pRes.ok) {
        const pData: EmailProvidersResponse = await pRes.json();
        setProvidersInfo(pData);
        if (!autoCheckedSetup) {
          setAutoCheckedSetup(true);
          const dbBroken = pData.system_status?.database ? !pData.system_status.database.connected : false;
          const anyUnready =
            !pData.encryption_ready ||
            pData.database_ephemeral ||
            dbBroken ||
            pData.providers.some((x) => !x.configured);
          if (anyUnready) setShowSetupGuide(true);
        }
      }
      if (dRes.ok) setDashboard(await dRes.json());
      if (prRes.ok) {
        const pd = await prRes.json();
        setProjects(pd.projects || []);
      }
      if (whRes.ok) setWebhookStatus(await whRes.json());
      if (msRes.ok) setModelStatus(await msRes.json());

      const qs = new URLSearchParams({
        search,
        classification: classificationFilter,
        approval_status: approvalFilter,
        low_confidence_only: String(lowConfOnly),
        include_ignored: classificationFilter === 'Irrelevant Email' ? 'true' : 'false',
        page: String(page),
        page_size: String(pageSize),
      });
      const mRes = await apiFetch(`/api/email/messages?${qs.toString()}`);
      if (mRes.ok) {
        const md = await mRes.json();
        setEmails(md.items || []);
        setTotalEmails(md.total || 0);
      }

      const aRes = await apiFetch('/api/email/audit-logs');
      if (aRes.ok) {
        const ad = await aRes.json();
        setAuditLogs(ad.logs || []);
      }
    } catch (err) {
      setErrorBanner(err instanceof Error ? err.message : 'Unable to reach email synchronization API.');
    } finally {
      setLoading(false);
    }
  }, [search, classificationFilter, approvalFilter, lowConfOnly, page]);

  useEffect(() => {
    refreshAll();
  }, [refreshAll]);

  // Surface OAuth callback notifications from URL params once
  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    const connected = params.get('connected');
    const oauthErr = params.get('oauth_error');
    if (connected) {
      onNotify(`Connected ${connected} mailbox via OAuth 2.0 (read-only). Ready to synchronize.`);
      window.history.replaceState({}, '', '/');
      refreshAll();
    } else if (oauthErr) {
      setErrorBanner(`OAuth Connection Error: ${oauthErr}`);
      window.history.replaceState({}, '', '/');
    }
  }, [onNotify, refreshAll]);

  // Poll running background job
  useEffect(() => {
    const job = dashboard?.latest_job;
    if (!job || (job.status !== 'running' && job.status !== 'queued')) return;
    const timer = window.setInterval(() => {
      refreshAll();
    }, 1500);
    return () => window.clearInterval(timer);
  }, [dashboard?.latest_job, refreshAll]);

  const loadEmailDetail = async (id: string) => {
    setSelectedEmailId(id);
    setDetailLoading(true);
    try {
      const res = await apiFetch(`/api/email/messages/${id}`);
      if (res.ok) {
        setSelectedEmailDetail(await res.json());
      }
    } finally {
      setDetailLoading(false);
    }
  };

  const loadProjectDetail = async (projectId: string) => {
    setSelectedProjectId(projectId);
    const res = await apiFetch(`/api/projects/${projectId}`);
    if (res.ok) {
      setSelectedProjectDetail(await res.json());
    }
  };

  const handleConnectOAuth = async (
    provider: EmailProvider,
    sendOverride?: boolean,
    hintOverride?: string
  ) => {
    setErrorBanner(null);
    const res = await apiFetch('/api/email/oauth/start', {
      method: 'POST',
      body: JSON.stringify({
        provider,
        email_hint: (hintOverride ?? emailHint).trim(),
        include_send: sendOverride ?? includeSendScope,
      }),
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      setErrorBanner(data.detail || `Failed to initiate ${provider} OAuth flow.`);
      setShowSetupGuide(true);
      return;
    }
    window.location.assign(data.authorize_url);
  };

  const handleTriggerSync = async (accountId: string) => {
    setErrorBanner(null);
    setSyncingAccountId(accountId);
    try {
      const senders = senderFilter
        .split(',')
        .map((s) => s.trim())
        .filter(Boolean);
      const idempotencyKey = `ui-${accountId}-${Math.floor(Date.now() / 5000)}`;
      const res = await apiFetch(`/api/email/sync/${accountId}`, {
        method: 'POST',
        body: JSON.stringify({
          idempotency_key: idempotencyKey,
          date_from: dateFrom || null,
          date_to: dateTo || null,
          sender_filters: senders.length ? senders : null,
        }),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        setErrorBanner(data.detail || 'Synchronization request failed.');
      } else if (data.already_running || data.deduplicated_or_concurrent) {
        onNotify('Sync job is already running or was deduplicated safely.');
      } else {
        onNotify('Inbox synchronization started.');
      }
      await refreshAll();
    } finally {
      setSyncingAccountId(null);
    }
  };

  const handleDisconnectPurge = async (accountId: string, emailAddress: string) => {
    if (
      !window.confirm(
        `Disconnect ${emailAddress}, revoke OAuth access, and permanently purge all synchronized emails from this workspace?`
      )
    ) {
      return;
    }
    const res = await apiFetch(`/api/email/accounts/${accountId}`, { method: 'DELETE' });
    if (res.ok) {
      setSelectedEmailId(null);
      setSelectedEmailDetail(null);
      onNotify(`Disconnected ${emailAddress} and purged all synced email data.`);
      await refreshAll();
    } else {
      const data = await res.json().catch(() => ({}));
      setErrorBanner(data.detail || 'Failed to disconnect account.');
    }
  };

  const handleRetryFailed = async () => {
    const res = await apiFetch('/api/email/retry-failed', {
      method: 'POST',
      body: JSON.stringify({}),
    });
    const data = await res.json().catch(() => ({}));
    if (res.ok) {
      onNotify(`Retried ${data.retried_total} job(s): ${data.recovered} recovered.`);
      await refreshAll();
    }
  };

  const handleConfirmMatch = async (
    emailId: string,
    action: 'confirm' | 'reject_match' | 'assign_existing' | 'create_new',
    projectId?: string,
    newProjectName?: string
  ) => {
    const res = await apiFetch(`/api/email/messages/${emailId}/match`, {
      method: 'POST',
      body: JSON.stringify({ action, project_id: projectId, new_project_name: newProjectName }),
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      setErrorBanner(data.detail || 'Could not update project match.');
      return;
    }
    onNotify(action === 'reject_match' ? 'Match rejected; email moved to unassigned queue.' : 'Project match updated.');
    setSelectedEmailDetail(data);
    await refreshAll();
  };

  const handleEnableWebhook = async (accountId: string, provider: EmailProvider) => {
    setErrorBanner(null);
    const endpoint =
      provider === 'google'
        ? `/api/email/webhooks/gmail/register/${accountId}`
        : `/api/email/webhooks/microsoft/subscribe/${accountId}`;
    const res = await apiFetch(endpoint, { method: 'POST', body: JSON.stringify({}) });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      setErrorBanner(data.detail || `Could not register ${provider} webhook subscription.`);
      return;
    }
    onNotify(`Registered ${provider === 'google' ? 'Gmail Pub/Sub push watch' : 'Microsoft Graph subscription'}.`);
    await refreshAll();
  };

  const handleProcessWebhooks = async () => {
    const res = await apiFetch('/api/email/webhooks/process', { method: 'POST' });
    const data = await res.json().catch(() => ({}));
    if (res.ok) {
      onNotify(`Webhook worker: ${data.processed} processed, ${data.emails_ingested} ingested.`);
      await refreshAll();
    }
  };

  const handleRetryWebhookEvent = async (eventId: string) => {
    const res = await apiFetch(`/api/email/webhooks/events/${eventId}/retry`, { method: 'POST' });
    if (res.ok) {
      onNotify('Webhook event re-queued and processed.');
      await refreshAll();
    }
  };

  const handleApproveOrReject = async (
    emailId: string,
    decision: 'approve' | 'reject',
    overrideCategory?: string,
    editedBrief?: Record<string, unknown>,
    projectName?: string
  ) => {
    const res = await apiFetch(`/api/email/messages/${emailId}/review`, {
      method: 'POST',
      body: JSON.stringify({
        decision,
        override_classification: overrideCategory,
        edited_brief: editedBrief,
        project_name: projectName,
      }),
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      setErrorBanner(data.detail || 'Review update failed.');
      return;
    }
    onNotify(
      decision === 'approve'
        ? `Approved & saved Project v${data.version}${data.conflicts?.length ? ` (${data.conflicts.length} conflict(s) flagged)` : ''}.`
        : 'Email update rejected cleanly.'
    );
    await loadEmailDetail(emailId);
    await refreshAll();
  };

  const handleResolveConflict = async (
    conflictId: string,
    resolution: 'resolved_keep_existing' | 'resolved_accept_new' | 'resolved_merged'
  ) => {
    const res = await apiFetch(`/api/email/conflicts/${conflictId}/resolve`, {
      method: 'POST',
      body: JSON.stringify({ resolution }),
    });
    if (!res.ok) {
      const d = await res.json().catch(() => ({}));
      setErrorBanner(d.detail || 'Conflict resolution failed.');
      return;
    }
    onNotify('Requirement conflict resolved cleanly.');
    if (selectedEmailId) await loadEmailDetail(selectedEmailId);
    if (selectedProjectId) await loadProjectDetail(selectedProjectId);
    await refreshAll();
  };

  const accounts = dashboard?.connected_accounts || [];
  const totalPages = Math.max(1, Math.ceil(totalEmails / pageSize));
  const activeJob = dashboard?.latest_job;
  const isJobRunning = activeJob?.status === 'running' || activeJob?.status === 'queued';

  return (
    <div className="max-w-[1440px] mx-auto px-4 sm:px-6 py-5 space-y-5">
      {/* Error & Storage Warning Banners */}
      {errorBanner && (
        <div className="rounded-xl border border-red-500/40 bg-red-500/10 px-4 py-3 text-xs text-red-700 dark:text-red-300 flex items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <AlertCircle className="w-4 h-4 shrink-0" />
            <span>{errorBanner}</span>
          </div>
          <button type="button" onClick={() => setErrorBanner(null)} className="underline">
            Dismiss
          </button>
        </div>
      )}

      {providersInfo && (!providersInfo.system_status?.database?.connected || providersInfo.database_ephemeral || !providersInfo.encryption_ready) && (
        <div
          className={`rounded-xl border px-4 py-2.5 text-xs flex flex-wrap items-center justify-between gap-2 ${
            providersInfo.system_status?.database && !providersInfo.system_status.database.connected
              ? 'border-red-500/40 bg-red-500/10 text-red-700 dark:text-red-300'
              : 'border-amber-500/35 bg-amber-500/10 text-amber-800 dark:text-amber-300'
          }`}
        >
          <div className="flex items-center gap-2">
            <Database className="w-4 h-4 shrink-0" />
            <span>
              {providersInfo.system_status?.database && !providersInfo.system_status.database.connected ? (
                <>
                  <strong>Database Connection Error:</strong> {providersInfo.system_status.database.error}
                </>
              ) : (
                <>
                  <strong>Production Setup Needed:</strong>{' '}
                  {!providersInfo.encryption_ready && 'INTENTLOCK_ENCRYPTION_KEY is missing. '}
                  {providersInfo.database_ephemeral &&
                    'DATABASE_URL is missing (running in Ephemeral /tmp SQLite mode — data resets on cold starts). '}
                </>
              )}
            </span>
          </div>
        </div>
      )}

      {/* Real-Time Sync Status Banner */}
      {isJobRunning && activeJob && (
        <div className="rounded-xl border border-cyan-500/40 bg-cyan-500/10 px-4 py-3 text-xs text-cyan-800 dark:text-cyan-200 flex items-center justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <Loader2 className="w-4 h-4 animate-spin text-cyan-500" />
            <span>
              Synchronizing mailbox idempotently ({activeJob.total_scanned} scanned · {activeJob.relevant_count} relevant ·{' '}
              {activeJob.ignored_count} ignored)...
            </span>
          </div>
          <span className="font-mono text-[11px]">{activeJob.id}</span>
        </div>
      )}

      {/* 1. Connect Email Account Interface */}
      <section className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white/90 dark:bg-navy-900/90 p-4 sm:p-5 shadow-md space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-base font-bold flex items-center gap-2">
              <ShieldCheck className="w-5 h-5 text-cyan-500" />
              Connect Email Account (OAuth 2.0 — Read-Only)
            </h2>
            <p className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">
              Zero password storage. Tokens are AES-256-GCM encrypted server-side with minimal scopes (<code className="font-mono">gmail.readonly</code> /{' '}
              <code className="font-mono">Mail.Read</code>).
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            {modelStatus && (
              <span
                className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg text-[11px] font-mono border ${
                  modelStatus.provider_state === 'hosted_ai_active' || modelStatus.provider_state === 'local_ollama_active'
                    ? 'border-emerald-500/40 bg-emerald-500/10 text-emerald-600 dark:text-emerald-300'
                    : 'border-amber-500/40 bg-amber-500/10 text-amber-600 dark:text-amber-300'
                }`}
              >
                <Cpu className="w-3.5 h-3.5" />
                {modelStatus.provider_state === 'hosted_ai_active'
                  ? `Hosted AI Active (${modelStatus.active_model})`
                  : modelStatus.provider_state === 'local_ollama_active'
                  ? `Local Ollama Active (${modelStatus.active_model})`
                  : modelStatus.provider_state === 'configuration_required'
                  ? 'AI Config Required · Deterministic Fallback'
                  : modelStatus.provider_state === 'provider_unavailable'
                  ? 'AI Unavailable · Deterministic Fallback'
                  : 'Deterministic Fallback Active'}
              </span>
            )}
            <button
              type="button"
              onClick={() => setShowSetupGuide((v) => !v)}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium border border-slate-300 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800"
            >
              <KeyRound className="w-3.5 h-3.5 text-cyan-500" />
              {showSetupGuide ? 'Hide OAuth & Webhook Health' : 'OAuth, AI & Webhook Health'}
            </button>
          </div>
        </div>

        <div className="flex flex-col md:flex-row gap-3 items-stretch md:items-center">
          <input
            type="email"
            value={emailHint}
            onChange={(e) => setEmailHint(e.target.value)}
            placeholder="Enter your Gmail or Outlook address (e.g. you@studio.com)..."
            className="flex-1 rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-navy-950 px-3.5 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-cyan-500/40"
          />
          <div className="flex flex-wrap gap-2">
            {providersInfo?.providers.map((p) => (
              <button
                key={p.provider}
                type="button"
                onClick={() => handleConnectOAuth(p.provider)}
                className={`inline-flex items-center gap-2 px-4 py-2 rounded-xl text-xs font-semibold transition ${
                  p.configured
                    ? 'bg-cyan-600 hover:bg-cyan-500 text-white shadow-sm'
                    : 'border border-amber-500/40 bg-amber-500/10 text-amber-700 dark:text-amber-300 hover:bg-amber-500/20'
                }`}
              >
                <Link2 className="w-3.5 h-3.5" />
                Connect {p.provider === 'google' ? 'Gmail' : 'Outlook'}
                <ExternalLink className="w-3 h-3 opacity-70" />
              </button>
            ))}
          </div>
        </div>

        <label className="inline-flex items-center gap-2 text-xs text-slate-600 dark:text-slate-300 cursor-pointer">
          <input
            type="checkbox"
            checked={includeSendScope}
            onChange={(e) => setIncludeSendScope(e.target.checked)}
            className="accent-cyan-500 rounded"
          />
          <span>
            Also authorize sending clarification replies (<code className="font-mono">gmail.send</code> /{' '}
            <code className="font-mono">Mail.Send</code>) so you can send Questions directly to client emails
          </span>
        </label>

        {showSetupGuide && providersInfo && (
          <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-navy-950 p-3.5 text-xs space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="font-semibold">Live System, Encryption &amp; OAuth Configuration Status</span>
              <span className="font-mono text-[11px] text-slate-500">
                Session: {providersInfo.session_initialized ? 'Active (HttpOnly)' : 'Blocked by DB error'}
              </span>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-2.5">
              {/* Encryption */}
              <div className="rounded-lg border border-slate-200 dark:border-slate-800 p-2.5 space-y-1">
                <div className="flex items-center justify-between">
                  <span className="font-semibold">AES-256-GCM Encryption</span>
                  <span className={`font-mono text-[10px] px-1.5 py-0.5 rounded ${providersInfo.encryption_ready ? 'bg-emerald-500/15 text-emerald-500' : 'bg-red-500/15 text-red-400'}`}>
                    {providersInfo.encryption_ready ? 'Ready' : 'Missing Key'}
                  </span>
                </div>
                <div className="text-[11px] text-slate-500 font-mono">
                  {providersInfo.system_status?.encryption.key_fingerprint
                    ? `Key ID: ${providersInfo.system_status.encryption.key_fingerprint} (${providersInfo.system_status.encryption.source})`
                    : providersInfo.system_status?.encryption.error || 'Set INTENTLOCK_ENCRYPTION_KEY'}
                </div>
              </div>

              {/* Database */}
              <div className="rounded-lg border border-slate-200 dark:border-slate-800 p-2.5 space-y-1">
                <div className="flex items-center justify-between">
                  <span className="font-semibold">Database Persistence</span>
                  <span
                    className={`font-mono text-[10px] px-1.5 py-0.5 rounded ${
                      providersInfo.system_status?.database?.connected && !providersInfo.database_ephemeral
                        ? 'bg-emerald-500/15 text-emerald-500'
                        : providersInfo.system_status?.database && !providersInfo.system_status.database.connected
                        ? 'bg-red-500/15 text-red-400'
                        : 'bg-amber-500/15 text-amber-400'
                    }`}
                  >
                    {providersInfo.system_status?.database && !providersInfo.system_status.database.connected
                      ? 'Error'
                      : providersInfo.database_ephemeral
                      ? 'Ephemeral SQLite'
                      : providersInfo.database_mode === 'postgresql'
                      ? 'PostgreSQL'
                      : 'SQLite Local'}
                  </span>
                </div>
                <div className="text-[11px] text-slate-500 font-mono break-words">
                  {providersInfo.system_status?.database?.error ||
                    `Connected via ${providersInfo.system_status?.database?.source_env_var || providersInfo.database_mode}`}
                </div>
              </div>

              {/* Gmail & Outlook OAuth */}
              {providersInfo.providers.map((p) => (
                <div key={p.provider} className="rounded-lg border border-slate-200 dark:border-slate-800 p-2.5 space-y-1">
                  <div className="flex items-center justify-between">
                    <span className="font-semibold">{p.provider === 'google' ? 'Google Gmail' : 'Microsoft Outlook'}</span>
                    <span className={`font-mono text-[10px] px-1.5 py-0.5 rounded ${p.configured ? 'bg-emerald-500/15 text-emerald-500' : 'bg-amber-500/15 text-amber-400'}`}>
                      {p.configured ? 'Configured' : 'Missing Vars'}
                    </span>
                  </div>
                  <div className="text-[10px] text-slate-500 font-mono break-all">URI: {p.redirect_uri}</div>
                  {!p.configured && (
                    <div className="text-[10px] text-amber-600 dark:text-amber-300 font-mono">
                      Need: {p.missing_env_vars.join(', ')}
                    </div>
                  )}
                </div>
              ))}
            </div>
          </div>
        )}

        {/* Connected Accounts & Sync Filter Controls */}
        {accounts.length > 0 && (
          <div className="pt-2 border-t border-slate-200 dark:border-slate-800 space-y-3">
            {accounts.map((acc) => (
              <div
                key={acc.id}
                className="rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50/70 dark:bg-navy-950/70 p-3 flex flex-col lg:flex-row lg:items-center justify-between gap-3"
              >
                <div className="space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-semibold text-sm">{acc.email_address}</span>
                    <span className="text-[10px] font-mono uppercase px-2 py-0.5 rounded bg-slate-200 dark:bg-slate-800">
                      {acc.provider}
                    </span>
                    <span
                      className={`text-[11px] font-mono px-2 py-0.5 rounded-full border ${
                        acc.status === 'connected'
                          ? 'bg-emerald-500/15 text-emerald-600 dark:text-emerald-300 border-emerald-500/30'
                          : 'bg-red-500/15 text-red-600 dark:text-red-300 border-red-500/30'
                      }`}
                    >
                      {acc.status}
                    </span>
                  </div>
                  <div className="text-[11px] text-slate-500 dark:text-slate-400">
                    Last Synced: {acc.last_synced_at ? new Date(acc.last_synced_at).toLocaleString() : 'Never'} · Scopes:{' '}
                    <span className="font-mono">{acc.scopes.slice(-1)[0] || 'read-only'}</span>
                  </div>
                  {acc.last_error && <div className="text-[11px] text-red-500">{acc.last_error}</div>}
                </div>

                <div className="flex flex-wrap items-center gap-2">
                  <input
                    type="date"
                    value={dateFrom}
                    onChange={(e) => setDateFrom(e.target.value)}
                    title="Filter From Date"
                    className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-navy-900 px-2 py-1 text-xs"
                  />
                  <input
                    type="date"
                    value={dateTo}
                    onChange={(e) => setDateTo(e.target.value)}
                    title="Filter To Date"
                    className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-navy-900 px-2 py-1 text-xs"
                  />
                  <input
                    type="text"
                    value={senderFilter}
                    onChange={(e) => setSenderFilter(e.target.value)}
                    placeholder="Sender filter (comma separated)"
                    className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-navy-900 px-2.5 py-1 text-xs w-44"
                  />
                  <button
                    type="button"
                    disabled={syncingAccountId === acc.id || isJobRunning}
                    onClick={() => handleTriggerSync(acc.id)}
                    className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold bg-cyan-600 hover:bg-cyan-500 text-white disabled:opacity-50"
                  >
                    <RefreshCw className={`w-3.5 h-3.5 ${syncingAccountId === acc.id ? 'animate-spin' : ''}`} />
                    Sync Inbox
                  </button>
                  <button
                    type="button"
                    onClick={() => handleEnableWebhook(acc.id, acc.provider)}
                    className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg text-xs border border-cyan-500/40 text-cyan-600 dark:text-cyan-300 hover:bg-cyan-500/10"
                    title="Enable automatic push webhook notifications"
                  >
                    <Radio className="w-3.5 h-3.5" />
                    Enable Push Watch
                  </button>
                  <button
                    type="button"
                    onClick={() => handleConnectOAuth(acc.provider, true, acc.email_address)}
                    className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg text-xs border border-slate-300 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800"
                  >
                    <RotateCcw className="w-3.5 h-3.5" />
                    {acc.can_send ? 'Reconnect' : 'Grant Send & Reconnect'}
                  </button>
                  <button
                    type="button"
                    onClick={() => handleDisconnectPurge(acc.id, acc.email_address)}
                    className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg text-xs border border-red-500/40 text-red-600 dark:text-red-300 hover:bg-red-500/10"
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                    Purge &amp; Disconnect
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </section>

      {/* 2. Email Intelligence KPI Dashboard (Real DB Numbers Only) */}
      <section className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-2.5">
        <KpiCard label="Connected Account" value={accounts[0]?.email_address || 'Not Connected'} mono={false} />
        <KpiCard label="Total Emails Scanned" value={String(dashboard?.total_emails_scanned ?? 0)} />
        <KpiCard label="Relevant Identified" value={String(dashboard?.relevant_emails_identified ?? 0)} accent="text-cyan-400" />
        <KpiCard label="Ignored (Noise/Spam)" value={String(dashboard?.ignored_emails ?? 0)} />
        <KpiCard label="New Project Requests" value={String(dashboard?.new_project_requests ?? 0)} accent="text-emerald-400" />
        <KpiCard label="Existing Updates" value={String(dashboard?.existing_project_updates ?? 0)} accent="text-cyan-400" />
        <KpiCard label="Pending Approvals" value={String(dashboard?.pending_approvals ?? 0)} accent="text-amber-400" />
        <KpiCard label="Requirement Conflicts" value={String(dashboard?.requirement_conflicts ?? 0)} accent="text-red-400" />
        <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white/80 dark:bg-navy-900/80 px-3 py-2 flex items-center justify-between gap-2">
          <div>
            <div className="text-[10px] font-mono uppercase text-slate-500">Failed Sync Jobs</div>
            <div className="text-base font-bold font-mono text-red-400">{dashboard?.failed_sync_jobs ?? 0}</div>
          </div>
          {(dashboard?.failed_sync_jobs ?? 0) > 0 && (
            <button
              type="button"
              onClick={handleRetryFailed}
              className="px-2 py-1 rounded text-[11px] bg-red-500/15 text-red-400 border border-red-500/30 hover:bg-red-500/25"
            >
              Retry
            </button>
          )}
        </div>
        <KpiCard
          label="Last Successful Sync"
          value={dashboard?.last_successful_sync ? new Date(dashboard.last_successful_sync).toLocaleTimeString() : 'None yet'}
        />
      </section>

      {/* Live Inbound Webhook Queue & Health Strip */}
      {webhookStatus && (
        <section className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white/85 dark:bg-navy-900/85 p-3.5 flex flex-col lg:flex-row lg:items-center justify-between gap-3 text-xs">
          <div className="flex flex-wrap items-center gap-3">
            <span className="font-bold flex items-center gap-1.5">
              <Activity className="w-4 h-4 text-cyan-500" />
              Inbound Reply Webhooks
            </span>
            <span className="font-mono text-[11px] px-2 py-0.5 rounded bg-slate-100 dark:bg-slate-800">
              Active Watches: {webhookStatus.subscriptions.filter((s) => s.status === 'active').length}
            </span>
            <span className="font-mono text-[11px] px-2 py-0.5 rounded bg-cyan-500/10 text-cyan-600 dark:text-cyan-300">
              Queued Events: {webhookStatus.pending_events}
            </span>
            {webhookStatus.failed_events > 0 && (
              <span className="font-mono text-[11px] px-2 py-0.5 rounded bg-red-500/15 text-red-500">
                Failed / Dead-Letter: {webhookStatus.failed_events}
              </span>
            )}
            <span className="text-[11px] text-slate-500">
              Gmail Pub/Sub: {webhookStatus.gmail_pubsub_configured ? 'Configured' : 'Needs Topic'} · MS Graph:{' '}
              {webhookStatus.microsoft_webhook_configured ? 'Configured' : 'Needs ClientState'}
            </span>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            {webhookStatus.events.slice(0, 1).map(
              (ev) =>
                (ev.status === 'dead_letter' || ev.status === 'retry_scheduled') && (
                  <button
                    key={ev.id}
                    type="button"
                    onClick={() => handleRetryWebhookEvent(ev.id)}
                    className="px-2.5 py-1 rounded-lg bg-red-500/15 text-red-500 border border-red-500/30 font-semibold"
                  >
                    Retry Failed Event
                  </button>
                )
            )}
            <button
              type="button"
              onClick={handleProcessWebhooks}
              className="px-3 py-1 rounded-lg bg-cyan-600 hover:bg-cyan-500 text-white font-semibold"
            >
              Process Pending Events
            </button>
          </div>
        </section>
      )}

      {/* Sub-view Switcher */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex gap-2">
          <button
            type="button"
            onClick={() => setSubView('inbox')}
            className={`inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl text-xs font-semibold transition ${
              subView === 'inbox'
                ? 'bg-cyan-600 text-white'
                : 'border border-slate-300 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800'
            }`}
          >
            <Mail className="w-3.5 h-3.5" />
            Inbox Triage ({totalEmails})
          </button>
          <button
            type="button"
            onClick={() => setSubView('projects')}
            className={`inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl text-xs font-semibold transition ${
              subView === 'projects'
                ? 'bg-cyan-600 text-white'
                : 'border border-slate-300 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800'
            }`}
          >
            <FolderKanban className="w-3.5 h-3.5" />
            Synchronized Projects ({projects.length})
          </button>
          <button
            type="button"
            onClick={() => setSubView('audit')}
            className={`inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl text-xs font-semibold transition ${
              subView === 'audit'
                ? 'bg-cyan-600 text-white'
                : 'border border-slate-300 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800'
            }`}
          >
            <History className="w-3.5 h-3.5" />
            Audit Log ({auditLogs.length})
          </button>
        </div>

        <button
          type="button"
          onClick={refreshAll}
          className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs border border-slate-300 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800"
        >
          <RefreshCw className="w-3.5 h-3.5" />
          Refresh Dashboard
        </button>
      </div>

      {/* Main Content Area */}
      {subView === 'inbox' && (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-start">
          {/* Left Feed: Search, Filters, Pagination */}
          <div className="lg:col-span-5 rounded-2xl border border-slate-200 dark:border-slate-800 bg-white/90 dark:bg-navy-900/90 p-4 space-y-3">
            <div className="relative">
              <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
              <input
                type="text"
                value={search}
                onChange={(e) => {
                  setSearch(e.target.value);
                  setPage(1);
                }}
                placeholder="Search subject, sender, rationale..."
                className="w-full rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-navy-950 pl-9 pr-3 py-2 text-xs"
              />
            </div>

            <div className="flex flex-wrap gap-2">
              <select
                value={classificationFilter}
                onChange={(e) => {
                  setClassificationFilter(e.target.value);
                  setPage(1);
                }}
                className="flex-1 min-w-[140px] rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-navy-950 px-2 py-1.5 text-xs"
              >
                {ALL_CLASSIFICATIONS.map((c) => (
                  <option key={c || 'all'} value={c}>
                    {c || 'All Relevant Categories'}
                  </option>
                ))}
              </select>
              <select
                value={approvalFilter}
                onChange={(e) => {
                  setApprovalFilter(e.target.value);
                  setPage(1);
                }}
                className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-navy-950 px-2 py-1.5 text-xs"
              >
                <option value="">All Approval States</option>
                <option value="pending">Pending Review</option>
                <option value="approved">Approved</option>
                <option value="rejected">Rejected</option>
              </select>
              <label className="inline-flex items-center gap-1.5 text-xs px-2 cursor-pointer">
                <input
                  type="checkbox"
                  checked={lowConfOnly}
                  onChange={(e) => {
                    setLowConfOnly(e.target.checked);
                    setPage(1);
                  }}
                  className="accent-cyan-500"
                />
                Low Confidence
              </label>
            </div>

            {loading ? (
              <div className="py-12 text-center text-xs text-slate-500">Loading inbox intelligence...</div>
            ) : emails.length === 0 ? (
              <div className="py-12 px-4 text-center border border-dashed border-slate-300 dark:border-slate-700 rounded-xl space-y-2">
                <Unplug className="w-8 h-8 text-slate-400 mx-auto" />
                <div className="text-sm font-semibold">
                  {accounts.length === 0 ? 'No Email Account Connected Yet' : 'No Matching Synchronized Emails'}
                </div>
                <p className="text-xs text-slate-500 max-w-xs mx-auto">
                  {accounts.length === 0
                    ? 'Connect your Gmail or Outlook account via OAuth 2.0 above to scan client threads securely.'
                    : 'Click Sync Inbox above or adjust your search/date filters. Irrelevant newsletters & spam are automatically excluded.'}
                </p>
              </div>
            ) : (
              <div className="space-y-2 max-h-[620px] overflow-y-auto pr-1">
                {emails.map((em) => (
                  <button
                    key={em.id}
                    type="button"
                    onClick={() => loadEmailDetail(em.id)}
                    className={`w-full text-left rounded-xl border p-3 transition ${
                      selectedEmailId === em.id
                        ? 'border-cyan-500 bg-cyan-500/10'
                        : 'border-slate-200 dark:border-slate-800 hover:border-cyan-500/40 bg-slate-50/60 dark:bg-navy-950/60'
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-[11px] font-mono text-cyan-600 dark:text-cyan-400 truncate">
                        {em.classification} · {Math.round(em.classification_confidence * 100)}%
                      </span>
                      <span className="text-[10px] font-mono text-slate-400 shrink-0">
                        {new Date(em.sent_at).toLocaleDateString()}
                      </span>
                    </div>
                    <div className="text-xs font-semibold mt-1 truncate">{em.subject}</div>
                    <div className="text-[11px] text-slate-500 truncate">{em.sender_email}</div>
                    <div className="flex flex-wrap gap-1.5 mt-2">
                      <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-slate-200 dark:bg-slate-800">
                        {em.approval_status}
                      </span>
                      {em.match_status === 'needs_confirmation' && (
                        <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-amber-500/15 text-amber-500">
                          Confirm Match
                        </span>
                      )}
                      {em.needs_manual_review && (
                        <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-amber-500/15 text-amber-500">
                          Review
                        </span>
                      )}
                      {em.conflicts.length > 0 && (
                        <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-red-500/15 text-red-400">
                          {em.conflicts.length} Conflict(s)
                        </span>
                      )}
                    </div>
                  </button>
                ))}
              </div>
            )}

            {/* Pagination */}
            <div className="flex items-center justify-between pt-2 border-t border-slate-200 dark:border-slate-800 text-xs">
              <span className="text-slate-500">
                Page {page} of {totalPages} ({totalEmails} total)
              </span>
              <div className="flex gap-1.5">
                <button
                  type="button"
                  disabled={page <= 1}
                  onClick={() => setPage((p) => Math.max(1, p - 1))}
                  className="px-2.5 py-1 rounded border border-slate-300 dark:border-slate-700 disabled:opacity-40"
                >
                  Prev
                </button>
                <button
                  type="button"
                  disabled={page >= totalPages}
                  onClick={() => setPage((p) => p + 1)}
                  className="px-2.5 py-1 rounded border border-slate-300 dark:border-slate-700 disabled:opacity-40"
                >
                  Next
                </button>
              </div>
            </div>
          </div>

          {/* Right Review Workbench */}
          <div className="lg:col-span-7">
            <EmailProjectReviewPanel
              detail={selectedEmailDetail}
              projects={projects}
              loading={detailLoading}
              onConfirmMatch={handleConfirmMatch}
              onApproveOrReject={handleApproveOrReject}
              onResolveConflict={handleResolveConflict}
              onOpenInAnalyzer={onOpenInAnalyzer}
              onNotify={onNotify}
            />
          </div>
        </div>
      )}

      {subView === 'projects' && (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-start">
          <div className="lg:col-span-4 rounded-2xl border border-slate-200 dark:border-slate-800 bg-white/90 dark:bg-navy-900/90 p-4 space-y-2">
            <h3 className="text-xs font-semibold uppercase text-slate-500">Synchronized Projects</h3>
            {projects.length === 0 ? (
              <p className="text-xs text-slate-500 py-8 text-center">
                Approve an email in Inbox Triage to create or synchronize a versioned project brief.
              </p>
            ) : (
              projects.map((p) => (
                <button
                  key={p.id}
                  type="button"
                  onClick={() => loadProjectDetail(p.id)}
                  className={`w-full text-left rounded-xl border p-3 transition ${
                    selectedProjectId === p.id
                      ? 'border-cyan-500 bg-cyan-500/10'
                      : 'border-slate-200 dark:border-slate-800 hover:border-cyan-500/40'
                  }`}
                >
                  <div className="flex items-center justify-between">
                    <span className="font-semibold text-xs truncate">{p.name}</span>
                    <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-cyan-500/15 text-cyan-500">
                      v{p.version}
                    </span>
                  </div>
                  <div className="text-[11px] text-slate-500 mt-0.5">
                    {p.client_email || 'No client email'} · Readiness {p.readiness_score}/100
                  </div>
                </button>
              ))
            )}
          </div>

          <div className="lg:col-span-8 rounded-2xl border border-slate-200 dark:border-slate-800 bg-white/90 dark:bg-navy-900/90 p-5">
            {!selectedProjectDetail ? (
              <div className="text-center text-xs text-slate-500 py-12">
                Select a project on the left to view cumulative requirements traceability, conflicts, and version history.
              </div>
            ) : (
              <div className="space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-200 dark:border-slate-800 pb-3">
                  <div>
                    <h3 className="text-base font-bold">{selectedProjectDetail.name}</h3>
                    <p className="text-xs text-slate-500">
                      Client: {selectedProjectDetail.client_email} · Version v{selectedProjectDetail.version} · Readiness{' '}
                      {selectedProjectDetail.readiness_score}/100 ({selectedProjectDetail.readiness_band})
                    </p>
                  </div>
                </div>

                {/* Conflicts inside Project */}
                {selectedProjectDetail.conflicts.length > 0 && (
                  <div className="space-y-2">
                    <h4 className="text-xs font-semibold text-red-400 flex items-center gap-1.5">
                      <AlertTriangle className="w-3.5 h-3.5" />
                      Project Conflicts ({selectedProjectDetail.conflicts.length})
                    </h4>
                    {selectedProjectDetail.conflicts.map((c, idx) => (
                      <div key={c.id || idx} className="rounded-lg border border-red-500/30 p-3 text-xs space-y-1.5">
                        <div className="flex justify-between">
                          <span className="font-semibold">{c.title}</span>
                          <span className="font-mono text-[11px]">{c.resolution_status}</span>
                        </div>
                        <div className="text-[11px]">
                          Existing: "{c.existing_quote}" vs Incoming: "{c.new_quote}"
                        </div>
                      </div>
                    ))}
                  </div>
                )}

                {/* Traceability Requirements */}
                <div className="space-y-2">
                  <h4 className="text-xs font-semibold uppercase text-slate-500">
                    Requirement Traceability Records ({selectedProjectDetail.requirements.length})
                  </h4>
                  <div className="space-y-1.5 max-h-64 overflow-y-auto">
                    {selectedProjectDetail.requirements.map((r) => (
                      <div key={r.id} className="rounded-lg border border-slate-200 dark:border-slate-800 p-2.5 text-xs">
                        <div className="flex items-center justify-between gap-2">
                          <span className="font-semibold flex items-center gap-1.5">
                            <CheckCircle2 className="w-3.5 h-3.5 text-emerald-500" />
                            {r.title}
                          </span>
                          <span className="font-mono text-[10px] px-1.5 py-0.5 rounded bg-slate-200 dark:bg-slate-800">
                            v{r.version} · {r.status}
                          </span>
                        </div>
                        <div className="font-mono text-[11px] text-slate-500 mt-1">"{r.evidence_quote}"</div>
                        <div className="text-[10px] text-slate-400 mt-0.5">
                          {r.sender_email} · {r.sent_at} · {r.source_reference}
                        </div>
                      </div>
                    ))}
                  </div>
                </div>

                {/* Version Control History */}
                <div className="space-y-1.5">
                  <h4 className="text-xs font-semibold uppercase text-slate-500">
                    Requirement Version Control ({selectedProjectDetail.versions.length})
                  </h4>
                  {selectedProjectDetail.versions.map((v) => (
                    <div
                      key={v.id}
                      className="rounded-lg border border-slate-200 dark:border-slate-800 px-3 py-2 text-xs flex justify-between gap-2"
                    >
                      <span>
                        <strong className="font-mono text-cyan-500">v{v.version_number}</strong> — {v.change_summary}
                      </span>
                      <span className="text-[11px] font-mono text-slate-400 shrink-0">
                        {new Date(v.created_at).toLocaleString()}
                      </span>
                    </div>
                  ))}
                </div>

                {/* Improvement 2 & 3: Reconciliation, Client Portal Links, Immutable Baselines, Diff & Change Requests */}
                <VersionDiffLedgerView
                  project={selectedProjectDetail}
                  onRefreshProject={() => loadProjectDetail(selectedProjectDetail.id)}
                  onNotify={onNotify}
                />
              </div>
            )}
          </div>
        </div>
      )}

      {subView === 'audit' && (
        <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white/90 dark:bg-navy-900/90 p-4">
          <h3 className="text-xs font-semibold uppercase text-slate-500 mb-3">
            Synchronization &amp; Security Audit Trail
          </h3>
          {auditLogs.length === 0 ? (
            <p className="text-xs text-slate-500 py-8 text-center">No audit events recorded yet.</p>
          ) : (
            <div className="space-y-1.5 max-h-[480px] overflow-y-auto">
              {auditLogs.map((log) => (
                <div
                  key={log.id}
                  className="rounded-lg border border-slate-200 dark:border-slate-800 px-3 py-2 text-xs flex flex-wrap items-center justify-between gap-2"
                >
                  <div>
                    <span className="font-mono font-semibold text-cyan-600 dark:text-cyan-400">{log.action}</span>{' '}
                    <span className="text-slate-500">
                      ({log.resource_type}: {log.resource_id})
                    </span>
                  </div>
                  <span className="font-mono text-[11px] text-slate-400">
                    {new Date(log.created_at).toLocaleString()}
                  </span>
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
};

const KpiCard: React.FC<{ label: string; value: string; accent?: string; mono?: boolean }> = ({
  label,
  value,
  accent = '',
  mono = true,
}) => (
  <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white/80 dark:bg-navy-900/80 px-3 py-2">
    <div className="text-[10px] font-mono uppercase text-slate-500 truncate">{label}</div>
    <div className={`text-sm sm:text-base font-bold truncate mt-0.5 ${mono ? 'font-mono' : ''} ${accent}`} title={value}>
      {value}
    </div>
  </div>
);
