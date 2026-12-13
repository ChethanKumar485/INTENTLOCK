import React, { useEffect, useRef } from 'react';
import { Lock, ShieldAlert } from 'lucide-react';
import {
  ConfirmedRequirement,
  ContradictionAlert,
  EvidenceHighlightTarget,
  IngestedRequest,
  UnclearRequirement,
} from '../types';

interface Props {
  ingested: IngestedRequest;
  confirmed: ConfirmedRequirement[];
  unclear: UnclearRequirement[];
  contradictions: ContradictionAlert[];
  activeTarget: EvidenceHighlightTarget | null;
  highContrast?: boolean;
  onSelectSpan: (target: EvidenceHighlightTarget) => void;
}

interface BoundarySpan {
  start: number;
  end: number;
  kind: 'confirmed' | 'unclear' | 'contradiction';
  itemId: string;
  label: string;
}

export const EvidenceHighlighter: React.FC<Props> = ({
  ingested,
  confirmed,
  unclear,
  contradictions,
  activeTarget,
  highContrast = false,
  onSelectSpan,
}) => {
  const activeSpanRef = useRef<HTMLButtonElement | null>(null);

  useEffect(() => {
    if (activeTarget && activeSpanRef.current) {
      activeSpanRef.current.scrollIntoView({ behavior: 'smooth', block: 'center' });
    }
  }, [activeTarget]);

  const rawText = ingested.raw_text;

  // Build span list supporting overlapping spans without corrupting raw_text!
  // We partition text at all unique boundary indices and color each segment by highest-priority active/overlapping span.
  const allSpans: BoundarySpan[] = [];

  for (const c of confirmed) {
    if (c.start >= 0 && c.end > c.start && c.end <= rawText.length) {
      allSpans.push({
        start: c.start,
        end: c.end,
        kind: 'confirmed',
        itemId: c.id,
        label: `Confirmed: ${c.title}`,
      });
    }
  }
  for (const u of unclear) {
    if (u.start >= 0 && u.end > u.start && u.end <= rawText.length) {
      allSpans.push({
        start: u.start,
        end: u.end,
        kind: 'unclear',
        itemId: u.id,
        label: `Unclear (${u.ambiguous_expression}): ${u.reason_for_ambiguity}`,
      });
    }
  }
  for (const ct of contradictions) {
    for (const sp of ct.spans) {
      if (sp.start >= 0 && sp.end > sp.start && sp.end <= rawText.length) {
        allSpans.push({
          start: sp.start,
          end: sp.end,
          kind: 'contradiction',
          itemId: ct.id,
          label: `Conflict: ${ct.title}`,
        });
      }
    }
  }

  const renderSentenceWithHighlights = (sentStart: number, sentEnd: number) => {
    const boundaries = new Set<number>([sentStart, sentEnd]);
    for (const sp of allSpans) {
      const s = Math.max(sentStart, sp.start);
      const e = Math.min(sentEnd, sp.end);
      if (s < e) {
        boundaries.add(s);
        boundaries.add(e);
      }
    }
    const pts = Array.from(boundaries).sort((a, b) => a - b);

    return pts.slice(0, -1).map((segStart, idx) => {
      const segEnd = pts[idx + 1];
      const sliceText = rawText.slice(segStart, segEnd);

      const overlapping = allSpans.filter((sp) => sp.start < segEnd && sp.end > segStart);
      if (overlapping.length === 0) {
        return <span key={`${segStart}-${segEnd}-${idx}`}>{sliceText}</span>;
      }

      // Priority: activeTarget match > contradiction > unclear > confirmed
      const activeMatch = activeTarget
        ? overlapping.find(
            (sp) => sp.itemId === activeTarget.itemId || (sp.start === activeTarget.start && sp.end === activeTarget.end)
          )
        : undefined;

      const prio: Record<BoundarySpan['kind'], number> = {
        contradiction: 3,
        unclear: 2,
        confirmed: 1,
      };
      const chosen =
        activeMatch ??
        [...overlapping].sort((a, b) => prio[b.kind] - prio[a.kind])[0];

      const isActive = Boolean(
        activeTarget &&
          (chosen.itemId === activeTarget.itemId ||
            (segStart >= activeTarget.start && segEnd <= activeTarget.end))
      );

      const colorCls =
        chosen.kind === 'contradiction'
          ? highContrast
            ? 'bg-red-500/35 text-red-950 dark:text-white border-b-4 border-red-600 font-semibold'
            : 'bg-red-500/20 text-red-950 dark:text-red-100 border-b-2 border-red-500 hover:bg-red-500/30'
          : chosen.kind === 'unclear'
          ? highContrast
            ? 'bg-amber-400/45 text-amber-950 dark:text-white border-b-4 border-amber-600 font-semibold'
            : 'bg-amber-400/25 text-amber-950 dark:text-amber-100 border-b-2 border-amber-500 hover:bg-amber-400/35'
          : highContrast
          ? 'bg-emerald-500/35 text-emerald-950 dark:text-white border-b-4 border-emerald-600 font-semibold'
          : 'bg-emerald-500/20 text-emerald-950 dark:text-emerald-100 border-b-2 border-emerald-500 hover:bg-emerald-500/30';

      return (
        <button
          key={`${segStart}-${segEnd}-${idx}`}
          type="button"
          ref={isActive && segStart === (activeTarget?.start ?? segStart) ? activeSpanRef : undefined}
          onClick={() =>
            onSelectSpan({
              start: chosen.start,
              end: chosen.end,
              kind: chosen.kind,
              itemId: chosen.itemId,
              label: chosen.label,
            })
          }
          title={`${chosen.label} (chars ${chosen.start}–${chosen.end})`}
          className={`inline text-left rounded-sm px-0.5 transition-all cursor-pointer ${colorCls} ${
            isActive ? 'ring-2 ring-cyan-400 ring-offset-1 ring-offset-slate-900 font-medium' : ''
          }`}
        >
          {sliceText}
        </button>
      );
    });
  };

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
        <span className="inline-flex items-center gap-1.5 font-mono text-cyan-600 dark:text-cyan-400">
          <Lock className="w-3.5 h-3.5" />
          IMMUTABLE SOURCE TEXT ({ingested.char_length} chars · {ingested.token_count} words)
        </span>
        <div className="flex flex-wrap items-center gap-3 text-[11px]">
          <span className="inline-flex items-center gap-1">
            <span className="w-2.5 h-2.5 rounded-sm bg-emerald-500/40 border border-emerald-500 inline-block" />
            Confirmed
          </span>
          <span className="inline-flex items-center gap-1">
            <span className="w-2.5 h-2.5 rounded-sm bg-amber-400/40 border border-amber-500 inline-block" />
            Unclear
          </span>
          <span className="inline-flex items-center gap-1">
            <span className="w-2.5 h-2.5 rounded-sm bg-red-500/40 border border-red-500 inline-block" />
            Conflict
          </span>
        </div>
      </div>

      {ingested.injection_alerts.length > 0 && (
        <div className="rounded-lg border border-red-500/40 bg-red-500/10 p-2.5 text-xs text-red-700 dark:text-red-300 flex items-start gap-2">
          <ShieldAlert className="w-4 h-4 shrink-0 mt-0.5 text-red-500" />
          <div>
            <span className="font-semibold">Prompt-Injection Guard Triggered:</span>{' '}
            {ingested.injection_alerts.length} instruction-like pattern(s) isolated strictly as untrusted client prose.
          </div>
        </div>
      )}

      {activeTarget && (
        <div className="rounded-md border border-cyan-500/40 bg-cyan-500/10 px-3 py-1.5 text-xs text-cyan-800 dark:text-cyan-200 flex items-center justify-between gap-2">
          <span>
            <strong>Evidence Spotlight:</strong> {activeTarget.label}{' '}
            <span className="font-mono opacity-80">[{activeTarget.start}:{activeTarget.end}]</span>
          </span>
        </div>
      )}

      <div className="rounded-xl border border-slate-200 dark:border-slate-700/80 bg-white dark:bg-navy-950/90 p-4 space-y-2.5 max-h-[420px] overflow-y-auto">
        {ingested.sentences.map((sent) => (
          <div key={sent.id} className="flex items-start gap-2.5 text-sm leading-relaxed">
            <span
              className="shrink-0 mt-0.5 px-1.5 py-0.5 rounded bg-slate-100 dark:bg-slate-800 text-[11px] font-mono text-slate-600 dark:text-cyan-400 border border-slate-200 dark:border-slate-700"
              title={`Offsets ${sent.start}–${sent.end}`}
            >
              {sent.id}
            </span>
            <p className="text-slate-800 dark:text-slate-100 break-words whitespace-pre-wrap">
              {renderSentenceWithHighlights(sent.start, sent.end)}
            </p>
          </div>
        ))}
      </div>
    </div>
  );
};
