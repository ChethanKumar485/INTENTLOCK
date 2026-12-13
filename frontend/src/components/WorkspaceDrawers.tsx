import React, { useState } from 'react';
import { Bookmark, Clock, Info, Settings, Trash2, X } from 'lucide-react';
import { AnalysisResponse } from '../types';

export interface SavedWorkspaceItem {
  id: string;
  title: string;
  rawText: string;
  score: number;
  band: string;
  savedAt: string;
  analysis?: AnalysisResponse;
}

export const SavedRequestsModal: React.FC<{
  open: boolean;
  onClose: () => void;
  items: SavedWorkspaceItem[];
  canSaveCurrent: boolean;
  onSaveCurrent: () => void;
  onLoadItem: (item: SavedWorkspaceItem) => void;
  onDeleteItem: (id: string) => void;
}> = ({ open, onClose, items, canSaveCurrent, onSaveCurrent, onLoadItem, onDeleteItem }) => {
  if (!open) return null;
  return (
    <ModalFrame title="Saved Requests (Local Browser Storage)" icon={<Bookmark className="w-4 h-4 text-indigo-500" />} onClose={onClose}>
      <div className="space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2 pb-2 border-b border-slate-200 dark:border-slate-800">
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Stored strictly on your device (<code className="font-mono">localStorage</code>). Never uploaded automatically.
          </p>
          <button
            type="button"
            disabled={!canSaveCurrent}
            onClick={onSaveCurrent}
            className="px-3 py-1.5 rounded-lg text-xs font-semibold bg-indigo-600 hover:bg-indigo-500 text-white disabled:opacity-45"
          >
            + Save Current Brief
          </button>
        </div>

        {items.length === 0 ? (
          <div className="py-10 text-center text-xs text-slate-500">
            No saved requests yet. Analyze a client request and click <strong>+ Save Current Brief</strong>.
          </div>
        ) : (
          <div className="space-y-2 max-h-80 overflow-y-auto">
            {items.map((item) => (
              <div
                key={item.id}
                className="rounded-xl border border-slate-200 dark:border-slate-800 p-3 flex items-center justify-between gap-3"
              >
                <button
                  type="button"
                  onClick={() => {
                    onLoadItem(item);
                    onClose();
                  }}
                  className="text-left min-w-0 flex-1 hover:text-indigo-500 transition"
                >
                  <div className="text-xs font-semibold truncate">{item.title}</div>
                  <div className="text-[11px] text-slate-500 truncate mt-0.5">{item.rawText}</div>
                  <div className="text-[10px] font-mono text-slate-400 mt-1">
                    {item.score}/100 ({item.band}) · {new Date(item.savedAt).toLocaleString()}
                  </div>
                </button>
                <button
                  type="button"
                  onClick={() => onDeleteItem(item.id)}
                  className="p-1.5 rounded-lg text-rose-500 hover:bg-rose-500/10"
                  title="Delete saved request"
                >
                  <Trash2 className="w-3.5 h-3.5" />
                </button>
              </div>
            ))}
          </div>
        )}
      </div>
    </ModalFrame>
  );
};

export const HistoryModal: React.FC<{
  open: boolean;
  onClose: () => void;
  items: SavedWorkspaceItem[];
  onLoadItem: (item: SavedWorkspaceItem) => void;
  onClearHistory: () => void;
}> = ({ open, onClose, items, onLoadItem, onClearHistory }) => {
  if (!open) return null;
  return (
    <ModalFrame title="Session Analysis History" icon={<Clock className="w-4 h-4 text-cyan-500" />} onClose={onClose}>
      <div className="space-y-3">
        <div className="flex items-center justify-between pb-2 border-b border-slate-200 dark:border-slate-800">
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Recent analyses from this browser session ({items.length}).
          </p>
          {items.length > 0 && (
            <button
              type="button"
              onClick={onClearHistory}
              className="px-2.5 py-1 rounded-lg text-xs text-rose-500 border border-rose-500/30 hover:bg-rose-500/10"
            >
              Clear History
            </button>
          )}
        </div>
        {items.length === 0 ? (
          <div className="py-10 text-center text-xs text-slate-500">
            Run an analysis to record session history entries here.
          </div>
        ) : (
          <div className="space-y-2 max-h-80 overflow-y-auto">
            {items.map((item) => (
              <button
                key={item.id}
                type="button"
                onClick={() => {
                  onLoadItem(item);
                  onClose();
                }}
                className="w-full text-left rounded-xl border border-slate-200 dark:border-slate-800 hover:border-indigo-500/50 p-3 transition"
              >
                <div className="flex justify-between gap-2">
                  <span className="text-xs font-semibold truncate">{item.title}</span>
                  <span className="text-[11px] font-mono text-indigo-500 shrink-0">{item.score}/100</span>
                </div>
                <div className="text-[11px] text-slate-500 truncate mt-0.5">{item.rawText}</div>
                <div className="text-[10px] font-mono text-slate-400 mt-1">
                  {new Date(item.savedAt).toLocaleString()}
                </div>
              </button>
            ))}
          </div>
        )}
      </div>
    </ModalFrame>
  );
};

