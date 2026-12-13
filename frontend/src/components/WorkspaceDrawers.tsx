import React, { useEffect, useState } from 'react';
import {
  Bookmark,
  Clock,
  Cpu,
  Download,
  Info,
  LayoutGrid,
  RotateCcw,
  Search,
  Settings,
  Shield,
  Sparkles,
  Trash2,
  X,
} from 'lucide-react';
import { ALL_TEMPLATES, DemoPreset, TEMPLATE_CATEGORIES } from '../data/presets';
import { ModelStatusResponse, SavedWorkspaceItem, WorkspacePreferences } from '../types';

export const TemplatesModal: React.FC<{
  open: boolean;
  onClose: () => void;
  onSelectTemplate: (preset: DemoPreset, autoRun: boolean) => void;
}> = ({ open, onClose, onSelectTemplate }) => {
  const [category, setCategory] = useState('All Templates');
  const [query, setQuery] = useState('');

  if (!open) return null;

  const q = query.trim().toLowerCase();
  const filtered = ALL_TEMPLATES.filter((t) => {
    if (category !== 'All Templates' && (t.category || 'General') !== category) return false;
    if (!q) return true;
    return (
      t.label.toLowerCase().includes(q) ||
      t.text.toLowerCase().includes(q) ||
      (t.category || '').toLowerCase().includes(q) ||
      (t.badge || '').toLowerCase().includes(q) ||
      (t.focus || '').toLowerCase().includes(q)
    );
  });

  return (
    <ModalFrame
      title={`Client Request Templates Library (${ALL_TEMPLATES.length} Templates)`}
      icon={<LayoutGrid className="w-4 h-4 text-indigo-500" />}
      onClose={onClose}
      wide
    >
      <div className="space-y-3">
        {/* Search */}
        <div className="relative">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
          <input
            type="search"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search across 108 industry templates (e.g. Stripe, HIPAA, RAG, SaaS, contradiction)..."
            className="w-full rounded-xl border border-slate-300 dark:border-slate-700 bg-slate-50 dark:bg-navy-950 pl-9 pr-3 py-2 text-xs focus:outline-none focus:ring-2 focus:ring-indigo-500/40"
          />
        </div>

        {/* Category Filter Pills */}
        <div className="flex flex-wrap gap-1.5 max-h-24 overflow-y-auto pb-1">
          {TEMPLATE_CATEGORIES.map((cat) => (
            <button
              key={cat}
              type="button"
              onClick={() => setCategory(cat)}
              className={`px-2.5 py-1 rounded-full text-[11px] font-medium transition ${
                category === cat
                  ? 'bg-indigo-600 text-white'
                  : 'border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-navy-950 text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800'
              }`}
            >
              {cat}
            </button>
          ))}
        </div>

        <div className="text-[11px] font-mono text-slate-500 flex justify-between">
          <span>
            Showing {filtered.length} of {ALL_TEMPLATES.length} templates
          </span>
          {query && (
            <button type="button" onClick={() => setQuery('')} className="underline text-indigo-500">
              Clear search
            </button>
          )}
        </div>

        {/* Template Grid */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-2.5 max-h-[54vh] overflow-y-auto pr-1">
          {filtered.map((tpl) => (
            <div
              key={tpl.id}
              className="rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50/70 dark:bg-navy-950/70 p-3 flex flex-col justify-between gap-2 hover:border-indigo-400 transition"
            >
              <div className="space-y-1">
                <div className="flex items-start justify-between gap-2">
                  <div className="text-xs font-bold text-slate-900 dark:text-slate-100">{tpl.label}</div>
                  <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-indigo-500/15 text-indigo-700 dark:text-indigo-300 shrink-0">
                    {tpl.badge}
                  </span>
                </div>
                <div className="text-[10px] font-mono text-slate-400">
                  {tpl.category} {tpl.focus ? `· ${tpl.focus}` : ''}
                </div>
                <p className="text-[11px] text-slate-600 dark:text-slate-300 line-clamp-3">{tpl.text}</p>
              </div>

              <div className="flex items-center gap-1.5 pt-1">
                <button
                  type="button"
                  onClick={() => {
                    onSelectTemplate(tpl, false);
                    onClose();
                  }}
                  className="flex-1 px-2.5 py-1.5 rounded-lg text-[11px] font-semibold border border-slate-300 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800 transition"
                >
                  Load Text
                </button>
                <button
                  type="button"
                  onClick={() => {
                    onSelectTemplate(tpl, true);
                    onClose();
                  }}
                  className="flex-1 inline-flex items-center justify-center gap-1 px-2.5 py-1.5 rounded-lg text-[11px] font-semibold bg-indigo-600 hover:bg-indigo-500 text-white transition"
                >
                  <Sparkles className="w-3 h-3" />
                  Load &amp; Analyze
                </button>
              </div>
            </div>
          ))}
        </div>
      </div>
    </ModalFrame>
  );
};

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
    <ModalFrame
      title="Saved Requests (Local Browser Storage)"
      icon={<Bookmark className="w-4 h-4 text-indigo-500" />}
      onClose={onClose}
    >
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
    <ModalFrame
      title="Session Analysis History"
      icon={<Clock className="w-4 h-4 text-cyan-500" />}
      onClose={onClose}
    >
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
  preferences: WorkspacePreferences;
  onChangePreferences: (prefs: WorkspacePreferences) => void;
  thresholds: { not_ready_max: number; clarification_required_max: number; nearly_ready_max: number };
  onApplyThresholds: (t: { not_ready_max: number; clarification_required_max: number; nearly_ready_max: number }) => void;
  modelStatus: ModelStatusResponse | null;
  onResetAllLocalData: () => void;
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
  preferences,
  onChangePreferences,
  thresholds,
  onApplyThresholds,
  modelStatus,
  onResetAllLocalData,
  onOpenAbout,
}) => {
  const [t, setT] = useState(thresholds);
  useEffect(() => {
    setT(thresholds);
  }, [thresholds]);

  if (!open) return null;

  const setPref = <K extends keyof WorkspacePreferences>(key: K, val: WorkspacePreferences[K]) => {
    onChangePreferences({ ...preferences, [key]: val });
  };

  return (
    <ModalFrame
      title="Workspace Settings & Engine Controls"
      icon={<Settings className="w-4 h-4 text-indigo-500" />}
      onClose={onClose}
      wide
    >
      <div className="space-y-4 text-xs max-h-[72vh] overflow-y-auto pr-1">
        {/* Appearance & Accessibility */}
        <div className="space-y-2">
          <div className="text-[11px] font-mono uppercase text-slate-500 font-semibold">
            Appearance &amp; Accessibility
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
            <div className="flex items-center justify-between p-3 rounded-xl border border-slate-200 dark:border-slate-800">
              <div>
                <div className="font-semibold">Color Theme</div>
                <div className="text-[11px] text-slate-500">Studio Light / Deep Navy Dark</div>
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
                <div className="font-semibold">Compact Card Density</div>
                <div className="text-[11px] text-slate-500">Tighter padding for small laptop screens</div>
              </div>
              <input
                type="checkbox"
                checked={preferences.compactMode}
                onChange={(e) => setPref('compactMode', e.target.checked)}
                className="accent-indigo-600 w-4 h-4"
              />
            </label>

            <label className="flex items-center justify-between p-3 rounded-xl border border-slate-200 dark:border-slate-800 cursor-pointer sm:col-span-2">
              <div>
                <div className="font-semibold">High-Contrast Evidence Highlighting</div>
                <div className="text-[11px] text-slate-500">
                  Adds bolder underlines and higher-contrast borders on matched quotes in Source Text
                </div>
              </div>
              <input
                type="checkbox"
                checked={preferences.highContrastEvidence}
                onChange={(e) => setPref('highContrastEvidence', e.target.checked)}
                className="accent-indigo-600 w-4 h-4"
              />
            </label>
          </div>
        </div>

        {/* Engine & Automation */}
        <div className="space-y-2">
          <div className="text-[11px] font-mono uppercase text-slate-500 font-semibold flex items-center gap-1.5">
            <Cpu className="w-3.5 h-3.5 text-cyan-500" />
            AI Inference &amp; Workflow Automation
          </div>
          <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50/70 dark:bg-navy-950/60 p-3 text-[11px] font-mono space-y-1">
            <div>
              Active Mode:{' '}
              <strong>{modelStatus?.default_inference_mode || 'deterministic_fallback'}</strong> · NLP:{' '}
              <strong>{modelStatus?.nlp_engine || 'deterministic_pos_lexical_engine'}</strong>
            </div>
            <div className="text-slate-500">
              {modelStatus?.ollama.reason || `Model configured: ${modelStatus?.ollama.active_model || 'none'}`}
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
            <label className="flex items-center justify-between p-3 rounded-xl border border-slate-200 dark:border-slate-800 cursor-pointer">
              <div>
                <div className="font-semibold">Prefer Local Ollama LLM</div>
                <div className="text-[11px] text-slate-500">Uses schema-locked LLM when online</div>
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
                <div className="font-semibold">Auto-Analyze Selected Templates</div>
                <div className="text-[11px] text-slate-500">Run verification immediately on preset click</div>
              </div>
              <input
                type="checkbox"
                checked={preferences.autoAnalyzeTemplate}
                onChange={(e) => setPref('autoAnalyzeTemplate', e.target.checked)}
                className="accent-indigo-600 w-4 h-4"
              />
            </label>
          </div>
        </div>

        {/* Export & Brief Defaults */}
        <div className="space-y-2">
          <div className="text-[11px] font-mono uppercase text-slate-500 font-semibold flex items-center gap-1.5">
            <Download className="w-3.5 h-3.5 text-indigo-500" />
            Export &amp; Scope Shield Defaults
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
            <div className="flex items-center justify-between p-3 rounded-xl border border-slate-200 dark:border-slate-800">
              <div>
                <div className="font-semibold">Quick Export Format</div>
                <div className="text-[11px] text-slate-500">Default download format</div>
              </div>
              <select
                value={preferences.defaultExportFormat}
                onChange={(e) => setPref('defaultExportFormat', e.target.value as 'html' | 'md' | 'json')}
                className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-navy-950 px-2 py-1 text-xs"
              >
                <option value="html">Standard Branded Report (.html)</option>
                <option value="md">Markdown (.md)</option>
                <option value="json">Structured JSON (.json)</option>
              </select>
            </div>

            <label className="flex items-center justify-between p-3 rounded-xl border border-slate-200 dark:border-slate-800 cursor-pointer">
              <div>
                <div className="font-semibold">Include Scope Shield in Briefs</div>
                <div className="text-[11px] text-slate-500">Append boundary clauses to Markdown exports</div>
              </div>
              <input
                type="checkbox"
                checked={preferences.includeScopeShieldInExport}
                onChange={(e) => setPref('includeScopeShieldInExport', e.target.checked)}
                className="accent-indigo-600 w-4 h-4"
              />
            </label>
          </div>
        </div>

        {/* Readiness Band Thresholds */}
        <div className="p-3 rounded-xl border border-slate-200 dark:border-slate-800 space-y-2.5">
          <div className="flex items-center justify-between">
            <div className="font-semibold">Scope Readiness Band Thresholds (0–100)</div>
            <button
              type="button"
              onClick={() => setT({ not_ready_max: 39, clarification_required_max: 69, nearly_ready_max: 89 })}
              className="inline-flex items-center gap-1 text-[11px] text-slate-500 hover:text-indigo-500"
            >
              <RotateCcw className="w-3 h-3" />
              Reset Defaults
            </button>
          </div>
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

        {/* Privacy & Local Storage */}
        <div className="space-y-2">
          <div className="text-[11px] font-mono uppercase text-slate-500 font-semibold flex items-center gap-1.5">
            <Shield className="w-3.5 h-3.5 text-emerald-500" />
            Privacy &amp; Device Storage
          </div>
          <label className="flex items-center justify-between p-3 rounded-xl border border-slate-200 dark:border-slate-800 cursor-pointer">
            <div>
              <div className="font-semibold">Save Draft Locally</div>
              <div className="text-[11px] text-slate-500">Opt-in browser localStorage draft persistence</div>
            </div>
            <input
              type="checkbox"
              checked={persistLocal}
              onChange={(e) => onChangePersistLocal(e.target.checked)}
              className="accent-indigo-600 w-4 h-4"
            />
          </label>
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              onClick={onResetAllLocalData}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl border border-rose-300 dark:border-rose-500/40 text-rose-600 dark:text-rose-300 hover:bg-rose-50 dark:hover:bg-rose-500/10 font-medium"
            >
              <Trash2 className="w-3.5 h-3.5" />
              Wipe Local Drafts, Saved Briefs &amp; History
            </button>
            <button
              type="button"
              onClick={() => {
                onClose();
                onOpenAbout();
              }}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl border border-slate-300 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800 font-medium"
            >
              <Info className="w-3.5 h-3.5 text-cyan-500" />
              About IntentLock &amp; Team Asterisk
            </button>
          </div>
        </div>
      </div>
    </ModalFrame>
  );
};

const ModalFrame: React.FC<{
  title: string;
  icon: React.ReactNode;
  onClose: () => void;
  wide?: boolean;
  children: React.ReactNode;
}> = ({ title, icon, onClose, wide = false, children }) => (
  <div className="no-print fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-950/60 backdrop-blur-sm">
    <div
      className={`w-full ${
        wide ? 'max-w-3xl' : 'max-w-lg'
      } rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-navy-900 shadow-2xl overflow-hidden`}
    >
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
