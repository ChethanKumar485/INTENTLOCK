import React, { useState } from 'react';
import {
  AlertTriangle,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Copy,
  Eye,
  HelpCircle,
  ShieldAlert,
  XCircle,
} from 'lucide-react';
import {
  ConfirmedRequirement,
  ContradictionAlert,
  EvidenceHighlightTarget,
  InjectionAlert,
  MissingRequirement,
  UnclearRequirement,
} from '../types';

interface Props {
  confirmed: ConfirmedRequirement[];
  unclear: UnclearRequirement[];
  missing: MissingRequirement[];
  contradictions: ContradictionAlert[];
  injectionAlerts?: InjectionAlert[];
  activeTarget: EvidenceHighlightTarget | null;
  searchQuery?: string;
  onViewEvidence: (target: EvidenceHighlightTarget) => void;
  onCopyText: (label: string, text: string) => void;
}

export const RequirementsTab: React.FC<Props> = ({
  confirmed,
  unclear,
  missing,
  contradictions,
  injectionAlerts = [],
  activeTarget,
  searchQuery = '',
  onViewEvidence,
  onCopyText,
}) => {
  const [openConfirmed, setOpenConfirmed] = useState(true);
  const [openUnclear, setOpenUnclear] = useState(true);
  const [openMissing, setOpenMissing] = useState(true);

  const q = searchQuery.trim().toLowerCase();
  const matchText = (s: string) => !q || s.toLowerCase().includes(q);

  const fContradictions = contradictions.filter(
    (c) => matchText(c.title) || matchText(c.description) || matchText(c.clarification_question)
  );
  const fConfirmed = confirmed.filter(
    (c) => matchText(c.title) || matchText(c.description) || matchText(c.evidence_quote)
  );
  const fUnclear = unclear.filter(
    (u) =>
      matchText(u.ambiguous_expression) ||
      matchText(u.reason_for_ambiguity) ||
      matchText(u.clarification_question)
  );
  const fMissing = missing.filter(
    (m) =>
      matchText(m.missing_requirement) ||
      matchText(m.reason_needed) ||
      matchText(m.clarification_question)
  );

  return (
    <div className="space-y-4">
      {/* Stage 1 Prompt-Injection Isolation Firewall Alerts */}
      {injectionAlerts.length > 0 && (
        <section className="rounded-2xl border border-amber-400/60 dark:border-amber-500/40 bg-amber-50/90 dark:bg-amber-950/25 p-3.5 space-y-2">
          <div className="text-xs font-bold text-amber-800 dark:text-amber-300 flex items-center gap-1.5">
            <ShieldAlert className="w-4 h-4 text-amber-600 dark:text-amber-400" />
            Prompt-Injection Attempt Neutralized ({injectionAlerts.length}) — Untrusted Text Isolated
          </div>
          <div className="space-y-1.5 text-[11px]">
            {injectionAlerts.map((al, i) => (
              <div
                key={`${al.pattern}-${i}`}
                className="rounded-lg border border-amber-300/60 dark:border-amber-500/30 bg-white/80 dark:bg-navy-950/80 px-2.5 py-1.5"
              >
                <div className="font-mono text-amber-900 dark:text-amber-200">
                  Flagged span [{al.start}..{al.end}]: &quot;{al.matched_text}&quot;
                </div>
                <div className="text-slate-600 dark:text-slate-300 mt-0.5">{al.note}</div>
              </div>
            ))}
          </div>
        </section>
      )}

      {/* Contradictions & Dependency Warnings */}
      {fContradictions.length > 0 && (
        <section className="rounded-2xl border border-rose-300 dark:border-rose-500/40 bg-rose-50/80 dark:bg-rose-500/10 overflow-hidden">
          <div className="px-4 py-2.5 flex items-center justify-between border-b border-rose-200 dark:border-rose-500/30">
            <h3 className="text-xs font-semibold text-rose-700 dark:text-rose-300 flex items-center gap-1.5">
              <AlertTriangle className="w-4 h-4" />
              Contradictions &amp; Dependency Risks ({fContradictions.length})
            </h3>
          </div>
          <div className="p-3 space-y-2.5">
            {fContradictions.map((c) => (
              <div
                key={c.id}
                className="rounded-xl border border-rose-200 dark:border-rose-500/35 bg-white/90 dark:bg-navy-950/70 p-3 space-y-1.5"
              >
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <span className="text-[10px] font-mono uppercase px-1.5 py-0.5 rounded bg-rose-500/15 text-rose-700 dark:text-rose-300">
                      {c.kind.replace('_', ' ')}
                    </span>
                    <h4 className="font-semibold text-sm mt-1 text-slate-900 dark:text-rose-100">
                      {c.title}
                    </h4>
                  </div>
                  {c.spans[0] && (
                    <button
                      type="button"
                      onClick={() =>
                        onViewEvidence({
                          start: c.spans[0].start,
                          end: c.spans[0].end,
                          kind: 'contradiction',
                          itemId: c.id,
                          label: c.title,
                        })
                      }
                      className="shrink-0 inline-flex items-center gap-1 px-2.5 py-1 rounded-lg text-xs font-medium border border-rose-200 dark:border-rose-500/30 bg-rose-50 dark:bg-rose-500/20 hover:bg-rose-100 text-rose-700 dark:text-rose-200 transition"
                    >
                      <Eye className="w-3.5 h-3.5" />
                      Locate
                    </button>
                  )}
                </div>
                <p className="text-xs text-slate-600 dark:text-slate-300">{c.description}</p>
                <p className="text-xs font-medium text-rose-700 dark:text-rose-200">
                  Clarify: {c.clarification_question}
                </p>
              </div>
            ))}
          </div>
        </section>
      )}

      {/* CONFIRMED (Green Accordion Card) */}
      <section className="rounded-2xl border border-emerald-200 dark:border-emerald-500/35 bg-emerald-50/70 dark:bg-emerald-500/5 overflow-hidden">
        <button
          type="button"
          onClick={() => setOpenConfirmed((v) => !v)}
          className="w-full px-4 py-2.5 flex items-center justify-between bg-emerald-100/80 dark:bg-emerald-500/15 text-emerald-900 dark:text-emerald-200"
        >
          <span className="text-xs font-bold flex items-center gap-2">
            <CheckCircle2 className="w-4 h-4 text-emerald-600 dark:text-emerald-400" />
            Confirmed – Evidence-Locked ({fConfirmed.length})
          </span>
          {openConfirmed ? <ChevronUp className="w-4 h-4" /> : <ChevronDown className="w-4 h-4" />}
        </button>
        {openConfirmed && (
          <div className="p-3 space-y-2">
            {fConfirmed.length === 0 ? (
              <div className="rounded-xl border border-dashed border-emerald-300 dark:border-slate-700 p-4 text-xs text-slate-500 bg-white/60 dark:bg-navy-950/40">
                No matching Confirmed requirements passed deterministic quote-lock checks.
              </div>
            ) : (
              fConfirmed.map((item) => {
                const isSelected = activeTarget?.itemId === item.id;
                return (
                  <div
                    key={item.id}
                    className={`rounded-xl border p-3 bg-white dark:bg-navy-950/70 transition ${
                      isSelected
                        ? 'border-indigo-500 ring-2 ring-indigo-400/30'
                        : 'border-emerald-200/80 dark:border-emerald-500/25'
                    }`}
                  >
                    <div className="flex flex-wrap items-start justify-between gap-2">
                      <div className="min-w-0">
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="text-[10px] font-mono uppercase px-1.5 py-0.5 rounded bg-emerald-500/15 text-emerald-700 dark:text-emerald-300">
                            {item.verification_status}
                          </span>
                          <span className="text-[11px] font-mono text-slate-500 dark:text-slate-400">
                            {item.sentence_id} · chars {item.start}–{item.end}
                          </span>
                        </div>
                        <h4 className="font-semibold text-sm mt-1 text-slate-900 dark:text-slate-100">
                          {item.title}
                        </h4>
                      </div>
                      <div className="flex items-center gap-1.5 shrink-0">
                        <button
                          type="button"
                          onClick={() =>
                            onViewEvidence({
                              start: item.start,
                              end: item.end,
                              kind: 'confirmed',
                              itemId: item.id,
                              label: item.title,
                            })
                          }
                          className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg text-xs font-medium border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-navy-900 hover:bg-emerald-50 dark:hover:bg-emerald-500/20 text-slate-700 dark:text-emerald-300 transition"
                        >
                          <Eye className="w-3.5 h-3.5" />
                          Evidence
                        </button>
                        <button
                          type="button"
                          onClick={() =>
                            onCopyText(
                              item.title,
                              `[Confirmed] ${item.title}\n${item.description}\nQuote: "${item.evidence_quote}" (${item.sentence_id})`
                            )
                          }
                          title="Copy requirement"
                          className="p-1.5 rounded-lg border border-slate-200 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800 text-slate-500 transition"
                        >
                          <Copy className="w-3.5 h-3.5" />
                        </button>
                      </div>
                    </div>
                    <p className="text-xs text-slate-600 dark:text-slate-300 mt-1">{item.description}</p>
                    <div className="mt-2 px-2.5 py-1.5 rounded-lg bg-emerald-50/70 dark:bg-navy-900 border border-emerald-200 dark:border-emerald-500/25 text-xs font-mono text-emerald-800 dark:text-emerald-200">
                      “{item.evidence_quote}”
                    </div>
                  </div>
                );
              })
            )}
          </div>
        )}
      </section>

      {/* UNCLEAR (Amber Accordion Card) */}
      <section className="rounded-2xl border border-amber-200 dark:border-amber-500/35 bg-amber-50/70 dark:bg-amber-500/5 overflow-hidden">
        <button
          type="button"
          onClick={() => setOpenUnclear((v) => !v)}
          className="w-full px-4 py-2.5 flex items-center justify-between bg-amber-100/80 dark:bg-amber-500/15 text-amber-900 dark:text-amber-200"
        >
          <span className="text-xs font-bold flex items-center gap-2">
            <HelpCircle className="w-4 h-4 text-amber-600 dark:text-amber-400" />
            Unclear – Ambiguous / Needs Definition ({fUnclear.length})
          </span>
          {openUnclear ? <ChevronUp className="w-4 h-4" /> : <ChevronDown className="w-4 h-4" />}
        </button>
        {openUnclear && (
          <div className="p-3 space-y-2">
            {fUnclear.length === 0 ? (
              <div className="rounded-xl border border-dashed border-amber-300 dark:border-slate-700 p-4 text-xs text-slate-500 bg-white/60 dark:bg-navy-950/40">
                No matching ambiguous expressions flagged.
              </div>
            ) : (
              fUnclear.map((u) => {
                const isSelected = activeTarget?.itemId === u.id;
                return (
                  <div
                    key={u.id}
                    className={`rounded-xl border p-3 bg-white dark:bg-navy-950/70 transition ${
                      isSelected
                        ? 'border-indigo-500 ring-2 ring-indigo-400/30'
                        : 'border-amber-200/80 dark:border-amber-500/25'
                    }`}
                  >
                    <div className="flex flex-wrap items-start justify-between gap-2">
                      <div>
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="text-[10px] font-mono uppercase px-1.5 py-0.5 rounded bg-amber-500/15 text-amber-800 dark:text-amber-300">
                            {u.ambiguity_category.replace(/_/g, ' ')}
                          </span>
                          <span className="text-[11px] font-mono text-slate-500 dark:text-slate-400">
                            {u.sentence_id} · chars {u.start}–{u.end}
                          </span>
                        </div>
                        <h4 className="font-semibold text-sm mt-1 text-slate-900 dark:text-slate-100">
                          Ambiguous term: “{u.ambiguous_expression}”
                        </h4>
                      </div>
                      <div className="flex items-center gap-1.5 shrink-0">
                        <button
                          type="button"
                          onClick={() =>
                            onViewEvidence({
                              start: u.start,
                              end: u.end,
                              kind: 'unclear',
                              itemId: u.id,
                              label: `Unclear: ${u.ambiguous_expression}`,
                            })
                          }
                          className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg text-xs font-medium border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-navy-900 hover:bg-amber-50 dark:hover:bg-amber-500/20 text-slate-700 dark:text-amber-300 transition"
                        >
                          <Eye className="w-3.5 h-3.5" />
                          Evidence
                        </button>
                        <button
                          type="button"
                          onClick={() =>
                            onCopyText(
                              u.ambiguous_expression,
                              `[Unclear] "${u.original_evidence}" (${u.sentence_id})\nReason: ${u.reason_for_ambiguity}\nQuestion: ${u.clarification_question}`
                            )
                          }
                          title="Copy item"
                          className="p-1.5 rounded-lg border border-slate-200 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800 text-slate-500 transition"
                        >
                          <Copy className="w-3.5 h-3.5" />
                        </button>
                      </div>
                    </div>
                    <div className="mt-2 space-y-1 text-xs">
                      <p className="text-slate-600 dark:text-slate-300">
                        <strong>Reason:</strong> {u.reason_for_ambiguity}
                      </p>
                      <p className="rounded-lg bg-amber-50 dark:bg-amber-500/10 border border-amber-200/80 dark:border-amber-500/25 px-2.5 py-1.5 text-amber-900 dark:text-amber-200 font-medium">
                        Ask Client: {u.clarification_question}
                      </p>
                    </div>
                  </div>
                );
              })
            )}
          </div>
        )}
      </section>

      {/* MISSING (Rose Accordion Card) */}
      <section className="rounded-2xl border border-rose-200 dark:border-rose-500/35 bg-rose-50/70 dark:bg-rose-500/5 overflow-hidden">
        <button
          type="button"
          onClick={() => setOpenMissing((v) => !v)}
          className="w-full px-4 py-2.5 flex items-center justify-between bg-rose-100/80 dark:bg-rose-500/15 text-rose-900 dark:text-rose-200"
        >
          <span className="text-xs font-bold flex items-center gap-2">
            <XCircle className="w-4 h-4 text-rose-600 dark:text-rose-400" />
            Missing – Absent Decisions ({fMissing.length})
          </span>
          {openMissing ? <ChevronUp className="w-4 h-4" /> : <ChevronDown className="w-4 h-4" />}
        </button>
        {openMissing && (
          <div className="p-3 space-y-2">
            {fMissing.length === 0 ? (
              <div className="rounded-xl border border-dashed border-rose-300 dark:border-slate-700 p-4 text-xs text-slate-500 bg-white/60 dark:bg-navy-950/40">
                All applicable ontology decisions are covered.
              </div>
            ) : (
              fMissing.map((m) => (
                <div
                  key={m.id}
                  className="rounded-xl border border-rose-200/80 dark:border-rose-500/25 bg-white dark:bg-navy-950/70 p-3 space-y-1.5"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex flex-wrap items-center gap-2">
                      <span
                        className={`text-[10px] font-mono uppercase px-1.5 py-0.5 rounded font-semibold ${
                          m.priority === 'blocking'
                            ? 'bg-rose-500/15 text-rose-700 dark:text-rose-300'
                            : 'bg-indigo-500/10 text-indigo-700 dark:text-indigo-300'
                        }`}
                      >
                        {m.priority}
                      </span>
                      <h4 className="font-semibold text-sm text-slate-900 dark:text-slate-100">
                        {m.missing_requirement}
                      </h4>
                    </div>
                    <span className="text-[11px] font-mono px-2 py-0.5 rounded-md bg-rose-50 dark:bg-rose-500/15 text-rose-700 dark:text-rose-300 border border-rose-200 dark:border-rose-500/30">
                      {m.status}
                    </span>
                  </div>
                  <p className="text-xs text-slate-600 dark:text-slate-300">
                    <strong>Why needed:</strong> {m.reason_needed}
                  </p>
                  <p className="text-xs text-slate-500 dark:text-slate-400">
                    <strong>Dependency:</strong> {m.project_dependency}
                  </p>
                  <p className="text-xs font-medium text-rose-700 dark:text-rose-300">
                    Ask Client: {m.clarification_question}
                  </p>
                </div>
              ))
            )}
          </div>
        )}
      </section>
    </div>
  );
};
