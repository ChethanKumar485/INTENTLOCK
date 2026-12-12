import React, { Suspense, lazy, useEffect, useState } from 'react';
import {
  AlertCircle,
  CheckCircle2,
  Copy,
  Download,
  Edit3,
  FileJson,
  FileText,
  HelpCircle,
  Info,
  Lock,
  Mail,
  Moon,
  Printer,
  RefreshCw,
  RotateCcw,
  Sparkles,
  Sun,
  Trash2,
  XCircle,
} from 'lucide-react';
import { EvidenceHighlighter } from './components/EvidenceHighlighter';
import { RequirementsTab } from './components/RequirementsTab';
import { DEMO_PRESETS } from './data/presets';

const AboutModal = lazy(() => import('./components/AboutModal').then((m) => ({ default: m.AboutModal })));
const BriefEditorTab = lazy(() => import('./components/BriefEditorTab').then((m) => ({ default: m.BriefEditorTab })));
const DeliverablesTab = lazy(() => import('./components/DeliverablesTab').then((m) => ({ default: m.DeliverablesTab })));
const QuestionnaireTab = lazy(() => import('./components/QuestionnaireTab').then((m) => ({ default: m.QuestionnaireTab })));
const ScopeShieldReadinessTab = lazy(() =>
  import('./components/ScopeShieldReadinessTab').then((m) => ({ default: m.ScopeShieldReadinessTab }))
);
const EmailIntegrationView = lazy(() =>
  import('./components/EmailIntegrationView').then((m) => ({ default: m.EmailIntegrationView }))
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
import {
  AnalysisResponse,
  BriefSection,
  ClarificationQuestion,
  DeliverableItem,
  EvidenceHighlightTarget,
  ModelStatusResponse,
  ScopeShieldClause,
} from './types';
import {
  buildDeliverablesText,
  buildMarkdownBrief,
  buildQuestionnaireText,
  downloadFile,
} from './utils/exporters';

type RightTab = 'requirements' | 'brief' | 'deliverables' | 'questions' | 'readiness';

const STORAGE_KEY = 'intentlock_local_draft_v1';

export default function App() {
  const [darkMode, setDarkMode] = useState(true);
  const [rawText, setRawText] = useState(DEMO_PRESETS[0].text);
  const [preferLlm, setPreferLlm] = useState(true);
  const [persistLocal, setPersistLocal] = useState(false);

  const [analysis, setAnalysis] = useState<AnalysisResponse | null>(null);
  const [editedSections, setEditedSections] = useState<BriefSection[]>([]);
  const [deliverables, setDeliverables] = useState<DeliverableItem[]>([]);
  const [questions, setQuestions] = useState<ClarificationQuestion[]>([]);
  const [scopeShield, setScopeShield] = useState<ScopeShieldClause[]>([]);

  const [isEditingSource, setIsEditingSource] = useState(true);
  const [activeTab, setActiveTab] = useState<RightTab>('requirements');
  const [activeTarget, setActiveTarget] = useState<EvidenceHighlightTarget | null>(null);

  const [isLoading, setIsLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [toastMsg, setToastMsg] = useState<string | null>(null);
  const [modelStatus, setModelStatus] = useState<ModelStatusResponse | null>(null);
  const [aboutOpen, setAboutOpen] = useState(false);
  const [workspaceMode, setWorkspaceMode] = useState<'analyzer' | 'email'>(() => {
    const q = new URLSearchParams(window.location.search);
    return q.get('view') === 'email' || q.has('connected') || q.has('oauth_error') ? 'email' : 'analyzer';
  });

  useEffect(() => {
    document.documentElement.classList.toggle('dark', darkMode);
  }, [darkMode]);

  useEffect(() => {
    fetchWithTimeout('/api/model-status', undefined, 5000)
      .then((r) => (r.ok ? r.json() : null))
      .then((data) => {
        if (data) setModelStatus(data);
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
      // ignore storage errors
    }
  }, []);

  useEffect(() => {
    if (!persistLocal) return;
    try {
      localStorage.setItem(
        STORAGE_KEY,
        JSON.stringify({ rawText, persistLocal: true })
      );
    } catch {
      // ignore quota errors
    }
  }, [rawText, persistLocal]);

  const showToast = (msg: string) => {
    setToastMsg(msg);
    setTimeout(() => {
      setToastMsg((curr) => (curr === msg ? null : curr));
    }, 3200);
  };

  const syncAnalysisState = (data: AnalysisResponse) => {
    setAnalysis(data);
    setEditedSections(data.brief.sections);
    setDeliverables(data.deliverables);
    setQuestions(data.questions);
    setScopeShield(data.scope_shield);
    setIsEditingSource(false);
    setActiveTarget(null);
  };

  const runAnalyze = async (
    textOverride?: string,
    thresholds?: { not_ready_max: number; clarification_required_max: number; nearly_ready_max: number }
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
          thresholds: thresholds ?? undefined,
        }),
      });
      if (!resp.ok) {
        const err = await resp.json().catch(() => ({ detail: 'Request failed' }));
        throw new Error(err.detail || `HTTP ${resp.status}`);
      }
      const data: AnalysisResponse = await resp.json();
      syncAnalysisState(data);
      showToast(
        data.inference.mode === 'ollama'
          ? `Analyzed via local Ollama (${data.inference.model_name})`
          : 'Analyzed via deterministic fallback engine'
      );
    } catch (e: any) {
      setErrorMsg(e?.message || 'Unable to reach IntentLock backend.');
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
      syncAnalysisState(data);
      showToast(`Applied ${answered.length} client clarification(s) & updated readiness score.`);
    } catch (e: any) {
      setErrorMsg(e?.message || 'Failed to recalculate readiness.');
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

  const handleOpenFromEmail = (emailBody: string, precomputed?: AnalysisResponse) => {
    setRawText(emailBody);
    if (precomputed) {
      setAnalysis(precomputed);
      setEditedSections(precomputed.brief.sections);
      setDeliverables(precomputed.deliverables);
      setQuestions(precomputed.questions);
      setScopeShield(precomputed.scope_shield);
      setIsEditingSource(false);
    }
    setWorkspaceMode('analyzer');
    showToast('Loaded synchronized email into Request Analyzer.');
  };

  const blockingCount = analysis
    ? questions.filter((q) => q.priority === 'blocking' && !q.answer?.trim()).length
    : 0;

  const readinessColor = !analysis
    ? 'text-slate-400'
    : analysis.readiness.score >= 90
    ? 'text-emerald-400'
    : analysis.readiness.score >= 70
    ? 'text-cyan-400'
    : analysis.readiness.score >= 40
    ? 'text-amber-400'
    : 'text-red-400';

  return (
    <div className="min-h-screen bg-slate-50 dark:bg-navy-950 text-slate-900 dark:text-slate-100 tech-grid-bg transition-colors">
      {/* Top Navbar */}
      <header className="no-print sticky top-0 z-30 border-b border-slate-200 dark:border-slate-800/90 bg-white/90 dark:bg-navy-900/90 backdrop-blur-md">
        <div className="max-w-[1440px] mx-auto px-4 sm:px-6 py-3 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <img
              src="/logo-mark.png"
              alt="IntentLock Logo"
              className="w-10 h-10 rounded-xl object-cover border border-cyan-500/40 shadow-sm"
            />
            <div>
              <div className="flex items-center gap-2">
                <h1 className="text-lg font-bold tracking-tight">IntentLock</h1>
                <span className="text-[11px] font-mono px-2 py-0.5 rounded-full bg-cyan-500/15 text-cyan-700 dark:text-cyan-300 border border-cyan-500/30">
                  Team Asterisk
                </span>
              </div>
              <p className="text-xs text-slate-500 dark:text-slate-400 hidden sm:block">
                Capture Intent. Eliminate Assumptions.
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {/* Workspace Switcher */}
            <div className="inline-flex rounded-lg border border-slate-300 dark:border-slate-700 bg-slate-100 dark:bg-navy-950 p-0.5">
              <button
                type="button"
                onClick={() => setWorkspaceMode('analyzer')}
                className={`px-2.5 py-1 rounded-md text-xs font-medium transition ${
                  workspaceMode === 'analyzer'
                    ? 'bg-cyan-600 text-white shadow-sm'
                    : 'text-slate-600 dark:text-slate-300 hover:text-slate-900 dark:hover:text-white'
                }`}
              >
                Request Analyzer
              </button>
              <button
                type="button"
                onClick={() => setWorkspaceMode('email')}
                className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md text-xs font-medium transition ${
                  workspaceMode === 'email'
                    ? 'bg-cyan-600 text-white shadow-sm'
                    : 'text-slate-600 dark:text-slate-300 hover:text-slate-900 dark:hover:text-white'
                }`}
              >
                <Mail className="w-3.5 h-3.5" />
                Email Sync
              </button>
            </div>

            {/* Honest Inference Mode Pill */}
            <div
              className={`text-[11px] font-mono px-2.5 py-1.5 rounded-lg border flex items-center gap-1.5 ${
                (analysis?.inference.mode ?? modelStatus?.default_inference_mode) === 'ollama'
                  ? 'border-emerald-500/30 bg-emerald-500/10 text-emerald-700 dark:text-emerald-300'
                  : 'border-amber-500/30 bg-amber-500/10 text-amber-800 dark:text-amber-300'
              }`}
              title={
                analysis?.inference.fallback_reason ||
                modelStatus?.ollama.reason ||
                'Reports whether local Ollama LLM or deterministic fallback is active'
              }
            >
              <span className="w-2 h-2 rounded-full bg-current" />
              {(analysis?.inference.mode ?? modelStatus?.default_inference_mode) === 'ollama'
                ? `Ollama: ${analysis?.inference.model_name ?? modelStatus?.ollama.active_model}`
                : 'Deterministic Fallback Mode'}
            </div>

            <button
              type="button"
              onClick={() => setAboutOpen(true)}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium border border-slate-300 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800 transition"
            >
              <Info className="w-3.5 h-3.5 text-cyan-500" />
              About
            </button>

            <button
              type="button"
              onClick={() => setDarkMode((d) => !d)}
              className="p-2 rounded-lg border border-slate-300 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800 transition"
              aria-label="Toggle dark/light theme"
              title="Toggle Dark / Light Mode"
            >
              {darkMode ? <Sun className="w-4 h-4 text-amber-400" /> : <Moon className="w-4 h-4 text-slate-700" />}
            </button>
          </div>
        </div>
      </header>

      {/* Top Summary Metrics Bar */}
      {workspaceMode === 'email' ? (
        <Suspense fallback={<div className="p-8 text-center text-xs text-slate-500">Loading Email Intelligence Workspace...</div>}>
          <EmailIntegrationView
            onOpenInAnalyzer={handleOpenFromEmail}
            onNotify={showToast}
          />
        </Suspense>
      ) : (
        <>
      <div className="no-print border-b border-slate-200 dark:border-slate-800/80 bg-white/60 dark:bg-navy-900/60">
        <div className="max-w-[1440px] mx-auto px-4 sm:px-6 py-2.5 flex flex-wrap items-center justify-between gap-3">
          <div className="grid grid-cols-2 sm:grid-cols-5 gap-2.5 flex-1">
            <div className="rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-navy-950/70 px-3 py-1.5">
              <div className="text-[10px] font-mono uppercase text-slate-500">Scope Readiness</div>
              <div className={`text-base font-bold font-mono ${readinessColor}`}>
                {analysis ? `${analysis.readiness.score}/100 · ${analysis.readiness.band}` : '— / 100'}
              </div>
            </div>
            <div className="rounded-lg border border-emerald-500/25 bg-emerald-500/5 px-3 py-1.5">
              <div className="text-[10px] font-mono uppercase text-emerald-600 dark:text-emerald-400">Confirmed</div>
              <div className="text-base font-bold font-mono text-emerald-600 dark:text-emerald-300 flex items-center gap-1.5">
                <CheckCircle2 className="w-4 h-4" />
                {analysis ? analysis.confirmed_requirements.length : 0}
              </div>
            </div>
            <div className="rounded-lg border border-amber-500/25 bg-amber-500/5 px-3 py-1.5">
              <div className="text-[10px] font-mono uppercase text-amber-600 dark:text-amber-400">Unclear</div>
              <div className="text-base font-bold font-mono text-amber-600 dark:text-amber-300 flex items-center gap-1.5">
                <HelpCircle className="w-4 h-4" />
                {analysis ? analysis.unclear_requirements.length : 0}
              </div>
            </div>
            <div className="rounded-lg border border-red-500/25 bg-red-500/5 px-3 py-1.5">
              <div className="text-[10px] font-mono uppercase text-red-600 dark:text-red-400">Missing (TBC)</div>
              <div className="text-base font-bold font-mono text-red-600 dark:text-red-300 flex items-center gap-1.5">
                <XCircle className="w-4 h-4" />
                {analysis ? analysis.missing_requirements.length : 0}
              </div>
            </div>
            <div className="rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-navy-950/70 px-3 py-1.5 col-span-2 sm:col-span-1">
              <div className="text-[10px] font-mono uppercase text-slate-500">Blocking Qs</div>
              <div className="text-base font-bold font-mono text-cyan-600 dark:text-cyan-400">
                {blockingCount}
              </div>
            </div>
          </div>

          {/* Quick Export Actions */}
          {analysis && (
            <div className="flex flex-wrap items-center gap-1.5">
              <button
                type="button"
                onClick={() => setActiveTab('brief')}
                className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg text-xs border border-slate-300 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800 transition"
              >
                <Edit3 className="w-3.5 h-3.5" />
                Edit Brief
              </button>
              <button
                type="button"
                onClick={() =>
                  copyToClipboard(
                    'Project Brief',
                    buildMarkdownBrief(analysis, editedSections, deliverables, questions, scopeShield)
                  )
                }
                className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg text-xs border border-slate-300 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800 transition"
              >
                <Copy className="w-3.5 h-3.5" />
                Copy Brief
              </button>
              <button
                type="button"
                onClick={() => copyToClipboard('Client Questions', buildQuestionnaireText(questions))}
                className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg text-xs border border-slate-300 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800 transition"
              >
                <Copy className="w-3.5 h-3.5" />
                Copy Qs
              </button>
              <button
                type="button"
                onClick={() =>
                  downloadFile(
                    'intentlock-project-brief.md',
                    buildMarkdownBrief(analysis, editedSections, deliverables, questions, scopeShield),
                    'text/markdown'
                  )
                }
                className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg text-xs border border-slate-300 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800 transition"
              >
                <Download className="w-3.5 h-3.5" />
                .MD
              </button>
              <button
                type="button"
                onClick={() =>
                  downloadFile(
                    'intentlock-analysis.json',
                    JSON.stringify(
                      {
                        ...analysis,
                        brief: { ...analysis.brief, sections: editedSections },
                        deliverables,
                        questions,
                        scope_shield: scopeShield,
                      },
                      null,
                      2
                    ),
                    'application/json'
                  )
                }
                className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg text-xs border border-slate-300 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800 transition"
              >
                <FileJson className="w-3.5 h-3.5" />
                .JSON
              </button>
              <button
                type="button"
                onClick={() => window.print()}
                className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg text-xs border border-slate-300 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800 transition"
              >
                <Printer className="w-3.5 h-3.5" />
                Print
              </button>
            </div>
          )}
        </div>
      </div>

      {/* Print-Friendly Header (only visible in Print) */}
      {analysis && (
        <div className="hidden print-only p-6 border-b border-slate-300">
          <div className="flex items-center justify-between">
            <div>
              <h1 className="text-2xl font-bold">{analysis.brief.project_title}</h1>
              <p className="text-sm text-slate-600">
                Generated by IntentLock (Team Asterisk) · Readiness: {analysis.readiness.score}/100 ({analysis.readiness.band})
              </p>
            </div>
            <img src="/logo-full.jpg" alt="Project Logo" className="h-16 rounded" />
          </div>
        </div>
      )}

      {/* Toast & Error Notifications */}
      {toastMsg && (
        <div className="no-print fixed bottom-5 right-5 z-40 rounded-xl border border-cyan-500/40 bg-navy-900 text-cyan-100 px-4 py-2.5 text-xs shadow-xl">
          {toastMsg}
        </div>
      )}

      {/* Main Split-Screen Workspace */}
      <main className="max-w-[1440px] mx-auto px-4 sm:px-6 py-5 grid lg:grid-cols-12 gap-5 items-start">
        {/* LEFT PANEL: Client Input & Immutable Evidence Viewer */}
        <section className="no-print lg:col-span-5 rounded-2xl border border-slate-200 dark:border-slate-800 bg-white/85 dark:bg-navy-900/85 backdrop-blur-sm p-4 sm:p-5 space-y-4 shadow-sm">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="text-sm font-semibold flex items-center gap-2">
              <FileText className="w-4 h-4 text-cyan-500" />
              Client Request Intake
            </h2>
            <div className="flex items-center gap-1.5">
              {analysis && (
                <button
                  type="button"
                  onClick={() => setIsEditingSource((v) => !v)}
                  className="px-2.5 py-1 rounded-lg text-xs border border-slate-300 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800 transition"
                >
                  {isEditingSource ? 'View Locked Evidence' : 'Edit / New Request'}
                </button>
              )}
              <button
                type="button"
                onClick={handleClearSession}
                className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg text-xs border border-red-500/30 text-red-600 dark:text-red-400 hover:bg-red-500/10 transition"
                title="Wipe session and localStorage draft"
              >
                <Trash2 className="w-3.5 h-3.5" />
                Clear
              </button>
            </div>
          </div>

          {/* Built-in Demo Presets */}
          <div className="space-y-1.5">
            <div className="text-[11px] font-mono uppercase text-slate-500 dark:text-slate-400">
              Demonstration Presets
            </div>
            <div className="flex flex-wrap gap-1.5">
              {DEMO_PRESETS.map((p) => (
                <button
                  key={p.id}
                  type="button"
                  onClick={() => {
                    setRawText(p.text);
                    setIsEditingSource(true);
                    runAnalyze(p.text);
                  }}
                  className="text-[11px] px-2.5 py-1 rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-navy-950 hover:border-cyan-500 transition flex items-center gap-1.5"
                >
                  <span>{p.label}</span>
                  <span className="text-[9px] font-mono px-1 rounded bg-cyan-500/15 text-cyan-700 dark:text-cyan-300">
                    {p.badge}
                  </span>
                </button>
              ))}
            </div>
          </div>

          {/* Input Textarea OR Immutable Evidence Highlighter */}
          {isEditingSource || !analysis ? (
            <div className="space-y-2.5">
              <label htmlFor="client-request-input" className="sr-only">
                Paste unstructured client message
              </label>
              <textarea
                id="client-request-input"
                rows={9}
                value={rawText}
                onChange={(e) => setRawText(e.target.value)}
                placeholder="Paste a single client email, WhatsApp message, or discovery note here..."
                className="w-full rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-navy-950 p-3.5 text-sm leading-relaxed focus:outline-none focus:ring-2 focus:ring-cyan-500"
              />
              <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                <span className="font-mono text-[11px] text-slate-500">
                  {rawText.length} / 25,000 chars · Zero external integrations
                </span>
                <label className="inline-flex items-center gap-1.5 text-[11px] text-slate-600 dark:text-slate-400 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={preferLlm}
                    onChange={(e) => setPreferLlm(e.target.checked)}
                    className="accent-cyan-500"
                  />
                  Prefer Local Ollama LLM (auto-fallback if offline)
                </label>
              </div>
            </div>
          ) : (
            <EvidenceHighlighter
              ingested={analysis.ingested}
              confirmed={analysis.confirmed_requirements}
              unclear={analysis.unclear_requirements}
              contradictions={analysis.contradictions}
              activeTarget={activeTarget}
              onSelectSpan={handleSelectSpan}
            />
          )}

          {errorMsg && (
            <div className="rounded-lg border border-red-500/40 bg-red-500/10 p-3 text-xs text-red-700 dark:text-red-300 flex items-start gap-2">
              <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
              <span>{errorMsg}</span>
            </div>
          )}

          {/* Primary Analyze / Reanalyze Buttons */}
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              disabled={isLoading}
              onClick={() => runAnalyze()}
              className="flex-1 inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-xl bg-gradient-to-r from-cyan-600 to-teal-600 hover:from-cyan-500 hover:to-teal-500 text-white font-semibold text-sm shadow-md disabled:opacity-50 transition"
            >
              {isLoading ? (
                <>
                  <RefreshCw className="w-4 h-4 animate-spin" />
                  Running 5-Stage Gate...
                </>
              ) : (
                <>
                  <Sparkles className="w-4 h-4" />
                  {analysis ? 'Reanalyze Request' : 'Analyze Request'}
                </>
              )}
            </button>
            {analysis && (
              <button
                type="button"
                onClick={() => {
                  setIsEditingSource(true);
                  setActiveTarget(null);
                }}
                className="inline-flex items-center gap-1.5 px-3.5 py-2.5 rounded-xl border border-slate-300 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800 text-xs font-medium transition"
              >
                <RotateCcw className="w-3.5 h-3.5" />
                New Analysis
              </button>
            )}
          </div>

          {/* Privacy & Optional Local Storage Disclosure */}
          <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50/80 dark:bg-navy-950/60 p-3 text-[11px] text-slate-600 dark:text-slate-400 space-y-1.5">
            <div className="flex items-center justify-between gap-2">
              <span className="inline-flex items-center gap-1.5 font-medium text-slate-700 dark:text-slate-300">
                <Lock className="w-3.5 h-3.5 text-teal-500" />
                Privacy-First Stateless Processing
              </span>
              <label className="inline-flex items-center gap-1.5 cursor-pointer">
                <input
                  type="checkbox"
                  checked={persistLocal}
                  onChange={(e) => {
                    const checked = e.target.checked;
                    setPersistLocal(checked);
                    if (!checked) localStorage.removeItem(STORAGE_KEY);
                  }}
                  className="accent-cyan-500"
                />
                Save draft locally
              </label>
            </div>
            <p>
              Client requests are never stored in a server database or logged. Browser <code className="font-mono">localStorage</code> draft persistence is strictly opt-in on your device.
            </p>
          </div>
        </section>

        {/* RIGHT PANEL: Verified Workspace */}
        <section className="lg:col-span-7 rounded-2xl border border-slate-200 dark:border-slate-800 bg-white/85 dark:bg-navy-900/85 backdrop-blur-sm p-4 sm:p-5 space-y-4 shadow-sm min-h-[540px]">
          {!analysis ? (
            <div className="h-full min-h-[460px] flex flex-col items-center justify-center text-center px-6 space-y-4">
              <img
                src="/logo-full.jpg"
                alt="IntentLock Brand Emblem"
                className="w-60 rounded-2xl border border-cyan-500/30 shadow-lg"
              />
              <div className="max-w-md space-y-2">
                <h2 className="text-lg font-bold">Zero Silent Assumptions</h2>
                <p className="text-xs text-slate-600 dark:text-slate-400 leading-relaxed">
                  Paste any unstructured email or chat message on the left—or click a demonstration preset—to run IntentLock’s 5-stage Hybrid Requirement Intelligence Engine. Every confirmed requirement will be locked to an exact verbatim quote.
                </p>
              </div>
              <button
                type="button"
                onClick={() => runAnalyze()}
                className="px-5 py-2.5 rounded-xl bg-cyan-600 hover:bg-cyan-500 text-white text-sm font-semibold transition"
              >
                Run Demo: Bakery Website Request
              </button>
            </div>
          ) : (
            <>
              {/* Tab Bar */}
              <div className="no-print flex flex-wrap gap-1.5 border-b border-slate-200 dark:border-slate-800 pb-3" role="tablist">
                {(
                  [
                    ['requirements', `Tri-State (${analysis.confirmed_requirements.length}/${analysis.unclear_requirements.length}/${analysis.missing_requirements.length})`],
                    ['brief', 'Project Brief (14)'],
                    ['deliverables', `Deliverables (${deliverables.length})`],
                    ['questions', `Questions (${questions.length})`],
                    ['readiness', `Scope Shield & Readiness (${analysis.readiness.score})`],
                  ] as Array<[RightTab, string]>
                ).map(([tabKey, label]) => (
                  <button
                    key={tabKey}
                    type="button"
                    role="tab"
                    aria-selected={activeTab === tabKey}
                    onClick={() => setActiveTab(tabKey)}
                    className={`px-3 py-1.5 rounded-lg text-xs font-medium transition ${
                      activeTab === tabKey
                        ? 'bg-cyan-600 text-white shadow-sm'
                        : 'bg-slate-100 dark:bg-navy-950 text-slate-700 dark:text-slate-300 hover:bg-slate-200 dark:hover:bg-slate-800'
                    }`}
                  >
                    {label}
                  </button>
                ))}
              </div>

              {/* Active Tab Content */}
              {activeTab === 'requirements' && (
                <RequirementsTab
                  confirmed={analysis.confirmed_requirements}
                  unclear={analysis.unclear_requirements}
                  missing={analysis.missing_requirements}
                  contradictions={analysis.contradictions}
                  activeTarget={activeTarget}
                  onViewEvidence={handleViewEvidence}
                  onCopyText={copyToClipboard}
                />
              )}

              {activeTab === 'brief' && (
                <Suspense fallback={<div className="p-4 text-xs text-slate-500">Loading editor...</div>}>
                  <BriefEditorTab
                    sections={editedSections}
                    onChangeSection={(key, content, provenance) =>
                      setEditedSections((prev) =>
                        prev.map((s) => (s.key === key ? { ...s, content, provenance } : s))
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
                    onChangeQuestions={setQuestions}
                    onApplyClarifications={applyClarifications}
                    isApplying={isLoading}
                    onCopyQuestions={() =>
                      copyToClipboard('Client Questionnaire', buildQuestionnaireText(questions))
                    }
                  />
                </Suspense>
              )}

              {activeTab === 'readiness' && (
                <Suspense fallback={<div className="p-4 text-xs text-slate-500">Loading readiness & audit...</div>}>
                  <ScopeShieldReadinessTab
                    readiness={analysis.readiness}
                    scopeShield={scopeShield}
                    auditLog={analysis.verification_audit}
                    riskIndicators={analysis.risk_indicators}
                    onChangeScopeShield={setScopeShield}
                    onRecomputeWithThresholds={(t) => runAnalyze(analysis.ingested.raw_text, t)}
                  />
                </Suspense>
              )}
            </>
          )}
        </section>
      </main>
        </>
      )}

      <Suspense fallback={null}>
        <AboutModal open={aboutOpen} onClose={() => setAboutOpen(false)} />
      </Suspense>
    </div>
  );
}
