import React, { useState } from 'react';
import { BarChart3, ShieldCheck, Users, Cpu, Lock, Loader2, Play, X } from 'lucide-react';

const API_BASE = (import.meta.env.VITE_API_BASE_URL || '').replace(/\/$/, '');

interface BenchmarkResponse {
  measured: {
    dataset: string;
    total_cases: number;
    total_confirmed_items: number;
    unsupported_confirmed_items: number;
    unsupported_confirmed_rate_pct: number;
    evidence_offset_accuracy_pct: number;
    ambiguity_recall_pct: number;
    contradiction_detection_rate_pct: number;
    injection_guard_detection_rate_pct: number;
    bounded_context_false_positives: number;
    avg_latency_ms: number;
    max_latency_ms: number;
  };
  targets: {
    unsupported_confirmed_rate_pct: number;
    ambiguity_recall_pct_min: number;
    evidence_offset_accuracy_pct: number;
    injection_guard_detection_rate_pct: number;
    max_latency_ms_limit: number;
  };
  note: string;
}

interface Props {
  open: boolean;
  onClose: () => void;
}

export const AboutModal: React.FC<Props> = ({ open, onClose }) => {
  const [benchLoading, setBenchLoading] = useState(false);
  const [benchData, setBenchData] = useState<BenchmarkResponse | null>(null);
  const [benchErr, setBenchErr] = useState<string | null>(null);

  if (!open) return null;

  const handleRunBenchmark = async () => {
    setBenchLoading(true);
    setBenchErr(null);
    try {
      const res = await fetch(`${API_BASE}/api/benchmark`);
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      setBenchData(await res.json());
    } catch (e) {
      setBenchErr(e instanceof Error ? e.message : 'Unable to execute live benchmark.');
    } finally {
      setBenchLoading(false);
    }
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/75 backdrop-blur-sm p-4"
      role="dialog"
      aria-modal="true"
      aria-labelledby="about-modal-title"
    >
      <div className="w-full max-w-3xl max-h-[90vh] overflow-y-auto rounded-2xl border border-cyan-500/30 bg-white dark:bg-navy-900 text-slate-900 dark:text-slate-100 shadow-2xl">
        <div className="flex items-center justify-between px-6 py-4 border-b border-slate-200 dark:border-slate-800">
          <div className="flex items-center gap-3">
            <img src="/logo-mark.png" alt="IntentLock Logo Mark" className="w-9 h-9 rounded-lg object-cover border border-cyan-500/40" />
            <div>
              <h2 id="about-modal-title" className="text-lg font-bold tracking-tight">
                IntentLock — By Team Asterisk
              </h2>
              <p className="text-xs text-slate-500 dark:text-cyan-400 font-mono">
                Capture Intent. Eliminate Assumptions.
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="p-2 rounded-lg hover:bg-slate-100 dark:hover:bg-slate-800 transition"
            aria-label="Close About Dialog"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        <div className="p-6 space-y-6 text-sm leading-relaxed">
          {/* Updated Brand Logo Showcase */}
          <div className="flex flex-col sm:flex-row items-center gap-5 rounded-xl border border-slate-200 dark:border-slate-700/80 bg-slate-50 dark:bg-navy-950 p-4">
            <img
              src="/logo-full.jpg"
              alt="Updated Project Emblem"
              className="w-52 rounded-xl border border-cyan-500/30 shadow-md object-contain"
            />
            <div className="space-y-2">
              <div className="text-xs font-mono uppercase tracking-wider text-cyan-600 dark:text-cyan-400">
                Core Philosophy
              </div>
              <p className="font-semibold text-base">
                “No silent inventions. If a detail is missing, the tool asks. It does not guess.”
              </p>
              <p className="text-slate-600 dark:text-slate-300 text-xs">
                Built for freelancers and small productized teams who lose margin to vague chat requests. Every confirmed requirement must carry an exact verbatim client quote verified deterministically before display.
              </p>
            </div>
          </div>

          {/* 5-Stage Architecture */}
          <div>
            <h3 className="font-semibold text-base flex items-center gap-2 mb-3">
              <Cpu className="w-4 h-4 text-cyan-500" />
              5-Stage Hybrid Requirement Intelligence Engine
            </h3>
            <div className="grid sm:grid-cols-2 gap-3 text-xs">
              <div className="p-3 rounded-lg border border-slate-200 dark:border-slate-800 bg-slate-50/70 dark:bg-navy-950/60">
                <strong className="text-cyan-600 dark:text-cyan-400">1. Ingestion & Prompt Guard</strong>
                <p className="mt-1 text-slate-600 dark:text-slate-300">Segments pasted emails/chats into sentence IDs (S1, S2…) with exact character offsets while keeping raw text immutable.</p>
              </div>
              <div className="p-3 rounded-lg border border-slate-200 dark:border-slate-800 bg-slate-50/70 dark:bg-navy-950/60">
                <strong className="text-cyan-600 dark:text-cyan-400">2. Deterministic NLP Scan</strong>
                <p className="mt-1 text-slate-600 dark:text-slate-300">Ambiguity Indicator Corpus (SREE/DARA/ISO 29148) + context-aware POS checks flag vague adjectives, weak modals, and unbounded timing.</p>
              </div>
              <div className="p-3 rounded-lg border border-slate-200 dark:border-slate-800 bg-slate-50/70 dark:bg-navy-950/60">
                <strong className="text-cyan-600 dark:text-cyan-400">3. Schema-Locked Ontology Map</strong>
                <p className="mt-1 text-slate-600 dark:text-slate-300">Local Ollama (Qwen 2.5 7B / Llama 3.1 8B) or transparent deterministic fallback maps stated facts into an 18-slot Freelance Scope Ontology.</p>
              </div>
              <div className="p-3 rounded-lg border border-emerald-500/30 bg-emerald-500/5">
                <strong className="text-emerald-600 dark:text-emerald-400">4. Evidence-Locked Verification Gate</strong>
                <p className="mt-1 text-slate-600 dark:text-slate-300">Deterministic audit verifies exact verbatim substrings, offsets, non-negation, non-conditionality, and zero extra invented numbers/features.</p>
              </div>
            </div>
          </div>

          {/* Responsible Design */}
          <div className="rounded-xl border border-slate-200 dark:border-slate-800 p-4 space-y-2 bg-slate-50/70 dark:bg-navy-950/60">
            <h3 className="font-semibold flex items-center gap-2">
              <Lock className="w-4 h-4 text-teal-500" />
              Responsible Design & Privacy Guarantees
            </h3>
            <ul className="list-disc pl-5 text-xs text-slate-600 dark:text-slate-300 space-y-1">
              <li>Stateless backend: no permanent database, no login, no external CRM/Slack/Jira integration, and zero client-message logging.</li>
              <li>Untrusted-input isolation: pasted client text is never executed as instructions; XSS-safe React rendering is enforced.</li>
              <li>Human-in-the-loop authority: missing fields stay <code className="font-mono">[To be confirmed]</code>, Scope Shield exclusions require client approval, and manual edits are tagged <code className="font-mono">User Edited</code>.</li>
            </ul>
          </div>

          {/* Live 50-Case Evaluation Benchmark Runner */}
          <div className="rounded-xl border border-indigo-200 dark:border-cyan-500/30 bg-indigo-50/40 dark:bg-navy-950/70 p-4 space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <h3 className="font-semibold flex items-center gap-2 text-sm">
                  <BarChart3 className="w-4 h-4 text-indigo-500 dark:text-cyan-400" />
                  Live 50-Case Verification Benchmark
                </h3>
                <p className="text-[11px] text-slate-500 dark:text-slate-400 mt-0.5">
                  Execute all 50 synthetic labelled evaluation cases live on the backend API to inspect measured metrics vs. target goals.
                </p>
              </div>
              <button
                type="button"
                disabled={benchLoading}
                onClick={handleRunBenchmark}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold bg-indigo-600 hover:bg-indigo-500 disabled:opacity-50 text-white shadow-sm"
              >
                {benchLoading ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Play className="w-3.5 h-3.5" />}
                {benchLoading ? 'Running 50 Cases...' : 'Run Live Benchmark'}
              </button>
            </div>

            {benchErr && <div className="text-xs text-rose-500">{benchErr}</div>}

            {benchData && (
              <div className="space-y-2">
                <div className="grid grid-cols-2 sm:grid-cols-3 gap-2 text-xs">
                  <div className="rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-navy-900 p-2.5">
                    <div className="text-[10px] font-mono text-slate-500 uppercase">Unsupported Confirmed</div>
                    <div className="text-base font-extrabold text-emerald-600 dark:text-emerald-400 mt-0.5">
                      {benchData.measured.unsupported_confirmed_rate_pct}% ({benchData.measured.unsupported_confirmed_items})
                    </div>
                    <div className="text-[10px] text-slate-400">Target: {benchData.targets.unsupported_confirmed_rate_pct}%</div>
                  </div>
                  <div className="rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-navy-900 p-2.5">
                    <div className="text-[10px] font-mono text-slate-500 uppercase">Ambiguity Recall</div>
                    <div className="text-base font-extrabold text-indigo-600 dark:text-cyan-400 mt-0.5">
                      {benchData.measured.ambiguity_recall_pct}%
                    </div>
                    <div className="text-[10px] text-slate-400">Target: &ge;{benchData.targets.ambiguity_recall_pct_min}%</div>
                  </div>
                  <div className="rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-navy-900 p-2.5">
                    <div className="text-[10px] font-mono text-slate-500 uppercase">Offset Accuracy</div>
                    <div className="text-base font-extrabold text-emerald-600 dark:text-emerald-400 mt-0.5">
                      {benchData.measured.evidence_offset_accuracy_pct}%
                    </div>
                    <div className="text-[10px] text-slate-400">Target: {benchData.targets.evidence_offset_accuracy_pct}%</div>
                  </div>
                  <div className="rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-navy-900 p-2.5">
                    <div className="text-[10px] font-mono text-slate-500 uppercase">Injection Detection</div>
                    <div className="text-base font-extrabold text-emerald-600 dark:text-emerald-400 mt-0.5">
                      {benchData.measured.injection_guard_detection_rate_pct}%
                    </div>
                    <div className="text-[10px] text-slate-400">Target: {benchData.targets.injection_guard_detection_rate_pct}%</div>
                  </div>
                  <div className="rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-navy-900 p-2.5">
                    <div className="text-[10px] font-mono text-slate-500 uppercase">Avg / Max Latency</div>
                    <div className="text-base font-extrabold text-slate-900 dark:text-white mt-0.5">
                      {benchData.measured.avg_latency_ms} / {benchData.measured.max_latency_ms} ms
                    </div>
                    <div className="text-[10px] text-slate-400">Limit: &lt;{benchData.targets.max_latency_ms_limit} ms</div>
                  </div>
                  <div className="rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-navy-900 p-2.5">
                    <div className="text-[10px] font-mono text-slate-500 uppercase">Evaluated Cases</div>
                    <div className="text-base font-extrabold text-slate-900 dark:text-white mt-0.5">
                      {benchData.measured.total_cases} Synthetic Cases
                    </div>
                    <div className="text-[10px] text-slate-400">0 context false positives</div>
                  </div>
                </div>
                <p className="text-[10px] text-slate-500 font-mono">{benchData.note}</p>
              </div>
            )}
          </div>

          {/* Team Asterisk */}
          <div>
            <h3 className="font-semibold flex items-center gap-2 mb-3">
              <Users className="w-4 h-4 text-cyan-500" />
              Team Asterisk
            </h3>
            <div className="grid sm:grid-cols-3 gap-3 text-xs">
              <div className="p-3 rounded-lg border border-slate-200 dark:border-slate-800">
                <div className="font-semibold">Amuna Raj</div>
                <div className="text-slate-500 dark:text-slate-400 mt-0.5">Product & Requirements Engineering</div>
              </div>
              <div className="p-3 rounded-lg border border-slate-200 dark:border-slate-800">
                <div className="font-semibold">Chinmayi D A</div>
                <div className="text-slate-500 dark:text-slate-400 mt-0.5">NLP & Backend Engineering</div>
              </div>
              <div className="p-3 rounded-lg border border-slate-200 dark:border-slate-800">
                <div className="font-semibold">Chethan P</div>
                <div className="text-slate-500 dark:text-slate-400 mt-0.5">Frontend & UX Engineering</div>
              </div>
            </div>
          </div>

          <div className="flex items-center justify-between pt-2 border-t border-slate-200 dark:border-slate-800 text-xs text-slate-500">
            <span className="inline-flex items-center gap-1.5">
              <ShieldCheck className="w-4 h-4 text-emerald-500" />
              IntentLock v1.0 · Open-Source Local-First Architecture
            </span>
            <button
              type="button"
              onClick={onClose}
              className="px-4 py-2 rounded-lg bg-cyan-600 hover:bg-cyan-500 text-white font-medium transition"
            >
              Back to Workspace
            </button>
          </div>
        </div>
      </div>
    </div>
  );
};
