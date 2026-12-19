import React from 'react';
import {
  BarChart3,
  Bookmark,
  BrainCircuit,
  CheckSquare,
  Cpu,
  FileText,
  HelpCircle,
  History,
  Home,
  LayoutGrid,
  Mail,
  Settings,
  ShieldCheck,
  X,
} from 'lucide-react';

export type NavSection =
  | 'analyzer'
  | 'email'
  | 'intelligence'
  | 'brief'
  | 'deliverables'
  | 'questions'
  | 'scope_shield'
  | 'readiness';

interface AppSidebarProps {
  activeNav: NavSection;
  onSelectNav: (nav: NavSection) => void;
  emailConnected: boolean;
  savedCount: number;
  historyCount: number;
  inferenceMode: 'hosted_llm' | 'ollama' | 'deterministic_fallback' | string;
  modelName?: string;
  mobileOpen: boolean;
  onCloseMobile: () => void;
  onOpenSaved: () => void;
  onOpenHistory: () => void;
  onScrollToTemplates: () => void;
  onOpenSettings: () => void;
  onOpenAbout: () => void;
  onOpenLanding?: () => void;
}

export const AppSidebar: React.FC<AppSidebarProps> = ({
  activeNav,
  onSelectNav,
  emailConnected,
  savedCount,
  historyCount,
  inferenceMode,
  modelName,
  mobileOpen,
  onCloseMobile,
  onOpenSaved,
  onOpenHistory,
  onScrollToTemplates,
  onOpenSettings,
  onOpenAbout,
  onOpenLanding,
}) => {
  const navItems: Array<{ id: NavSection; label: string; icon: React.ReactNode; dot?: boolean }> = [
    { id: 'analyzer', label: 'Request Analyzer', icon: <Home className="w-4 h-4" /> },
    { id: 'email', label: 'Email Sync', icon: <Mail className="w-4 h-4" />, dot: emailConnected },
    { id: 'intelligence', label: 'Intelligence Center', icon: <BrainCircuit className="w-4 h-4" /> },
    { id: 'brief', label: 'Project Brief', icon: <FileText className="w-4 h-4" /> },
    { id: 'deliverables', label: 'Deliverables', icon: <CheckSquare className="w-4 h-4" /> },
    { id: 'questions', label: 'Questions', icon: <HelpCircle className="w-4 h-4" /> },
    { id: 'scope_shield', label: 'Scope Shield', icon: <ShieldCheck className="w-4 h-4" /> },
    { id: 'readiness', label: 'Readiness', icon: <BarChart3 className="w-4 h-4" /> },
  ];

  const handleNavClick = (id: NavSection) => {
    onSelectNav(id);
    onCloseMobile();
  };

  const sidebarBody = (
    <div className="sidebar-gradient text-slate-200 w-64 h-full flex flex-col justify-between border-r border-indigo-950/80 select-none">
      <div className="p-4 space-y-6 overflow-y-auto">
        {/* Brand Header */}
        <div className="flex items-center justify-between gap-2 px-1">
          <button
            type="button"
            onClick={() => {
              if (onOpenLanding) {
                onOpenLanding();
                onCloseMobile();
              } else {
                handleNavClick('analyzer');
              }
            }}
            title="Return to IntentLock Landing Page"
            className="flex items-center gap-3 text-left group"
          >
            <img
              src="/logo-mark.png"
              alt="IntentLock"
              className="w-10 h-10 rounded-xl object-cover border border-cyan-400/40 shadow-md shadow-indigo-950/60"
            />
            <div>
              <div className="text-base font-bold tracking-tight text-white leading-tight group-hover:text-cyan-300 transition">
                IntentLock
              </div>
              <div className="text-[11px] text-indigo-300/80 font-medium">by Team Asterisk</div>
            </div>
          </button>
          <button
            type="button"
            onClick={onCloseMobile}
            className="lg:hidden p-1.5 rounded-lg text-indigo-300 hover:bg-white/10"
            aria-label="Close sidebar"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* Primary Navigation */}
        <nav className="space-y-1">
          {navItems.map((item) => {
            const active = activeNav === item.id;
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => handleNavClick(item.id)}
                className={`w-full flex items-center justify-between px-3 py-2.5 rounded-xl text-[13px] font-medium transition ${
                  active
                    ? 'bg-gradient-to-r from-indigo-600 via-violet-600 to-purple-600 text-white shadow-lg shadow-indigo-950/50'
                    : 'text-indigo-200/80 hover:text-white hover:bg-white/8'
                }`}
              >
                <span className="flex items-center gap-2.5">
                  <span className={active ? 'text-white' : 'text-indigo-300/80'}>{item.icon}</span>
                  {item.label}
                </span>
                {item.dot && (
                  <span
                    className="w-2 h-2 rounded-full bg-emerald-400 shadow-[0_0_8px_rgba(52,211,153,0.9)]"
                    title="Email account connected"
                  />
                )}
              </button>
            );
          })}
        </nav>

        {/* WORKSPACE Group */}
        <div className="space-y-1.5 pt-2 border-t border-white/10">
          <div className="px-3 text-[10px] font-mono uppercase tracking-widest text-indigo-300/60">
            Workspace
          </div>
          <button
            type="button"
            onClick={() => {
              onOpenSaved();
              onCloseMobile();
            }}
            className="w-full flex items-center justify-between px-3 py-2 rounded-xl text-[13px] text-indigo-200/80 hover:text-white hover:bg-white/8 transition"
          >
            <span className="flex items-center gap-2.5">
              <Bookmark className="w-4 h-4 text-indigo-300/80" />
              Saved Requests
            </span>
            {savedCount > 0 && (
              <span className="text-[10px] font-mono px-1.5 py-0.5 rounded-full bg-indigo-500/30 text-indigo-200">
                {savedCount}
              </span>
            )}
          </button>
          <button
            type="button"
            onClick={() => {
              onOpenHistory();
              onCloseMobile();
            }}
            className="w-full flex items-center justify-between px-3 py-2 rounded-xl text-[13px] text-indigo-200/80 hover:text-white hover:bg-white/8 transition"
          >
            <span className="flex items-center gap-2.5">
              <History className="w-4 h-4 text-indigo-300/80" />
              History
            </span>
            {historyCount > 0 && (
              <span className="text-[10px] font-mono px-1.5 py-0.5 rounded-full bg-indigo-500/30 text-indigo-200">
                {historyCount}
              </span>
            )}
          </button>
          <button
            type="button"
            onClick={() => {
              onScrollToTemplates();
              onCloseMobile();
            }}
            className="w-full flex items-center gap-2.5 px-3 py-2 rounded-xl text-[13px] text-indigo-200/80 hover:text-white hover:bg-white/8 transition"
          >
            <LayoutGrid className="w-4 h-4 text-indigo-300/80" />
            Templates
          </button>
        </div>

        {/* SETTINGS Group */}
        <div className="space-y-1.5 pt-2 border-t border-white/10">
          <div className="px-3 text-[10px] font-mono uppercase tracking-widest text-indigo-300/60">
            Settings
          </div>
          <button
            type="button"
            onClick={() => {
              onOpenSettings();
              onCloseMobile();
            }}
            className="w-full flex items-center gap-2.5 px-3 py-2 rounded-xl text-[13px] text-indigo-200/80 hover:text-white hover:bg-white/8 transition"
          >
            <Settings className="w-4 h-4 text-indigo-300/80" />
            Settings
          </button>
        </div>
      </div>

      {/* Bottom Engine Card */}
      <div className="p-4">
        <button
          type="button"
          onClick={() => {
            onOpenAbout();
            onCloseMobile();
          }}
          className="w-full text-left rounded-2xl border border-indigo-400/25 bg-gradient-to-br from-indigo-900/60 via-violet-900/40 to-cyan-900/30 p-3 hover:border-cyan-400/50 transition"
        >
          <div className="flex items-center gap-2.5">
            <div className="w-9 h-9 rounded-xl bg-gradient-to-br from-cyan-400 to-violet-500 flex items-center justify-center text-white shadow-sm shrink-0">
              <Cpu className="w-4 h-4" />
            </div>
            <div className="min-w-0">
              <div className="text-xs font-semibold text-white leading-tight truncate">
                Requirement Intelligence
              </div>
              <div className="text-[10px] text-indigo-200/80 truncate mt-0.5">
                {inferenceMode === 'hosted_llm'
                  ? `Hosted AI (${modelName || 'remote'})`
                  : inferenceMode === 'ollama'
                  ? `Ollama (${modelName || 'local'})`
                  : 'Deterministic Fallback'}
              </div>
            </div>
          </div>
        </button>
      </div>
    </div>
  );

  return (
    <>
      {/* Desktop Sticky Sidebar */}
      <aside className="no-print hidden lg:block sticky top-0 h-screen shrink-0 z-30">
        {sidebarBody}
      </aside>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="no-print fixed inset-0 z-50 lg:hidden flex">
          <div className="fixed inset-0 bg-slate-950/60 backdrop-blur-sm" onClick={onCloseMobile} />
          <div className="relative z-10 h-full">{sidebarBody}</div>
        </div>
      )}
    </>
  );
};