export const SettingsModal: React.FC<{
  open: boolean;
  onClose: () => void;
  darkMode: boolean;
  onToggleDark: () => void;
  preferLlm: boolean;
  onChangePreferLlm: (v: boolean) => void;
  persistLocal: boolean;
  onChangePersistLocal: (v: boolean) => void;
  thresholds: { not_ready_max: number; clarification_required_max: number; nearly_ready_max: number };
  onApplyThresholds: (t: { not_ready_max: number; clarification_required_max: number; nearly_ready_max: number }) => void;
  onOpenAbout: () => void;
}> = ({
  open,
  onClose,
  darkMode,
  onToggleDark,
  preferLlm,
  onChangePreferLlm,
  persistLocal,
  onChangePersistLocal,
  thresholds,
  onApplyThresholds,
  onOpenAbout,
}) => {
  const [t, setT] = useState(thresholds);
  if (!open) return null;
  return (
    <ModalFrame title="Workspace Settings" icon={<Settings className="w-4 h-4 text-indigo-500" />} onClose={onClose}>
      <div className="space-y-4 text-xs">
        <div className="flex items-center justify-between p-3 rounded-xl border border-slate-200 dark:border-slate-800">
          <div>
            <div className="font-semibold">Appearance Theme</div>
            <div className="text-slate-500">Switch between crisp Studio Light and Deep Navy Dark mode.</div>
          </div>
          <button
            type="button"
            onClick={onToggleDark}
            className="px-3 py-1.5 rounded-lg border border-slate-300 dark:border-slate-700 font-medium hover:bg-slate-100 dark:hover:bg-slate-800"
          >
            {darkMode ? 'Dark Mode' : 'Studio Light'}
          </button>
        </div>

        <label className="flex items-center justify-between p-3 rounded-xl border border-slate-200 dark:border-slate-800 cursor-pointer">
          <div>
            <div className="font-semibold">Prefer Local Ollama LLM When Available</div>
            <div className="text-slate-500">Uses schema-locked Ollama when online, deterministic engine otherwise.</div>
          </div>
          <input
            type="checkbox"
            checked={preferLlm}
            onChange={(e) => onChangePreferLlm(e.target.checked)}
            className="accent-indigo-600 w-4 h-4"
          />
        </label>

        <label className="flex items-center justify-between p-3 rounded-xl border border-slate-200 dark:border-slate-800 cursor-pointer">
          <div>
            <div className="font-semibold">Save Draft Locally</div>
            <div className="text-slate-500">Opt-in browser localStorage draft retention across page reloads.</div>
          </div>
          <input
            type="checkbox"
            checked={persistLocal}
            onChange={(e) => onChangePersistLocal(e.target.checked)}
            className="accent-indigo-600 w-4 h-4"
          />
        </label>

        <div className="p-3 rounded-xl border border-slate-200 dark:border-slate-800 space-y-2.5">
          <div className="font-semibold">Scope Readiness Band Thresholds (0–100)</div>
          <div className="grid grid-cols-3 gap-2">
            <label className="space-y-1">
              <span className="text-[11px] text-slate-500">Not Ready Max</span>
              <input
                type="number"
                value={t.not_ready_max}
                onChange={(e) => setT({ ...t, not_ready_max: Number(e.target.value) })}
                className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-navy-950 px-2 py-1"
              />
            </label>
            <label className="space-y-1">
              <span className="text-[11px] text-slate-500">Clarification Max</span>
              <input
                type="number"
                value={t.clarification_required_max}
                onChange={(e) => setT({ ...t, clarification_required_max: Number(e.target.value) })}
                className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-navy-950 px-2 py-1"
              />
            </label>
            <label className="space-y-1">
              <span className="text-[11px] text-slate-500">Nearly Ready Max</span>
              <input
                type="number"
                value={t.nearly_ready_max}
                onChange={(e) => setT({ ...t, nearly_ready_max: Number(e.target.value) })}
                className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-navy-950 px-2 py-1"
              />
            </label>
          </div>
          <button
            type="button"
            onClick={() => {
              onApplyThresholds(t);
              onClose();
            }}
            className="px-3 py-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white font-semibold"
          >
            Apply Thresholds
          </button>
        </div>

        <button
          type="button"
          onClick={() => {
            onClose();
            onOpenAbout();
          }}
          className="w-full inline-flex items-center justify-center gap-1.5 py-2 rounded-xl border border-slate-300 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800 font-medium"
        >
          <Info className="w-3.5 h-3.5 text-cyan-500" />
          About IntentLock &amp; Team Asterisk
        </button>
      </div>
    </ModalFrame>
  );
};

const ModalFrame: React.FC<{
  title: string;
  icon: React.ReactNode;
  onClose: () => void;
  children: React.ReactNode;
}> = ({ title, icon, onClose, children }) => (
  <div className="no-print fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-950/60 backdrop-blur-sm">
    <div className="w-full max-w-lg rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-navy-900 shadow-2xl overflow-hidden">
      <div className="px-4 py-3 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between">
        <h3 className="text-sm font-bold flex items-center gap-2">
          {icon}
          {title}
        </h3>
        <button type="button" onClick={onClose} className="p-1 rounded-lg hover:bg-slate-100 dark:hover:bg-slate-800">
          <X className="w-4 h-4" />
        </button>
      </div>
      <div className="p-4">{children}</div>
    </div>
  </div>
);
