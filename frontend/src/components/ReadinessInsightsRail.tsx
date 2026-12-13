import React from 'react';
import {
  AlertCircle,
  ArrowRight,
  CheckCircle2,
  ChevronRight,
  HelpCircle,
  Info,
  ShieldCheck,
  Zap,
} from 'lucide-react';
import { AnalysisResponse } from '../types';

interface ReadinessInsightsRailProps {
  analysis: AnalysisResponse | null;
  blockingCount: number;
  onJumpToTab: (tab: 'requirements' | 'brief' | 'deliverables' | 'questions' | 'readiness') => void;
  onHighlightFirstUnclear: () => void;
}

export const ReadinessInsightsRail: React.FC<ReadinessInsightsRailProps> = ({
  analysis,
  blockingCount,
  onJumpToTab,
  onHighlightFirstUnclear,
}) => {
  const score = analysis?.readiness.score ?? 0;
  const band = analysis?.readiness.band ?? 'Not Analyzed';
  const confirmedLen = analysis?.confirmed_requirements.length ?? 0;
  const unclearLen = analysis?.unclear_requirements.length ?? 0;
  const missingLen = analysis?.missing_requirements.length ?? 0;
  const conflictsLen = analysis?.contradictions.length ?? 0;
  const deliverablesLen = analysis?.deliverables.length ?? 0;

  // Semi-circle SVG arc math (radius 64, circumference = pi * r = ~201)
  const radius = 64;
  const semiCircumference = Math.PI * radius;
  const filledLength = (Math.max(0, Math.min(100, score)) / 100) * semiCircumference;

  const bandPillClass =
    score >= 90
      ? 'bg-emerald-500/15 text-emerald-700 dark:text-emerald-300 border-emerald-500/30'
      : score >= 70
      ? 'bg-cyan-500/15 text-cyan-700 dark:text-cyan-300 border-cyan-500/30'
      : score >= 40
      ? 'bg-amber-500/15 text-amber-700 dark:text-amber-300 border-amber-500/30'
      : 'bg-rose-500/15 text-rose-700 dark:text-rose-300 border-rose-500/30';

  return (
    <div className="space-y-4">
      {/* Project Readiness Gauge Card */}
      <div className="rounded-2xl border border-slate-200/90 dark:border-slate-800 bg-white dark:bg-navy-900/90 p-4 shadow-sm">
        <div className="flex items-center justify-between mb-1">
          <h3 className="text-sm font-bold flex items-center gap-1.5 text-slate-900 dark:text-slate-100">
            <span className="w-5 h-5 rounded-full bg-indigo-500/15 text-indigo-600 dark:text-indigo-400 flex items-center justify-center">
              <ShieldCheck className="w-3.5 h-3.5" />
            </span>
            Project Readiness
          </h3>
          <button
            type="button"
            onClick={() => onJumpToTab('readiness')}
            title={analysis?.readiness.disclaimer || 'View transparent scoring deductions'}
            className="text-slate-400 hover:text-indigo-500 transition"
          >
            <Info className="w-4 h-4" />
          </button>
        </div>

        <div className="relative flex flex-col items-center pt-2 pb-1">
          <svg viewBox="0 0 160 94" className="w-44 h-28 overflow-visible">
            <defs>
              <linearGradient id="readinessArcGrad" x1="0%" y1="0%" x2="100%" y2="0%">
                <stop offset="0%" stopColor="#6366f1" />
                <stop offset="55%" stopColor="#8b5cf6" />
                <stop offset="100%" stopColor="#06b6d4" />
              </linearGradient>
            </defs>
            <path
              d="M 16 80 A 64 64 0 0 1 144 80"
              fill="none"
              stroke="currentColor"
              strokeWidth="12"
              strokeLinecap="round"
              className="text-slate-200 dark:text-slate-800"
            />
            <path
              d="M 16 80 A 64 64 0 0 1 144 80"
              fill="none"
              stroke="url(#readinessArcGrad)"
              strokeWidth="12"
              strokeLinecap="round"
              strokeDasharray={`${filledLength} ${semiCircumference}`}
            />
          </svg>
          <div className="-mt-12 text-center">
            <div className="text-3xl font-extrabold font-mono tracking-tight text-slate-900 dark:text-white">
              {analysis ? `${score}%` : '—'}
            </div>
            <span
              className={`inline-block mt-1 text-[11px] font-semibold px-2.5 py-0.5 rounded-full border ${bandPillClass}`}
            >
              {band}
            </span>
          </div>
        </div>
        {analysis && (
          <div className="mt-2.5 space-y-2">
            <div
              className={`rounded-xl border px-3 py-2 text-[11px] flex items-center justify-between gap-2 ${
                score >= 90 && blockingCount === 0 && conflictsLen === 0
                  ? 'border-emerald-500/35 bg-emerald-500/10 text-emerald-800 dark:text-emerald-200'
                  : score >= 70 && conflictsLen === 0
                  ? 'border-cyan-500/35 bg-cyan-500/10 text-cyan-800 dark:text-cyan-200'
                  : score >= 40
                  ? 'border-amber-500/35 bg-amber-500/10 text-amber-800 dark:text-amber-200'
                  : 'border-rose-500/35 bg-rose-500/10 text-rose-800 dark:text-rose-200'
              }`}
            >
              <div>
                <div className="font-bold uppercase tracking-wide text-[10px]">
                  {score >= 90 && blockingCount === 0 && conflictsLen === 0
                    ? 'Safe to Estimate & Contract'
                    : score >= 70 && conflictsLen === 0
                    ? 'Pending Final Sign-Off'
                    : score >= 40
                    ? 'Quote With Scope Shield Only'
                    : 'Do Not Quote Yet'}
                </div>
                <div className="opacity-85 mt-0.5">
                  {unclearLen + missingLen} silent assumptions blocked
                </div>
              </div>
              <span className="font-mono font-bold text-xs shrink-0">
                {confirmedLen} locked
              </span>
            </div>
            <p className="text-[11px] text-slate-500 dark:text-slate-400 text-center">
              {analysis.readiness.summary}
            </p>
          </div>
        )}
      </div>

      {/* Key Insights Card */}
      <div className="rounded-2xl border border-slate-200/90 dark:border-slate-800 bg-white dark:bg-navy-900/90 p-4 shadow-sm space-y-2.5">
        <h3 className="text-sm font-bold flex items-center gap-1.5 text-slate-900 dark:text-slate-100">
          <BarSparkIcon />
          Key Insights
        </h3>
        {!analysis ? (
          <p className="text-xs text-slate-500">Analyze a client message to populate evidence-locked insights.</p>
        ) : (
          <ul className="space-y-2 text-xs text-slate-700 dark:text-slate-300">
            <li className="flex items-center gap-2">
              <CheckCircle2 className="w-4 h-4 text-emerald-500 shrink-0" />
              <span>
                <strong>{confirmedLen}</strong> requirement{confirmedLen === 1 ? '' : 's'} confirmed
              </span>
            </li>
            <li className="flex items-center gap-2">
              <HelpCircle className="w-4 h-4 text-amber-500 shrink-0" />
              <span>
                <strong>{unclearLen}</strong> ambiguous item{unclearLen === 1 ? '' : 's'} need clarification
              </span>
            </li>
            <li className="flex items-center gap-2">
              <AlertCircle className="w-4 h-4 text-rose-500 shrink-0" />
              <span>
                <strong>{missingLen}</strong> critical decision{missingLen === 1 ? '' : 's'} missing
              </span>
            </li>
            <li className="flex items-center gap-2">
              <ShieldCheck className="w-4 h-4 text-indigo-500 shrink-0" />
              <span>
                {conflictsLen > 0
                  ? `${conflictsLen} conflict(s) flagged · ${deliverablesLen} deliverable(s)`
                  : `${deliverablesLen} deliverable(s) · ${blockingCount} blocking Q(s)`}
              </span>
            </li>
          </ul>
        )}
      </div>

      {/* Suggested Next Actions Card */}
      <div className="rounded-2xl border border-slate-200/90 dark:border-slate-800 bg-white dark:bg-navy-900/90 p-4 shadow-sm space-y-2.5">
        <h3 className="text-sm font-bold flex items-center gap-1.5 text-slate-900 dark:text-slate-100">
          <Zap className="w-4 h-4 text-amber-500" />
          Suggested Next Actions
        </h3>

        <div className="space-y-2">
          <button
            type="button"
            disabled={!analysis}
            onClick={() => onJumpToTab('questions')}
            className="w-full flex items-center justify-between gap-2 px-3 py-2 rounded-xl border border-rose-200 dark:border-rose-500/30 bg-rose-50/70 dark:bg-rose-500/10 hover:bg-rose-100/80 dark:hover:bg-rose-500/20 text-left text-xs transition disabled:opacity-45"
          >
            <span className="flex items-center gap-2 text-rose-800 dark:text-rose-200 font-medium">
              <AlertCircle className="w-3.5 h-3.5 text-rose-500 shrink-0" />
              Answer {missingLen} missing decision{missingLen === 1 ? '' : 's'}
            </span>
            <ChevronRight className="w-3.5 h-3.5 text-rose-400 shrink-0" />
          </button>

          <button
            type="button"
            disabled={!analysis || unclearLen === 0}
            onClick={onHighlightFirstUnclear}
            className="w-full flex items-center justify-between gap-2 px-3 py-2 rounded-xl border border-amber-200 dark:border-amber-500/30 bg-amber-50/70 dark:bg-amber-500/10 hover:bg-amber-100/80 dark:hover:bg-amber-500/20 text-left text-xs transition disabled:opacity-45"
          >
            <span className="flex items-center gap-2 text-amber-800 dark:text-amber-200 font-medium">
              <HelpCircle className="w-3.5 h-3.5 text-amber-500 shrink-0" />
              Clarify {unclearLen} ambiguous item{unclearLen === 1 ? '' : 's'}
            </span>
            <ChevronRight className="w-3.5 h-3.5 text-amber-400 shrink-0" />
          </button>

          <button
            type="button"
            disabled={!analysis}
            onClick={() => onJumpToTab('readiness')}
            className="w-full flex items-center justify-between gap-2 px-3 py-2 rounded-xl border border-indigo-200 dark:border-indigo-500/30 bg-indigo-50/70 dark:bg-indigo-500/10 hover:bg-indigo-100/80 dark:hover:bg-indigo-500/20 text-left text-xs transition disabled:opacity-45"
          >
            <span className="flex items-center gap-2 text-indigo-800 dark:text-indigo-200 font-medium">
              <ShieldCheck className="w-3.5 h-3.5 text-indigo-500 shrink-0" />
              Review Scope Shield &amp; Audit
            </span>
            <ChevronRight className="w-3.5 h-3.5 text-indigo-400 shrink-0" />
          </button>
        </div>

        <button
          type="button"
          disabled={!analysis}
          onClick={() => onJumpToTab('brief')}
          className="w-full mt-2 inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-xl text-xs font-semibold text-white bg-gradient-to-r from-violet-600 via-indigo-600 to-purple-600 hover:from-violet-500 hover:to-purple-500 shadow-md shadow-indigo-500/25 disabled:opacity-45 transition"
        >
          View Project Brief
          <ArrowRight className="w-3.5 h-3.5" />
        </button>
      </div>
    </div>
  );
};

const BarSparkIcon: React.FC = () => (
  <span className="w-5 h-5 rounded-md bg-violet-500/15 text-violet-600 dark:text-violet-400 flex items-center justify-center text-[11px] font-mono font-bold">
    III
  </span>
);
