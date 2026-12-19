import React, { useState } from 'react';
import {
  AlertTriangle,
  CheckCircle2,
  FileText,
  FileUp,
  GitPullRequest,
  Plus,
  RefreshCw,
  Scale,
  XCircle,
} from 'lucide-react';
import { CrossDocumentConflict, ProjectDocumentItem } from '../../types';

interface ConflictDnaPanelProps {
  documents: ProjectDocumentItem[];
  conflicts: CrossDocumentConflict[];
  busy: boolean;
  onUploadFile: (file: File, title: string, docType: string) => Promise<void>;
  onAddTextDoc: (title: string, docType: string, contentText: string) => Promise<void>;
  onScanConflicts: () => Promise<void>;
  onResolveConflict: (
    conflictId: string,
    resolutionStatus: string,
    note: string,
    supersededSource?: string,
    createChangeRequest?: boolean
  ) => Promise<void>;
}

export const ConflictDnaPanel: React.FC<ConflictDnaPanelProps> = ({
  documents,
  conflicts,
  busy,
  onUploadFile,
  onAddTextDoc,
  onScanConflicts,
  onResolveConflict,
}) => {
  const [title, setTitle] = useState('');
  const [docType, setDocType] = useState('proposal');
  const [contentText, setContentText] = useState('');
  const [notesById, setNotesById] = useState<Record<string, string>>({});

  const handleFileChange = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    await onUploadFile(file, title || file.name, docType);
    e.target.value = '';
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h3 className="text-sm font-bold flex items-center gap-2">
            <Scale className="w-4 h-4 text-amber-500" />
            ConflictDNA — Cross-Document Conflict Intelligence
          </h3>
          <p className="text-xs text-slate-500">
            Compares emails, proposals, contracts, portal responses, and approved baselines using authority precedence without losing original quotes.
          </p>
        </div>
        <button
          type="button"
          disabled={busy}
          onClick={onScanConflicts}
          className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg text-xs font-semibold bg-amber-600 hover:bg-amber-500 text-white disabled:opacity-50"
        >
          <RefreshCw className={`w-3.5 h-3.5 ${busy ? 'animate-spin' : ''}`} />
          Scan Cross-Document Conflicts
        </button>
      </div>

      {/* Add Document / Upload TXT, DOCX, PDF */}
      <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-navy-900 p-4 space-y-3 text-xs">
        <div className="font-semibold flex items-center gap-1.5">
          <FileUp className="w-4 h-4 text-cyan-500" />
          Ingest Project Document (Proposal, Contract, Transcript, DOCX, PDF, TXT)
        </div>
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-2">
          <input
            type="text"
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            placeholder="Document title (e.g., Phase 1 Signed Proposal)"
            className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-navy-950 px-3 py-1.5"
          />
          <select
            value={docType}
            onChange={(e) => setDocType(e.target.value)}
            aria-label="Document source type"
            className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-navy-950 px-3 py-1.5"
          >
            <option value="contract">Signed Contract (Authority 90)</option>
            <option value="proposal">Project Proposal (Authority 70)</option>
            <option value="meeting_transcript">Meeting Transcript (Authority 35)</option>
            <option value="notes">Scope Notes (Authority 25)</option>
          </select>
          <label className="inline-flex items-center justify-center gap-1.5 px-3 py-1.5 rounded-lg border border-cyan-500/40 bg-cyan-500/10 text-cyan-600 dark:text-cyan-300 cursor-pointer font-semibold">
            <FileUp className="w-3.5 h-3.5" />
            Upload .PDF / .DOCX / .TXT
            <input type="file" accept=".txt,.md,.docx,.pdf" onChange={handleFileChange} className="hidden" />
          </label>
        </div>
        <div className="flex flex-col sm:flex-row gap-2">
          <textarea
            rows={2}
            value={contentText}
            onChange={(e) => setContentText(e.target.value)}
            placeholder="Or paste proposal / contract / meeting transcript clauses directly..."
            className="flex-1 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-navy-950 px-3 py-2"
          />
          <button
            type="button"
            disabled={busy || !contentText.trim()}
            onClick={async () => {
              await onAddTextDoc(title.trim() || `${docType} excerpt`, docType, contentText);
              setTitle('');
              setContentText('');
            }}
            className="inline-flex items-center justify-center gap-1.5 px-4 py-2 rounded-lg bg-cyan-600 hover:bg-cyan-500 text-white font-semibold disabled:opacity-40"
          >
            <Plus className="w-3.5 h-3.5" /> Add Document
          </button>
        </div>

        {documents.length > 0 && (
          <div className="flex flex-wrap gap-2 pt-1">
            {documents.map((d) => (
              <span
                key={d.id}
                className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg border border-slate-200 dark:border-slate-800 text-[11px]"
              >
                <FileText className="w-3 h-3 text-cyan-500" />
                <strong>{d.title}</strong> ({d.doc_type} · Auth {d.source_authority})
                {d.needs_ocr_or_manual && (
                  <span className="text-amber-500 font-mono">Requires OCR/Manual Review</span>
                )}
              </span>
            ))}
          </div>
        )}
      </div>

      {/* Side-by-Side Conflicts List */}
      {conflicts.length === 0 ? (
        <div className="rounded-2xl border border-dashed border-slate-300 dark:border-slate-700 p-8 text-center text-xs text-slate-500">
          No cross-document conflicts detected yet. Upload a proposal or contract above and click <strong>Scan Cross-Document Conflicts</strong>.
        </div>
      ) : (
        <div className="space-y-3">
          {conflicts.map((c) => (
            <div
              key={c.id}
              className={`rounded-2xl border p-4 space-y-3 text-xs ${
                c.resolution_status === 'open'
                  ? 'border-red-500/40 bg-red-500/5'
                  : 'border-slate-200 dark:border-slate-800 bg-white dark:bg-navy-900'
              }`}
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <AlertTriangle className={`w-4 h-4 ${c.severity === 'critical' ? 'text-red-500' : 'text-amber-500'}`} />
                  <span className="font-bold">
                    {c.classification} — {c.conflict_category}
                  </span>
                  <span className="font-mono text-[10px] px-2 py-0.5 rounded bg-slate-200 dark:bg-slate-800">
                    {c.is_verified_factual ? 'Verified Factual Mismatch' : 'AI Semantic Suspected'}
                  </span>
                </div>
                <span className="font-mono text-[10px] uppercase px-2 py-0.5 rounded bg-amber-500/15 text-amber-600 dark:text-amber-300">
                  {c.resolution_status}
                </span>
              </div>

              <p className="text-slate-600 dark:text-slate-300">{c.description}</p>

              {/* Source A vs Source B Side-by-Side */}
              <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white/80 dark:bg-navy-950/70 p-3 space-y-1">
                  <div className="flex justify-between text-[10px] font-mono text-cyan-600 dark:text-cyan-400">
                    <span>SOURCE A: {c.source_a_name}</span>
                    <span>Authority {c.source_a_authority}</span>
                  </div>
                  <div className="font-mono text-[11px]">"{c.source_a_quote}"</div>
                  <div className="text-[10px] text-slate-500">
                    Normalized: <strong>{c.normalized_a}</strong> · Ref: {c.source_a_ref}
                  </div>
                </div>
                <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white/80 dark:bg-navy-950/70 p-3 space-y-1">
                  <div className="flex justify-between text-[10px] font-mono text-amber-600 dark:text-amber-400">
                    <span>SOURCE B: {c.source_b_name}</span>
                    <span>Authority {c.source_b_authority}</span>
                  </div>
                  <div className="font-mono text-[11px]">"{c.source_b_quote}"</div>
                  <div className="text-[10px] text-slate-500">
                    Normalized: <strong>{c.normalized_b}</strong> · Ref: {c.source_b_ref}
                  </div>
                </div>
              </div>

              <div className="text-[11px] text-slate-500">
                <strong>Guidance:</strong> {c.suggested_resolution}
              </div>

              {c.resolution_status === 'open' && (
                <div className="flex flex-wrap items-center gap-2 pt-1">
                  <input
                    type="text"
                    value={notesById[c.id] || ''}
                    onChange={(e) => setNotesById((p) => ({ ...p, [c.id]: e.target.value }))}
                    placeholder="Resolution note or evidence reference..."
                    className="flex-1 min-w-[200px] rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-navy-950 px-2.5 py-1"
                  />
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() => onResolveConflict(c.id, 'confirmed', notesById[c.id] || 'Confirmed conflict by owner')}
                    className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-emerald-600 text-white font-semibold"
                  >
                    <CheckCircle2 className="w-3 h-3" /> Confirm &amp; Reconcile
                  </button>
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() => onResolveConflict(c.id, 'superseded', notesById[c.id] || 'Older draft superseded', c.source_b_name)}
                    className="px-2.5 py-1 rounded-lg border border-cyan-500/40 text-cyan-600 dark:text-cyan-300"
                  >
                    Mark Superseded
                  </button>
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() => onResolveConflict(c.id, 'scr_created', notesById[c.id] || 'Routed to Change Request', '', true)}
                    className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-amber-600 text-white font-semibold"
                  >
                    <GitPullRequest className="w-3 h-3" /> Create Change Request
                  </button>
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() => onResolveConflict(c.id, 'false_positive', notesById[c.id] || 'Dismissed false positive')}
                    className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg border border-slate-300 dark:border-slate-700"
                  >
                    <XCircle className="w-3 h-3" /> False Positive
                  </button>
                </div>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
};
