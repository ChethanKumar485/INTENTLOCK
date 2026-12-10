import React, { useState } from 'react';
import { Activity, Shield, SlidersHorizontal, Terminal } from 'lucide-react';
import {
  ReadinessAssessment,
  ScopeShieldClause,
  VerificationAuditEntry,
} from '../types';

interface Props {
  readiness: ReadinessAssessment;
  scopeShield: ScopeShieldClause[];
  auditLog: VerificationAuditEntry[];
  riskIndicators: string[];
  onChangeScopeShield: (clauses: ScopeShieldClause[]) => void;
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
  onChangeScopeShield,
  onRecomputeWithThresholds,
}) => {
  const [notReadyMax, setNotReadyMax] = useState(39);
  const [clarMax, setClarMax] = useState(69);
  const [nearlyMax, setNearlyMax] = useState(89);

  const toggleClause = (id: string, field: 'included' | 'client_confirmed') => {
    onChangeScopeShield(
      scopeShield.map((c) => (c.id === id ? { ...c, [field]: !c[field] } : c))
    );
  };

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
                  {d.reason} <span className="font-mono text-amber-600 dark:text-amber-400">(-{d.points_deducted} pts)</span>
                </div>
                <div className="text-slate-600 dark:text-slate-400 mt-0.5">Action: {d.remediation_action}</div>
              </div>
            ))}
          </div>
        )}

        {/* Configurable Thresholds */}
        <div className="pt-2 border-t border-slate-200 dark:border-slate-800 space-y-2">
          <div className="flex items-center justify-between text-[11px] font-mono text-slate-500">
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
              className="px-2.5 py-1 rounded bg-slate-200 dark:bg-slate-800 hover:bg-cyan-600 hover:text-white text-[11px] transition"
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
      <section className="space-y-2.5">
        <div>
          <h3 className="text-sm font-semibold flex items-center gap-1.5">
            <Shield className="w-4 h-4 text-teal-500" />
            Scope Shield — Suggested Boundary Clauses ({scopeShield.length})
          </h3>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Every exclusion is explicitly labelled <strong>Suggested — Requires Client Approval</strong> unless confirmed by the client.
          </p>
        </div>
        <div className="space-y-2">
          {scopeShield.map((clause) => (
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
                    className="accent-cyan-500"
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
                </div>
              </div>
              <p className="text-slate-700 dark:text-slate-300">{clause.clause_text}</p>
              <p className="text-[11px] text-slate-500">{clause.rationale}</p>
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
    </div>
  );
};
