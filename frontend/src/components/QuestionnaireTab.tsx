import React from 'react';
import { Copy, Eraser, MessageSquareText, RefreshCw, Send, Sparkles } from 'lucide-react';
import { ClarificationQuestion, EmailSourceContext, QuestionPriority } from '../types';

const DEMO_ANSWERS_BY_SLOT: Record<string, string> = {
  timeline: 'Target launch by June 15, 2026 (6 weeks from kickoff).',
  budget: 'Fixed budget range is $3,500 USD.',
  functional_requirements: 'Core pages: Home, Menu/Services, About, Gallery, and Contact inquiry form.',
  deliverables: 'Responsive web app plus staging preview and source handover.',
  content_ownership: 'Client will supply all brand copy, logo files, and high-res photos before UI freeze.',
  design_expectations: 'Clean editorial layout with warm typography and mobile-first navigation.',
  target_audience: 'Local retail customers browsing on iOS/Android mobile browsers.',
  integrations: 'Email inquiry notifications + Google Maps embed; no online payments in Phase 1.',
  hosting: 'Deploy on client Vercel account with custom domain DNS.',
  security: 'HTTPS enforced, basic contact form rate-limiting, no customer PII stored.',
  accessibility: 'Meet WCAG 2.1 AA color contrast and keyboard focus standards.',
  maintenance: 'Includes 14-day post-launch bugfix warranty; ongoing updates billed separately.',
  revision_limits: 'Up to 2 structured design revision rounds prior to build sign-off.',
  acceptance_criteria: 'Client signs off on staging site across desktop Chrome and mobile Safari.',
  definition_of_done: 'Production URL live, mobile tested, and repository/credentials transferred.',
  project_objective: 'Attract local customers and capture pre-order/booking inquiries online.',
};

interface Props {
  questions: ClarificationQuestion[];
  searchQuery?: string;
  emailContext?: EmailSourceContext | null;
  onChangeQuestions: (questions: ClarificationQuestion[]) => void;
  onApplyClarifications: () => void;
  isApplying: boolean;
  onCopyQuestions: () => void;
  onOpenSendModal?: () => void;
}

const GROUPS: Array<{ key: QuestionPriority; title: string; badgeCls: string }> = [
  {
    key: 'blocking',
    title: 'Blocking Questions (Must confirm before quoting)',
    badgeCls: 'bg-red-500/15 text-red-700 dark:text-red-300 border-red-500/30',
  },
  {
    key: 'important',
    title: 'Important Clarifications',
    badgeCls: 'bg-amber-500/15 text-amber-800 dark:text-amber-300 border-amber-500/30',
  },
  {
    key: 'optional',
    title: 'Optional Clarifications',
    badgeCls: 'bg-cyan-500/15 text-cyan-700 dark:text-cyan-300 border-cyan-500/30',
  },
];

