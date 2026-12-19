import React, { useCallback, useEffect, useState } from 'react';
import {
  AlertTriangle,
  CheckCircle2,
  Clock,
  FileCheck2,
  GitCompare,
  Lock,
  MessageSquare,
  Send,
  ShieldAlert,
  ShieldCheck,
  XCircle,
} from 'lucide-react';
import { ClientPortalView } from '../types';

const API_BASE = (import.meta.env.VITE_API_BASE_URL || '').replace(/\/$/, '');

interface ClientPortalPageProps {
  portalToken: string;
}

const STATUS_BADGE: Record<string, string> = {
  Confirmed: 'bg-emerald-500/15 text-emerald-600 dark:text-emerald-300 border-emerald-500/30',
  Approved: 'bg-emerald-500/15 text-emerald-600 dark:text-emerald-300 border-emerald-500/30',
  'Requires Clarification': 'bg-amber-500/15 text-amber-600 dark:text-amber-300 border-amber-500/30',
  Missing: 'bg-red-500/15 text-red-600 dark:text-red-300 border-red-500/30',
  'Suggested — Requires Client Approval':
    'bg-cyan-500/15 text-cyan-600 dark:text-cyan-300 border-cyan-500/30',
  Rejected: 'bg-red-500/15 text-red-600 dark:text-red-300 border-red-500/30',
  Contradicted: 'bg-red-500/20 text-red-600 dark:text-red-300 border-red-500/40',
};

