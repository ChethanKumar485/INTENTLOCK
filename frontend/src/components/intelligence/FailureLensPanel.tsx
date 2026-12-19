import React, { useState } from 'react';
import {
  Activity,
  AlertTriangle,
  CheckCircle2,
  RefreshCw,
  ShieldAlert,
  ShieldCheck,
} from 'lucide-react';
import { RiskAssessmentData } from '../../types';

interface FailureLensPanelProps {
  risk: RiskAssessmentData | null;
  readinessScore: number;
  history: Array<{
    id: string;
    brief_version_label: string;
    risk_score: number;
    risk_band: string;
    assessment_confidence: string;
    readiness_score_snapshot: number;
    created_at: string;
  }>;
  busy: boolean;
  onRunAssessment: () => Promise<void>;
  onUpdateFactor: (
    factorId: string,
    status: 'mitigating' | 'resolved_with_evidence' | 'residual_accepted',
    note: string,
    evidenceRef: string
  ) => Promise<void>;
}

const BAND_COLORS: Record<string, string> = {
  'Low Risk': 'text-emerald-500 border-emerald-500/40 bg-emerald-500/10',
  'Moderate Risk': 'text-amber-500 border-amber-500/40 bg-amber-500/10',
  'High Risk': 'text-orange-500 border-orange-500/40 bg-orange-500/10',
  'Critical Risk': 'text-red-500 border-red-500/40 bg-red-500/10',
};

