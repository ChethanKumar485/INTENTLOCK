import React, { useEffect, useMemo, useState } from 'react';
import {
  AlertCircle,
  CheckCircle2,
  ExternalLink,
  KeyRound,
  Loader2,
  Mail,
  Send,
  ShieldAlert,
  X,
} from 'lucide-react';
import {
  ClarificationQuestion,
  ConnectedEmailAccount,
  EmailSourceContext,
  SyncedEmailSummary,
} from '../types';
import { buildQuestionnaireEmailBody } from '../utils/exporters';

const API_BASE = (import.meta.env.VITE_API_BASE_URL || '').replace(/\/$/, '');

interface SendQuestionsEmailModalProps {
  open: boolean;
  onClose: () => void;
  questions: ClarificationQuestion[];
  projectTitle?: string;
  emailContext?: EmailSourceContext | null;
  onNotify: (msg: string) => void;
  onGoToEmailSync?: () => void;
}

export const SendQuestionsEmailModal: React.FC<SendQuestionsEmailModalProps> = ({
  open,
  onClose,
  questions,
  projectTitle,
  emailContext,
  onNotify,
  onGoToEmailSync,
}) => {
  const [accounts, setAccounts] = useState<ConnectedEmailAccount[]>([]);
  const [recentClientEmails, setRecentClientEmails] = useState<SyncedEmailSummary[]>([]);
  const [loadingAccounts, setLoadingAccounts] = useState(false);

  const [selectedAccountId, setSelectedAccountId] = useState('');
  const [toEmail, setToEmail] = useState('');
  const [subject, setSubject] = useState('');
  const [priorityFilter, setPriorityFilter] = useState<'all' | 'blocking' | 'blocking_important'>('all');
  const [onlyUnanswered, setOnlyUnanswered] = useState(true);
  const [bodyText, setBodyText] = useState('');
  const [bodyEditedManually, setBodyEditedManually] = useState(false);

  const [sending, setSending] = useState(false);
  const [authorizingSend, setAuthorizingSend] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [needsSendScope, setNeedsSendScope] = useState<{
    provider: 'google' | 'microsoft';
    email_address: string;
    message: string;
  } | null>(null);
  const [sentReceipt, setSentReceipt] = useState<{
    from_email: string;
    to_email: string;
    sent_at: string;
    provider_message_id: string;
  } | null>(null);

  const defaultBody = useMemo(
    () =>
      buildQuestionnaireEmailBody(questions, {
        clientName: emailContext?.sender_name,
        projectTitle,
        priorityFilter,
        onlyUnanswered,
      }),
    [questions, emailContext?.sender_name, projectTitle, priorityFilter, onlyUnanswered]
  );

  // Initialize form when modal opens
  useEffect(() => {
    if (!open) return;
    setErrorMsg(null);
    setNeedsSendScope(null);
    setSentReceipt(null);
    setBodyEditedManually(false);

    const initialTo = emailContext?.sender_email || '';
    setToEmail(initialTo);

    const rawSubj = emailContext?.subject?.trim();
    if (rawSubj) {
      setSubject(rawSubj.toLowerCase().startsWith('re:') ? rawSubj : `Re: ${rawSubj}`);
    } else {
      setSubject(`Clarification Questions: ${projectTitle || 'Project Brief Scope'}`);
    }

    setBodyText(
      buildQuestionnaireEmailBody(questions, {
        clientName: emailContext?.sender_name,
        projectTitle,
        priorityFilter: 'all',
        onlyUnanswered: true,
      })
    );

    setLoadingAccounts(true);
    Promise.all([
      fetch(`${API_BASE}/api/email/accounts`, { credentials: 'include' }).then((r) => (r.ok ? r.json() : null)),
      fetch(`${API_BASE}/api/email/messages?page=1&page_size=12`, { credentials: 'include' }).then((r) =>
        r.ok ? r.json() : null
      ),
    ])
      .then(([accData, msgData]) => {
        const list: ConnectedEmailAccount[] = accData?.accounts || [];
        setAccounts(list);
        if (list.length > 0) {
          const matched = emailContext?.account_id
            ? list.find((a) => a.id === emailContext.account_id)
            : undefined;
          const sendReady = list.find((a) => a.can_send && a.status === 'connected');
          const chosen = matched || sendReady || list[0];
          setSelectedAccountId(chosen.id);
          if (chosen.can_send === false) {
            setNeedsSendScope({
              provider: chosen.provider,
              email_address: chosen.email_address,
              message: `${chosen.email_address} currently has read-only access. Click "Authorize Send Permission" once to send clarification questions directly.`,
            });
          }
        }
        const syncedItems: SyncedEmailSummary[] = msgData?.items || [];
        setRecentClientEmails(syncedItems);
        if (!initialTo && syncedItems.length > 0 && syncedItems[0].sender_email) {
          setToEmail(syncedItems[0].sender_email);
        }
      })
      .catch(() => {})
      .finally(() => setLoadingAccounts(false));
  }, [open, emailContext, projectTitle, questions]);

  // Keep body updated with filter options unless the user edited the textarea manually
  useEffect(() => {
    if (!open || bodyEditedManually) return;
    setBodyText(defaultBody);
  }, [open, bodyEditedManually, defaultBody]);

  // Update send-scope warning when user switches connected mailbox
  useEffect(() => {
    if (!selectedAccountId || accounts.length === 0) return;
    const acc = accounts.find((a) => a.id === selectedAccountId);
    if (acc && acc.can_send === false) {
      setNeedsSendScope({
        provider: acc.provider,
        email_address: acc.email_address,
        message: `${acc.email_address} currently has read-only access. Authorize Send permission once to email clients directly.`,
      });
    } else {
      setNeedsSendScope(null);
    }
  }, [selectedAccountId, accounts]);

  if (!open) return null;

  const selectedAccount = accounts.find((a) => a.id === selectedAccountId) || accounts[0] || null;
  const matchingRecentEmail =
    emailContext ||
    recentClientEmails.find((m) => m.sender_email.toLowerCase() === toEmail.trim().toLowerCase());

  const handleAuthorizeSend = async (provider: 'google' | 'microsoft', hint?: string) => {
    setAuthorizingSend(true);
    setErrorMsg(null);
    try {
      const resp = await fetch(`${API_BASE}/api/email/oauth/start`, {
        method: 'POST',
        credentials: 'include',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          provider,
          email_hint: hint || '',
          include_send: true,
        }),
      });
      const data = await resp.json().catch(() => ({}));
      if (!resp.ok || !data.authorize_url) {
        setErrorMsg(data.detail || `Failed to start ${provider} OAuth authorization.`);
        return;
      }
      window.location.assign(data.authorize_url);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Unable to start OAuth send authorization.');
    } finally {
      setAuthorizingSend(false);
    }
  };

  const handleSendEmail = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrorMsg(null);
    setSending(true);
    try {
      const resp = await fetch(`${API_BASE}/api/email/send-questions`, {
        method: 'POST',
        credentials: 'include',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          account_id: selectedAccount?.id || null,
          synced_email_id:
            emailContext?.email_id ||
            (matchingRecentEmail && 'id' in matchingRecentEmail ? matchingRecentEmail.id : null),
          to_email: toEmail.trim(),
          subject: subject.trim(),
          body_text: bodyText,
          thread_id: emailContext?.provider_thread_id || matchingRecentEmail?.provider_thread_id || null,
          in_reply_to: emailContext?.internet_message_id || matchingRecentEmail?.internet_message_id || null,
          question_ids: questions.map((q) => q.id),
        }),
      });
      const data = await resp.json().catch(() => ({}));
      if (!resp.ok) {
        if (resp.status === 403 && data?.detail?.code === 'SEND_SCOPE_REQUIRED') {
          setNeedsSendScope({
            provider: data.detail.provider,
            email_address: data.detail.email_address,
            message: data.detail.message,
          });
          return;
        }
        const detailStr =
          typeof data.detail === 'string'
            ? data.detail
            : data?.detail?.message || `Email send failed (HTTP ${resp.status}).`;
        setErrorMsg(detailStr);
        return;
      }

      setSentReceipt({
        from_email: data.from_email,
        to_email: data.to_email,
        sent_at: data.sent_at,
        provider_message_id: data.provider_message_id || '',
      });
      onNotify(`Questions sent from ${data.from_email} to ${data.to_email}.`);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Network error sending email.');
    } finally {
      setSending(false);
    }
  };

  const mailtoHref = `mailto:${encodeURIComponent(toEmail.trim())}?subject=${encodeURIComponent(
    subject.trim()
  )}&body=${encodeURIComponent(bodyText)}`;

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/70 backdrop-blur-sm p-4"
      role="dialog"
      aria-modal="true"
      aria-labelledby="send-questions-title"
    >
      <div className="w-full max-w-2xl max-h-[92vh] overflow-y-auto rounded-2xl border border-indigo-300/60 dark:border-cyan-500/30 bg-white dark:bg-navy-900 text-slate-900 dark:text-slate-100 shadow-2xl">
        {/* Header */}
        <div className="sidebar-gradient text-white px-5 py-4 flex items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <img
              src="/logo-mark.png"
              alt="IntentLock"
              className="w-9 h-9 rounded-xl object-cover border border-cyan-400/50"
            />
            <div>
              <h2 id="send-questions-title" className="text-sm font-bold tracking-tight flex items-center gap-2">
                <Send className="w-4 h-4 text-cyan-300" />
                Send Clarification Questions to Client
              </h2>
              <p className="text-[11px] text-indigo-200/85">
                Dispatch questions directly from your connected developer mailbox to the client&apos;s email.
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="p-1.5 rounded-lg text-indigo-200 hover:bg-white/10 transition"
            aria-label="Close modal"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        <form onSubmit={handleSendEmail} className="p-5 space-y-4 text-xs">
          {/* Success Receipt */}
          {sentReceipt && (
            <div className="rounded-xl border border-emerald-500/40 bg-emerald-500/10 p-4 space-y-1.5">
              <div className="font-bold text-emerald-700 dark:text-emerald-300 flex items-center gap-2 text-sm">
                <CheckCircle2 className="w-4 h-4" />
                Clarification Questions Sent
              </div>
              <p className="text-slate-700 dark:text-slate-200">
                Delivered from <span className="font-mono font-semibold">{sentReceipt.from_email}</span> to{' '}
                <span className="font-mono font-semibold">{sentReceipt.to_email}</span>.
              </p>
              {sentReceipt.provider_message_id && (
                <div className="text-[11px] font-mono text-slate-500 dark:text-slate-400">
                  Message ID: {sentReceipt.provider_message_id}
                </div>
              )}
            </div>
          )}

          {/* Error Alert */}
          {errorMsg && (
            <div className="rounded-xl border border-rose-500/40 bg-rose-500/10 p-3 flex items-start gap-2 text-rose-700 dark:text-rose-300">
              <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
              <span>{errorMsg}</span>
            </div>
          )}

          {/* Developer From Account */}
          <div className="space-y-1.5">
            <label className="font-semibold text-slate-700 dark:text-slate-200 flex items-center justify-between">
              <span>From (Connected Developer Email)</span>
              {loadingAccounts && <span className="text-[11px] text-slate-400">Loading accounts...</span>}
            </label>

            {!loadingAccounts && accounts.length === 0 ? (
              <div className="rounded-xl border border-amber-400/50 bg-amber-50 dark:bg-amber-500/10 p-3.5 space-y-2.5">
                <div className="font-semibold text-amber-800 dark:text-amber-200 flex items-center gap-1.5">
                  <ShieldAlert className="w-4 h-4" />
                  No Connected Developer Mailbox Found
                </div>
                <p className="text-slate-600 dark:text-slate-300">
                  Connect your Gmail or Outlook account with send access to dispatch clarification questions directly,
                  or open the message in your desktop mail app below.
                </p>
                <div className="flex flex-wrap gap-2">
                  <button
                    type="button"
                    disabled={authorizingSend}
                    onClick={() => handleAuthorizeSend('google')}
                    className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white font-semibold"
                  >
                    <Mail className="w-3.5 h-3.5" />
                    Connect Gmail (Read + Send)
                  </button>
                  <button
                    type="button"
                    disabled={authorizingSend}
                    onClick={() => handleAuthorizeSend('microsoft')}
                    className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-slate-300 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800 font-semibold"
                  >
                    Connect Outlook (Read + Send)
                  </button>
                  {onGoToEmailSync && (
                    <button
                      type="button"
                      onClick={() => {
                        onClose();
                        onGoToEmailSync();
                      }}
                      className="px-3 py-1.5 rounded-lg text-indigo-600 dark:text-cyan-400 hover:underline font-semibold"
                    >
                      Open Email Sync →
                    </button>
                  )}
                </div>
              </div>
            ) : (
              <select
                value={selectedAccount?.id || ''}
                onChange={(e) => setSelectedAccountId(e.target.value)}
                className="w-full rounded-xl border border-slate-300 dark:border-slate-700 bg-slate-50 dark:bg-navy-950 px-3 py-2 text-xs font-medium"
              >
                {accounts.map((acc) => (
                  <option key={acc.id} value={acc.id}>
                    {acc.email_address} ({acc.provider === 'google' ? 'Gmail' : 'Outlook'} ·{' '}
                    {acc.can_send ? 'Send Ready' : 'Read-Only — Upgrade Required'})
                  </option>
                ))}
              </select>
            )}
          </div>

          {/* Upgrade Send Permission Prompt when existing account is read-only */}
          {needsSendScope && (
            <div className="rounded-xl border border-amber-400/50 bg-amber-50 dark:bg-amber-500/10 p-3.5 space-y-2">
              <div className="font-semibold text-amber-800 dark:text-amber-200 flex items-center gap-1.5">
                <KeyRound className="w-4 h-4" />
                Send Permission Needed for {needsSendScope.email_address}
              </div>
              <p className="text-slate-600 dark:text-slate-300">{needsSendScope.message}</p>
              <button
                type="button"
                disabled={authorizingSend}
                onClick={() => handleAuthorizeSend(needsSendScope.provider, needsSendScope.email_address)}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-amber-600 hover:bg-amber-500 text-white font-semibold"
              >
                {authorizingSend ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <KeyRound className="w-3.5 h-3.5" />}
                Authorize Send Permission Now
              </button>
            </div>
          )}

          {/* Client Recipient Email */}
          <div className="space-y-1.5">
            <label htmlFor="client-to-email" className="font-semibold text-slate-700 dark:text-slate-200 block">
              To (Client Email Received From)
            </label>
            <input
              id="client-to-email"
              type="email"
              required
              value={toEmail}
              onChange={(e) => setToEmail(e.target.value)}
              placeholder="client@company.com"
              className="w-full rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-navy-950 px-3 py-2 text-xs focus:outline-none focus:ring-2 focus:ring-cyan-500"
            />
            {recentClientEmails.length > 0 && (
              <div className="flex flex-wrap items-center gap-1.5 pt-0.5">
                <span className="text-[11px] text-slate-500">Recent synced clients:</span>
                {Array.from(new Set(recentClientEmails.map((m) => m.sender_email)))
                  .slice(0, 4)
                  .map((sender) => (
                    <button
                      key={sender}
                      type="button"
                      onClick={() => {
                        setToEmail(sender);
                        const match = recentClientEmails.find((m) => m.sender_email === sender);
                        if (match?.subject && !emailContext?.subject) {
                          setSubject(
                            match.subject.toLowerCase().startsWith('re:') ? match.subject : `Re: ${match.subject}`
                          );
                        }
                      }}
                      className={`px-2 py-0.5 rounded-md text-[11px] font-mono border transition ${
                        toEmail.trim().toLowerCase() === sender.toLowerCase()
                          ? 'bg-cyan-500/15 border-cyan-500/40 text-cyan-700 dark:text-cyan-300'
                          : 'border-slate-200 dark:border-slate-700 text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800'
                      }`}
                    >
                      {sender}
                    </button>
                  ))}
              </div>
            )}
          </div>

          {/* Subject + Threading indicator */}
          <div className="space-y-1.5">
            <div className="flex items-center justify-between">
              <label htmlFor="client-email-subj" className="font-semibold text-slate-700 dark:text-slate-200">
                Email Subject
              </label>
              {(emailContext?.provider_thread_id || matchingRecentEmail?.provider_thread_id) && (
                <span className="text-[10px] font-mono px-2 py-0.5 rounded-full bg-emerald-500/10 text-emerald-700 dark:text-emerald-300 border border-emerald-500/25">
                  Replies in original client thread
                </span>
              )}
            </div>
            <input
              id="client-email-subj"
              type="text"
              required
              value={subject}
              onChange={(e) => setSubject(e.target.value)}
              className="w-full rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-navy-950 px-3 py-2 text-xs focus:outline-none focus:ring-2 focus:ring-cyan-500"
            />
          </div>

          {/* Question Filters + Message Body */}
          <div className="space-y-2">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="font-semibold text-slate-700 dark:text-slate-200">Questions Message Body</span>
              <div className="flex flex-wrap items-center gap-2">
                <select
                  value={priorityFilter}
                  onChange={(e) => {
                    setPriorityFilter(e.target.value as 'all' | 'blocking' | 'blocking_important');
                    setBodyEditedManually(false);
                  }}
                  aria-label="Filter question priorities for email"
                  className="rounded-lg border border-slate-300 dark:border-slate-700 bg-slate-50 dark:bg-navy-950 px-2 py-1 text-[11px]"
                >
                  <option value="all">All Priorities</option>
                  <option value="blocking_important">Blocking + Important</option>
                  <option value="blocking">Blocking Only</option>
                </select>
                <label className="inline-flex items-center gap-1.5 text-[11px] text-slate-600 dark:text-slate-300 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={onlyUnanswered}
                    onChange={(e) => {
                      setOnlyUnanswered(e.target.checked);
                      setBodyEditedManually(false);
                    }}
                    className="rounded border-slate-300"
                  />
                  Unanswered only
                </label>
              </div>
            </div>
            <textarea
              rows={9}
              required
              value={bodyText}
              onChange={(e) => {
                setBodyText(e.target.value);
                setBodyEditedManually(true);
              }}
              className="w-full rounded-xl border border-slate-300 dark:border-slate-700 bg-slate-50 dark:bg-navy-950 p-3 text-xs font-mono leading-relaxed focus:outline-none focus:ring-2 focus:ring-cyan-500"
            />
          </div>

          {/* Footer Actions */}
          <div className="flex flex-wrap items-center justify-between gap-2 pt-2 border-t border-slate-200 dark:border-slate-800">
            <a
              href={mailtoHref}
              className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl text-xs font-medium border border-slate-300 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800 transition"
            >
              <ExternalLink className="w-3.5 h-3.5" />
              Open in Mail App
            </a>

            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={onClose}
                className="px-3.5 py-2 rounded-xl text-xs font-medium border border-slate-300 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800"
              >
                Close
              </button>
              <button
                type="submit"
                disabled={sending || !selectedAccount || !toEmail.trim() || !bodyText.trim()}
                className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl text-xs font-semibold bg-gradient-to-r from-indigo-600 via-violet-600 to-cyan-600 hover:opacity-95 disabled:opacity-45 text-white shadow-md transition"
              >
                {sending ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Send className="w-3.5 h-3.5" />}
                {sending ? 'Sending Email...' : 'Send Questions Now'}
              </button>
            </div>
          </div>
        </form>
      </div>
    </div>
  );
};
