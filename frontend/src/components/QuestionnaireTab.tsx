import React from 'react';
import { Copy, MessageSquareText, RefreshCw, Send } from 'lucide-react';
import { ClarificationQuestion, EmailSourceContext, QuestionPriority } from '../types';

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
