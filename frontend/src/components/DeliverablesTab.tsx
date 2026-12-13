import React, { useState } from 'react';
import { ArrowDown, ArrowUp, CheckSquare, Copy, Eye, Plus, Trash2 } from 'lucide-react';
import { DeliverableItem, EvidenceHighlightTarget } from '../types';

interface Props {
  deliverables: DeliverableItem[];
  searchQuery?: string;
  onChange: (items: DeliverableItem[]) => void;
  onViewEvidence: (target: EvidenceHighlightTarget) => void;
  onCopyDeliverables: () => void;
}

export const DeliverablesTab: React.FC<Props> = ({
  deliverables,
  searchQuery = '',
  onChange,
  onViewEvidence,
  onCopyDeliverables,
}) => {
  const q = searchQuery.trim().toLowerCase();
  const visibleDeliverables = deliverables.filter(
    (d) =>
      !q ||
      d.name.toLowerCase().includes(q) ||
      d.description.toLowerCase().includes(q) ||
      d.acceptance_criteria.toLowerCase().includes(q)
  );
  const [newName, setNewName] = useState('');
  const [newDesc, setNewDesc] = useState('');

  const updateItem = (id: string, patch: Partial<DeliverableItem>) => {
    onChange(deliverables.map((d) => (d.id === id ? { ...d, ...patch } : d)));
  };

  const moveItem = (idx: number, dir: -1 | 1) => {
    const target = idx + dir;
    if (target < 0 || target >= deliverables.length) return;
    const copy = [...deliverables];
    const [removed] = copy.splice(idx, 1);
    copy.splice(target, 0, removed);
    onChange(copy);
  };

  const addDeliverable = () => {
    if (!newName.trim()) return;
    const item: DeliverableItem = {
      id: `DEL-USER-${Date.now()}`,
      name: newName.trim(),
      description: newDesc.trim() || 'Added manually during scope review.',
      requirement_source: 'User Added',
      acceptance_criteria: 'Pending Clarification',
      dependencies: 'None specified',
      completed: false,
      provenance: 'User Edited',
    };
    onChange([...deliverables, item]);
    setNewName('');
    setNewDesc('');
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h3 className="text-sm font-semibold flex items-center gap-1.5">
            <CheckSquare className="w-4 h-4 text-cyan-500" />
            Interactive Deliverables Checklist ({deliverables.length})
          </h3>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Track status, edit acceptance criteria, reorder, or add new deliverables.
          </p>
        </div>
        <button
          type="button"
          onClick={onCopyDeliverables}
          className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium border border-slate-300 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800 transition"
        >
          <Copy className="w-3.5 h-3.5" />
          Copy Checklist
        </button>
      </div>

      {/* Add Deliverable Bar */}
      <div className="rounded-xl border border-dashed border-cyan-500/40 bg-cyan-500/5 p-3 space-y-2">
        <div className="text-[11px] font-mono uppercase text-cyan-600 dark:text-cyan-400">
          Add Deliverable (Tagged User Edited)
        </div>
        <div className="grid sm:grid-cols-2 gap-2">
          <input
            type="text"
            placeholder="Deliverable name..."
            value={newName}
            onChange={(e) => setNewName(e.target.value)}
            className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-navy-900 px-3 py-1.5 text-xs focus:outline-none focus:ring-2 focus:ring-cyan-500"
          />
          <div className="flex gap-2">
            <input
              type="text"
              placeholder="Short description (optional)..."
              value={newDesc}
              onChange={(e) => setNewDesc(e.target.value)}
              className="flex-1 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-navy-900 px-3 py-1.5 text-xs focus:outline-none focus:ring-2 focus:ring-cyan-500"
            />
            <button
              type="button"
              onClick={addDeliverable}
              className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-cyan-600 hover:bg-cyan-500 text-white text-xs font-medium transition"
            >
              <Plus className="w-3.5 h-3.5" />
              Add
            </button>
          </div>
        </div>
      </div>

      {visibleDeliverables.length === 0 ? (
        <div className="rounded-xl border border-slate-200 dark:border-slate-800 p-4 text-xs text-slate-500">
          {deliverables.length === 0
            ? 'No explicit deliverables detected yet. Add deliverables above or clarify with the client.'
            : 'No deliverables match your search filter.'}
        </div>
      ) : (
        <div className="space-y-2.5">
          {visibleDeliverables.map((d, idx) => (
            <div
              key={d.id}
              className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-navy-950/70 p-3.5 space-y-2"
            >
              <div className="flex items-start justify-between gap-2">
                <div className="flex items-start gap-2.5 flex-1">
                  <input
                    type="checkbox"
                    checked={d.completed}
                    onChange={(e) => updateItem(d.id, { completed: e.target.checked })}
                    aria-label={`Mark ${d.name} complete`}
                    className="mt-1 w-4 h-4 accent-cyan-500 rounded cursor-pointer"
                  />
                  <div className="flex-1 space-y-1.5">
                    <input
                      type="text"
                      value={d.name}
                      onChange={(e) => updateItem(d.id, { name: e.target.value, provenance: 'User Edited' })}
                      className={`w-full bg-transparent font-semibold text-sm border-b border-transparent focus:border-cyan-500 focus:outline-none ${
                        d.completed ? 'line-through text-slate-400' : 'text-slate-900 dark:text-slate-100'
                      }`}
                    />
                    <div className="flex flex-wrap items-center gap-2 text-[11px]">
                      <span className="px-1.5 py-0.5 rounded bg-slate-100 dark:bg-slate-800 font-mono text-slate-600 dark:text-slate-300">
                        {d.requirement_source}
                      </span>
                      <span className="px-1.5 py-0.5 rounded bg-cyan-500/10 text-cyan-700 dark:text-cyan-300 font-mono">
                        {d.provenance}
                      </span>
                      {d.start != null && d.end != null && (
                        <button
                          type="button"
                          onClick={() =>
                            onViewEvidence({
                              start: d.start!,
                              end: d.end!,
                              kind: d.provenance.includes('Ambiguity') ? 'unclear' : 'confirmed',
                              itemId: d.id,
                              label: d.name,
                            })
                          }
                          className="inline-flex items-center gap-1 text-cyan-600 dark:text-cyan-400 hover:underline"
                        >
                          <Eye className="w-3 h-3" />
                          View Quote
                        </button>
                      )}
                    </div>
                  </div>
                </div>

                <div className="flex items-center gap-1">
                  <button
                    type="button"
                    onClick={() => moveItem(idx, -1)}
                    disabled={idx === 0}
                    title="Move up"
                    className="p-1 rounded hover:bg-slate-100 dark:hover:bg-slate-800 disabled:opacity-30"
                  >
                    <ArrowUp className="w-3.5 h-3.5" />
                  </button>
                  <button
                    type="button"
                    onClick={() => moveItem(idx, 1)}
                    disabled={idx === deliverables.length - 1}
                    title="Move down"
                    className="p-1 rounded hover:bg-slate-100 dark:hover:bg-slate-800 disabled:opacity-30"
                  >
                    <ArrowDown className="w-3.5 h-3.5" />
                  </button>
                  <button
                    type="button"
                    onClick={() => onChange(deliverables.filter((x) => x.id !== d.id))}
                    title="Remove deliverable"
                    className="p-1 rounded hover:bg-red-500/15 text-red-500"
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                  </button>
                </div>
              </div>

              <div className="grid sm:grid-cols-2 gap-2 pl-6 text-xs">
                <div>
                  <span className="text-[10px] font-mono uppercase text-slate-400">Acceptance Criteria</span>
                  <input
                    type="text"
                    value={d.acceptance_criteria}
                    onChange={(e) => updateItem(d.id, { acceptance_criteria: e.target.value, provenance: 'User Edited' })}
                    className="w-full mt-0.5 rounded border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-navy-900 px-2 py-1 text-xs"
                  />
                </div>
                <div>
                  <span className="text-[10px] font-mono uppercase text-slate-400">Dependencies</span>
                  <input
                    type="text"
                    value={d.dependencies}
                    onChange={(e) => updateItem(d.id, { dependencies: e.target.value, provenance: 'User Edited' })}
                    className="w-full mt-0.5 rounded border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-navy-900 px-2 py-1 text-xs"
                  />
                </div>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
};
