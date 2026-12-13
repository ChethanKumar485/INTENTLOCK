import React from 'react';
import { Check, Edit3, RotateCcw } from 'lucide-react';
import { BriefSection } from '../types';

interface Props {
  sections: BriefSection[];
  searchQuery?: string;
  onChangeSection: (key: string, content: string, provenance: string) => void;
  onResetSections: () => void;
}

export const BriefEditorTab: React.FC<Props> = ({
  sections,
  searchQuery = '',
  onChangeSection,
  onResetSections,
}) => {
  const q = searchQuery.trim().toLowerCase();
  const visibleSections = sections.filter(
    (s) => !q || s.title.toLowerCase().includes(q) || s.content.toLowerCase().includes(q)
  );
  const provenanceBadgeCls = (prov: string) => {
    if (prov === 'Client Confirmed' || prov === 'User Confirmed' || prov === 'Client Clarification') {
      return 'bg-emerald-500/15 text-emerald-700 dark:text-emerald-300 border-emerald-500/30';
    }
    if (prov === 'User Edited') {
      return 'bg-cyan-500/15 text-cyan-700 dark:text-cyan-300 border-cyan-500/30';
    }
    if (prov === 'Ambiguity Flagged' || prov === 'Suggested — Requires Client Approval') {
      return 'bg-amber-500/15 text-amber-700 dark:text-amber-300 border-amber-500/30';
    }
    return 'bg-red-500/15 text-red-700 dark:text-red-300 border-red-500/30';
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h3 className="text-sm font-semibold flex items-center gap-1.5">
            <Edit3 className="w-4 h-4 text-cyan-500" />
            Editable Project Brief (14 Sections)
          </h3>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Manual edits automatically switch provenance to <code className="font-mono">User Edited</code> so unquoted edits never impersonate client text.
          </p>
        </div>
        <button
          type="button"
          onClick={onResetSections}
          className="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg text-xs border border-slate-300 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800 transition"
        >
          <RotateCcw className="w-3.5 h-3.5" />
          Reset Edits
        </button>
      </div>

      <div className="space-y-3">
        {visibleSections.map((sec) => (
          <div
            key={sec.key}
            className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-navy-950/70 p-3.5 space-y-2"
          >
            <div className="flex flex-wrap items-center justify-between gap-2">
              <label htmlFor={`brief-sec-${sec.key}`} className="text-xs font-semibold text-slate-800 dark:text-slate-100">
                {sec.title}
              </label>
              <div className="flex items-center gap-2">
                <span className={`text-[10px] font-mono px-2 py-0.5 rounded border ${provenanceBadgeCls(sec.provenance)}`}>
                  {sec.provenance}
                </span>
                {sec.provenance !== 'User Confirmed' && sec.provenance !== 'Client Confirmed' && (
                  <button
                    type="button"
                    onClick={() => onChangeSection(sec.key, sec.content, 'User Confirmed')}
                    className="inline-flex items-center gap-1 text-[11px] px-2 py-0.5 rounded border border-emerald-500/40 text-emerald-700 dark:text-emerald-300 hover:bg-emerald-500/15 transition"
                    title="Mark as manually verified by you/client"
                  >
                    <Check className="w-3 h-3" />
                    Confirm
                  </button>
                )}
              </div>
            </div>
            <textarea
              id={`brief-sec-${sec.key}`}
              rows={Math.min(6, Math.max(2, sec.content.split('\n').length))}
              value={sec.content}
              onChange={(e) => onChangeSection(sec.key, e.target.value, 'User Edited')}
              className="w-full rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-navy-900 px-3 py-2 text-xs leading-relaxed text-slate-800 dark:text-slate-100 focus:outline-none focus:ring-2 focus:ring-cyan-500"
            />
          </div>
        ))}
      </div>
    </div>
  );
};
