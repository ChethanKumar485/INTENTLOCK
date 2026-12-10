import React from 'react';
import {
  AlertTriangle,
  CheckCircle2,
  Copy,
  Eye,
  HelpCircle,
  XCircle,
} from 'lucide-react';
import {
  ConfirmedRequirement,
  ContradictionAlert,
  EvidenceHighlightTarget,
  MissingRequirement,
  UnclearRequirement,
} from '../types';

interface Props {
  confirmed: ConfirmedRequirement[];
  unclear: UnclearRequirement[];
  missing: MissingRequirement[];
  contradictions: ContradictionAlert[];
  activeTarget: EvidenceHighlightTarget | null;
  onViewEvidence: (target: EvidenceHighlightTarget) => void;
  onCopyText: (label: string, text: string) => void;
}

export const RequirementsTab: React.FC<Props> = ({
  confirmed,
  unclear,
  missing,
  contradictions,
  activeTarget,
  onViewEvidence,
  onCopyText,
}) => {
  return (
    <div className="space-y-6">
      {/* Contradictions & Dependency Warnings */}
      {contradictions.length > 0 && (
        <section className="space-y-2.5">
          <h3 className="text-xs font-mono uppercase tracking-wider text-red-500 flex items-center gap-1.5 font-semibold">
            <AlertTriangle className="w-4 h-4" />
            Contradictions & Dependency Risks ({contradictions.length})
          </h3>
          <div className="space-y-2.5">
            {contradictions.map((c) => (
              <div
                key={c.id}
                className="rounded-xl border border-red-500/40 bg-red-500/10 p-3.5 space-y-2"
              >
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <span className="text-[10px] font-mono uppercase px-1.5 py-0.5 rounded bg-red-500/20 text-red-700 dark:text-red-300">
                      {c.kind.replace('_', ' ')}
                    </span>
                    <h4 className="font-semibold text-sm mt-1 text-red-900 dark:text-red-100">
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
                      className="shrink-0 inline-flex items-center gap-1 px-2.5 py-1 rounded-md text-xs font-medium bg-red-500/20 hover:bg-red-500/30 text-red-800 dark:text-red-200 transition"
                    >
                      <Eye className="w-3.5 h-3.5" />
                      Locate
                    </button>
                  )}
                </div>
                <p className="text-xs text-slate-700 dark:text-slate-300">{c.description}</p>
                <p className="text-xs font-medium text-red-800 dark:text-red-200">
                  Clarify: {c.clarification_question}
                </p>
              </div>
            ))}
          </div>
        </section>
      )}

      {/* CONFIRMED (Green) */}
      <section className="space-y-2.5">
        <div className="flex items-center justify-between">
          <h3 className="text-xs font-mono uppercase tracking-wider text-emerald-600 dark:text-emerald-400 flex items-center gap-1.5 font-semibold">
            <CheckCircle2 className="w-4 h-4" />
            Confirmed — Evidence-Locked ({confirmed.length})
          </h3>
        </div>
        {confirmed.length === 0 ? (
          <div className="rounded-xl border border-dashed border-slate-300 dark:border-slate-700 p-4 text-xs text-slate-500">
            No requirements passed all deterministic quote-lock checks as unambiguous Confirmed facts.
          </div>
        ) : (
          <div className="space-y-2.5">
            {confirmed.map((item) => {
              const isSelected = activeTarget?.itemId === item.id;
              return (
                <div
                  key={item.id}
                  className={`rounded-xl border p-3.5 transition ${
                    isSelected
                      ? 'border-cyan-400 bg-emerald-500/10 ring-1 ring-cyan-400'
                      : 'border-emerald-500/35 bg-emerald-500/5'
                  }`}
                >
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div className="space-y-0.5">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="text-[10px] font-mono uppercase px-1.5 py-0.5 rounded bg-emerald-500/20 text-emerald-700 dark:text-emerald-300">
                          {item.verification_status}
                        </span>
                        <span className="text-[11px] font-mono text-slate-500 dark:text-slate-400">
                          {item.sentence_id} · chars {item.start}–{item.end}
                        </span>
                      </div>
                      <h4 className="font-semibold text-sm text-slate-900 dark:text-slate-100">
                        {item.title}
                      </h4>
                    </div>
                    <div className="flex items-center gap-1.5">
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
                        className="inline-flex items-center gap-1 px-2.5 py-1 rounded-md text-xs font-medium bg-emerald-600/15 hover:bg-emerald-600/25 text-emerald-700 dark:text-emerald-300 transition"
                      >
                        <Eye className="w-3.5 h-3.5" />
                        View Evidence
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
                        className="p-1.5 rounded-md hover:bg-slate-200 dark:hover:bg-slate-800 text-slate-500 transition"
                      >
                        <Copy className="w-3.5 h-3.5" />
                      </button>
                    </div>
                  </div>
                  <p className="text-xs text-slate-600 dark:text-slate-300 mt-1.5">{item.description}</p>
                  <div className="mt-2 px-2.5 py-1.5 rounded-md bg-white/70 dark:bg-navy-950/70 border border-emerald-500/25 text-xs font-mono text-emerald-800 dark:text-emerald-200">
                    “{item.evidence_quote}”
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </section>

      {/* UNCLEAR (Amber) */}
      <section className="space-y-2.5">
        <h3 className="text-xs font-mono uppercase tracking-wider text-amber-600 dark:text-amber-400 flex items-center gap-1.5 font-semibold">
          <HelpCircle className="w-4 h-4" />
          Unclear — Ambiguous / Needs Definition ({unclear.length})
        </h3>
        {unclear.length === 0 ? (
          <div className="rounded-xl border border-dashed border-slate-300 dark:border-slate-700 p-4 text-xs text-slate-500">
            No ambiguous expressions flagged.
          </div>
        ) : (
          <div className="space-y-2.5">
            {unclear.map((u) => {
              const isSelected = activeTarget?.itemId === u.id;
              return (
                <div
                  key={u.id}
                  className={`rounded-xl border p-3.5 transition ${
                    isSelected
                      ? 'border-cyan-400 bg-amber-500/15 ring-1 ring-cyan-400'
                      : 'border-amber-500/35 bg-amber-500/5'
                  }`}
                >
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div>
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="text-[10px] font-mono uppercase px-1.5 py-0.5 rounded bg-amber-500/20 text-amber-800 dark:text-amber-300">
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
                    <div className="flex items-center gap-1.5">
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
                        className="inline-flex items-center gap-1 px-2.5 py-1 rounded-md text-xs font-medium bg-amber-500/20 hover:bg-amber-500/30 text-amber-800 dark:text-amber-200 transition"
                      >
                        <Eye className="w-3.5 h-3.5" />
                        View Evidence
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
                        className="p-1.5 rounded-md hover:bg-slate-200 dark:hover:bg-slate-800 text-slate-500 transition"
                      >
                        <Copy className="w-3.5 h-3.5" />
                      </button>
                    </div>
                  </div>
                  <div className="mt-2 grid gap-1.5 text-xs">
                    <p className="text-slate-700 dark:text-slate-300">
                      <strong>Reason:</strong> {u.reason_for_ambiguity}
                    </p>
                    <p className="text-slate-600 dark:text-slate-400">
                      <strong>Project Impact:</strong> {u.potential_impact}
                    </p>
                    <p className="text-amber-800 dark:text-amber-200 font-medium">
                      <strong>Ask Client:</strong> {u.clarification_question}
                    </p>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </section>

      {/* MISSING (Red) */}
      <section className="space-y-2.5">
        <h3 className="text-xs font-mono uppercase tracking-wider text-red-600 dark:text-red-400 flex items-center gap-1.5 font-semibold">
          <XCircle className="w-4 h-4" />
          Missing — Absent Decisions ({missing.length})
        </h3>
        {missing.length === 0 ? (
          <div className="rounded-xl border border-dashed border-slate-300 dark:border-slate-700 p-4 text-xs text-slate-500">
            All applicable ontology decisions are covered.
          </div>
        ) : (
          <div className="space-y-2.5">
            {missing.map((m) => (
              <div
                key={m.id}
                className="rounded-xl border border-red-500/35 bg-red-500/5 p-3.5 space-y-1.5"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex flex-wrap items-center gap-2">
                    <span
                      className={`text-[10px] font-mono uppercase px-1.5 py-0.5 rounded font-semibold ${
                        m.priority === 'blocking'
                          ? 'bg-red-500/20 text-red-700 dark:text-red-300'
                          : 'bg-slate-200 dark:bg-slate-800 text-slate-700 dark:text-slate-300'
                      }`}
                    >
                      {m.priority}
                    </span>
                    <h4 className="font-semibold text-sm text-slate-900 dark:text-slate-100">
                      {m.missing_requirement}
                    </h4>
                  </div>
                  <span className="text-[11px] font-mono px-2 py-0.5 rounded bg-red-500/15 text-red-700 dark:text-red-300 border border-red-500/30">
                    {m.status}
                  </span>
                </div>
                <p className="text-xs text-slate-700 dark:text-slate-300">
                  <strong>Why needed:</strong> {m.reason_needed}
                </p>
                <p className="text-xs text-slate-600 dark:text-slate-400">
                  <strong>Dependency:</strong> {m.project_dependency}
                </p>
                <p className="text-xs font-medium text-red-700 dark:text-red-300">
                  <strong>Ask Client:</strong> {m.clarification_question}
                </p>
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  );
};
