import React, { Suspense, lazy, useEffect, useState } from 'react';
import {
  AlertCircle,
  Bell,
  BrainCircuit,
  Briefcase,
  CheckCircle2,
  ClipboardList,
  Copy,
  Cpu,
  Download,
  Edit3,
  FileJson,
  FileText,
  HelpCircle,
  Lock,
  Menu,
  Moon,
  Plus,
  Printer,
  RefreshCw,
  Search,
  Shield,
  ShoppingCart,
  Smartphone,
  Sparkles,
  Store,
  Sun,
  Trash2,
  XCircle,
} from 'lucide-react';
import { AppSidebar, NavSection } from './components/AppSidebar';
import { EvidenceHighlighter } from './components/EvidenceHighlighter';
import { ReadinessInsightsRail } from './components/ReadinessInsightsRail';
import { RequirementsTab } from './components/RequirementsTab';
import { DEMO_PRESETS, DemoPreset } from './data/presets';
import {
  AnalysisResponse,
  BriefSection,
  ClarificationQuestion,
  DEFAULT_PREFERENCES,
  DeliverableItem,
  EmailSourceContext,
  EvidenceHighlightTarget,
  ModelStatusResponse,
  SavedWorkspaceItem,
  ScopeShieldClause,
  WorkspacePreferences,
} from './types';
import {
  buildDeliverablesText,
  buildMarkdownBrief,
  buildQuestionnaireText,
  downloadFile,
} from './utils/exporters';
import { downloadStandardReport, printStandardReport } from './utils/reportGenerator';

const AboutModal = lazy(() => import('./components/AboutModal').then((m) => ({ default: m.AboutModal })));
const BriefEditorTab = lazy(() =>
  import('./components/BriefEditorTab').then((m) => ({ default: m.BriefEditorTab }))
);
const DeliverablesTab = lazy(() =>
  import('./components/DeliverablesTab').then((m) => ({ default: m.DeliverablesTab }))
);
const QuestionnaireTab = lazy(() =>
  import('./components/QuestionnaireTab').then((m) => ({ default: m.QuestionnaireTab }))
);
const ScopeShieldReadinessTab = lazy(() =>
  import('./components/ScopeShieldReadinessTab').then((m) => ({ default: m.ScopeShieldReadinessTab }))
);
const EmailIntegrationView = lazy(() =>
  import('./components/EmailIntegrationView').then((m) => ({ default: m.EmailIntegrationView }))
);
const SavedRequestsModal = lazy(() =>
  import('./components/WorkspaceDrawers').then((m) => ({ default: m.SavedRequestsModal }))
);
const HistoryModal = lazy(() =>
  import('./components/WorkspaceDrawers').then((m) => ({ default: m.HistoryModal }))
);
const SettingsModal = lazy(() =>
  import('./components/WorkspaceDrawers').then((m) => ({ default: m.SettingsModal }))
);
const TemplatesModal = lazy(() =>
  import('./components/WorkspaceDrawers').then((m) => ({ default: m.TemplatesModal }))
);
const DedicatedSectionWindow = lazy(() =>
  import('./components/DedicatedSectionWindow').then((m) => ({ default: m.DedicatedSectionWindow }))
);
const LandingPage = lazy(() =>
  import('./components/LandingPage').then((m) => ({ default: m.LandingPage }))
);
const SendQuestionsEmailModal = lazy(() =>
  import('./components/SendQuestionsEmailModal').then((m) => ({ default: m.SendQuestionsEmailModal }))
);
const ClientPortalPage = lazy(() =>
  import('./components/ClientPortalPage').then((m) => ({ default: m.ClientPortalPage }))
);
const IntelligenceCenterView = lazy(() =>
  import('./components/IntelligenceCenterView').then((m) => ({ default: m.IntelligenceCenterView }))
);

const API_BASE = (import.meta.env.VITE_API_BASE_URL || '').replace(/\/$/, '');

async function fetchWithTimeout(input: string, init?: RequestInit, timeoutMs = 15000): Promise<Response> {
  const controller = new AbortController();
  const timer = window.setTimeout(() => controller.abort(), timeoutMs);
  try {
    return await fetch(`${API_BASE}${input}`, { ...init, signal: controller.signal });
  } finally {
    window.clearTimeout(timer);
  }
}

type RightTab = 'requirements' | 'brief' | 'deliverables' | 'questions' | 'readiness';

const STORAGE_KEY = 'intentlock_local_draft_v1';
const SAVED_KEY = 'intentlock_saved_requests_v1';
const THEME_KEY = 'intentlock_theme_v1';
const PREFS_KEY = 'intentlock_prefs_v1';

const PRESET_META: Record<string, { icon: React.ReactNode; pillClass: string }> = {
  bakery: {
    icon: <Store className="w-4 h-4 text-indigo-600 dark:text-indigo-400" />,
    pillClass: 'bg-indigo-100 text-indigo-700 dark:bg-indigo-500/20 dark:text-indigo-300',
  },
  mobile: {
    icon: <Smartphone className="w-4 h-4 text-violet-600 dark:text-violet-400" />,
    pillClass: 'bg-emerald-100 text-emerald-700 dark:bg-emerald-500/20 dark:text-emerald-300',
  },
  ecommerce: {
    icon: <ShoppingCart className="w-4 h-4 text-amber-600 dark:text-amber-400" />,
    pillClass: 'bg-sky-100 text-sky-700 dark:bg-sky-500/20 dark:text-sky-300',
  },
  portfolio: {
    icon: <Briefcase className="w-4 h-4 text-purple-600 dark:text-purple-400" />,
    pillClass: 'bg-teal-100 text-teal-700 dark:bg-teal-500/20 dark:text-teal-300',
  },
  bms: {
    icon: <Cpu className="w-4 h-4 text-cyan-600 dark:text-cyan-400" />,
    pillClass: 'bg-violet-100 text-violet-700 dark:bg-violet-500/20 dark:text-violet-300',
  },
  contradiction: {
    icon: <AlertCircle className="w-4 h-4 text-rose-600 dark:text-rose-400" />,
    pillClass: 'bg-rose-100 text-rose-700 dark:bg-rose-500/20 dark:text-rose-300',
  },
};

