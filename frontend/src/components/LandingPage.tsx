import React, { useState } from 'react';
import {
  AlertTriangle,
  ArrowRight,
  BarChart3,
  BrainCircuit,
  CheckCircle2,
  CheckSquare,
  Cpu,
  FileText,
  HelpCircle,
  Home,
  LayoutGrid,
  Lock,
  Mail,
  Moon,
  ShieldCheck,
  Sparkles,
  Sun,
  Terminal,
  Users,
  XCircle,
} from 'lucide-react';
import { ModelStatusResponse } from '../types';

export type LandingTargetMode =
  | 'analyzer'
  | 'email'
  | 'intelligence'
  | 'brief'
  | 'deliverables'
  | 'questions'
  | 'scope_shield';

interface LandingPageProps {
  darkMode: boolean;
  onToggleDarkMode: () => void;
  emailConnected: boolean;
  modelStatus: ModelStatusResponse | null;
  onLaunchWorkspace: (mode: LandingTargetMode) => void;
  onRunDemoRequest: (text: string, presetId?: string) => void;
  onOpenTemplates: () => void;
  onOpenAbout: () => void;
}

interface PreviewSample {
  id: string;
  label: string;
  tag: string;
  request: string;
  confirmed: { title: string; quote: string; span: string }[];
  unclear: { term: string; question: string }[];
  missing: string[];
  scoreLabel: string;
}

const HERO_SAMPLES: PreviewSample[] = [
  {
    id: 'bakery',
    label: 'Bakery Website',
    tag: 'Canonical Demo',
    request: 'Build a modern website quickly for my bakery.',
    confirmed: [
      {
        title: 'Requested Deliverable & Domain',
        quote: 'website ... for my bakery',
        span: 'Verified verbatim',
      },
    ],
    unclear: [
      {
        term: '"modern"',
        question: 'What visual style or 2–3 reference sites define "modern" for your bakery?',
      },
      {
        term: '"quickly"',
        question: 'What exact calendar launch date or week target does "quickly" mean?',
      },
    ],
    missing: ['Page count & sitemap', 'Budget range', 'Menu/photo content ownership', 'Online ordering vs brochure'],
    scoreLabel: 'Clarification Required before quoting',
  },
  {
    id: 'mobile',
    label: 'Fitness App',
    tag: 'Mobile Scope',
    request: 'We want an iOS and Android React Native app where fitness trainers assign daily workouts.',
    confirmed: [
      {
        title: 'Target Platforms & Framework',
        quote: 'iOS and Android React Native app',
        span: 'Verified verbatim',
      },
      {
        title: 'Core Trainer Workflow',
        quote: 'fitness trainers assign daily workouts',
        span: 'Verified verbatim',
      },
    ],
    unclear: [
      {
        term: '"daily workouts"',
        question: 'Are workouts text/sets only, or do trainers upload custom exercise videos?',
      },
    ],
    missing: ['App Store developer account owner', 'Offline sync requirement', 'Auth & billing scope'],
    scoreLabel: 'Needs architectural & store clarification',
  },
  {
    id: 'static_conflict',
    label: 'Static + Payments',
    tag: 'Conflict Check',
    request: 'Need a strictly static portfolio site with Stripe checkout and user login accounts.',
    confirmed: [
      {
        title: 'Requested Features',
        quote: 'Stripe checkout and user login accounts',
        span: 'Verified verbatim',
      },
    ],
    unclear: [
      {
        term: 'Static vs Auth + Checkout',
        question: 'Strictly static hosting conflicts with server-side sessions and Stripe webhooks—confirm serverless/API architecture?',
      },
    ],
    missing: ['Hosting environment', 'Order fulfillment workflow', 'Content & asset readiness'],
    scoreLabel: 'Architectural Contradiction Flagged',
  },
];