export const FailureLensPanel: React.FC<FailureLensPanelProps> = ({
  risk,
  readinessScore,
  history,
  busy,
  onRunAssessment,
  onUpdateFactor,
}) => {
  const [notes, setNotes] = useState<Record<string, string>>({});
  const [evRefs, setEvRefs] = useState<Record<string, string>>({});

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h3 className="text-sm font-bold flex items-center gap-2">
            <ShieldAlert className="w-4 h-4 text-rose-500" />
            FailureLens — Pre-Development Risk Intelligence
          </h3>
          <p className="text-xs text-slate-500">
            Risk Score measures implementation, dependency, contradiction &amp; feasibility threats—kept strictly separate from Readiness Score (completeness).
          </p>
        </div>
        <button
          type="button"
          disabled={busy}
          onClick={onRunAssessment}
          className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg text-xs font-semibold bg-rose-600 hover:bg-rose-500 text-white disabled:opacity-50"
        >
          <RefreshCw className={`w-3.5 h-3.5 ${busy ? 'animate-spin' : ''}`} />
          Run Risk Assessment
        </button>
      </div>

      {!risk ? (
        <div className="rounded-2xl border border-dashed border-slate-300 dark:border-slate-700 p-10 text-center text-xs text-slate-500">
          Click <strong>Run Risk Assessment</strong> to evaluate incomplete decisions, dependency chains, contradictions, timeline/budget feasibility, and security gaps.
        </div>
      ) : (
        <>
          {/* Score Comparison & Confidence Strip */}
          <div className="grid grid-cols-1 md:grid-cols-4 gap-3">
            <div className={`rounded-2xl border p-4 ${BAND_COLORS[risk.risk_band] || ''}`}>
              <div className="text-[10px] font-mono uppercase opacity-80">FailureLens Risk Score</div>
              <div className="text-3xl font-black mt-1">{risk.risk_score} / 100</div>
              <div className="text-xs font-bold mt-0.5">{risk.risk_band}</div>
            </div>
            <div className="rounded-2xl border border-cyan-500/30 bg-cyan-500/5 p-4">
              <div className="text-[10px] font-mono uppercase text-slate-500">Scope Readiness Score</div>
              <div className="text-3xl font-black text-cyan-500 mt-1">{readinessScore} / 100</div>
              <div className="text-[11px] text-slate-500 mt-0.5">Completeness &amp; approval readiness</div>
            </div>
            <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-navy-900 p-4 md:col-span-2 space-y-1.5 text-xs">
              <div className="flex items-center justify-between">
                <span className="font-bold">Assessment Confidence: {risk.assessment_confidence}</span>
                <span className="font-mono text-[10px] text-slate-500">Version: {risk.brief_version_label}</span>
              </div>
              <p className="text-slate-600 dark:text-slate-300">{risk.explanation_summary}</p>
              {risk.insufficient_inputs.length > 0 && (
                <div className="text-[11px] text-amber-600 dark:text-amber-300">
                  <strong>Missing Inputs Lowering Confidence:</strong> {risk.insufficient_inputs.join(', ')}
                </div>
              )}
            </div>
          </div>

          {/* Risk Pillar Heatmap */}
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-2.5">
            {Object.entries(risk.heatmap || {}).map(([pillar, stats]) => (
              <div
                key={pillar}
                className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-navy-900 p-3 text-xs"
              >
                <div className="text-[11px] text-slate-500 truncate">{pillar}</div>
                <div className="flex items-baseline justify-between mt-1">
                  <span className="text-lg font-bold font-mono text-rose-500">+{stats.score}</span>
                  <span className="text-[11px] font-mono text-slate-400">{stats.count} factor(s)</span>
                </div>
                <div className="w-full h-1.5 rounded-full bg-slate-100 dark:bg-slate-800 mt-2 overflow-hidden">
                  <div
                    className="h-full bg-rose-500 rounded-full"
                    style={{ width: `${Math.min(100, stats.score * 2.5)}%` }}
                  />
                </div>
              </div>
            ))}
          </div>

          {/* Explainable Risk Factors & Mitigation Workflow */}
          <div className="space-y-3">
            <h4 className="text-xs font-bold uppercase text-slate-500">
              Identified Risk Factors &amp; Mitigation Workflow ({risk.factors.length})
            </h4>
            {risk.factors.map((f) => (
              <div key={f.id} className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-navy-900 p-4 space-y-2.5 text-xs">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <AlertTriangle
                      className={`w-4 h-4 ${
                        f.severity === 'critical' ? 'text-red-500' : f.severity === 'high' ? 'text-orange-500' : 'text-amber-500'
                      }`}
                    />
                    <span className="font-bold">{f.title}</span>
                    <span className="font-mono text-[10px] px-2 py-0.5 rounded bg-slate-100 dark:bg-slate-800">
                      {f.category} · +{f.score_contribution} pts · {f.severity.toUpperCase()}
                    </span>
                  </div>
                  <span
                    className={`font-mono text-[10px] px-2 py-0.5 rounded ${
                      f.resolution_status === 'resolved_with_evidence'
                        ? 'bg-emerald-500/15 text-emerald-500'
                        : f.resolution_status === 'residual_accepted'
                        ? 'bg-cyan-500/15 text-cyan-500'
                        : 'bg-rose-500/15 text-rose-500'
                    }`}
                  >
                    {f.resolution_status}
                  </span>
                </div>
                <p className="text-slate-600 dark:text-slate-300">
                  <strong>Trigger:</strong> {f.triggering_condition} — <strong>Consequence:</strong> {f.potential_consequences}
                </p>
                <div className="text-[11px] text-cyan-600 dark:text-cyan-300">
                  <strong>Mitigation:</strong> {f.recommended_mitigation} · <strong>Owner:</strong> {f.stakeholder}
                </div>
                {f.supporting_evidence.length > 0 && (
                  <div className="font-mono text-[11px] text-slate-500">
                    Evidence: {f.supporting_evidence.join(' | ')}
                  </div>
                )}

                {f.resolution_status === 'open' || f.resolution_status === 'mitigating' ? (
                  <div className="flex flex-wrap gap-2 pt-1">
                    <input
                      type="text"
                      value={evRefs[f.id] || ''}
                      onChange={(e) => setEvRefs((p) => ({ ...p, [f.id]: e.target.value }))}
                      placeholder="Evidence ref (e.g., Portal reply / Conflict resolved ID)"
                      className="flex-1 min-w-[200px] rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-navy-950 px-2.5 py-1"
                    />
                    <input
                      type="text"
                      value={notes[f.id] || ''}
                      onChange={(e) => setNotes((p) => ({ ...p, [f.id]: e.target.value }))}
                      placeholder="Mitigation note..."
                      className="w-48 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-navy-950 px-2.5 py-1"
                    />
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() =>
                        onUpdateFactor(
                          f.id,
                          'resolved_with_evidence',
                          notes[f.id] || 'Resolved cleanly',
                          evRefs[f.id] || ''
                        )
                      }
                      className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-emerald-600 text-white font-semibold"
                    >
                      <CheckCircle2 className="w-3 h-3" /> Resolve w/ Evidence
                    </button>
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() =>
                        onUpdateFactor(
                          f.id,
                          'residual_accepted',
                          notes[f.id] || 'Residual risk acknowledged by owner',
                          ''
                        )
                      }
                      className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg border border-cyan-500/40 text-cyan-600 dark:text-cyan-300"
                    >
                      <ShieldCheck className="w-3 h-3" /> Accept Residual Risk
                    </button>
                  </div>
                ) : (
                  f.evidence_ref && (
                    <div className="text-[11px] font-mono text-emerald-500">
                      Verified Resolution Ref: {f.evidence_ref} ({f.mitigation_note})
                    </div>
                  )
                )}
              </div>
            ))}
          </div>

          {/* Version Risk Trends */}
          {history.length > 0 && (
            <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-navy-900 p-4 space-y-2 text-xs">
              <div className="font-bold flex items-center gap-1.5">
                <Activity className="w-4 h-4 text-cyan-500" />
                Historical Risk Assessments Across Versions ({history.length})
              </div>
              {history.slice(0, 6).map((h) => (
                <div key={h.id} className="flex justify-between font-mono text-[11px] border-b border-slate-100 dark:border-slate-800 pb-1">
                  <span>
                    {h.brief_version_label} · Risk <strong>{h.risk_score}/100</strong> ({h.risk_band}) vs Readiness {h.readiness_score_snapshot}/100
                  </span>
                  <span className="text-slate-400">{new Date(h.created_at).toLocaleString()}</span>
                </div>
              ))}
            </div>
          )}
        </>
      )}
    </div>
  );
};
