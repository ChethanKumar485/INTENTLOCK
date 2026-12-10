import React from 'react';
import { ShieldCheck, Users, Cpu, Lock, X } from 'lucide-react';

interface Props {
  open: boolean;
  onClose: () => void;
}

export const AboutModal: React.FC<Props> = ({ open, onClose }) => {
  if (!open) return null;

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