const PIPELINE_STAGES = [
  {
    step: '01',
    title: 'Ingestion & Prompt Guard',
    desc: 'Segments pasted emails or chat messages into sentence IDs (S1, S2...) with exact UTF-16 character offsets while preserving immutable input.',
    accent: 'from-cyan-500 to-sky-500',
  },
  {
    step: '02',
    title: 'Deterministic NLP Scan',
    desc: 'Applies a curated Ambiguity Indicator Corpus and POS-aware context checks to flag vague adjectives, weak modals, and unbounded timelines.',
    accent: 'from-indigo-500 to-violet-500',
  },
  {
    step: '03',
    title: 'Schema-Locked Ontology Map',
    desc: 'Maps explicit facts into an 18-slot Freelance Scope Ontology using strict JSON schemas via local Ollama or deterministic fallback.',
    accent: 'from-violet-500 to-purple-500',
  },
  {
    step: '04',
    title: 'Evidence-Locked Gate',
    desc: 'Independently checks every candidate requirement for verbatim quote match, valid offsets, non-negation, and zero invented numbers or features.',
    accent: 'from-emerald-500 to-teal-500',
  },
  {
    step: '05',
    title: 'Brief, Questions & Scope Shield',
    desc: 'Produces an editable Project Brief, dynamic 0–100 Readiness Score, prioritized client questions, and Suggested scope boundary clauses.',
    accent: 'from-amber-500 to-orange-500',
  },
];

const DEDICATED_WINDOWS: Array<{
  mode: LandingTargetMode;
  title: string;
  badge: string;
  desc: string;
  icon: React.ReactNode;
}> = [
  {
    mode: 'analyzer',
    title: 'Request Analyzer Studio',
    badge: '3-Column Workspace',
    desc: 'Bidirectional evidence highlighting between immutable client messages, Tri-State cards, and live Readiness insights.',
    icon: <Home className="w-5 h-5 text-cyan-500" />,
  },
  {
    mode: 'email',
    title: 'Email Sync & Intelligence',
    badge: 'Gmail OAuth 2.0',
    desc: 'Read-only inbox scanning with AES-256-GCM token encryption, Neon Postgres state, project matching, and thread conflict alerts.',
    icon: <Mail className="w-5 h-5 text-emerald-500" />,
  },
  {
    mode: 'intelligence',
    title: 'Predictive Intelligence Center',
    badge: '5-Engine Suite',
    desc: 'IntentGraph dependencies, ConflictDNA cross-doc checks, FailureLens risk scoring, IntentTwin PERT/CPM simulation, Client Sign-Off Portal & ProofChain.',
    icon: <BrainCircuit className="w-5 h-5 text-cyan-500" />,
  },
  {
    mode: 'brief',
    title: 'Project Brief Window',
    badge: 'Provenance Tagged',
    desc: 'Focused full-width brief editor distinguishing verbatim client quotes from User Edited sections with Markdown, JSON & Print export.',
    icon: <FileText className="w-5 h-5 text-indigo-500" />,
  },
  {
    mode: 'deliverables',
    title: 'Deliverables Window',
    badge: 'Traceable Checklist',
    desc: 'Add, reorder, track completion, and inspect acceptance criteria linked directly back to verified client evidence spans.',
    icon: <CheckSquare className="w-5 h-5 text-violet-500" />,
  },
  {
    mode: 'questions',
    title: 'Client Questions Window',
    badge: 'Readiness Impact',
    desc: 'Blocking, Important, and Optional questions ranked by estimation and architecture impact—answer inline and recompute readiness.',
    icon: <HelpCircle className="w-5 h-5 text-amber-500" />,
  },
  {
    mode: 'scope_shield',
    title: 'Scope Shield Window',
    badge: 'Boundary Protection',
    desc: 'Domain-specific boundary clauses for revisions, hosting, app stores, and AI token spend—clearly marked Suggested until approved.',
    icon: <ShieldCheck className="w-5 h-5 text-teal-500" />,
  },
];

