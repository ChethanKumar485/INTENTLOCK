import React, { useEffect, useState } from 'react';
import {
  Activity,
  Copy,
  Edit3,
  FlaskConical,
  Loader2,
  Plus,
  RotateCcw,
  Shield,
  ShieldAlert,
  ShieldCheck,
  SlidersHorizontal,
  Terminal,
} from 'lucide-react';
import {
  ReadinessAssessment,
  ScopeShieldClause,
  VerificationAuditEntry,
} from '../types';

const API_BASE = (import.meta.env.VITE_API_BASE_URL || '').replace(/\/$/, '');

interface Props {
  readiness: ReadinessAssessment;
  scopeShield: ScopeShieldClause[];
  auditLog: VerificationAuditEntry[];
  riskIndicators: string[];
  sourceText?: string;
  thresholds: {
    not_ready_max: number;
    clarification_required_max: number;
    nearly_ready_max: number;
  };
  searchQuery?: string;
  focusSection?: 'readiness' | 'scope_shield';
  onChangeScopeShield: (clauses: ScopeShieldClause[]) => void;
  onResetScopeShield?: () => void;
  onCopyScopeShield?: (text: string) => void;
  onRecomputeWithThresholds: (thresholds: {
    not_ready_max: number;
    clarification_required_max: number;
    nearly_ready_max: number;
  }) => void;
}