export const ClientPortalPage: React.FC<ClientPortalPageProps> = ({ portalToken }) => {
  const [portal, setPortal] = useState<ClientPortalView | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  // OTP Verification State
  const [otpInput, setOtpInput] = useState('');
  const [devOtpHint, setDevOtpHint] = useState<string | null>(null);

  // Direct clarification inputs keyed by question.id
  const [answers, setAnswers] = useState<Record<string, string>>({});
  const [answerComments, setAnswerComments] = useState<Record<string, string>>({});
  const [answerTypes, setAnswerTypes] = useState<Record<string, string>>({});

  // Clause comments & alternate wording keyed by clause_id
  const [clauseNotes, setClauseNotes] = useState<Record<string, string>>({});
  const [clauseWording, setClauseWording] = useState<Record<string, string>>({});

  // Sign-off form state
  const [approverName, setApproverName] = useState('');
  const [ackVersion, setAckVersion] = useState('');
  const [approvalStatement, setApprovalStatement] = useState(
    'I confirm the verified requirements, approved scope clauses, and exclusions above represent our agreed baseline.'
  );
  const [deferredAck, setDeferredAck] = useState(false);

  const loadPortal = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await fetch(`${API_BASE}/api/portal/${encodeURIComponent(portalToken)}`);
      const data = await res.json();
      if (!res.ok) {
        throw new Error(typeof data.detail === 'string' ? data.detail : 'Unable to load client sign-off portal.');
      }
      setPortal(data);
      setApproverName((prev) => prev || data.client_name || data.client_email || '');
      setAckVersion((prev) => prev || data.target_version_label || 'draft');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to load portal.');
    } finally {
      setLoading(false);
    }
  }, [portalToken]);

  useEffect(() => {
    loadPortal();
  }, [loadPortal]);

  const requestOtp = async () => {
    setBusy(true);
    setError(null);
    try {
      const res = await fetch(`${API_BASE}/api/portal/${encodeURIComponent(portalToken)}/otp/request`, {
        method: 'POST',
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || 'Could not issue verification code.');
      setNotice(data.delivery_note);
      if (data.otp_preview_code) setDevOtpHint(data.otp_preview_code);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'OTP request failed.');
    } finally {
      setBusy(false);
    }
  };

  const verifyOtp = async () => {
    setBusy(true);
    setError(null);
    try {
      const res = await fetch(`${API_BASE}/api/portal/${encodeURIComponent(portalToken)}/otp/verify`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ otp_code: otpInput }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || 'Invalid verification code.');
      setNotice('Identity verified. Formal approval actions unlocked.');
      await loadPortal();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'OTP verification failed.');
    } finally {
      setBusy(false);
    }
  };

  const submitClarification = async (qId: string, linkedSlot: string) => {
    const val = (answers[qId] || '').trim();
    if (!val) {
      setError('Please enter your response before submitting.');
      return;
    }
    setBusy(true);
    setError(null);
    try {
      const res = await fetch(`${API_BASE}/api/portal/${encodeURIComponent(portalToken)}/clarify`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          question_id: qId,
          linked_slot: linkedSlot,
          response_type: answerTypes[qId] || 'text',
          response_value: val,
          comment: answerComments[qId] || '',
        }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || 'Could not submit clarification.');
      setPortal(data.portal);
      setNotice(
        `Response saved & verified (${data.reconciliation?.readiness_reason || 'Updated readiness'}).`
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Clarification failed.');
    } finally {
      setBusy(false);
    }
  };

  const decideClause = async (
    clauseId: string,
    topic: string,
    clauseText: string,
    decision: 'approved' | 'rejected' | 'modification_requested'
  ) => {
    setBusy(true);
    setError(null);
    try {
      const res = await fetch(
        `${API_BASE}/api/portal/${encodeURIComponent(portalToken)}/clauses/${encodeURIComponent(clauseId)}/decide`,
        {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            decision,
            clause_topic: topic,
            clause_text: clauseText,
            alternative_wording: clauseWording[clauseId] || '',
            client_comment: clauseNotes[clauseId] || '',
          }),
        }
      );
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || 'Could not record clause decision.');
      setPortal(data.portal);
      setNotice(`Scope Shield clause "${topic}" marked ${decision.replace('_', ' ')}.`);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Clause decision failed.');
    } finally {
      setBusy(false);
    }
  };

  const approveBaseline = async () => {
    if (!portal) return;
    setBusy(true);
    setError(null);
    try {
      const res = await fetch(
        `${API_BASE}/api/portal/${encodeURIComponent(portalToken)}/approve-baseline`,
        {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            approver_name: approverName,
            approver_email: portal.client_email,
            acknowledged_version_label: ackVersion,
            approval_statement: approvalStatement,
            bump: portal.brief_versions.length === 0 ? 'major' : 'minor',
            deferred_acknowledged: deferredAck,
          }),
        }
      );
      const data = await res.json();
      if (!res.ok) {
        const msg =
          typeof data.detail === 'object' && data.detail?.blockers
            ? `${data.detail.message} ${data.detail.blockers.join(' ')}`
            : data.detail || 'Baseline approval blocked.';
        throw new Error(msg);
      }
      setPortal(data.portal);
      setNotice(
        `Immutable baseline ${data.version.version_label} locked (SHA-256: ${data.version.document_sha256.slice(0, 16)}...).`
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Approval failed.');
    } finally {
      setBusy(false);
    }
  };

  const decideChangeRequest = async (
    scrId: string,
    decision: 'Approved' | 'Rejected' | 'Under Review'
  ) => {
    setBusy(true);
    setError(null);
    try {
      const res = await fetch(
        `${API_BASE}/api/portal/${encodeURIComponent(portalToken)}/change-requests/${encodeURIComponent(scrId)}/decide`,
        {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            decision,
            client_comment: `Client response via sign-off portal: ${decision}`,
          }),
        }
      );
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || 'Could not update change request.');
      setPortal(data.portal);
      setNotice(`Scope change request updated to "${decision}".`);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Change request decision failed.');
    } finally {
      setBusy(false);
    }
  };

  if (loading) {
    return (
      <div className="min-h-screen bg-slate-950 text-slate-100 flex items-center justify-center p-6">
        <div className="text-center space-y-2">
          <Lock className="w-8 h-8 text-cyan-400 mx-auto animate-pulse" />
          <div className="text-sm font-mono">Loading scoped IntentLock Client Portal...</div>
        </div>
      </div>
    );
  }

  if (error && !portal) {
    return (
      <div className="min-h-screen bg-slate-950 text-slate-100 flex items-center justify-center p-6">
        <div className="max-w-md w-full rounded-2xl border border-red-500/40 bg-slate-900 p-6 text-center space-y-3">
          <ShieldAlert className="w-10 h-10 text-red-400 mx-auto" />
          <h1 className="text-lg font-bold">Client Portal Access Denied</h1>
          <p className="text-xs text-slate-300">{error}</p>
        </div>
      </div>
    );
  }

  if (!portal) return null;

  return (
    <div className="min-h-screen bg-slate-50 dark:bg-slate-950 text-slate-900 dark:text-slate-100 pb-16">
      {/* Client Header */}
      <header className="border-b border-slate-200 dark:border-slate-800 bg-white/95 dark:bg-slate-900/95 sticky top-0 z-20 backdrop-blur">
        <div className="max-w-5xl mx-auto px-4 sm:px-6 py-3.5 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <img src="/logo-mark.png" alt="IntentLock" className="w-9 h-9 rounded-lg border border-cyan-500/40" />
            <div>
              <div className="text-sm font-bold flex items-center gap-2">
                <span>IntentLock Client Review &amp; Sign-Off Portal</span>
                <span className="text-[11px] font-mono px-2 py-0.5 rounded bg-cyan-500/15 text-cyan-600 dark:text-cyan-300">
                  {portal.target_version_label}
                </span>
              </div>
              <div className="text-xs text-slate-500">
                Project: <strong>{portal.project_name}</strong> · Invited Reviewer: {portal.client_email}
              </div>
            </div>
          </div>

          <div className="flex items-center gap-3">
            <div className="text-right">
              <div className="text-[10px] font-mono uppercase text-slate-500">Scope Readiness</div>
              <div className="text-sm font-bold text-cyan-600 dark:text-cyan-400">
                {portal.readiness_score}/100 · {portal.readiness_band}
              </div>
            </div>
          </div>
        </div>
      </header>

      <main className="max-w-5xl mx-auto px-4 sm:px-6 pt-6 space-y-6">
        {notice && (
          <div className="rounded-xl border border-emerald-500/40 bg-emerald-500/10 px-4 py-3 text-xs text-emerald-700 dark:text-emerald-200 flex items-center justify-between">
            <span>{notice}</span>
            <button type="button" onClick={() => setNotice(null)} className="font-mono text-[11px] underline">
              Dismiss
            </button>
          </div>
        )}
        {error && (
          <div className="rounded-xl border border-red-500/40 bg-red-500/10 px-4 py-3 text-xs text-red-700 dark:text-red-200">
            {error}
          </div>
        )}

        {/* OTP Challenge Gate if enabled */}
        {portal.otp_required && !portal.otp_verified && (
          <section className="rounded-2xl border border-amber-500/40 bg-amber-500/10 p-5 space-y-3">
            <div className="flex items-center gap-2 text-sm font-bold text-amber-600 dark:text-amber-300">
              <Lock className="w-4 h-4" />
              Identity Verification Required for Formal Approval
            </div>
            <p className="text-xs text-slate-600 dark:text-slate-300">
              This brief link requires a one-time 6-digit verification code for {portal.client_email} before approving clauses or signing off the baseline.
            </p>
            <div className="flex flex-wrap items-center gap-2">
              <button
                type="button"
                disabled={busy}
                onClick={requestOtp}
                className="px-3 py-1.5 rounded-lg text-xs font-semibold bg-amber-600 text-white hover:bg-amber-500"
              >
                Request Verification Code
              </button>
              <input
                type="text"
                value={otpInput}
                onChange={(e) => setOtpInput(e.target.value)}
                placeholder="Enter 6-digit code"
                className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-1.5 text-xs w-40 font-mono"
              />
              <button
                type="button"
                disabled={busy || !otpInput.trim()}
                onClick={verifyOtp}
                className="px-3 py-1.5 rounded-lg text-xs font-semibold bg-emerald-600 text-white hover:bg-emerald-500 disabled:opacity-50"
              >
                Verify Identity
              </button>
              {devOtpHint && (
                <span className="text-[11px] font-mono text-slate-500">Preview code: {devOtpHint}</span>
              )}
            </div>
          </section>
        )}

        {/* 1. Overview */}
        <section className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5 space-y-3">
          <h2 className="text-base font-bold">{portal.overview.project_title}</h2>
          {portal.overview.project_objective && (
            <p className="text-xs text-slate-600 dark:text-slate-300">{portal.overview.project_objective}</p>
          )}
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 pt-2 border-t border-slate-200 dark:border-slate-800 text-xs">
            <div>
              <div className="text-[10px] font-mono uppercase text-slate-500">Timeline</div>
              <div className="font-medium mt-0.5">{portal.overview.timeline || '[Pending Clarification]'}</div>
            </div>
            <div>
              <div className="text-[10px] font-mono uppercase text-slate-500">Budget</div>
              <div className="font-medium mt-0.5">{portal.overview.budget || '[Pending Clarification]'}</div>
            </div>
            <div>
              <div className="text-[10px] font-mono uppercase text-slate-500">Active Approved Baseline</div>
              <div className="font-medium mt-0.5">{portal.active_baseline_label || 'Not yet formally locked'}</div>
            </div>
          </div>
        </section>

        {/* 2. Verified Requirements (With Original Quotes) */}
        <section className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5 space-y-3">
          <h3 className="text-sm font-bold flex items-center gap-2">
            <CheckCircle2 className="w-4 h-4 text-emerald-500" />
            Verified Project Requirements ({portal.confirmed_requirements.length})
          </h3>
          {portal.confirmed_requirements.length === 0 ? (
            <p className="text-xs text-slate-500">No verified requirements locked yet.</p>
          ) : (
            <div className="space-y-2">
              {portal.confirmed_requirements.map((r) => (
                <div key={r.id} className="rounded-xl border border-emerald-500/25 bg-emerald-500/5 p-3 text-xs space-y-1">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-semibold">{r.title}</span>
                    <span className={`text-[10px] font-mono px-2 py-0.5 rounded border ${STATUS_BADGE[r.visual_status] || ''}`}>
                      {r.visual_status}
                    </span>
                  </div>
                  <p className="text-slate-600 dark:text-slate-300">{r.description}</p>
                  {r.evidence_quote && (
                    <div className="font-mono text-[11px] text-slate-500 bg-white/60 dark:bg-slate-950/60 px-2.5 py-1.5 rounded">
                      Quoted Evidence: "{r.evidence_quote}"
                    </div>
                  )}
                </div>
              ))}
            </div>
          )}
        </section>

        {/* 3. Deliverables & Acceptance Criteria */}
        <section className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5 space-y-3">
          <h3 className="text-sm font-bold">Deliverables &amp; Acceptance Criteria ({portal.deliverables.length})</h3>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-2.5">
            {portal.deliverables.map((d) => (
              <div key={d.id} className="rounded-xl border border-slate-200 dark:border-slate-800 p-3 text-xs space-y-1">
                <div className="font-semibold">{d.name}</div>
                <p className="text-slate-600 dark:text-slate-300">{d.description}</p>
                <div className="text-[11px] text-slate-500">
                  <strong>Acceptance:</strong> {d.acceptance_criteria}
                </div>
              </div>
            ))}
          </div>
        </section>

        {/* 4. Contradictions & Conflicts */}
        {portal.conflicts.length > 0 && (
          <section className="rounded-2xl border border-red-500/40 bg-red-500/5 p-5 space-y-3">
            <h3 className="text-sm font-bold text-red-600 dark:text-red-300 flex items-center gap-2">
              <AlertTriangle className="w-4 h-4" />
              Requirement Contradictions ({portal.conflicts.length})
            </h3>
            {portal.conflicts.map((c) => (
              <div key={c.id} className="rounded-xl border border-red-500/30 bg-white dark:bg-slate-900 p-3 text-xs space-y-1.5">
                <div className="flex items-center justify-between gap-2">
                  <span className="font-semibold">{c.title}</span>
                  <span className={`text-[10px] font-mono px-2 py-0.5 rounded border ${STATUS_BADGE[c.visual_status] || ''}`}>
                    {c.visual_status}
                  </span>
                </div>
                <p>{c.description}</p>
                <div className="text-[11px] font-mono text-slate-500">
                  Existing: "{c.existing_quote}" vs New: "{c.new_quote}"
                </div>
              </div>
            ))}
          </section>
        )}

        {/* 5. Direct Client Clarification Questions */}
        <section className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5 space-y-3">
          <h3 className="text-sm font-bold flex items-center gap-2">
            <MessageSquare className="w-4 h-4 text-amber-500" />
            Missing Decisions &amp; Clarification Questions ({portal.questions.length})
          </h3>
          <div className="space-y-3">
            {portal.questions.map((q) => (
              <div key={q.id} className="rounded-xl border border-slate-200 dark:border-slate-800 p-3.5 space-y-2 text-xs">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="font-semibold">
                    [{q.priority.toUpperCase()}] {q.question}
                  </span>
                  <span className={`text-[10px] font-mono px-2 py-0.5 rounded border ${STATUS_BADGE[q.visual_status] || ''}`}>
                    {q.reconciliation_status}
                  </span>
                </div>
                {q.evidence_quote && (
                  <div className="text-[11px] font-mono text-emerald-600 dark:text-emerald-300">
                    Verified Reply Quote: "{q.evidence_quote}"
                  </div>
                )}
                <div className="flex flex-wrap gap-2 items-center pt-1">
                  <select
                    value={answerTypes[q.id] || 'text'}
                    onChange={(e) => setAnswerTypes((prev) => ({ ...prev, [q.id]: e.target.value }))}
                    className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-2 py-1.5 text-xs"
                  >
                    <option value="text">Short Response</option>
                    <option value="long_text">Detailed Specification</option>
                    <option value="date">Target Date</option>
                    <option value="number">Budget / Count</option>
                  </select>
                  <input
                    type={answerTypes[q.id] === 'date' ? 'date' : answerTypes[q.id] === 'number' ? 'number' : 'text'}
                    value={answers[q.id] ?? ''}
                    onChange={(e) => setAnswers((prev) => ({ ...prev, [q.id]: e.target.value }))}
                    placeholder="Provide exact detail (e.g., Launch on June 30, 2026; fixed budget $6,500)..."
                    className="flex-1 min-w-[220px] rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-1.5 text-xs"
                  />
                  <input
                    type="text"
                    value={answerComments[q.id] ?? ''}
                    onChange={(e) => setAnswerComments((prev) => ({ ...prev, [q.id]: e.target.value }))}
                    placeholder="Optional comment"
                    className="w-40 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-2.5 py-1.5 text-xs"
                  />
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() => submitClarification(q.id, q.linked_slot)}
                    className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-cyan-600 hover:bg-cyan-500 text-white font-semibold disabled:opacity-50"
                  >
                    <Send className="w-3.5 h-3.5" />
                    Submit Answer
                  </button>
                </div>
              </div>
            ))}
          </div>
        </section>

        {/* 6. Scope Shield Clauses Approval */}
        <section className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5 space-y-3">
          <h3 className="text-sm font-bold flex items-center gap-2">
            <ShieldCheck className="w-4 h-4 text-cyan-500" />
            Scope Shield Boundary Clauses ({portal.scope_shield_clauses.length})
          </h3>
          <p className="text-xs text-slate-500">
            Suggested clauses never become binding commitments until you explicitly approve or modify them below.
          </p>
          <div className="space-y-3">
            {portal.scope_shield_clauses.map((cl) => (
              <div key={cl.clause_id} className="rounded-xl border border-slate-200 dark:border-slate-800 p-3.5 space-y-2 text-xs">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="font-semibold">{cl.topic}</span>
                  <span className={`text-[10px] font-mono px-2 py-0.5 rounded border ${STATUS_BADGE[cl.portal_status] || ''}`}>
                    {cl.portal_status}
                  </span>
                </div>
                <p className="text-slate-600 dark:text-slate-300">{cl.clause_text}</p>
                <div className="flex flex-wrap gap-2">
                  <input
                    type="text"
                    value={clauseWording[cl.clause_id] || ''}
                    onChange={(e) => setClauseWording((prev) => ({ ...prev, [cl.clause_id]: e.target.value }))}
                    placeholder="Optional alternative wording..."
                    className="flex-1 min-w-[200px] rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-2.5 py-1 text-xs"
                  />
                  <input
                    type="text"
                    value={clauseNotes[cl.clause_id] || ''}
                    onChange={(e) => setClauseNotes((prev) => ({ ...prev, [cl.clause_id]: e.target.value }))}
                    placeholder="Comment..."
                    className="w-44 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-2.5 py-1 text-xs"
                  />
                </div>
                <div className="flex flex-wrap gap-2 pt-1">
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() => decideClause(cl.clause_id, cl.topic, cl.clause_text, 'approved')}
                    className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white font-semibold"
                  >
                    <CheckCircle2 className="w-3 h-3" />
                    Approve Clause
                  </button>
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() => decideClause(cl.clause_id, cl.topic, cl.clause_text, 'modification_requested')}
                    className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg border border-amber-500/40 text-amber-600 dark:text-amber-300"
                  >
                    Request Modification
                  </button>
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() => decideClause(cl.clause_id, cl.topic, cl.clause_text, 'rejected')}
                    className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg border border-red-500/40 text-red-600 dark:text-red-300"
                  >
                    <XCircle className="w-3 h-3" />
                    Reject
                  </button>
                </div>
              </div>
            ))}
          </div>
        </section>

        {/* 7. Pending Change Requests */}
        {portal.change_requests.length > 0 && (
          <section className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5 space-y-3">
            <h3 className="text-sm font-bold flex items-center gap-2">
              <GitCompare className="w-4 h-4 text-cyan-500" />
              Scope Change Requests ({portal.change_requests.length})
            </h3>
            {portal.change_requests.map((cr) => (
              <div key={cr.id} className="rounded-xl border border-slate-200 dark:border-slate-800 p-3.5 space-y-2 text-xs">
                <div className="flex items-center justify-between gap-2">
                  <span className="font-semibold">{cr.title}</span>
                  <span className="font-mono text-[11px] px-2 py-0.5 rounded bg-cyan-500/15 text-cyan-600 dark:text-cyan-300">
                    {cr.lifecycle_status}
                  </span>
                </div>
                <p className="text-slate-600 dark:text-slate-300">{cr.description}</p>
                {cr.lifecycle_status === 'Awaiting Client Approval' && (
                  <div className="flex gap-2 pt-1">
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() => decideChangeRequest(cr.id, 'Approved')}
                      className="px-3 py-1 rounded-lg bg-emerald-600 text-white font-semibold"
                    >
                      Approve Change Request
                    </button>
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() => decideChangeRequest(cr.id, 'Rejected')}
                      className="px-3 py-1 rounded-lg border border-red-500/40 text-red-500"
                    >
                      Reject Change
                    </button>
                  </div>
                )}
              </div>
            ))}
          </section>
        )}

        {/* 8. Formal Brief Sign-Off */}
        <section className="rounded-2xl border border-cyan-500/35 bg-white dark:bg-slate-900 p-5 space-y-4">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-bold flex items-center gap-2">
              <FileCheck2 className="w-4 h-4 text-cyan-500" />
              Formal Project Brief Baseline Sign-Off
            </h3>
            <span className="text-[11px] font-mono text-slate-500">Creates immutable SHA-256 snapshot</span>
          </div>

          {!portal.can_sign_off && (
            <div className="rounded-xl border border-red-500/40 bg-red-500/10 p-3 text-xs text-red-700 dark:text-red-200 space-y-1">
              <div className="font-semibold">Sign-Off Blocked Until Mandatory Items Are Resolved:</div>
              <ul className="list-disc pl-5">
                {portal.sign_off_blockers.map((b, i) => (
                  <li key={i}>{b}</li>
                ))}
              </ul>
            </div>
          )}

          {portal.optional_deferred_items.length > 0 && (
            <label className="flex items-start gap-2 text-xs cursor-pointer">
              <input
                type="checkbox"
                checked={deferredAck}
                onChange={(e) => setDeferredAck(e.target.checked)}
                className="mt-0.5 accent-cyan-600"
              />
              <span>
                I acknowledge {portal.optional_deferred_items.length} optional deferred item(s) remain outside this baseline unless separately scoped.
              </span>
            </label>
          )}

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
            <div>
              <label className="block text-[11px] font-mono text-slate-500 mb-1">Approver Full Name</label>
              <input
                type="text"
                value={approverName}
                onChange={(e) => setApproverName(e.target.value)}
                className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2"
              />
            </div>
            <div>
              <label className="block text-[11px] font-mono text-slate-500 mb-1">
                Confirm Version Label ({portal.target_version_label})
              </label>
              <input
                type="text"
                value={ackVersion}
                onChange={(e) => setAckVersion(e.target.value)}
                className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 font-mono"
              />
            </div>
          </div>
          <textarea
            rows={2}
            value={approvalStatement}
            onChange={(e) => setApprovalStatement(e.target.value)}
            className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-xs"
          />
          <button
            type="button"
            disabled={busy || !portal.can_sign_off}
            onClick={approveBaseline}
            className="inline-flex items-center gap-2 px-4 py-2 rounded-xl text-xs font-bold bg-emerald-600 hover:bg-emerald-500 text-white disabled:opacity-40"
          >
            <Lock className="w-4 h-4" />
            Formally Approve &amp; Lock Immutable Brief Baseline
          </button>

          {portal.brief_versions.length > 0 && (
            <div className="pt-3 border-t border-slate-200 dark:border-slate-800 space-y-2">
              <div className="text-xs font-semibold flex items-center gap-1.5">
                <Clock className="w-3.5 h-3.5 text-slate-400" />
                Approved Immutable Baselines ({portal.brief_versions.length})
              </div>
              {portal.brief_versions.map((v) => (
                <div
                  key={v.id}
                  className="rounded-lg border border-emerald-500/30 bg-emerald-500/5 px-3 py-2 text-[11px] flex flex-wrap justify-between gap-2"
                >
                  <span>
                    <strong className="font-mono text-emerald-600 dark:text-emerald-300">{v.version_label}</strong> ·{' '}
                    Approved by {v.approver_name} ({v.approver_email})
                  </span>
                  <span className="font-mono text-slate-500">
                    SHA-256: {v.document_sha256.slice(0, 14)}… · {new Date(v.approved_at_utc).toLocaleString()}
                  </span>
                </div>
              ))}
            </div>
          )}
        </section>
      </main>
    </div>
  );
};