export default function App() {
  const [darkMode, setDarkMode] = useState<boolean>(() => {
    try {
      return localStorage.getItem(THEME_KEY) === 'dark';
    } catch {
      return false;
    }
  });
  const [rawText, setRawText] = useState(DEMO_PRESETS[0].text);
  const [selectedPresetId, setSelectedPresetId] = useState<string>(DEMO_PRESETS[0].id);
  const [preferLlm, setPreferLlm] = useState(true);
  const [persistLocal, setPersistLocal] = useState(false);

  const [analysis, setAnalysis] = useState<AnalysisResponse | null>(null);
  const [editedSections, setEditedSections] = useState<BriefSection[]>([]);
  const [deliverables, setDeliverables] = useState<DeliverableItem[]>([]);
  const [questions, setQuestions] = useState<ClarificationQuestion[]>([]);
  const [scopeShield, setScopeShield] = useState<ScopeShieldClause[]>([]);
  const [emailSourceContext, setEmailSourceContext] = useState<EmailSourceContext | null>(null);
  const [sendQuestionsOpen, setSendQuestionsOpen] = useState(false);

  const [isEditingSource, setIsEditingSource] = useState(true);
  const [activeTab, setActiveTab] = useState<RightTab>('requirements');
  const [activeTarget, setActiveTarget] = useState<EvidenceHighlightTarget | null>(null);
  const [searchQuery, setSearchQuery] = useState('');

  const [isLoading, setIsLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [toastMsg, setToastMsg] = useState<string | null>(null);
  const [modelStatus, setModelStatus] = useState<ModelStatusResponse | null>(null);
  const [emailConnected, setEmailConnected] = useState(false);
  const [pendingEmailCount, setPendingEmailCount] = useState(0);

  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [aboutOpen, setAboutOpen] = useState(false);
  const [savedOpen, setSavedOpen] = useState(false);
  const [historyOpen, setHistoryOpen] = useState(false);
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [templatesOpen, setTemplatesOpen] = useState(false);
  const [exportMenuOpen, setExportMenuOpen] = useState(false);
  const [notifOpen, setNotifOpen] = useState(false);
  const [readinessFocus, setReadinessFocus] = useState<'readiness' | 'scope_shield'>('readiness');

  const [preferences, setPreferences] = useState<WorkspacePreferences>(() => {
    try {
      const raw = localStorage.getItem(PREFS_KEY);
      return raw ? { ...DEFAULT_PREFERENCES, ...JSON.parse(raw) } : DEFAULT_PREFERENCES;
    } catch {
      return DEFAULT_PREFERENCES;
    }
  });

  const [thresholds, setThresholds] = useState({
    not_ready_max: 39,
    clarification_required_max: 69,
    nearly_ready_max: 89,
  });

  const [savedItems, setSavedItems] = useState<SavedWorkspaceItem[]>(() => {
    try {
      const raw = localStorage.getItem(SAVED_KEY);
      return raw ? JSON.parse(raw) : [];
    } catch {
      return [];
    }
  });
  const [historyItems, setHistoryItems] = useState<SavedWorkspaceItem[]>([]);

  const [workspaceMode, setWorkspaceMode] = useState<
    'landing' | 'analyzer' | 'email' | 'intelligence' | 'brief' | 'deliverables' | 'questions' | 'scope_shield'
  >(() => {
    const q = new URLSearchParams(window.location.search);
    if (q.get('view') === 'email' || q.has('connected') || q.has('oauth_error')) return 'email';
    const view = q.get('view');
    if (
      view === 'analyzer' ||
      view === 'intelligence' ||
      view === 'brief' ||
      view === 'deliverables' ||
      view === 'questions' ||
      view === 'scope_shield'
    ) {
      return view;
    }
    return 'landing';
  });

  useEffect(() => {
    document.documentElement.classList.toggle('dark', darkMode);
    try {
      localStorage.setItem(THEME_KEY, darkMode ? 'dark' : 'light');
    } catch {
      // ignore
    }
  }, [darkMode]);

  useEffect(() => {
    fetchWithTimeout('/api/model-status', undefined, 5000)
      .then((r) => (r.ok ? r.json() : null))
      .then((data) => {
        if (data) setModelStatus(data);
      })
      .catch(() => {});

    fetch(`${API_BASE}/api/email/dashboard`, { credentials: 'include' })
      .then((r) => (r.ok ? r.json() : null))
      .then((d) => {
        if (d) {
          setEmailConnected((d.connected_accounts || []).length > 0);
          setPendingEmailCount(d.pending_approvals || 0);
        }
      })
      .catch(() => {});

    try {
      const saved = localStorage.getItem(STORAGE_KEY);
      if (saved) {
        const parsed = JSON.parse(saved);
        if (parsed.rawText) setRawText(parsed.rawText);
        if (parsed.persistLocal) setPersistLocal(true);
      }
    } catch {
      // ignore
    }
  }, []);

  useEffect(() => {
    if (!persistLocal) return;
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify({ rawText, persistLocal: true }));
    } catch {
      // ignore
    }
  }, [rawText, persistLocal]);

  const showToast = (msg: string) => {
    setToastMsg(msg);
    setTimeout(() => {
      setToastMsg((curr) => (curr === msg ? null : curr));
    }, 3200);
  };

  const syncAnalysisState = (data: AnalysisResponse, recordHistory = true) => {
    setAnalysis(data);
    setEditedSections(data.brief.sections);
    setDeliverables(data.deliverables);
    setQuestions(data.questions);
    setScopeShield(data.scope_shield);
    setIsEditingSource(false);
    setActiveTarget(null);
    if (recordHistory) {
      setHistoryItems((prev) => [
        {
          id: `hist-${Date.now()}`,
          title: data.brief.project_title || 'Client Request Analysis',
          rawText: data.ingested.raw_text,
          score: data.readiness.score,
          band: data.readiness.band,
          savedAt: new Date().toISOString(),
          analysis: data,
        },
        ...prev.slice(0, 19),
      ]);
    }
  };

  const runAnalyze = async (
    textOverride?: string,
    customThresholds?: { not_ready_max: number; clarification_required_max: number; nearly_ready_max: number }
  ) => {
    const input = (textOverride ?? rawText).trim();
    if (!input) {
      setErrorMsg('Please paste a client request before analyzing.');
      return;
    }
    setIsLoading(true);
    setErrorMsg(null);
    try {
      const resp = await fetchWithTimeout('/api/analyze', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          raw_text: textOverride ?? rawText,
          prefer_llm: preferLlm,
          thresholds: customThresholds ?? thresholds,
        }),
      });
      if (!resp.ok) {
        const err = await resp.json().catch(() => ({ detail: 'Request failed' }));
        throw new Error(err.detail || `HTTP ${resp.status}`);
      }
      const data: AnalysisResponse = await resp.json();
      syncAnalysisState(data, true);
      showToast(
        data.inference.mode === 'ollama'
          ? `Analyzed via local Ollama (${data.inference.model_name})`
          : 'Analyzed via deterministic fallback engine'
      );
    } catch (e: unknown) {
      setErrorMsg(e instanceof Error ? e.message : 'Unable to reach IntentLock backend.');
    } finally {
      setIsLoading(false);
    }
  };

  const applyClarifications = async () => {
    if (!analysis) return;
    const answered = questions
      .filter((q) => q.answer && q.answer.trim().length > 0)
      .map((q) => ({
        question_id: q.id,
        linked_slot: q.linked_slot,
        question: q.question,
        answer: q.answer!.trim(),
      }));
    if (answered.length === 0) return;

    setIsLoading(true);
    setErrorMsg(null);
    try {
      const resp = await fetchWithTimeout('/api/clarify', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          raw_text: analysis.ingested.raw_text,
          clarifications: answered,
          prefer_llm: false,
        }),
      });
      if (!resp.ok) {
        const err = await resp.json().catch(() => ({ detail: 'Clarify failed' }));
        throw new Error(err.detail || `HTTP ${resp.status}`);
      }
      const data: AnalysisResponse = await resp.json();
      syncAnalysisState(data, false);
      showToast(`Applied ${answered.length} client clarification(s) & updated readiness score.`);
    } catch (e: unknown) {
      setErrorMsg(e instanceof Error ? e.message : 'Failed to recalculate readiness.');
    } finally {
      setIsLoading(false);
    }
  };

  const copyToClipboard = async (label: string, content: string) => {
    try {
      await navigator.clipboard.writeText(content);
      showToast(`${label} copied to clipboard.`);
    } catch {
      showToast(`Prepared ${label} (${content.length} chars) — clipboard permission blocked.`);
    }
  };

  const handleClearSession = () => {
    setRawText('');
    setSelectedPresetId('');
    setEmailSourceContext(null);
    setAnalysis(null);
    setEditedSections([]);
    setDeliverables([]);
    setQuestions([]);
    setScopeShield([]);
    setActiveTarget(null);
    setIsEditingSource(true);
    setErrorMsg(null);
    try {
      localStorage.removeItem(STORAGE_KEY);
    } catch {
      // ignore
    }
    showToast('Session cleared. No client text retained.');
  };

  const handleSelectSpan = (target: EvidenceHighlightTarget) => {
    setActiveTarget(target);
    setActiveTab('requirements');
  };

  const handleViewEvidence = (target: EvidenceHighlightTarget) => {
    setIsEditingSource(false);
    setActiveTarget(target);
  };

  const handleOpenFromEmail = (
    emailBody: string,
    precomputed?: AnalysisResponse,
    emailContext?: EmailSourceContext
  ) => {
    setRawText(emailBody);
    setSelectedPresetId('');
    setEmailSourceContext(emailContext ?? null);
    if (precomputed) {
      syncAnalysisState(precomputed, true);
    }
    setWorkspaceMode('analyzer');
    showToast('Loaded synchronized email into Request Analyzer.');
  };

  const handleSaveCurrent = () => {
    if (!analysis) return;
    const item: SavedWorkspaceItem = {
      id: `sav-${Date.now()}`,
      title: analysis.brief.project_title || 'Saved Project Brief',
      rawText: analysis.ingested.raw_text,
      score: analysis.readiness.score,
      band: analysis.readiness.band,
      savedAt: new Date().toISOString(),
      analysis,
    };
    const next = [item, ...savedItems];
    setSavedItems(next);
    try {
      localStorage.setItem(SAVED_KEY, JSON.stringify(next));
    } catch {
      // ignore
    }
    showToast('Saved brief snapshot to local browser workspace.');
  };

  const handleDeleteSaved = (id: string) => {
    const next = savedItems.filter((x) => x.id !== id);
    setSavedItems(next);
    try {
      localStorage.setItem(SAVED_KEY, JSON.stringify(next));
    } catch {
      // ignore
    }
  };

  const handleLoadSnapshot = (item: SavedWorkspaceItem) => {
    setWorkspaceMode('analyzer');
    setRawText(item.rawText);
    setSelectedPresetId('');
    if (item.analysis) {
      syncAnalysisState(item.analysis, false);
    } else {
      setAnalysis(null);
      setIsEditingSource(true);
    }
    showToast(`Loaded "${item.title}".`);
  };

  const handleUpdatePreferences = (next: WorkspacePreferences) => {
    setPreferences(next);
    try {
      localStorage.setItem(PREFS_KEY, JSON.stringify(next));
    } catch {
      // ignore
    }
  };

  const handleResetAllLocalData = () => {
    setSavedItems([]);
    setHistoryItems([]);
    setPreferences(DEFAULT_PREFERENCES);
    setPersistLocal(false);
    setThresholds({ not_ready_max: 39, clarification_required_max: 69, nearly_ready_max: 89 });
    try {
      localStorage.removeItem(STORAGE_KEY);
      localStorage.removeItem(SAVED_KEY);
      localStorage.removeItem(PREFS_KEY);
    } catch {
      // ignore
    }
    showToast('All local drafts, saved briefs, history, and settings reset cleanly.');
  };

  const handleSelectTemplate = (preset: DemoPreset, forceAnalyze?: boolean) => {
    setWorkspaceMode('analyzer');
    setSelectedPresetId(preset.id);
    setEmailSourceContext(null);
    setRawText(preset.text);
    setIsEditingSource(true);
    if (forceAnalyze ?? preferences.autoAnalyzeTemplate) {
      runAnalyze(preset.text);
    }
  };

  const isDedicatedSectionWindow =
    workspaceMode === 'brief' ||
    workspaceMode === 'deliverables' ||
    workspaceMode === 'questions' ||
    workspaceMode === 'scope_shield';

  const sidebarActiveNav: NavSection =
    workspaceMode === 'email'
      ? 'email'
      : workspaceMode === 'intelligence'
      ? 'intelligence'
      : isDedicatedSectionWindow
      ? workspaceMode
      : activeTab === 'brief'
      ? 'brief'
      : activeTab === 'deliverables'
      ? 'deliverables'
      : activeTab === 'questions'
      ? 'questions'
      : activeTab === 'readiness'
      ? readinessFocus
      : 'analyzer';

  const handleSelectSidebarNav = (nav: NavSection) => {
    if (
      nav === 'email' ||
      nav === 'intelligence' ||
      nav === 'brief' ||
      nav === 'deliverables' ||
      nav === 'questions' ||
      nav === 'scope_shield'
    ) {
      setWorkspaceMode(nav);
      return;
    }
    setWorkspaceMode('analyzer');
    if (nav === 'analyzer') setActiveTab('requirements');
    else if (nav === 'readiness') {
      setReadinessFocus('readiness');
      setActiveTab('readiness');
    }
  };

  const blockingCount = analysis
    ? questions.filter((q) => q.priority === 'blocking' && !q.answer?.trim()).length
    : 0;
  const conflictsCount = analysis?.contradictions.length ?? 0;
  const injectionCount = analysis?.ingested.injection_alerts.length ?? 0;
  const unreadAlerts = blockingCount + conflictsCount + injectionCount + pendingEmailCount;

  const readinessScore = analysis?.readiness.score ?? 0;
  const readinessRingRadius = 22;
  const readinessCircumference = 2 * Math.PI * readinessRingRadius;
  const readinessDashOffset =
    readinessCircumference - (Math.max(0, Math.min(100, readinessScore)) / 100) * readinessCircumference;

  const charCount = rawText.length;
  const wordCount = rawText.trim() ? rawText.trim().split(/\s+/).length : 0;

  // Public Scoped Client Sign-Off Portal Route (?portal=<token>) — isolated from internal workspace
  const portalToken = new URLSearchParams(window.location.search).get('portal');
  if (portalToken) {
    return (
      <Suspense
        fallback={
          <div className="min-h-screen flex items-center justify-center bg-slate-950 text-slate-200 text-xs font-mono">
            Loading Client Sign-Off Portal...
          </div>
        }
      >
        <ClientPortalPage portalToken={portalToken} />
      </Suspense>
    );
  }

  return (
    <div className="min-h-screen bg-[#f4f5fb] dark:bg-navy-950 text-slate-900 dark:text-slate-100 tech-grid-bg transition-colors">
      {workspaceMode === 'landing' ? (
        <Suspense
          fallback={<div className="p-10 text-center text-xs text-slate-500">Loading IntentLock Landing Page...</div>}
        >
          <LandingPage
            darkMode={darkMode}
            onToggleDarkMode={() => setDarkMode((d) => !d)}
            emailConnected={emailConnected}
            modelStatus={modelStatus}
            onLaunchWorkspace={(mode) => {
              setWorkspaceMode(mode);
              if (mode === 'analyzer') setActiveTab('requirements');
            }}
            onRunDemoRequest={(text, presetId) => {
              setWorkspaceMode('analyzer');
              setActiveTab('requirements');
              if (presetId) setSelectedPresetId(presetId);
              setRawText(text);
              setIsEditingSource(true);
              runAnalyze(text);
            }}
            onOpenTemplates={() => setTemplatesOpen(true)}
            onOpenAbout={() => setAboutOpen(true)}
          />
        </Suspense>
      ) : (
        <div className="min-h-screen flex">
          {/* Persistent Deep-Indigo Left Sidebar */}
          <AppSidebar
            activeNav={sidebarActiveNav}
            onSelectNav={handleSelectSidebarNav}
            emailConnected={emailConnected}
            savedCount={savedItems.length}
            historyCount={historyItems.length}
            inferenceMode={analysis?.inference.mode ?? modelStatus?.default_inference_mode ?? 'deterministic_fallback'}
            modelName={analysis?.inference.model_name ?? modelStatus?.ollama.active_model}
            mobileOpen={mobileMenuOpen}
            onCloseMobile={() => setMobileMenuOpen(false)}
            onOpenSaved={() => setSavedOpen(true)}
            onOpenHistory={() => setHistoryOpen(true)}
            onScrollToTemplates={() => setTemplatesOpen(true)}
            onOpenSettings={() => setSettingsOpen(true)}
            onOpenAbout={() => setAboutOpen(true)}
            onOpenLanding={() => setWorkspaceMode('landing')}
          />

          {/* Right Main Column */}
          <div className="flex-1 min-w-0 flex flex-col">
            {/* Top Utility Header */}
            <header className="no-print sticky top-0 z-20 border-b border-slate-200/80 dark:border-slate-800/80 bg-white/85 dark:bg-navy-900/90 backdrop-blur-md">
              <div className="max-w-[1440px] mx-auto px-4 sm:px-6 py-2.5 flex items-center justify-between gap-3">
                <div className="flex items-center gap-2.5">
                  <button
                    type="button"
                    onClick={() => setMobileMenuOpen(true)}
                    className="lg:hidden p-2 rounded-xl border border-slate-200 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800"
                    aria-label="Open navigation menu"
                  >
                    <Menu className="w-4 h-4" />
                  </button>
                  <div className="hidden sm:flex items-center gap-2 text-xs text-slate-500 dark:text-slate-400">
                    <button
                      type="button"
                      onClick={() => setWorkspaceMode('landing')}
                      className="text-indigo-600 dark:text-cyan-400 hover:underline font-medium"
                    >
                      Overview
                    </button>
                    <span className="text-slate-300 dark:text-slate-700">/</span>
                    <span className="font-semibold text-slate-800 dark:text-slate-200">
                  {workspaceMode === 'email'
                    ? 'Email Sync & Intelligence'
                    : workspaceMode === 'intelligence'
                    ? 'Predictive Intelligence Center'
                    : workspaceMode === 'brief'
                    ? 'Project Brief Window'
                    : workspaceMode === 'deliverables'
                    ? 'Deliverables Checklist Window'
                    : workspaceMode === 'questions'
                    ? 'Client Questions Window'
                    : workspaceMode === 'scope_shield'
                    ? 'Scope Shield & Boundaries Window'
                    : 'Request Analyzer Workspace'}
                </span>
                <span className="text-slate-300 dark:text-slate-700">•</span>
                <span
                  className={`font-mono text-[11px] px-2 py-0.5 rounded-full border ${
                    (analysis?.inference.mode ?? modelStatus?.default_inference_mode) === 'hosted_llm' ||
                    (analysis?.inference.mode ?? modelStatus?.default_inference_mode) === 'ollama'
                      ? 'border-emerald-500/30 bg-emerald-500/10 text-emerald-700 dark:text-emerald-300'
                      : 'border-amber-500/30 bg-amber-500/10 text-amber-700 dark:text-amber-300'
                  }`}
                >
                  {(() => {
                    const pState = analysis?.inference.provider_state ?? modelStatus?.provider_state;
                    const activeM = analysis?.inference.model_name ?? modelStatus?.active_model ?? modelStatus?.ollama.active_model;
                    if (pState === 'hosted_ai_active') return `Hosted AI Active: ${activeM}`;
                    if (pState === 'local_ollama_active' || (analysis?.inference.mode ?? modelStatus?.default_inference_mode) === 'ollama') {
                      return `Local Ollama Active: ${activeM}`;
                    }
                    if (pState === 'provider_unavailable') return 'Provider Unavailable (Fallback Active)';
                    if (pState === 'configuration_required') return 'Configuration Required (Fallback Active)';
                    return 'Deterministic Fallback Active';
                  })()}
                </span>
              </div>
            </div>

            <div className="flex items-center gap-2.5 flex-1 justify-end max-w-2xl">
              {/* Live Search Bar */}
              <div className="relative flex-1 max-w-xs sm:max-w-sm">
                <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
                <input
                  type="search"
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  placeholder="Search requests, briefs, deliverables..."
                  className="w-full rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50/80 dark:bg-navy-950 pl-9 pr-3 py-1.5 text-xs focus:outline-none focus:ring-2 focus:ring-indigo-500/35"
                />
              </div>

              {/* Notifications Popover */}
              <div className="relative">
                <button
                  type="button"
                  onClick={() => setNotifOpen((v) => !v)}
                  className="relative p-2 rounded-xl border border-slate-200 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800 transition"
                  aria-label="Notifications"
                >
                  <Bell className="w-4 h-4 text-slate-600 dark:text-slate-300" />
                  {unreadAlerts > 0 && (
                    <span className="absolute -top-1 -right-1 min-w-[18px] h-[18px] px-1 rounded-full bg-indigo-600 text-white text-[10px] font-bold flex items-center justify-center">
                      {unreadAlerts}
                    </span>
                  )}
                </button>
                {notifOpen && (
                  <div className="absolute right-0 mt-2 w-72 rounded-2xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-navy-900 shadow-xl p-3 space-y-2 text-xs z-40">
                    <div className="font-bold text-slate-800 dark:text-slate-100 pb-1 border-b border-slate-100 dark:border-slate-800">
                      Workspace Alerts ({unreadAlerts})
                    </div>
                    {unreadAlerts === 0 ? (
                      <p className="text-slate-500 py-2">No open blocking questions, conflicts, or pending reviews.</p>
                    ) : (
                      <div className="space-y-1.5">
                        {blockingCount > 0 && (
                          <button
                            type="button"
                            onClick={() => {
                              setWorkspaceMode('analyzer');
                              setActiveTab('questions');
                              setNotifOpen(false);
                            }}
                            className="w-full text-left p-2 rounded-lg bg-rose-50 dark:bg-rose-500/10 text-rose-700 dark:text-rose-300 hover:opacity-90"
                          >
                            {blockingCount} blocking client question(s) open
                          </button>
                        )}
                        {conflictsCount > 0 && (
                          <button
                            type="button"
                            onClick={() => {
                              setWorkspaceMode('analyzer');
                              setActiveTab('requirements');
                              setNotifOpen(false);
                            }}
                            className="w-full text-left p-2 rounded-lg bg-amber-50 dark:bg-amber-500/10 text-amber-800 dark:text-amber-300 hover:opacity-90"
                          >
                            {conflictsCount} scope contradiction(s) flagged
                          </button>
                        )}
                        {pendingEmailCount > 0 && (
                          <button
                            type="button"
                            onClick={() => {
                              setWorkspaceMode('email');
                              setNotifOpen(false);
                            }}
                            className="w-full text-left p-2 rounded-lg bg-indigo-50 dark:bg-indigo-500/10 text-indigo-700 dark:text-indigo-300 hover:opacity-90"
                          >
                            {pendingEmailCount} synced email(s) pending review
                          </button>
                        )}
                      </div>
                    )}
                  </div>
                )}
              </div>

              <button
                type="button"
                onClick={() => setDarkMode((d) => !d)}
                className="p-2 rounded-xl border border-slate-200 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800 transition"
                aria-label="Toggle dark/light theme"
                title="Toggle Studio Light / Deep Navy Dark Mode"
              >
                {darkMode ? <Sun className="w-4 h-4 text-amber-400" /> : <Moon className="w-4 h-4 text-slate-600" />}
              </button>

              <button
                type="button"
                onClick={() => setAboutOpen(true)}
                className="inline-flex items-center gap-1.5 pl-1 pr-2 py-1 rounded-full border border-slate-200 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800 transition"
                title="About Team Asterisk & IntentLock"
              >
                <span className="w-7 h-7 rounded-full bg-gradient-to-br from-indigo-600 to-violet-600 text-white text-xs font-bold flex items-center justify-center">
                  TA
                </span>
              </button>
            </div>
          </div>
        </header>

        {/* Main View Area */}
        {workspaceMode === 'email' ? (
          <Suspense
            fallback={
              <div className="p-10 text-center text-xs text-slate-500">Loading Email Intelligence Workspace...</div>
            }
          >
            <EmailIntegrationView onOpenInAnalyzer={handleOpenFromEmail} onNotify={showToast} />
          </Suspense>
        ) : workspaceMode === 'intelligence' ? (
          <Suspense
            fallback={
              <div className="p-10 text-center text-xs text-slate-500">Loading Predictive Intelligence Center...</div>
            }
          >
            <IntelligenceCenterView initialRawText={rawText} onNotify={showToast} />
          </Suspense>
        ) : isDedicatedSectionWindow ? (
          <Suspense
            fallback={
              <div className="p-10 text-center text-xs text-slate-500">Loading Dedicated Studio Window...</div>
            }
          >
            <DedicatedSectionWindow
              kind={workspaceMode}
              analysis={analysis}
              editedSections={editedSections}
              deliverables={deliverables}
              questions={questions}
              scopeShield={scopeShield}
              thresholds={thresholds}
              searchQuery={searchQuery}
              isLoading={isLoading}
              includeScopeShieldInExport={preferences.includeScopeShieldInExport}
              emailContext={emailSourceContext}
              onChangeSection={(key, content, provenance) => {
                setEditedSections((prev) =>
                  prev.map((sec) => (sec.key === key ? { ...sec, content, provenance } : sec))
                );
              }}
              onResetSections={() => {
                if (analysis) {
                  setEditedSections(analysis.brief.sections);
                  showToast('Brief edits reset to verified output.');
                }
              }}
              onChangeDeliverables={setDeliverables}
              onChangeQuestions={setQuestions}
              onApplyClarifications={applyClarifications}
              onChangeScopeShield={setScopeShield}
              onResetScopeShield={() => {
                if (analysis) {
                  setScopeShield(analysis.scope_shield);
                  showToast('Scope Shield clauses reset to generated defaults.');
                }
              }}
              onRecomputeWithThresholds={(t) => {
                setThresholds(t);
                if (analysis) runAnalyze(analysis.ingested.raw_text, t);
              }}
              onViewEvidence={(target) => {
                setWorkspaceMode('analyzer');
                setActiveTab('requirements');
                handleViewEvidence(target);
              }}
              onCopyText={copyToClipboard}
              onBackToAnalyzer={() => {
                setWorkspaceMode('analyzer');
                setActiveTab('requirements');
              }}
              onOpenTemplates={() => setTemplatesOpen(true)}
              onAnalyzeDemo={() => runAnalyze()}
              onOpenSendQuestionsModal={() => setSendQuestionsOpen(true)}
            />
          </Suspense>
        ) : (
          <div className={`max-w-[1440px] w-full mx-auto px-4 sm:px-6 ${preferences.compactMode ? 'py-2.5 space-y-2.5' : 'py-4 space-y-4'}`}>
            {/* Hero Banner */}
            <section className="no-print rounded-2xl border border-indigo-200/70 dark:border-indigo-500/25 bg-gradient-to-r from-indigo-50 via-white to-violet-50/90 dark:from-navy-900 dark:via-navy-900 dark:to-indigo-950/60 px-5 py-4 flex items-center justify-between gap-4 shadow-sm">
              <div className="space-y-1">
                <h1 className="text-lg sm:text-2xl font-extrabold tracking-tight text-slate-900 dark:text-white leading-snug">
                  Turn Client Requests into{' '}
                  <span className="text-transparent bg-clip-text bg-gradient-to-r from-indigo-600 via-violet-600 to-cyan-500">
                    Clear, Verified &amp; Actionable Project Briefs
                  </span>
                </h1>
                <p className="text-xs sm:text-sm text-slate-600 dark:text-slate-300">
                  AI-powered requirement analysis with zero assumptions · Evidence-locked by Team Asterisk
                </p>
              </div>
              {/* Clean Vector Illustration matching studio card */}
              <div className="hidden md:flex items-center gap-3 shrink-0 pr-2" aria-hidden="true">
                <div className="w-16 h-16 rounded-2xl bg-gradient-to-br from-indigo-500/15 to-cyan-500/20 border border-indigo-300/50 dark:border-indigo-500/30 flex items-center justify-center shadow-inner">
                  <ClipboardList className="w-8 h-8 text-indigo-600 dark:text-cyan-400" />
                </div>
              </div>
            </section>

            {/* 5 Pastel KPI Summary Cards Row */}
            <section className="no-print grid grid-cols-2 sm:grid-cols-3 xl:grid-cols-5 gap-3">
              {/* 1. Analysis Readiness */}
              <button
                type="button"
                onClick={() => setActiveTab('readiness')}
                className="text-left rounded-2xl border border-indigo-200/80 dark:border-indigo-500/30 bg-white dark:bg-navy-900/90 px-4 py-3 flex items-center gap-3 shadow-sm hover:border-indigo-400 transition"
              >
                <div className="relative w-12 h-12 shrink-0">
                  <svg viewBox="0 0 56 56" className="w-12 h-12 -rotate-90">
                    <circle
                      cx="28"
                      cy="28"
                      r={readinessRingRadius}
                      fill="none"
                      stroke="currentColor"
                      strokeWidth="5"
                      className="text-slate-200 dark:text-slate-800"
                    />
                    <circle
                      cx="28"
                      cy="28"
                      r={readinessRingRadius}
                      fill="none"
                      stroke="#6366f1"
                      strokeWidth="5"
                      strokeLinecap="round"
                      strokeDasharray={readinessCircumference}
                      strokeDashoffset={analysis ? readinessDashOffset : readinessCircumference}
                    />
                  </svg>
                  <span className="absolute inset-0 flex items-center justify-center text-[11px] font-bold font-mono text-indigo-600 dark:text-indigo-300">
                    {analysis ? `${readinessScore}%` : '—'}
                  </span>
                </div>
                <div className="min-w-0">
                  <div className="text-xs font-semibold text-slate-600 dark:text-slate-300">Analysis Readiness</div>
                  <div className="text-xs font-bold font-mono text-rose-600 dark:text-rose-400 truncate mt-0.5">
                    {analysis ? `${readinessScore} / 100 · ${analysis.readiness.band}` : 'Run analysis'}
                  </div>
                </div>
              </button>

              {/* 2. Confirmed */}
              <button
                type="button"
                onClick={() => setActiveTab('requirements')}
                className="text-left rounded-2xl border border-emerald-200 dark:border-emerald-500/30 bg-gradient-to-br from-emerald-50 to-white dark:from-emerald-950/30 dark:to-navy-900 px-4 py-3 shadow-sm hover:border-emerald-400 transition"
              >
                <div className="flex items-center gap-1.5 text-xs font-semibold text-emerald-700 dark:text-emerald-300">
                  <CheckCircle2 className="w-4 h-4" />
                  Confirmed
                </div>
                <div className="mt-1 flex items-baseline gap-2">
                  <span className="text-2xl font-extrabold font-mono text-slate-900 dark:text-white">
                    {analysis ? analysis.confirmed_requirements.length : 0}
                  </span>
                  <span className="text-[11px] font-mono px-2 py-0.5 rounded-full bg-emerald-500/15 text-emerald-700 dark:text-emerald-300">
                    Evidence-Locked
                  </span>
                </div>
              </button>

              {/* 3. Unclear */}
              <button
                type="button"
                onClick={() => setActiveTab('requirements')}
                className="text-left rounded-2xl border border-amber-200 dark:border-amber-500/30 bg-gradient-to-br from-amber-50 to-white dark:from-amber-950/25 dark:to-navy-900 px-4 py-3 shadow-sm hover:border-amber-400 transition"
              >
                <div className="flex items-center gap-1.5 text-xs font-semibold text-amber-700 dark:text-amber-300">
                  <HelpCircle className="w-4 h-4" />
                  Unclear
                </div>
                <div className="mt-1 flex items-baseline gap-2">
                  <span className="text-2xl font-extrabold font-mono text-slate-900 dark:text-white">
                    {analysis ? analysis.unclear_requirements.length : 0}
                  </span>
                  <span className="text-[11px] font-mono px-2 py-0.5 rounded-full bg-amber-500/15 text-amber-700 dark:text-amber-300">
                    Ambiguous
                  </span>
                </div>
              </button>

              {/* 4. Missing (Info) */}
              <button
                type="button"
                onClick={() => setActiveTab('requirements')}
                className="text-left rounded-2xl border border-rose-200 dark:border-rose-500/30 bg-gradient-to-br from-rose-50 to-white dark:from-rose-950/25 dark:to-navy-900 px-4 py-3 shadow-sm hover:border-rose-400 transition"
              >
                <div className="flex items-center gap-1.5 text-xs font-semibold text-rose-700 dark:text-rose-300">
                  <XCircle className="w-4 h-4" />
                  Missing (Info)
                </div>
                <div className="mt-1 flex items-baseline gap-2">
                  <span className="text-2xl font-extrabold font-mono text-slate-900 dark:text-white">
                    {analysis ? analysis.missing_requirements.length : 0}
                  </span>
                  <span className="text-[11px] font-mono px-2 py-0.5 rounded-full bg-rose-500/15 text-rose-700 dark:text-rose-300">
                    [To be confirmed]
                  </span>
                </div>
              </button>

              {/* 5. Blocking Gaps & Conflicts */}
              <button
                type="button"
                onClick={() => setActiveTab('questions')}
                className="text-left rounded-2xl border border-violet-200 dark:border-violet-500/30 bg-gradient-to-br from-violet-50 to-white dark:from-violet-950/25 dark:to-navy-900 px-4 py-3 shadow-sm hover:border-violet-400 transition"
              >
                <div className="flex items-center gap-1.5 text-xs font-semibold text-violet-700 dark:text-violet-300">
                  <Shield className="w-4 h-4" />
                  Blocking Gaps
                </div>
                <div className="mt-1 flex items-baseline gap-2">
                  <span className="text-2xl font-extrabold font-mono text-slate-900 dark:text-white">
                    {blockingCount + conflictsCount}
                  </span>
                  <span className="text-[11px] font-mono px-2 py-0.5 rounded-full bg-violet-500/15 text-violet-700 dark:text-violet-300">
                    {conflictsCount > 0 ? `${conflictsCount} conflict(s)` : 'Questions'}
                  </span>
                </div>
              </button>
            </section>

            {/* Feedback Toasts & Errors */}
            {toastMsg && (
              <div className="no-print rounded-xl border border-indigo-400/40 bg-indigo-500/10 px-4 py-2 text-xs text-indigo-700 dark:text-cyan-200 font-medium">
                {toastMsg}
              </div>
            )}
            {errorMsg && (
              <div className="no-print rounded-xl border border-rose-500/40 bg-rose-500/10 px-4 py-2.5 text-xs text-rose-700 dark:text-rose-200 flex items-center gap-2">
                <AlertCircle className="w-4 h-4 shrink-0" />
                {errorMsg}
              </div>
            )}

            {/* 3-Column Studio Workspace */}
            <main className="grid grid-cols-1 lg:grid-cols-12 gap-4 items-start">
              {/* LEFT COLUMN: Client Request Intake */}
              <section className="no-print lg:col-span-4 rounded-2xl border border-slate-200/90 dark:border-slate-800 bg-white dark:bg-navy-900/90 p-4 space-y-4 shadow-sm">
                <div className="flex items-center justify-between gap-2">
                  <h2 className="text-sm font-bold flex items-center gap-2">
                    <span className="w-7 h-7 rounded-lg bg-indigo-500/10 text-indigo-600 dark:text-indigo-400 flex items-center justify-center">
                      <FileText className="w-4 h-4" />
                    </span>
                    Client Request Intake
                  </h2>
                  <div className="flex items-center gap-1.5">
                    {analysis && (
                      <button
                        type="button"
                        onClick={() => setIsEditingSource((v) => !v)}
                        className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg text-xs font-medium border border-slate-200 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800"
                      >
                        <Edit3 className="w-3.5 h-3.5" />
                        {isEditingSource ? 'Evidence View' : 'Edit / New'}
                      </button>
                    )}
                    <button
                      type="button"
                      onClick={handleClearSession}
                      className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg text-xs font-medium border border-rose-200 dark:border-rose-500/30 text-rose-600 dark:text-rose-300 hover:bg-rose-50 dark:hover:bg-rose-500/10"
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                      Clear
                    </button>
                  </div>
                </div>

                {/* 6 Featured Template Cards + 108-Template Library Launcher */}
                <div className="space-y-2">
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs font-semibold text-slate-600 dark:text-slate-300">
                      Choose Template (Optional)
                    </span>
                    <button
                      type="button"
                      onClick={() => setTemplatesOpen(true)}
                      className="text-[11px] font-semibold text-indigo-600 dark:text-cyan-400 hover:underline"
                    >
                      Browse All 108 Templates →
                    </button>
                  </div>
                  <div className="grid grid-cols-2 sm:grid-cols-3 gap-2">
                    {DEMO_PRESETS.map((p) => {
                      const meta = PRESET_META[p.id] || PRESET_META.bakery;
                      const isSel = selectedPresetId === p.id;
                      return (
                        <button
                          key={p.id}
                          type="button"
                          onClick={() => handleSelectTemplate(p)}
                          className={`rounded-xl border p-2 text-left transition flex flex-col justify-between gap-1.5 ${
                            isSel
                              ? 'border-indigo-500 bg-indigo-50/70 dark:bg-indigo-500/15 ring-1 ring-indigo-500/40'
                              : 'border-slate-200 dark:border-slate-800 hover:border-indigo-300 bg-slate-50/60 dark:bg-navy-950/60'
                          }`}
                        >
                          <div className="flex items-start justify-between gap-1">
                            {meta.icon}
                            {isSel && <CheckCircle2 className="w-3.5 h-3.5 text-indigo-600 shrink-0" />}
                          </div>
                          <div className="text-[11px] font-semibold leading-tight text-slate-800 dark:text-slate-100 line-clamp-2">
                            {p.label.replace(' (PPTX Demo)', '')}
                          </div>
                          <span className={`self-start text-[10px] font-semibold px-1.5 py-0.5 rounded ${meta.pillClass}`}>
                            {p.badge}
                          </span>
                        </button>
                      );
                    })}
                  </div>
                </div>

                {/* Source Text Input / Highlighted Evidence */}
                <div className="space-y-2">
                  <div className="flex items-center justify-between text-xs">
                    <span className="font-semibold text-slate-700 dark:text-slate-200">Input Your Source Text</span>
                    <span className="font-mono text-[11px] text-slate-400">
                      ({charCount} chars · {wordCount} words)
                    </span>
                  </div>

                  {isEditingSource || !analysis ? (
                    <textarea
                      rows={5}
                      value={rawText}
                      onChange={(e) => {
                        setRawText(e.target.value);
                        setSelectedPresetId('');
                      }}
                      placeholder="Paste client email, WhatsApp message, or chat request here..."
                      className="w-full rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50/70 dark:bg-navy-950 p-3 text-sm leading-relaxed focus:outline-none focus:ring-2 focus:ring-indigo-500/40"
                    />
                  ) : (
                    <EvidenceHighlighter
                      ingested={analysis.ingested}
                      confirmed={analysis.confirmed_requirements}
                      unclear={analysis.unclear_requirements}
                      contradictions={analysis.contradictions}
                      activeTarget={activeTarget}
                      highContrast={preferences.highContrastEvidence}
                      onSelectSpan={handleSelectSpan}
                    />
                  )}
                </div>

                {/* Primary CTA Row */}
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    disabled={isLoading || !rawText.trim()}
                    onClick={() => runAnalyze()}
                    className="flex-1 inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-xl font-semibold text-xs sm:text-sm text-white bg-gradient-to-r from-violet-600 via-indigo-600 to-purple-600 hover:from-violet-500 hover:to-purple-500 disabled:opacity-50 shadow-md shadow-indigo-500/25 transition"
                  >
                    {isLoading ? (
                      <RefreshCw className="w-4 h-4 animate-spin" />
                    ) : (
                      <Sparkles className="w-4 h-4" />
                    )}
                    {isLoading ? 'Analyzing...' : analysis ? 'Reanalyze Request' : 'Analyze Request'}
                  </button>
                  <button
                    type="button"
                    onClick={handleClearSession}
                    className="inline-flex items-center gap-1 px-3 py-2.5 rounded-xl text-xs font-semibold border border-slate-200 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800 transition"
                  >
                    <Plus className="w-3.5 h-3.5" />
                    New Analysis
                  </button>
                </div>

                {/* Privacy-First Footer Card */}
                <div className="rounded-xl border border-indigo-200/70 dark:border-indigo-500/25 bg-indigo-50/60 dark:bg-indigo-950/30 p-3 flex items-start justify-between gap-2 text-[11px]">
                  <div className="space-y-1">
                    <div className="font-semibold text-slate-800 dark:text-slate-100 flex items-center gap-1.5">
                      <Lock className="w-3.5 h-3.5 text-indigo-600 dark:text-cyan-400" />
                      Privacy-First Stateless Processing
                    </div>
                    <p className="text-slate-500 dark:text-slate-400 leading-relaxed">
                      Manual requests are analyzed ephemerally with zero server logs. Local drafts stay strictly on your device.
                    </p>
                    <label className="inline-flex items-center gap-1.5 pt-1 text-slate-700 dark:text-slate-200 cursor-pointer font-medium">
                      <input
                        type="checkbox"
                        checked={persistLocal}
                        onChange={(e) => setPersistLocal(e.target.checked)}
                        className="accent-indigo-600"
                      />
                      Save draft locally
                    </label>
                  </div>
                  <Shield className="w-8 h-8 text-indigo-500/40 shrink-0 mt-1" />
                </div>
              </section>

              {/* CENTER COLUMN: Analysis Results Workspace */}
              <section className="lg:col-span-5 rounded-2xl border border-slate-200/90 dark:border-slate-800 bg-white dark:bg-navy-900/90 p-4 space-y-4 shadow-sm">
                <div className="no-print flex flex-wrap items-center justify-between gap-2">
                  <h2 className="text-sm font-bold flex items-center gap-2">
                    <span className="w-7 h-7 rounded-lg bg-violet-500/10 text-violet-600 dark:text-violet-400 flex items-center justify-center font-mono text-xs font-bold">
                      |||
                    </span>
                    Analysis Results
                  </h2>

                  {analysis && (
                    <div className="flex flex-wrap items-center gap-1.5 relative">
                      <button
                        type="button"
                        onClick={() =>
                          copyToClipboard(
                            'Project Brief',
                            buildMarkdownBrief(
                              analysis,
                              editedSections,
                              deliverables,
                              questions,
                              preferences.includeScopeShieldInExport ? scopeShield : []
                            )
                          )
                        }
                        className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg text-xs font-medium border border-slate-200 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800"
                      >
                        <Copy className="w-3.5 h-3.5" />
                        Copy Brief
                      </button>

                      <div className="relative">
                        <button
                          type="button"
                          onClick={() => setExportMenuOpen((v) => !v)}
                          className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg text-xs font-medium border border-slate-200 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800"
                        >
                          <Download className="w-3.5 h-3.5" />
                          Export Report
                        </button>
                        {exportMenuOpen && (
                          <div className="absolute right-0 mt-1 w-60 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-navy-900 shadow-xl p-1.5 z-30 text-xs space-y-0.5">
                            <button
                              type="button"
                              onClick={() => {
                                downloadStandardReport({
                                  analysis,
                                  sections: editedSections,
                                  deliverables,
                                  questions,
                                  scopeShield,
                                  includeScopeShield: preferences.includeScopeShieldInExport,
                                  includeSourceRequest: preferences.includeSourceInExport,
                                  emailContext: emailSourceContext,
                                });
                                setExportMenuOpen(false);
                                showToast('Downloaded Standard Branded Report (.html with IntentLock logo).');
                              }}
                              className="w-full text-left px-2.5 py-2 rounded-lg bg-indigo-50/80 dark:bg-indigo-500/15 hover:bg-indigo-100 dark:hover:bg-indigo-500/25 flex items-center gap-2 font-semibold text-indigo-700 dark:text-cyan-300"
                            >
                              <FileText className="w-3.5 h-3.5 text-indigo-600 dark:text-cyan-400 shrink-0" />
                              Standard Report (.html / Logo)
                            </button>
                            <button
                              type="button"
                              onClick={() => {
                                downloadFile(
                                  'intentlock-project-brief.md',
                                  buildMarkdownBrief(
                                    analysis,
                                    editedSections,
                                    deliverables,
                                    questions,
                                    preferences.includeScopeShieldInExport ? scopeShield : []
                                  ),
                                  'text/markdown'
                                );
                                setExportMenuOpen(false);
                              }}
                              className="w-full text-left px-2.5 py-1.5 rounded-lg hover:bg-slate-100 dark:hover:bg-slate-800 flex items-center gap-2"
                            >
                              <FileText className="w-3.5 h-3.5 text-slate-500" />
                              Export Markdown (.md)
                            </button>
                            <button
                              type="button"
                              onClick={() => {
                                downloadFile(
                                  'intentlock-analysis.json',
                                  JSON.stringify(analysis, null, 2),
                                  'application/json'
                                );
                                setExportMenuOpen(false);
                              }}
                              className="w-full text-left px-2.5 py-1.5 rounded-lg hover:bg-slate-100 dark:hover:bg-slate-800 flex items-center gap-2"
                            >
                              <FileJson className="w-3.5 h-3.5 text-cyan-500" />
                              Export JSON (.json)
                            </button>
                          </div>
                        )}
                      </div>

                      <button
                        type="button"
                        onClick={() => setWorkspaceMode('intelligence')}
                        className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg text-xs font-semibold border border-cyan-500/40 bg-cyan-500/10 text-cyan-700 dark:text-cyan-300 hover:bg-cyan-500/20"
                        title="Open this brief inside Predictive Intelligence Center (IntentGraph, ConflictDNA, FailureLens, IntentTwin, Client Portal & ProofChain)"
                      >
                        <BrainCircuit className="w-3.5 h-3.5" />
                        Intelligence Center
                      </button>

                      <button
                        type="button"
                        onClick={() =>
                          printStandardReport({
                            analysis,
                            sections: editedSections,
                            deliverables,
                            questions,
                            scopeShield,
                            includeScopeShield: preferences.includeScopeShieldInExport,
                            includeSourceRequest: preferences.includeSourceInExport,
                            emailContext: emailSourceContext,
                          })
                        }
                        className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg text-xs font-semibold bg-indigo-600 hover:bg-indigo-500 text-white shadow-sm"
                      >
                        <Printer className="w-3.5 h-3.5" />
                        Print / PDF
                      </button>
                    </div>
                  )}
                </div>

                {/* Pill Sub-Tabs */}
                <div className="no-print flex flex-wrap gap-1.5">
                  {(
                    [
                      ['requirements', `Tri-State (${analysis ? analysis.confirmed_requirements.length : 0}/${analysis ? analysis.missing_requirements.length : 0})`],
                      ['brief', `Project Brief (${editedSections.length || 14})`],
                      ['deliverables', `Deliverables (${deliverables.length})`],
                      ['questions', `Questions (${questions.length})`],
                      ['readiness', `Scope Shield (${scopeShield.length})`],
                    ] as Array<[RightTab, string]>
                  ).map(([id, label]) => (
                    <button
                      key={id}
                      type="button"
                      onClick={() => setActiveTab(id)}
                      className={`px-3 py-1.5 rounded-xl text-xs font-semibold transition ${
                        activeTab === id
                          ? 'bg-gradient-to-r from-indigo-600 to-violet-600 text-white shadow-sm'
                          : 'border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-navy-950 text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800'
                      }`}
                    >
                      {label}
                    </button>
                  ))}
                </div>

                {!analysis ? (
                  <div className="rounded-2xl border border-dashed border-slate-300 dark:border-slate-700 p-10 text-center space-y-2.5">
                    <Sparkles className="w-9 h-9 text-indigo-500 mx-auto" />
                    <h3 className="text-sm font-bold">Ready for Zero-Assumption Verification</h3>
                    <p className="text-xs text-slate-500 dark:text-slate-400 max-w-sm mx-auto">
                      Select a template or paste any unstructured client message on the left and click{' '}
                      <strong>Analyze Request</strong> to inspect verified quotes, unclear expressions, and missing scope decisions.
                    </p>
                  </div>
                ) : (
                  <>
                    {activeTab === 'requirements' && (
                      <RequirementsTab
                        confirmed={analysis.confirmed_requirements}
                        unclear={analysis.unclear_requirements}
                        missing={analysis.missing_requirements}
                        contradictions={analysis.contradictions}
                        injectionAlerts={analysis.ingested.injection_alerts}
                        activeTarget={activeTarget}
                        searchQuery={searchQuery}
                        onViewEvidence={handleViewEvidence}
                        onCopyText={copyToClipboard}
                      />
                    )}

                    {activeTab === 'brief' && (
                      <Suspense fallback={<div className="p-4 text-xs text-slate-500">Loading brief editor...</div>}>
                        <BriefEditorTab
                          sections={editedSections}
                          searchQuery={searchQuery}
                          onChangeSection={(key, content, provenance) =>
                            setEditedSections((prev) =>
                              prev.map((sec) => (sec.key === key ? { ...sec, content, provenance } : sec))
                            )
                          }
                          onResetSections={() => {
                            setEditedSections(analysis.brief.sections);
                            showToast('Brief edits reset to verified output.');
                          }}
                        />
                      </Suspense>
                    )}

                    {activeTab === 'deliverables' && (
                      <Suspense fallback={<div className="p-4 text-xs text-slate-500">Loading checklist...</div>}>
                        <DeliverablesTab
                          deliverables={deliverables}
                          searchQuery={searchQuery}
                          onChange={setDeliverables}
                          onViewEvidence={handleViewEvidence}
                          onCopyDeliverables={() =>
                            copyToClipboard('Deliverables Checklist', buildDeliverablesText(deliverables))
                          }
                        />
                      </Suspense>
                    )}

                    {activeTab === 'questions' && (
                      <Suspense fallback={<div className="p-4 text-xs text-slate-500">Loading questionnaire...</div>}>
                        <QuestionnaireTab
                          questions={questions}
                          searchQuery={searchQuery}
                          emailContext={emailSourceContext}
                          onChangeQuestions={setQuestions}
                          onApplyClarifications={applyClarifications}
                          isApplying={isLoading}
                          onCopyQuestions={() =>
                            copyToClipboard('Client Questionnaire', buildQuestionnaireText(questions))
                          }
                          onOpenSendModal={() => setSendQuestionsOpen(true)}
                        />
                      </Suspense>
                    )}

                    {activeTab === 'readiness' && (
                      <Suspense fallback={<div className="p-4 text-xs text-slate-500">Loading readiness &amp; audit...</div>}>
                        <ScopeShieldReadinessTab
                          readiness={analysis.readiness}
                          scopeShield={scopeShield}
                          auditLog={analysis.verification_audit}
                          riskIndicators={analysis.risk_indicators}
                          sourceText={analysis.ingested.raw_text}
                          thresholds={thresholds}
                          searchQuery={searchQuery}
                          focusSection={readinessFocus}
                          onChangeScopeShield={setScopeShield}
                          onResetScopeShield={() => {
                            setScopeShield(analysis.scope_shield);
                            showToast('Scope Shield clauses reset to generated defaults.');
                          }}
                          onCopyScopeShield={(txt) => copyToClipboard('Scope Shield Clauses', txt)}
                          onRecomputeWithThresholds={(t) => {
                            setThresholds(t);
                            runAnalyze(analysis.ingested.raw_text, t);
                          }}
                        />
                      </Suspense>
                    )}
                  </>
                )}
              </section>

              {/* RIGHT COLUMN: Readiness Gauge, Key Insights & Suggested Actions */}
              <aside className="no-print lg:col-span-3">
                <ReadinessInsightsRail
                  analysis={analysis}
                  blockingCount={blockingCount}
                  onJumpToTab={(t) => setActiveTab(t)}
                  onHighlightFirstUnclear={() => {
                    if (analysis?.unclear_requirements[0]) {
                      const u = analysis.unclear_requirements[0];
                      setActiveTab('requirements');
                      handleViewEvidence({
                        start: u.start,
                        end: u.end,
                        kind: 'unclear',
                        itemId: u.id,
                        label: `Unclear: ${u.ambiguous_expression}`,
                      });
                    }
                  }}
                />
              </aside>
            </main>
          </div>
        )}
          </div>
        </div>
      )}

      {/* Lazy-Loaded Modals */}
      <Suspense fallback={null}>
        <AboutModal open={aboutOpen} onClose={() => setAboutOpen(false)} />
        <SavedRequestsModal
          open={savedOpen}
          onClose={() => setSavedOpen(false)}
          items={savedItems}
          canSaveCurrent={Boolean(analysis)}
          onSaveCurrent={handleSaveCurrent}
          onLoadItem={handleLoadSnapshot}
          onDeleteItem={handleDeleteSaved}
        />
        <HistoryModal
          open={historyOpen}
          onClose={() => setHistoryOpen(false)}
          items={historyItems}
          onLoadItem={handleLoadSnapshot}
          onClearHistory={() => setHistoryItems([])}
        />
        <SettingsModal
          open={settingsOpen}
          onClose={() => setSettingsOpen(false)}
          darkMode={darkMode}
          onToggleDark={() => setDarkMode((d) => !d)}
          preferLlm={preferLlm}
          onChangePreferLlm={setPreferLlm}
          persistLocal={persistLocal}
          onChangePersistLocal={setPersistLocal}
          preferences={preferences}
          onChangePreferences={handleUpdatePreferences}
          thresholds={thresholds}
          onApplyThresholds={(t) => {
            setThresholds(t);
            if (analysis) runAnalyze(analysis.ingested.raw_text, t);
            else showToast('Updated Readiness Score band thresholds.');
          }}
          modelStatus={modelStatus}
          onResetAllLocalData={handleResetAllLocalData}
          onOpenAbout={() => setAboutOpen(true)}
        />
        <TemplatesModal
          open={templatesOpen}
          onClose={() => setTemplatesOpen(false)}
          onSelectTemplate={handleSelectTemplate}
        />
        <SendQuestionsEmailModal
          open={sendQuestionsOpen}
          onClose={() => setSendQuestionsOpen(false)}
          questions={questions}
          projectTitle={analysis?.brief.project_title}
          emailContext={emailSourceContext}
          onNotify={showToast}
          onGoToEmailSync={() => setWorkspaceMode('email')}
        />
      </Suspense>
    </div>
  );
}