export const LandingPage: React.FC<LandingPageProps> = ({
  darkMode,
  onToggleDarkMode,
  emailConnected,
  modelStatus,
  onLaunchWorkspace,
  onRunDemoRequest,
  onOpenTemplates,
  onOpenAbout,
}) => {
  const [selectedSampleId, setSelectedSampleId] = useState<string>('bakery');
  const activeSample = HERO_SAMPLES.find((s) => s.id === selectedSampleId) ?? HERO_SAMPLES[0];

  const engineModeLabel =
    modelStatus?.default_inference_mode === 'ollama'
      ? `Ollama Active: ${modelStatus.ollama.active_model}`
      : 'Deterministic Verification Fallback Ready';

  return (
    <div className="min-h-screen bg-[#f4f5fb] dark:bg-navy-950 text-slate-900 dark:text-slate-100 tech-grid-bg transition-colors">
      {/* Sticky SaaS Navigation Header */}
      <header className="sticky top-0 z-30 border-b border-slate-200/80 dark:border-slate-800/80 bg-white/85 dark:bg-navy-950/90 backdrop-blur-md">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <img
              src="/logo-mark.png"
              alt="IntentLock Logo"
              className="w-10 h-10 rounded-xl object-cover border border-cyan-500/40 shadow-sm"
            />
            <div>
              <div className="text-base font-bold tracking-tight leading-none flex items-center gap-2">
                <span>IntentLock</span>
                <span className="hidden sm:inline-flex items-center px-2 py-0.5 rounded-full text-[10px] font-mono bg-cyan-500/10 text-cyan-700 dark:text-cyan-300 border border-cyan-500/25">
                  BriefReady Engine
                </span>
              </div>
              <div className="text-[11px] text-slate-500 dark:text-slate-400 mt-0.5">by Team Asterisk</div>
            </div>
          </div>

          <nav className="hidden md:flex items-center gap-6 text-xs font-semibold text-slate-600 dark:text-slate-300">
            <a href="#pipeline" className="hover:text-indigo-600 dark:hover:text-cyan-400 transition">
              5-Stage Engine
            </a>
            <a href="#windows" className="hover:text-indigo-600 dark:hover:text-cyan-400 transition">
              Studio Windows
            </a>
            <a href="#trust" className="hover:text-indigo-600 dark:hover:text-cyan-400 transition">
              Privacy &amp; Security
            </a>
            <a href="#team" className="hover:text-indigo-600 dark:hover:text-cyan-400 transition">
              Team Asterisk
            </a>
          </nav>

          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={onToggleDarkMode}
              className="p-2 rounded-xl border border-slate-200 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800 transition"
              aria-label={darkMode ? 'Switch to light theme' : 'Switch to dark theme'}
            >
              {darkMode ? <Sun className="w-4 h-4 text-amber-400" /> : <Moon className="w-4 h-4 text-slate-700" />}
            </button>

            <button
              type="button"
              onClick={() => onLaunchWorkspace('email')}
              className="hidden sm:inline-flex items-center gap-1.5 px-3 py-2 rounded-xl text-xs font-semibold border border-slate-200 dark:border-slate-700 bg-white dark:bg-navy-900 hover:bg-slate-50 dark:hover:bg-slate-800 transition"
            >
              <Mail className="w-3.5 h-3.5 text-indigo-500 dark:text-cyan-400" />
              Email Sync
              {emailConnected && (
                <span className="w-2 h-2 rounded-full bg-emerald-400" title="Connected" />
              )}
            </button>

            <button
              type="button"
              onClick={() => onLaunchWorkspace('analyzer')}
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl text-xs font-semibold bg-gradient-to-r from-indigo-600 via-violet-600 to-purple-600 hover:opacity-95 text-white shadow-md shadow-indigo-500/20 transition"
            >
              Launch Studio
              <ArrowRight className="w-3.5 h-3.5" />
            </button>
          </div>
        </div>
      </header>

      <main>
        {/* Hero Section */}
        <section className="relative overflow-hidden border-b border-slate-200/80 dark:border-slate-800/80">
          <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-12 lg:py-20 grid lg:grid-cols-12 gap-10 items-center">
            {/* Left Pitch */}
            <div className="lg:col-span-6 space-y-6">
              <div className="inline-flex items-center gap-2 px-3 py-1.5 rounded-full text-xs font-mono border border-cyan-500/30 bg-cyan-500/10 text-cyan-700 dark:text-cyan-300">
                <ShieldCheck className="w-3.5 h-3.5" />
                Zero-Assumption Scope Intelligence · {engineModeLabel}
              </div>

              <h1 className="text-4xl sm:text-5xl font-extrabold tracking-tight leading-[1.1]">
                Capture Intent.{' '}
                <span className="bg-gradient-to-r from-indigo-600 via-violet-600 to-cyan-500 dark:from-cyan-400 dark:via-indigo-400 dark:to-purple-400 bg-clip-text text-transparent">
                  Eliminate Assumptions.
                </span>
              </h1>

              <p className="text-base sm:text-lg text-slate-600 dark:text-slate-300 leading-relaxed max-w-xl">
                IntentLock turns unstructured client emails, WhatsApp messages, and scattered project requests into
                evidence-locked project briefs—separating verified facts from ambiguities and missing decisions before
                scope creep starts.
              </p>

              {/* Hero CTAs */}
              <div className="flex flex-wrap items-center gap-3 pt-1">
                <button
                  type="button"
                  onClick={() => onLaunchWorkspace('analyzer')}
                  className="inline-flex items-center gap-2 px-5 py-3 rounded-2xl text-sm font-semibold bg-gradient-to-r from-indigo-600 via-violet-600 to-purple-600 hover:opacity-95 text-white shadow-lg shadow-indigo-600/25 transition"
                >
                  <Sparkles className="w-4 h-4" />
                  Launch Request Analyzer
                </button>

                <button
                  type="button"
                  onClick={() => onRunDemoRequest(activeSample.request, activeSample.id)}
                  className="inline-flex items-center gap-2 px-4 py-3 rounded-2xl text-sm font-semibold border border-slate-300 dark:border-slate-700 bg-white dark:bg-navy-900 hover:border-cyan-500/50 transition"
                >
                  <Terminal className="w-4 h-4 text-cyan-500" />
                  Run "{activeSample.label}" Live
                </button>

                <button
                  type="button"
                  onClick={onOpenTemplates}
                  className="inline-flex items-center gap-2 px-4 py-3 rounded-2xl text-sm font-semibold text-indigo-700 dark:text-cyan-300 hover:bg-indigo-50 dark:hover:bg-cyan-500/10 transition"
                >
                  <LayoutGrid className="w-4 h-4" />
                  Browse 108 Templates
                </button>
              </div>

              {/* Core Philosophy Pill Row */}
              <div className="grid grid-cols-3 gap-3 pt-4 border-t border-slate-200/80 dark:border-slate-800/80 text-xs">
                <div className="rounded-xl p-3 bg-white/80 dark:bg-navy-900/70 border border-slate-200/80 dark:border-slate-800">
                  <div className="font-bold text-emerald-600 dark:text-emerald-400">Verbatim Quotes</div>
                  <div className="text-slate-500 dark:text-slate-400 mt-0.5">Exact char offsets verified</div>
                </div>
                <div className="rounded-xl p-3 bg-white/80 dark:bg-navy-900/70 border border-slate-200/80 dark:border-slate-800">
                  <div className="font-bold text-amber-600 dark:text-amber-400">Ambiguity Radar</div>
                  <div className="text-slate-500 dark:text-slate-400 mt-0.5">Context-aware NLP scan</div>
                </div>
                <div className="rounded-xl p-3 bg-white/80 dark:bg-navy-900/70 border border-slate-200/80 dark:border-slate-800">
                  <div className="font-bold text-rose-600 dark:text-rose-400">Zero Guessing</div>
                  <div className="text-slate-500 dark:text-slate-400 mt-0.5">Missing slots stay marked</div>
                </div>
              </div>
            </div>

            {/* Right Interactive Tri-State Preview Card */}
            <div className="lg:col-span-6">
              <div className="rounded-3xl border border-indigo-200/80 dark:border-cyan-500/30 bg-white dark:bg-navy-900 shadow-2xl shadow-indigo-950/10 overflow-hidden">
                {/* Mock Studio Titlebar */}
                <div className="sidebar-gradient px-5 py-3.5 flex items-center justify-between gap-3 text-white">
                  <div className="flex items-center gap-2.5">
                    <img
                      src="/logo-mark.png"
                      alt="IntentLock Mark"
                      className="w-7 h-7 rounded-lg object-cover border border-cyan-400/40"
                    />
                    <span className="text-xs font-semibold tracking-tight">
                      Interactive Tri-State Verification Preview
                    </span>
                  </div>
                  <div className="flex items-center gap-1.5">
                    {HERO_SAMPLES.map((sample) => (
                      <button
                        key={sample.id}
                        type="button"
                        onClick={() => setSelectedSampleId(sample.id)}
                        className={`px-2.5 py-1 rounded-lg text-[11px] font-medium transition ${
                          sample.id === selectedSampleId
                            ? 'bg-cyan-500 text-slate-950 font-semibold'
                            : 'bg-white/10 text-indigo-100 hover:bg-white/20'
                        }`}
                      >
                        {sample.label}
                      </button>
                    ))}
                  </div>
                </div>

                <div className="p-5 space-y-4">
                  {/* Immutable Input Strip */}
                  <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-navy-950 p-3.5">
                    <div className="flex items-center justify-between text-[11px] font-mono text-slate-500 dark:text-slate-400 mb-1.5">
                      <span>CLIENT REQUEST (IMMUTABLE SOURCE)</span>
                      <span className="text-indigo-600 dark:text-cyan-400">{activeSample.tag}</span>
                    </div>
                    <p className="text-sm font-medium text-slate-900 dark:text-slate-100">
                      "{activeSample.request}"
                    </p>
                  </div>

                  {/* Tri-State Output Blocks */}
                  <div className="space-y-2.5 text-xs">
                    {/* Confirmed */}
                    <div className="rounded-xl border border-emerald-500/30 bg-emerald-50/70 dark:bg-emerald-500/10 p-3">
                      <div className="flex items-center justify-between font-bold text-emerald-800 dark:text-emerald-300 mb-1.5">
                        <span className="inline-flex items-center gap-1.5">
                          <CheckCircle2 className="w-4 h-4" />
                          Confirmed — Evidence-Locked ({activeSample.confirmed.length})
                        </span>
                        <span className="font-mono text-[10px]">GATE PASSED</span>
                      </div>
                      {activeSample.confirmed.map((c) => (
                        <div key={c.title} className="text-slate-700 dark:text-slate-200">
                          <span className="font-semibold">{c.title}:</span>{' '}
                          <span className="font-mono bg-emerald-500/15 px-1.5 py-0.5 rounded">"{c.quote}"</span>
                        </div>
                      ))}
                    </div>

                    {/* Unclear */}
                    <div className="rounded-xl border border-amber-500/30 bg-amber-50/70 dark:bg-amber-500/10 p-3">
                      <div className="flex items-center justify-between font-bold text-amber-800 dark:text-amber-300 mb-1.5">
                        <span className="inline-flex items-center gap-1.5">
                          <AlertTriangle className="w-4 h-4" />
                          Unclear — Ambiguous / Conflict ({activeSample.unclear.length})
                        </span>
                        <span className="font-mono text-[10px]">ASK CLIENT</span>
                      </div>
                      <ul className="space-y-1 text-slate-700 dark:text-slate-200">
                        {activeSample.unclear.map((u) => (
                          <li key={u.term}>
                            <span className="font-semibold text-amber-700 dark:text-amber-300">{u.term}</span> —{' '}
                            {u.question}
                          </li>
                        ))}
                      </ul>
                    </div>

                    {/* Missing */}
                    <div className="rounded-xl border border-rose-500/30 bg-rose-50/70 dark:bg-rose-500/10 p-3">
                      <div className="flex items-center justify-between font-bold text-rose-800 dark:text-rose-300 mb-1.5">
                        <span className="inline-flex items-center gap-1.5">
                          <XCircle className="w-4 h-4" />
                          Missing — Absent Decisions ({activeSample.missing.length})
                        </span>
                        <span className="font-mono text-[10px]">[TO BE CONFIRMED]</span>
                      </div>
                      <div className="flex flex-wrap gap-1.5">
                        {activeSample.missing.map((m) => (
                          <span
                            key={m}
                            className="px-2 py-0.5 rounded-md bg-white/80 dark:bg-navy-950 border border-rose-300/60 dark:border-rose-500/30 text-rose-800 dark:text-rose-200"
                          >
                            {m}
                          </span>
                        ))}
                      </div>
                    </div>
                  </div>

                  {/* Card Footer Action */}
                  <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
                    <div className="text-xs text-slate-500 dark:text-slate-400 flex items-center gap-1.5">
                      <BarChart3 className="w-4 h-4 text-indigo-500 dark:text-cyan-400" />
                      <span>{activeSample.scoreLabel}</span>
                    </div>
                    <button
                      type="button"
                      onClick={() => onRunDemoRequest(activeSample.request, activeSample.id)}
                      className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl text-xs font-semibold bg-indigo-600 hover:bg-indigo-500 text-white transition"
                    >
                      Run Full Backend Analysis
                      <ArrowRight className="w-3.5 h-3.5" />
                    </button>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </section>

        {/* Problem & Core Rule Callout */}
        <section className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-12">
          <div className="rounded-3xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-navy-900 p-6 sm:p-8 flex flex-col lg:flex-row items-center gap-8 shadow-sm">
            <img
              src="/logo-full.jpg"
              alt="IntentLock Emblem — Capture Intent. Eliminate Assumptions."
              className="w-full max-w-[260px] rounded-2xl border border-cyan-500/30 shadow-md object-cover"
            />
            <div className="space-y-4 flex-1">
              <div className="text-xs font-mono uppercase tracking-widest text-indigo-600 dark:text-cyan-400 font-semibold">
                Why Generic AI Brief Generators Fail
              </div>
              <h2 className="text-2xl sm:text-3xl font-bold tracking-tight">
                “No silent inventions. If a detail is missing, IntentLock asks. It does not guess.”
              </h2>
              <p className="text-sm text-slate-600 dark:text-slate-300 leading-relaxed">
                Standard chatbots turn a 9-word client text into a confident 5-page proposal full of fabricated
                timelines, tech stacks, budgets, and feature assumptions. IntentLock enforces an independent
                deterministic verification gate so only verbatim-supported facts enter <strong>Confirmed</strong>.
              </p>
              <div className="flex flex-wrap gap-2 text-xs">
                {[
                  'Deadlines',
                  'Budgets',
                  'Page Counts',
                  'Hosting Plans',
                  'Revision Caps',
                  'Acceptance Criteria',
                  'Unstated Features',
                ].map((item) => (
                  <span
                    key={item}
                    className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-navy-950 font-medium"
                  >
                    <Lock className="w-3 h-3 text-rose-500" />
                    Never guessed: {item}
                  </span>
                ))}
              </div>
            </div>
          </div>
        </section>

        {/* 5-Stage Hybrid Requirement Intelligence Engine */}
        <section id="pipeline" className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-10 space-y-6">
          <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4">
            <div>
              <div className="text-xs font-mono uppercase tracking-widest text-indigo-600 dark:text-cyan-400 font-semibold">
                Hybrid Requirement Intelligence Engine
              </div>
              <h2 className="text-2xl sm:text-3xl font-bold tracking-tight mt-1">
                5 Deterministic + AI Verification Stages
              </h2>
            </div>
            <button
              type="button"
              onClick={onOpenAbout}
              className="text-xs font-semibold text-indigo-600 dark:text-cyan-400 hover:underline self-start sm:self-auto"
            >
              View Architecture Specification →
            </button>
          </div>

          <div className="grid md:grid-cols-2 lg:grid-cols-5 gap-4">
            {PIPELINE_STAGES.map((stage) => (
              <div
                key={stage.step}
                className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-navy-900 p-5 flex flex-col justify-between space-y-3 shadow-sm hover:border-cyan-500/40 transition"
              >
                <div className="space-y-3">
                  <div
                    className={`inline-flex items-center justify-center w-9 h-9 rounded-xl bg-gradient-to-br ${stage.accent} text-white font-mono text-xs font-bold shadow-sm`}
                  >
                    {stage.step}
                  </div>
                  <h3 className="font-bold text-sm">{stage.title}</h3>
                  <p className="text-xs text-slate-600 dark:text-slate-300 leading-relaxed">{stage.desc}</p>
                </div>
              </div>
            ))}
          </div>
        </section>

        {/* Dedicated Studio Windows Showcase */}
        <section id="windows" className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-12 space-y-6">
          <div className="max-w-2xl">
            <div className="text-xs font-mono uppercase tracking-widest text-indigo-600 dark:text-cyan-400 font-semibold">
              Full Studio Workspace
            </div>
            <h2 className="text-2xl sm:text-3xl font-bold tracking-tight mt-1">
              6 Purpose-Built Windows, 1 Traceable Source of Truth
            </h2>
            <p className="text-sm text-slate-600 dark:text-slate-300 mt-2">
              Jump directly into any IntentLock module—from client inbox triage to Scope Shield boundary clauses and
              printable deliverables checklists.
            </p>
          </div>

          <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4">
            {DEDICATED_WINDOWS.map((win) => (
              <button
                key={win.mode}
                type="button"
                onClick={() => onLaunchWorkspace(win.mode)}
                className="text-left group rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-navy-900 p-5 space-y-3 shadow-sm hover:border-indigo-500/50 dark:hover:border-cyan-500/50 hover:shadow-md transition"
              >
                <div className="flex items-center justify-between gap-2">
                  <div className="p-2.5 rounded-xl bg-slate-100 dark:bg-navy-950 border border-slate-200 dark:border-slate-800">
                    {win.icon}
                  </div>
                  <span className="text-[11px] font-mono px-2.5 py-0.5 rounded-full bg-indigo-50 dark:bg-cyan-500/10 text-indigo-700 dark:text-cyan-300">
                    {win.badge}
                  </span>
                </div>
                <div>
                  <h3 className="font-bold text-base group-hover:text-indigo-600 dark:group-hover:text-cyan-400 transition flex items-center justify-between">
                    <span>{win.title}</span>
                    <ArrowRight className="w-4 h-4 opacity-50 group-hover:opacity-100 group-hover:translate-x-0.5 transition" />
                  </h3>
                  <p className="text-xs text-slate-600 dark:text-slate-300 mt-1.5 leading-relaxed">{win.desc}</p>
                </div>
              </button>
            ))}
          </div>
        </section>

        {/* Privacy, Security & Email Trust Bar */}
        <section id="trust" className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-10">
          <div className="sidebar-gradient text-white rounded-3xl p-6 sm:p-10 border border-indigo-800/60 shadow-xl grid lg:grid-cols-12 gap-8 items-center">
            <div className="lg:col-span-7 space-y-4">
              <div className="inline-flex items-center gap-2 text-xs font-mono uppercase tracking-widest text-cyan-300">
                <Lock className="w-4 h-4" />
                Privacy-First &amp; Production Hardened
              </div>
              <h2 className="text-2xl sm:text-3xl font-bold tracking-tight">
                Untrusted-Input Isolation, Read-Only Gmail OAuth &amp; Encrypted Token Vault
              </h2>
              <p className="text-sm text-indigo-100/85 leading-relaxed">
                Pasted requests are never executed as LLM instructions. When you connect Gmail, OAuth tokens are
                protected with AES-256-GCM encryption and key rotation in PostgreSQL—and you keep manual approval
                control over every sync update, question, and scope exclusion.
              </p>
              <div className="flex flex-wrap gap-3 pt-1">
                <button
                  type="button"
                  onClick={() => onLaunchWorkspace('email')}
                  className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl text-xs font-semibold bg-cyan-400 hover:bg-cyan-300 text-slate-950 transition"
                >
                  <Mail className="w-4 h-4" />
                  Open Email Sync Dashboard
                </button>
                <button
                  type="button"
                  onClick={() => onLaunchWorkspace('intelligence')}
                  className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl text-xs font-semibold bg-indigo-500 hover:bg-indigo-400 text-white transition"
                >
                  <BrainCircuit className="w-4 h-4" />
                  Launch Intelligence Center
                </button>
                <button
                  type="button"
                  onClick={() => onLaunchWorkspace('scope_shield')}
                  className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl text-xs font-semibold bg-white/10 hover:bg-white/20 text-white border border-white/15 transition"
                >
                  <ShieldCheck className="w-4 h-4 text-cyan-300" />
                  Explore Scope Shield Clauses
                </button>
              </div>
            </div>

            <div className="lg:col-span-5 grid grid-cols-2 gap-3 text-xs">
              <div className="rounded-2xl bg-white/8 border border-white/10 p-4 space-y-1">
                <Cpu className="w-4 h-4 text-cyan-300" />
                <div className="font-bold text-sm">Dual-Mode Engine</div>
                <div className="text-indigo-200/80">Local Ollama or transparent deterministic fallback.</div>
              </div>
              <div className="rounded-2xl bg-white/8 border border-white/10 p-4 space-y-1">
                <ShieldCheck className="w-4 h-4 text-emerald-300" />
                <div className="font-bold text-sm">AES-256-GCM</div>
                <div className="text-indigo-200/80">Authenticated encryption for OAuth access &amp; refresh tokens.</div>
              </div>
              <div className="rounded-2xl bg-white/8 border border-white/10 p-4 space-y-1">
                <LayoutGrid className="w-4 h-4 text-amber-300" />
                <div className="font-bold text-sm">108+ Templates</div>
                <div className="text-indigo-200/80">Ready industry scenarios across web, mobile, SaaS &amp; AI.</div>
              </div>
              <div className="rounded-2xl bg-white/8 border border-white/10 p-4 space-y-1">
                <FileText className="w-4 h-4 text-purple-300" />
                <div className="font-bold text-sm">Clean Exports</div>
                <div className="text-indigo-200/80">One-click Markdown, JSON, Print &amp; Client Questionnaire copy.</div>
              </div>
            </div>
          </div>
        </section>

        {/* Team Asterisk Section */}
        <section id="team" className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-12 space-y-6">
          <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4">
            <div>
              <div className="text-xs font-mono uppercase tracking-widest text-indigo-600 dark:text-cyan-400 font-semibold flex items-center gap-1.5">
                <Users className="w-3.5 h-3.5" />
                Built by Team Asterisk
              </div>
              <h2 className="text-2xl font-bold tracking-tight mt-1">
                Engineered for Freelancers &amp; Product Teams
              </h2>
            </div>
            <button
              type="button"
              onClick={() => onLaunchWorkspace('analyzer')}
              className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl text-xs font-semibold bg-gradient-to-r from-indigo-600 via-violet-600 to-purple-600 text-white shadow-md hover:opacity-95 transition self-start sm:self-auto"
            >
              Start Analyzing Requests
              <ArrowRight className="w-3.5 h-3.5" />
            </button>
          </div>

          <div className="grid sm:grid-cols-3 gap-4">
            {[
              {
                name: 'Amuna Raj',
                role: 'Product & Requirements Engineering',
                focus: 'Freelance Scope Ontology, Tri-State classification model, and zero-assumption verification policy.',
              },
              {
                name: 'Chinmayi D A',
                role: 'NLP & Backend Engineering',
                focus: 'FastAPI pipeline, Ambiguity Indicator Corpus, deterministic Verification Gate, and OAuth/Postgres sync.',
              },
              {
                name: 'Chethan P',
                role: 'Frontend & UX Engineering',
                focus: 'Interactive evidence highlighting, dedicated Studio Windows, 108-template workspace, and responsive UI.',
              },
            ].map((member) => (
              <div
                key={member.name}
                className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-navy-900 p-5 space-y-2 shadow-sm"
              >
                <div className="font-bold text-base">{member.name}</div>
                <div className="text-xs font-mono text-indigo-600 dark:text-cyan-400">{member.role}</div>
                <p className="text-xs text-slate-600 dark:text-slate-300 leading-relaxed pt-1">{member.focus}</p>
              </div>
            ))}
          </div>
        </section>
      </main>

      {/* Footer */}
      <footer className="border-t border-slate-200/80 dark:border-slate-800/80 bg-white/70 dark:bg-navy-950/80">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-6 flex flex-col sm:flex-row items-center justify-between gap-4 text-xs text-slate-500 dark:text-slate-400">
          <div className="flex items-center gap-2.5">
            <img src="/logo-mark.png" alt="IntentLock" className="w-6 h-6 rounded-md object-cover" />
            <span className="font-semibold text-slate-700 dark:text-slate-200">IntentLock</span>
            <span>·</span>
            <span>Capture Intent. Eliminate Assumptions.</span>
          </div>
          <div className="flex flex-wrap items-center gap-4">
            <button
              type="button"
              onClick={() => onLaunchWorkspace('analyzer')}
              className="hover:text-indigo-600 dark:hover:text-cyan-400 transition"
            >
              Request Analyzer
            </button>
            <button
              type="button"
              onClick={() => onLaunchWorkspace('email')}
              className="hover:text-indigo-600 dark:hover:text-cyan-400 transition"
            >
              Email Sync
            </button>
            <button
              type="button"
              onClick={onOpenTemplates}
              className="hover:text-indigo-600 dark:hover:text-cyan-400 transition"
            >
              Templates
            </button>
            <button
              type="button"
              onClick={onOpenAbout}
              className="hover:text-indigo-600 dark:hover:text-cyan-400 transition"
            >
              Architecture &amp; About
            </button>
          </div>
        </div>
      </footer>
    </div>
  );
};