export const QuestionnaireTab: React.FC<Props> = ({
  questions,
  searchQuery = '',
  emailContext,
  onChangeQuestions,
  onApplyClarifications,
  isApplying,
  onCopyQuestions,
  onOpenSendModal,
}) => {
  const qLower = searchQuery.trim().toLowerCase();
  const updateQ = (id: string, patch: Partial<ClarificationQuestion>) => {
    onChangeQuestions(questions.map((q) => (q.id === id ? { ...q, ...patch } : q)));
  };

  const answeredCount = questions.filter((q) => q.answer && q.answer.trim().length > 0).length;

  const fillDemoClientReplies = () => {
    onChangeQuestions(
      questions.map((q) => {
        if (q.answer && q.answer.trim().length > 0) return q;
        const slot = (q.linked_slot || '').toLowerCase();
        const qText = q.question.toLowerCase();
        let reply = DEMO_ANSWERS_BY_SLOT[slot];
        if (!reply) {
          if (qText.includes('date') || qText.includes('quick') || qText.includes('launch') || qText.includes('timeline')) {
            reply = DEMO_ANSWERS_BY_SLOT.timeline;
          } else if (qText.includes('budget') || qText.includes('cost') || qText.includes('price')) {
            reply = DEMO_ANSWERS_BY_SLOT.budget;
          } else if (qText.includes('style') || qText.includes('modern') || qText.includes('design')) {
            reply = DEMO_ANSWERS_BY_SLOT.design_expectations;
          } else if (qText.includes('copy') || qText.includes('photo') || qText.includes('content')) {
            reply = DEMO_ANSWERS_BY_SLOT.content_ownership;
          } else if (qText.includes('page') || qText.includes('feature') || qText.includes('order')) {
            reply = DEMO_ANSWERS_BY_SLOT.functional_requirements;
          } else {
            reply = 'Confirmed for Phase 1 scope — client approved during clarification review.';
          }
        }
        return { ...q, answer: reply };
      })
    );
  };

  const clearAllReplies = () => {
    onChangeQuestions(questions.map((q) => ({ ...q, answer: '' })));
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h3 className="text-sm font-semibold flex items-center gap-1.5">
            <MessageSquareText className="w-4 h-4 text-cyan-500" />
            Prioritized Client Questionnaire ({questions.length})
          </h3>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Enter client replies below and recalculate readiness while keeping original request text immutable.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            disabled={questions.length === 0}
            onClick={fillDemoClientReplies}
            title="Populate sample editable client replies for live demo testing"
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium border border-indigo-300 dark:border-indigo-500/40 bg-indigo-50/70 dark:bg-indigo-500/10 text-indigo-700 dark:text-indigo-300 hover:bg-indigo-100 dark:hover:bg-indigo-500/20 disabled:opacity-40 transition"
          >
            <Sparkles className="w-3.5 h-3.5" />
            Simulate Client Reply
          </button>
          {answeredCount > 0 && (
            <button
              type="button"
              onClick={clearAllReplies}
              className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg text-xs font-medium border border-slate-300 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800 transition"
              title="Clear recorded replies"
            >
              <Eraser className="w-3.5 h-3.5" />
              Clear
            </button>
          )}
          {onOpenSendModal && (
            <button
              type="button"
              disabled={questions.length === 0}
              onClick={onOpenSendModal}
              className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg text-xs font-semibold bg-gradient-to-r from-indigo-600 via-violet-600 to-cyan-600 hover:opacity-95 disabled:opacity-40 text-white shadow-sm transition"
              title={
                emailContext?.sender_email
                  ? `Email clarification questions directly to ${emailContext.sender_email}`
                  : 'Send clarification questions from your connected developer mailbox to client email'
              }
            >
              <Send className="w-3.5 h-3.5" />
              {emailContext?.sender_email ? `Send to ${emailContext.sender_email}` : 'Send to Client Mail'}
            </button>
          )}
          <button
            type="button"
            onClick={onCopyQuestions}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium border border-slate-300 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800 transition"
          >
            <Copy className="w-3.5 h-3.5" />
            Copy for Email / WhatsApp
          </button>
          <button
            type="button"
            onClick={onApplyClarifications}
            disabled={isApplying || answeredCount === 0}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium bg-cyan-600 hover:bg-cyan-500 disabled:opacity-40 text-white transition"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${isApplying ? 'animate-spin' : ''}`} />
            Recalculate Readiness ({answeredCount})
          </button>
        </div>
      </div>

      {GROUPS.map((g) => {
        const items = questions.filter(
          (q) =>
            q.priority === g.key &&
            (!qLower ||
              q.question.toLowerCase().includes(qLower) ||
              q.category.toLowerCase().includes(qLower) ||
              (q.answer || '').toLowerCase().includes(qLower))
        );
        if (items.length === 0) return null;
        return (
          <div key={g.key} className="space-y-2.5">
            <div className={`inline-flex items-center gap-2 text-[11px] font-mono uppercase px-2.5 py-1 rounded border ${g.badgeCls}`}>
              {g.title} ({items.length})
            </div>
            <div className="space-y-2.5">
              {items.map((q) => (
                <div
                  key={q.id}
                  className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-navy-950/70 p-3.5 space-y-2"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] font-mono text-slate-500 dark:text-slate-400">
                    <span>
                      {q.id} · {q.category}
                    </span>
                    <span className="px-1.5 py-0.5 rounded bg-slate-100 dark:bg-slate-800 uppercase">
                      Impact: {q.impact_area}
                    </span>
                  </div>
                  <textarea
                    rows={2}
                    value={q.question}
                    onChange={(e) => updateQ(q.id, { question: e.target.value })}
                    aria-label={`Edit question ${q.id}`}
                    className="w-full rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-navy-900 px-2.5 py-1.5 text-xs text-slate-900 dark:text-slate-100 focus:outline-none focus:ring-2 focus:ring-cyan-500"
                  />
                  <div>
                    <label htmlFor={`ans-${q.id}`} className="text-[10px] font-mono uppercase text-emerald-600 dark:text-emerald-400">
                      Client Answer (Recorded as Separate Clarification Evidence)
                    </label>
                    <input
                      id={`ans-${q.id}`}
                      type="text"
                      placeholder="Paste client's reply here..."
                      value={q.answer ?? ''}
                      onChange={(e) => updateQ(q.id, { answer: e.target.value })}
                      className="w-full mt-1 rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-navy-950 px-2.5 py-1.5 text-xs focus:outline-none focus:ring-2 focus:ring-emerald-500"
                    />
                  </div>
                </div>
              ))}
            </div>
          </div>
        );
      })}
    </div>
  );
};