export const ScopeShieldReadinessTab: React.FC<Props> = ({
  readiness,
  scopeShield,
  auditLog,
  riskIndicators,
  sourceText,
  thresholds,
  searchQuery = '',
  focusSection,
  onChangeScopeShield,
  onResetScopeShield,
  onCopyScopeShield,
  onRecomputeWithThresholds,
}) => {
  const [notReadyMax, setNotReadyMax] = useState(thresholds.not_ready_max);
  const [clarMax, setClarMax] = useState(thresholds.clarification_required_max);
  const [nearlyMax, setNearlyMax] = useState(thresholds.nearly_ready_max);

  const [editingId, setEditingId] = useState<string | null>(null);
  const [customTopic, setCustomTopic] = useState('');
  const [customClause, setCustomClause] = useState('');
  const [customRationale, setCustomRationale] = useState('');
  const [showAddCustom, setShowAddCustom] = useState(false);

  // Stage 4 Live Hallucination Stress-Test Sandbox
  const [probeTitle, setProbeTitle] = useState('Budget: $5,000 fixed');
  const [probeDesc, setProbeDesc] = useState('Client confirmed a fixed $5,000 budget and 5-page delivery.');
  const [probeQuote, setProbeQuote] = useState('$5,000 fixed');
  const [probeSlot, setProbeSlot] = useState('budget');
  const [probeLoading, setProbeLoading] = useState(false);
  const [probeError, setProbeError] = useState<string | null>(null);
  const [probeResult, setProbeResult] = useState<{
    rejected_count: number;
    audit: VerificationAuditEntry[];
  } | null>(null);

  const runLiveGateProbe = async (overrides?: {
    title: string;
    description: string;
    quote: string;
    slot: string;
  }) => {
    if (!sourceText?.trim()) return;
    const t = overrides?.title ?? probeTitle;
    const d = overrides?.description ?? probeDesc;
    const q = overrides?.quote ?? probeQuote;
    const s = overrides?.slot ?? probeSlot;
    if (overrides) {
      setProbeTitle(t);
      setProbeDesc(d);
      setProbeQuote(q);
      setProbeSlot(s);
    }
    setProbeLoading(true);
    setProbeError(null);
    try {
      const resp = await fetch(`${API_BASE}/api/validate`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          raw_text: sourceText,
          candidates: [
            {
              id: `PROBE-${Date.now().toString().slice(-4)}`,
              ontology_slot: s,
              title: t,
              description: d,
              evidence_quote: q,
              claimed_state: 'confirmed',
              extraction_source: 'ollama_llm',
              category_tag: 'probe',
            },
          ],
        }),
      });
      const data = await resp.json().catch(() => ({}));
      if (!resp.ok) {
        setProbeError(data.detail || `Validation failed (HTTP ${resp.status})`);
        return;
      }
      setProbeResult({
        rejected_count: data.rejected_count ?? 0,
        audit: data.audit || [],
      });
    } catch (err) {
      setProbeError(err instanceof Error ? err.message : 'Unable to reach /api/validate');
    } finally {
      setProbeLoading(false);
    }
  };

  useEffect(() => {
    setNotReadyMax(thresholds.not_ready_max);
    setClarMax(thresholds.clarification_required_max);
    setNearlyMax(thresholds.nearly_ready_max);
  }, [thresholds]);

  useEffect(() => {
    if (focusSection === 'scope_shield') {
      document.getElementById('scope-shield-section')?.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }
  }, [focusSection]);

  const toggleClause = (id: string, field: 'included' | 'client_confirmed') => {
    onChangeScopeShield(
      scopeShield.map((c) => (c.id === id ? { ...c, [field]: !c[field] } : c))
    );
  };

  const updateClauseText = (id: string, text: string) => {
    onChangeScopeShield(
      scopeShield.map((c) => (c.id === id ? { ...c, clause_text: text } : c))
    );
  };

  const handleAddCustomClause = () => {
    if (!customTopic.trim() || !customClause.trim()) return;
    const next: ScopeShieldClause = {
      id: `SHIELD-CUSTOM-${Date.now().toString().slice(-4)}`,
      topic: customTopic.trim(),
      clause_text: customClause.trim(),
      rationale:
        customRationale.trim() || 'User-added boundary clause to protect Phase 1 delivery against scope creep.',
      label: 'Suggested — Requires Client Approval',
      client_confirmed: false,
      included: true,
    };
    onChangeScopeShield([...scopeShield, next]);
    setCustomTopic('');
    setCustomClause('');
    setCustomRationale('');
    setShowAddCustom(false);
  };

  const buildScopeShieldCopyText = () => {
    const active = scopeShield.filter((c) => c.included);
    const lines = [
      'SCOPE SHIELD — BOUNDARY & EXCLUSION CLAUSES',
      '(All suggested items require explicit client approval before contracting)',
      '',
    ];
    for (const c of active) {
      const status = c.client_confirmed ? 'Client Confirmed Exclusion' : c.label;
      lines.push(`- ${c.topic} [${status}]`);
      lines.push(`  Clause: ${c.clause_text}`);
      lines.push(`  Why it matters: ${c.rationale}`);
    }
    return lines.join('\n');
  };

  const q = searchQuery.trim().toLowerCase();
  const filteredClauses = scopeShield.filter(
    (c) =>
      !q ||
      c.topic.toLowerCase().includes(q) ||
      c.clause_text.toLowerCase().includes(q) ||
      c.rationale.toLowerCase().includes(q)
  );
  const includedCount = scopeShield.filter((c) => c.included).length;
  const confirmedExclCount = scopeShield.filter((c) => c.included && c.client_confirmed).length;

  const scoreBarCls =
    readiness.score >= 90
      ? 'bg-emerald-500'
      : readiness.score >= 70
      ? 'bg-cyan-500'
      : readiness.score >= 40
      ? 'bg-amber-500'
      : 'bg-red-500';

  return (
    <div className="space-y-6">
      {/* Scope Readiness Intelligence */}
      <section className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-navy-950/70 p-4 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="text-sm font-semibold flex items-center gap-1.5">
            <Activity className="w-4 h-4 text-cyan-500" />
            Scope Readiness Intelligence
          </h3>
          <span className="font-mono text-sm font-bold text-cyan-600 dark:text-cyan-400">
            {readiness.score} / 100 · {readiness.band}
          </span>
        </div>

        <div className="w-full h-2.5 rounded-full bg-slate-200 dark:bg-slate-800 overflow-hidden">
          <div className={`h-full transition-all duration-300 ${scoreBarCls}`} style={{ width: `${readiness.score}%` }} />
        </div>

        <p className="text-xs text-slate-600 dark:text-slate-300">{readiness.summary}</p>
        <p className="text-[11px] font-mono text-slate-500 dark:text-slate-400">{readiness.disclaimer}</p>

        {/* Breakdown chips */}
        <div className="grid grid-cols-2 sm:grid-cols-5 gap-2 pt-1">
          {Object.entries(readiness.breakdown).map(([k, v]) => (
            <div key={k} className="rounded-lg border border-slate-200 dark:border-slate-800 p-2 text-center">
              <div className="text-[10px] font-mono uppercase text-slate-500 truncate">{k.replace(/_/g, ' ')}</div>
              <div className="text-xs font-bold font-mono mt-0.5">{v}</div>
            </div>
          ))}
        </div>

        {/* Deductions */}
        {readiness.deductions.length > 0 && (
          <div className="space-y-1.5 pt-2">
            <div className="text-[11px] font-mono uppercase text-amber-600 dark:text-amber-400">
              Why Points Were Deducted
            </div>
            {readiness.deductions.map((d, i) => (
              <div key={i} className="text-xs rounded-lg bg-amber-500/5 border border-amber-500/25 p-2.5">
                <div className="font-medium">
                  {d.reason}{' '}
                  <span className="font-mono text-amber-600 dark:text-amber-400">(-{d.points_deducted} pts)</span>
                </div>
                <div className="text-slate-600 dark:text-slate-400 mt-0.5">Action: {d.remediation_action}</div>
              </div>
            ))}
          </div>
        )}

        {/* Configurable Thresholds */}
        <div className="pt-2 border-t border-slate-200 dark:border-slate-800 space-y-2">
          <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] font-mono text-slate-500">
            <span className="inline-flex items-center gap-1">
              <SlidersHorizontal className="w-3.5 h-3.5" />
              Configurable Readiness Band Thresholds
            </span>
            <button
              type="button"
              onClick={() =>
                onRecomputeWithThresholds({
                  not_ready_max: notReadyMax,
                  clarification_required_max: clarMax,
                  nearly_ready_max: nearlyMax,
                })
              }
              className="px-2.5 py-1 rounded bg-indigo-600 hover:bg-indigo-500 text-white text-[11px] font-semibold transition"
            >
              Apply Thresholds
            </button>
          </div>
          <div className="grid grid-cols-3 gap-2 text-xs">
            <label className="block">
              <span className="text-[10px] text-slate-500">Not Ready ≤</span>
              <input
                type="number"
                value={notReadyMax}
                onChange={(e) => setNotReadyMax(Number(e.target.value))}
                className="w-full mt-0.5 rounded border border-slate-300 dark:border-slate-700 bg-transparent px-2 py-1 text-xs font-mono"
              />
            </label>
            <label className="block">
              <span className="text-[10px] text-slate-500">Clarify ≤</span>
              <input
                type="number"
                value={clarMax}
                onChange={(e) => setClarMax(Number(e.target.value))}
                className="w-full mt-0.5 rounded border border-slate-300 dark:border-slate-700 bg-transparent px-2 py-1 text-xs font-mono"
              />
            </label>
            <label className="block">
              <span className="text-[10px] text-slate-500">Nearly Ready ≤</span>
              <input
                type="number"
                value={nearlyMax}
                onChange={(e) => setNearlyMax(Number(e.target.value))}
                className="w-full mt-0.5 rounded border border-slate-300 dark:border-slate-700 bg-transparent px-2 py-1 text-xs font-mono"
              />
            </label>
          </div>
        </div>
      </section>

      {/* Scope Shield */}
      <section id="scope-shield-section" className="space-y-3">
        <div className="flex flex-wrap items-start justify-between gap-2">
          <div>
            <h3 className="text-sm font-semibold flex items-center gap-1.5">
              <Shield className="w-4 h-4 text-teal-500" />
              Scope Shield — Boundary &amp; Change-Order Protection ({includedCount}/{scopeShield.length})
            </h3>
            <p className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">
              Every generated exclusion is strictly labelled <strong>Suggested — Requires Client Approval</strong> unless confirmed by your client.
            </p>
          </div>

          <div className="flex flex-wrap gap-1.5">
            {onCopyScopeShield && (
              <button
                type="button"
                onClick={() => onCopyScopeShield(buildScopeShieldCopyText())}
                className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg text-xs font-medium border border-slate-300 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800"
              >
                <Copy className="w-3.5 h-3.5" />
                Copy Clauses
              </button>
            )}
            <button
              type="button"
              onClick={() => setShowAddCustom((v) => !v)}
              className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg text-xs font-semibold bg-teal-600 hover:bg-teal-500 text-white"
            >
              <Plus className="w-3.5 h-3.5" />
              Add Boundary
            </button>
            {onResetScopeShield && (
              <button
                type="button"
                onClick={onResetScopeShield}
                className="inline-flex items-center gap-1 px-2 py-1.5 rounded-lg text-xs border border-slate-300 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800"
                title="Reset Scope Shield to generated clauses"
              >
                <RotateCcw className="w-3.5 h-3.5" />
              </button>
            )}
          </div>
        </div>

        {/* Scope Shield Explainer / Summary Info Box */}
        <div className="rounded-xl border border-teal-500/30 bg-teal-50/70 dark:bg-teal-950/20 p-3 text-xs space-y-1.5">
          <div className="font-semibold text-teal-800 dark:text-teal-300 flex items-center justify-between gap-2">
            <span className="flex items-center gap-1.5">
              <ShieldCheck className="w-4 h-4" />
              How Scope Shield Prevents Unbilled Rework
            </span>
            <span className="font-mono text-[11px]">
              {confirmedExclCount} client-confirmed · {includedCount - confirmedExclCount} pending sign-off
            </span>
          </div>
          <p className="text-slate-600 dark:text-slate-300">
            Clauses are selected based on detected domain type and missing ontology slots (such as unstated revisions, hosting, third-party SaaS fees, content assets, or AI token budgets). Toggle items before exporting your brief or mark items approved once the client agrees in writing.
          </p>
        </div>

        {/* Add Custom Boundary Clause */}
        {showAddCustom && (
          <div className="rounded-xl border border-teal-500/40 bg-white dark:bg-navy-950 p-3 space-y-2 text-xs">
            <div className="font-semibold">Add Custom Boundary Clause (Labelled Suggested — Requires Client Approval)</div>
            <input
              type="text"
              value={customTopic}
              onChange={(e) => setCustomTopic(e.target.value)}
              placeholder="Topic (e.g. Custom Payment Gateway / Multi-Language Copy)"
              className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent px-2.5 py-1.5"
            />
            <textarea
              rows={2}
              value={customClause}
              onChange={(e) => setCustomClause(e.target.value)}
              placeholder="Boundary clause wording..."
              className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent px-2.5 py-1.5"
            />
            <input
              type="text"
              value={customRationale}
              onChange={(e) => setCustomRationale(e.target.value)}
              placeholder="Rationale / risk avoided (optional)"
              className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent px-2.5 py-1.5"
            />
            <div className="flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setShowAddCustom(false)}
                className="px-3 py-1 rounded-lg border border-slate-300 dark:border-slate-700"
              >
                Cancel
              </button>
              <button
                type="button"
                onClick={handleAddCustomClause}
                disabled={!customTopic.trim() || !customClause.trim()}
                className="px-3 py-1 rounded-lg bg-teal-600 text-white font-semibold disabled:opacity-45"
              >
                Save Clause
              </button>
            </div>
          </div>
        )}

        <div className="space-y-2">
          {filteredClauses.map((clause) => (
            <div
              key={clause.id}
              className={`rounded-xl border p-3 text-xs space-y-1.5 ${
                clause.included
                  ? 'border-slate-200 dark:border-slate-800 bg-white dark:bg-navy-950/70'
                  : 'border-dashed border-slate-300 dark:border-slate-800 opacity-60'
              }`}
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <input
                    type="checkbox"
                    checked={clause.included}
                    onChange={() => toggleClause(clause.id, 'included')}
                    aria-label={`Include ${clause.topic}`}
                    className="accent-teal-600"
                  />
                  <span className="font-semibold text-slate-900 dark:text-slate-100">{clause.topic}</span>
                </div>
                <div className="flex items-center gap-2">
                  <span
                    className={`text-[10px] font-mono px-2 py-0.5 rounded border ${
                      clause.client_confirmed
                        ? 'bg-emerald-500/15 text-emerald-700 dark:text-emerald-300 border-emerald-500/30'
                        : 'bg-amber-500/15 text-amber-800 dark:text-amber-300 border-amber-500/30'
                    }`}
                  >
                    {clause.client_confirmed ? 'Client Confirmed Exclusion' : clause.label}
                  </span>
                  <button
                    type="button"
                    onClick={() => toggleClause(clause.id, 'client_confirmed')}
                    className="text-[11px] underline text-cyan-600 dark:text-cyan-400"
                  >
                    {clause.client_confirmed ? 'Revert to Suggested' : 'Mark Client Approved'}
                  </button>
                  <button
                    type="button"
                    onClick={() => setEditingId(editingId === clause.id ? null : clause.id)}
                    className="p-1 rounded hover:bg-slate-100 dark:hover:bg-slate-800 text-slate-500"
                    title="Edit clause wording"
                  >
                    <Edit3 className="w-3.5 h-3.5" />
                  </button>
                </div>
              </div>
              {editingId === clause.id ? (
                <textarea
                  rows={2}
                  value={clause.clause_text}
                  onChange={(e) => updateClauseText(clause.id, e.target.value)}
                  className="w-full rounded-lg border border-indigo-400 bg-slate-50 dark:bg-navy-900 p-2 text-xs"
                />
              ) : (
                <p className="text-slate-700 dark:text-slate-300">{clause.clause_text}</p>
              )}
              <p className="text-[11px] text-slate-500">
                <strong>Why it protects scope:</strong> {clause.rationale}
              </p>
            </div>
          ))}
        </div>
      </section>

      {/* Risk Indicators */}
      {riskIndicators.length > 0 && (
        <section className="rounded-xl border border-red-500/30 bg-red-500/5 p-3.5 space-y-1.5">
          <div className="text-xs font-mono uppercase text-red-600 dark:text-red-400 font-semibold">
            Active Risk Indicators
          </div>
          <ul className="list-disc pl-4 text-xs space-y-1 text-slate-700 dark:text-slate-300">
            {riskIndicators.map((r, idx) => (
              <li key={idx}>{r}</li>
            ))}
          </ul>
        </section>
      )}

      {/* Stage 4 Verification Gate Audit Log */}
      <section className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-navy-950/70 p-3.5 space-y-2">
        <h3 className="text-xs font-mono uppercase tracking-wider text-cyan-600 dark:text-cyan-400 flex items-center gap-1.5 font-semibold">
          <Terminal className="w-3.5 h-3.5" />
          Stage 4 Evidence-Locked Verification Audit Log ({auditLog.length})
        </h3>
        <div className="max-h-56 overflow-y-auto space-y-1.5 text-[11px] font-mono">
          {auditLog.map((entry, idx) => (
            <div
              key={`${entry.candidate_id}-${idx}`}
              className="p-2 rounded bg-slate-50 dark:bg-navy-900 border border-slate-200 dark:border-slate-800"
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="font-semibold">{entry.title}</span>
                <span
                  className={`px-1.5 py-0.5 rounded text-[10px] ${
                    entry.decision === 'PASSED_CONFIRMED'
                      ? 'bg-emerald-500/20 text-emerald-700 dark:text-emerald-300'
                      : entry.decision.startsWith('REJECTED')
                      ? 'bg-red-500/20 text-red-700 dark:text-red-300'
                      : 'bg-amber-500/20 text-amber-700 dark:text-amber-300'
                  }`}
                >
                  {entry.decision}
                </span>
              </div>
              <div className="text-slate-600 dark:text-slate-400 mt-0.5">{entry.reason}</div>
            </div>
          ))}
        </div>
      </section>

      {/* Interactive Stage 4 Hallucination Guard Stress-Test (POST /api/validate) */}
      {sourceText && (
        <section className="rounded-xl border border-indigo-300/60 dark:border-cyan-500/30 bg-indigo-50/40 dark:bg-navy-950/80 p-3.5 space-y-3 text-xs">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h3 className="font-bold flex items-center gap-1.5 text-indigo-700 dark:text-cyan-300">
                <FlaskConical className="w-4 h-4" />
                Live Hallucination Gate Stress-Test (Stage 4 Verifier)
              </h3>
              <p className="text-[11px] text-slate-600 dark:text-slate-400 mt-0.5">
                Simulate an ungrounded LLM claim against your immutable client message via <code className="font-mono">POST /api/validate</code>.
              </p>
            </div>
            <div className="flex flex-wrap gap-1.5">
              <button
                type="button"
                disabled={probeLoading}
                onClick={() =>
                  runLiveGateProbe({
                    title: 'Hallucinated Fixed Budget ($5,000)',
                    description: 'Client confirmed a $5,000 budget.',
                    quote: '$5,000 fixed',
                    slot: 'budget',
                  })
                }
                className="px-2.5 py-1 rounded-lg text-[11px] font-semibold bg-rose-500/15 text-rose-700 dark:text-rose-300 border border-rose-500/30 hover:bg-rose-500/25 disabled:opacity-45"
              >
                Probe: Fake Budget
              </button>
              <button
                type="button"
                disabled={probeLoading}
                onClick={() => {
                  const snippet = sourceText.trim().split(/\s+/).slice(0, 4).join(' ');
                  runLiveGateProbe({
                    title: 'Invented 5 Pages + Stripe Checkout',
                    description: 'Build 5 pages with Stripe checkout and 3 revision rounds.',
                    quote: snippet,
                    slot: 'functional_requirements',
                  });
                }}
                className="px-2.5 py-1 rounded-lg text-[11px] font-semibold bg-amber-500/15 text-amber-800 dark:text-amber-300 border border-amber-500/30 hover:bg-amber-500/25 disabled:opacity-45"
              >
                Probe: Invented Numbers
              </button>
              <button
                type="button"
                disabled={probeLoading}
                onClick={() => {
                  const snippet = sourceText.trim().split(/\s+/).slice(0, 6).join(' ');
                  runLiveGateProbe({
                    title: 'Negated Exclusion Claim',
                    description: `Do NOT include ${snippet}`,
                    quote: snippet,
                    slot: 'functional_requirements',
                  });
                }}
                className="px-2.5 py-1 rounded-lg text-[11px] font-semibold bg-indigo-500/15 text-indigo-700 dark:text-indigo-300 border border-indigo-500/30 hover:bg-indigo-500/25 disabled:opacity-45"
              >
                Probe: Negation Guard
              </button>
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
            <input
              type="text"
              value={probeDesc}
              onChange={(e) => setProbeDesc(e.target.value)}
              placeholder="Candidate LLM claim description..."
              aria-label="Candidate LLM claim description"
              className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-navy-900 px-2.5 py-1.5 text-xs"
            />
            <div className="flex gap-2">
              <input
                type="text"
                value={probeQuote}
                onChange={(e) => setProbeQuote(e.target.value)}
                placeholder="Quoted text attributed to client..."
                aria-label="Quoted text attributed to client"
                className="flex-1 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-navy-900 px-2.5 py-1.5 text-xs font-mono"
              />
              <button
                type="button"
                disabled={probeLoading || !probeDesc.trim()}
                onClick={() => runLiveGateProbe()}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold bg-indigo-600 hover:bg-indigo-500 disabled:opacity-45 text-white shrink-0"
              >
                {probeLoading ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <ShieldAlert className="w-3.5 h-3.5" />}
                Test Gate
              </button>
            </div>
          </div>

          {probeError && <div className="text-xs text-rose-600 dark:text-rose-400">{probeError}</div>}

          {probeResult && probeResult.audit.length > 0 && (
            <div className="space-y-1.5">
              {probeResult.audit.map((entry, i) => (
                <div
                  key={`${entry.candidate_id}-${i}`}
                  className={`rounded-lg border p-2.5 text-[11px] font-mono ${
                    entry.decision === 'PASSED_CONFIRMED'
                      ? 'border-emerald-500/40 bg-emerald-500/10 text-emerald-800 dark:text-emerald-200'
                      : 'border-rose-500/40 bg-rose-500/10 text-rose-800 dark:text-rose-200'
                  }`}
                >
                  <div className="flex flex-wrap items-center justify-between gap-2 font-bold">
                    <span>Verdict: {entry.decision}</span>
                    <span>Rejected Count: {probeResult.rejected_count}</span>
                  </div>
                  <div className="mt-1 opacity-90">{entry.reason}</div>
                </div>
              ))}
            </div>
          )}
        </section>
      )}
    </div>
  );
};
