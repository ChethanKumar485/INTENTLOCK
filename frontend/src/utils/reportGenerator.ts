import {
  AnalysisResponse,
  BriefSection,
  ClarificationQuestion,
  DeliverableItem,
  EmailSourceContext,
  ScopeShieldClause,
} from '../types';
import { downloadFile } from './exporters';

let cachedLogoDataUrl: string | null = null;

function escapeHtml(value: unknown): string {
  return String(value ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

export function slugifyReportName(input: string, fallback = 'project-brief'): string {
  const slug = (input || '')
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-+|-+$/g, '')
    .slice(0, 48);
  return slug || fallback;
}

export async function getEmbeddedLogoSrc(): Promise<string> {
  if (cachedLogoDataUrl) return cachedLogoDataUrl;
  try {
    const resp = await fetch('/logo-mark.png');
    if (!resp.ok) throw new Error('logo fetch failed');
    const blob = await resp.blob();
    const dataUrl = await new Promise<string>((resolve, reject) => {
      const reader = new FileReader();
      reader.onloadend = () => resolve(typeof reader.result === 'string' ? reader.result : '');
      reader.onerror = () => reject(new Error('FileReader failed'));
      reader.readAsDataURL(blob);
    });
    if (dataUrl) {
      cachedLogoDataUrl = dataUrl;
      return dataUrl;
    }
  } catch {
    // Fallback to origin URL when offline cache isn't available
  }
  return typeof window !== 'undefined' ? `${window.location.origin}/logo-mark.png` : '/logo-mark.png';
}

export type ReportScope = 'full' | 'brief' | 'deliverables' | 'questions' | 'scope_shield';

export interface StandardReportOptions {
  analysis: AnalysisResponse;
  sections: BriefSection[];
  deliverables: DeliverableItem[];
  questions: ClarificationQuestion[];
  scopeShield: ScopeShieldClause[];
  reportScope?: ReportScope;
  includeScopeShield?: boolean;
  includeSourceRequest?: boolean;
  emailContext?: EmailSourceContext | null;
  reportSubtitle?: string;
  logoSrc?: string;
}

const DEFAULT_SUBTITLE_BY_SCOPE: Record<ReportScope, string> = {
  full: 'Standard Project Brief & Scope Verification Report',
  brief: 'Project Brief & Provenance Report',
  deliverables: 'Deliverables & Acceptance Criteria Report',
  questions: 'Client Clarification Questionnaire Report',
  scope_shield: 'Scope Shield & Boundary Clauses Report',
};

function bandStyle(band: AnalysisResponse['readiness']['band']): { bg: string; fg: string; border: string } {
  if (band === 'Ready for Human Review') {
    return { bg: '#ecfdf5', fg: '#065f46', border: '#6ee7b7' };
  }
  if (band === 'Nearly Ready') {
    return { bg: '#ecfeff', fg: '#155e75', border: '#67e8f9' };
  }
  if (band === 'Clarification Required') {
    return { bg: '#fffbeb', fg: '#92400e', border: '#fcd34d' };
  }
  return { bg: '#fff1f2', fg: '#9f1239', border: '#fda4af' };
}

function provenanceBadge(prov: string): string {
  const lower = (prov || '').toLowerCase();
  if (lower.includes('client confirmed')) {
    return '<span class="badge badge-green">Client Confirmed</span>';
  }
  if (lower.includes('user')) {
    return `<span class="badge badge-indigo">${escapeHtml(prov)}</span>`;
  }
  if (lower.includes('missing')) {
    return `<span class="badge badge-red">${escapeHtml(prov)}</span>`;
  }
  return `<span class="badge badge-amber">${escapeHtml(prov || 'Clarification')}</span>`;
}

export function buildStandardHtmlReport(opts: StandardReportOptions): string {
  const {
    analysis,
    sections,
    deliverables,
    questions,
    scopeShield,
    reportScope = 'full',
    includeScopeShield = true,
    includeSourceRequest = true,
    emailContext,
    reportSubtitle = DEFAULT_SUBTITLE_BY_SCOPE[reportScope],
    logoSrc = '/logo-mark.png',
  } = opts;

  const generatedAt = new Date().toLocaleString(undefined, {
    year: 'numeric',
    month: 'short',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
  });
  const docId = `IL-${new Date().toISOString().slice(0, 10).replace(/-/g, '')}-${String(
    analysis.ingested.char_length
  ).padStart(3, '0')}`;

  const bandColors = bandStyle(analysis.readiness.band);
  const openBlockingCount = questions.filter((q) => q.priority === 'blocking' && !q.answer?.trim()).length;
  const completedDeliv = deliverables.filter((d) => d.completed).length;
  const definedAcCount = deliverables.filter(
    (d) => d.acceptance_criteria && !d.acceptance_criteria.toLowerCase().includes('pending')
  ).length;
  const answeredQs = questions.filter((q) => q.answer && q.answer.trim().length > 0).length;
  const briefClientConfirmed = sections.filter((s) => s.provenance === 'Client Confirmed').length;
  const briefUserEdited = sections.filter((s) => s.provenance.startsWith('User')).length;
  const briefMissing = sections.filter((s) => s.provenance.includes('Missing')).length;
  const activeClauses = scopeShield.filter((c) => c.included);
  const confirmedClauses = activeClauses.filter((c) => c.client_confirmed).length;

  const kpiCardsHtml =
    reportScope === 'brief'
      ? `
        <div class="kpi-cell"><div class="k-num" style="color:#4f46e5;">${sections.length}</div><div class="k-lbl">Brief Sections</div></div>
        <div class="kpi-cell"><div class="k-num" style="color:#059669;">${briefClientConfirmed}</div><div class="k-lbl">Client Confirmed</div></div>
        <div class="kpi-cell"><div class="k-num" style="color:#0891b2;">${briefUserEdited}</div><div class="k-lbl">User Edited</div></div>
        <div class="kpi-cell"><div class="k-num" style="color:#e11d48;">${briefMissing}</div><div class="k-lbl">Missing [TBC]</div></div>`
      : reportScope === 'deliverables'
      ? `
        <div class="kpi-cell"><div class="k-num" style="color:#4f46e5;">${deliverables.length}</div><div class="k-lbl">Deliverables</div></div>
        <div class="kpi-cell"><div class="k-num" style="color:#059669;">${completedDeliv}</div><div class="k-lbl">Completed</div></div>
        <div class="kpi-cell"><div class="k-num" style="color:#0891b2;">${definedAcCount}</div><div class="k-lbl">AC Defined</div></div>
        <div class="kpi-cell"><div class="k-num" style="color:#d97706;">${deliverables.length - definedAcCount}</div><div class="k-lbl">Pending AC</div></div>`
      : reportScope === 'questions'
      ? `
        <div class="kpi-cell"><div class="k-num" style="color:#4f46e5;">${questions.length}</div><div class="k-lbl">Total Questions</div></div>
        <div class="kpi-cell"><div class="k-num" style="color:#e11d48;">${openBlockingCount}</div><div class="k-lbl">Open Blocking</div></div>
        <div class="kpi-cell"><div class="k-num" style="color:#059669;">${answeredQs}</div><div class="k-lbl">Answered</div></div>
        <div class="kpi-cell"><div class="k-num" style="color:#d97706;">${questions.length - answeredQs}</div><div class="k-lbl">Remaining</div></div>`
      : reportScope === 'scope_shield'
      ? `
        <div class="kpi-cell"><div class="k-num" style="color:#4f46e5;">${activeClauses.length}</div><div class="k-lbl">Active Clauses</div></div>
        <div class="kpi-cell"><div class="k-num" style="color:#059669;">${confirmedClauses}</div><div class="k-lbl">Client Confirmed</div></div>
        <div class="kpi-cell"><div class="k-num" style="color:#d97706;">${activeClauses.length - confirmedClauses}</div><div class="k-lbl">Pending Approval</div></div>
        <div class="kpi-cell"><div class="k-num" style="color:#e11d48;">${analysis.risk_indicators.length}</div><div class="k-lbl">Risk Indicators</div></div>`
      : `
        <div class="kpi-cell"><div class="k-num" style="color:#059669;">${analysis.confirmed_requirements.length}</div><div class="k-lbl">Confirmed</div></div>
        <div class="kpi-cell"><div class="k-num" style="color:#d97706;">${analysis.unclear_requirements.length}</div><div class="k-lbl">Unclear</div></div>
        <div class="kpi-cell"><div class="k-num" style="color:#e11d48;">${analysis.missing_requirements.length}</div><div class="k-lbl">Missing [TBC]</div></div>
        <div class="kpi-cell"><div class="k-num" style="color:#4f46e5;">${openBlockingCount}</div><div class="k-lbl">Open Blocking Qs</div></div>`;

  const riskRows = (analysis.risk_indicators || [])
    .map(
      (r) => `
      <tr>
        <td>${escapeHtml(r)}</td>
      </tr>`
    )
    .join('');

  const confirmedRows = analysis.confirmed_requirements
    .map(
      (req) => `
      <tr>
        <td class="mono nowrap">${escapeHtml(req.id)}</td>
        <td>
          <strong>${escapeHtml(req.title)}</strong>
          <div class="muted">${escapeHtml(req.description)}</div>
        </td>
        <td><code class="quote">"${escapeHtml(req.evidence_quote)}"</code></td>
        <td class="mono nowrap">${escapeHtml(req.sentence_id)} [${req.start}..${req.end}]</td>
        <td class="center"><span class="badge badge-green">${escapeHtml(req.verification_status)}</span></td>
      </tr>`
    )
    .join('');

  const unclearRows = analysis.unclear_requirements
    .map(
      (u) => `
      <tr>
        <td><strong>"${escapeHtml(u.ambiguous_expression)}"</strong><div class="muted">${escapeHtml(u.ambiguity_category)}</div></td>
        <td><code class="quote">"${escapeHtml(u.original_evidence)}"</code> <span class="mono">(${escapeHtml(u.sentence_id)})</span></td>
        <td>${escapeHtml(u.reason_for_ambiguity)}<div class="muted"><strong>Impact:</strong> ${escapeHtml(u.potential_impact)}</div></td>
        <td>${escapeHtml(u.clarification_question)}</td>
      </tr>`
    )
    .join('');

  const missingRows = analysis.missing_requirements
    .map(
      (m) => `
      <tr>
        <td class="center"><span class="badge badge-${m.priority === 'blocking' ? 'red' : m.priority === 'important' ? 'amber' : 'slate'}">${escapeHtml(m.priority.toUpperCase())}</span></td>
        <td><strong>${escapeHtml(m.missing_requirement)}</strong></td>
        <td>${escapeHtml(m.reason_needed)}<div class="muted"><strong>Dependency:</strong> ${escapeHtml(m.project_dependency)}</div></td>
        <td>${escapeHtml(m.clarification_question)}</td>
        <td class="mono nowrap">${escapeHtml(m.status)}</td>
      </tr>`
    )
    .join('');

  const briefBlocks = sections
    .map(
      (sec) => `
      <div class="brief-card">
        <div class="brief-card-head">
          <h4>${escapeHtml(sec.title)}</h4>
          ${provenanceBadge(sec.provenance)}
        </div>
        <div class="brief-card-body">${escapeHtml(sec.content).replace(/\n/g, '<br/>')}</div>
      </div>`
    )
    .join('');

  const deliverableRows = deliverables
    .map(
      (d, idx) => `
      <tr>
        <td class="mono center">${idx + 1}</td>
        <td class="center"><span class="badge ${d.completed ? 'badge-green' : 'badge-slate'}">${d.completed ? 'DONE' : 'OPEN'}</span></td>
        <td>
          <strong>${escapeHtml(d.name)}</strong>
          <div class="muted">${escapeHtml(d.description)}</div>
        </td>
        <td>
          <div>${escapeHtml(d.requirement_source)}</div>
          ${d.evidence_quote ? `<div class="muted">Quote: "${escapeHtml(d.evidence_quote)}"</div>` : ''}
          <div class="muted">${escapeHtml(d.provenance)}</div>
        </td>
        <td>${escapeHtml(d.acceptance_criteria)}</td>
        <td>${escapeHtml(d.dependencies)}</td>
      </tr>`
    )
    .join('');

  const questionRows = questions
    .map(
      (q, idx) => `
      <tr>
        <td class="mono center">${idx + 1}</td>
        <td class="center"><span class="badge badge-${q.priority === 'blocking' ? 'red' : q.priority === 'important' ? 'amber' : 'indigo'}">${escapeHtml(q.priority.toUpperCase())}</span></td>
        <td class="mono nowrap">${escapeHtml(q.impact_area)}</td>
        <td>
          <strong>${escapeHtml(q.question)}</strong>
          ${
            q.answer?.trim()
              ? `<div class="answer-box"><strong>Client Clarification:</strong> ${escapeHtml(q.answer.trim())}</div>`
              : `<div class="muted">Awaiting client response</div>`
          }
        </td>
      </tr>`
    )
    .join('');

  const shieldRows = activeClauses
    .map(
      (c) => `
      <tr>
        <td><strong>${escapeHtml(c.topic)}</strong></td>
        <td>
          <span class="badge ${c.client_confirmed ? 'badge-green' : 'badge-amber'}">
            ${escapeHtml(c.client_confirmed ? 'Client Confirmed' : c.label)}
          </span>
        </td>
        <td>${escapeHtml(c.clause_text)}<div class="muted">${escapeHtml(c.rationale)}</div></td>
      </tr>`
    )
    .join('');

  const deductionRows = analysis.readiness.deductions
    .map(
      (d) => `
      <tr>
        <td class="mono nowrap red-text">-${d.points_deducted} pts</td>
        <td>${escapeHtml(d.reason)}</td>
        <td>${escapeHtml(d.remediation_action)}</td>
      </tr>`
    )
    .join('');

  return `<!doctype html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>${escapeHtml(analysis.brief.project_title)} — IntentLock Standard Report</title>
  <style>
    @page { size: A4; margin: 14mm; }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      padding: 0;
      font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Arial, sans-serif;
      color: #0f172a;
      background: #f1f5f9;
      font-size: 12px;
      line-height: 1.5;
    }
    .toolbar {
      position: sticky;
      top: 0;
      z-index: 20;
      background: #0b0d2a;
      color: #e2e8f0;
      padding: 10px 24px;
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
      border-bottom: 1px solid rgba(34, 211, 238, 0.25);
    }
    .toolbar-brand { display: flex; align-items: center; gap: 10px; font-size: 12px; font-weight: 600; }
    .toolbar-brand img { width: 28px; height: 28px; border-radius: 6px; object-fit: cover; border: 1px solid rgba(34,211,238,0.45); }
    .print-btn {
      border: 0;
      border-radius: 8px;
      padding: 8px 16px;
      background: linear-gradient(90deg, #4f46e5, #0891b2);
      color: #ffffff;
      font-size: 12px;
      font-weight: 600;
      cursor: pointer;
    }
    .page {
      max-width: 960px;
      margin: 22px auto;
      background: #ffffff;
      border: 1px solid #cbd5e1;
      border-radius: 12px;
      overflow: hidden;
      box-shadow: 0 12px 30px rgba(15, 23, 42, 0.08);
    }
    .report-header {
      background: linear-gradient(135deg, #0b0d2a 0%, #171a4a 60%, #1e293b 100%);
      color: #ffffff;
      padding: 24px 28px;
      border-bottom: 4px solid #06b6d4;
    }
    .header-top {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 16px;
      flex-wrap: wrap;
    }
    .brand-lockup { display: flex; align-items: center; gap: 14px; }
    .brand-logo {
      width: 56px;
      height: 56px;
      border-radius: 12px;
      object-fit: cover;
      border: 1.5px solid rgba(34, 211, 238, 0.55);
      background: #0f172a;
    }
    .brand-name { font-size: 20px; font-weight: 800; letter-spacing: -0.02em; }
    .brand-tag { font-size: 11px; color: #67e8f9; font-family: ui-monospace, SFMono-Regular, Menlo, monospace; margin-top: 2px; }
    .doc-pill {
      text-align: right;
      font-size: 11px;
      color: #cbd5e1;
    }
    .doc-pill .doc-type {
      display: inline-block;
      padding: 4px 10px;
      border-radius: 999px;
      border: 1px solid rgba(103, 232, 249, 0.4);
      background: rgba(6, 182, 212, 0.14);
      color: #a5f3fc;
      font-size: 10px;
      font-weight: 700;
      letter-spacing: 0.05em;
      text-transform: uppercase;
      margin-bottom: 6px;
    }
    .project-banner {
      margin-top: 18px;
      padding-top: 14px;
      border-top: 1px solid rgba(255, 255, 255, 0.14);
      display: flex;
      justify-content: space-between;
      align-items: flex-end;
      gap: 16px;
      flex-wrap: wrap;
    }
    .project-title { font-size: 22px; font-weight: 800; margin: 0; color: #ffffff; }
    .meta-grid {
      display: grid;
      grid-template-columns: repeat(4, minmax(0, 1fr));
      gap: 10px;
      padding: 14px 28px;
      background: #f8fafc;
      border-bottom: 1px solid #e2e8f0;
    }
    .meta-item .label { font-size: 10px; text-transform: uppercase; letter-spacing: 0.05em; color: #64748b; font-weight: 700; }
    .meta-item .val { font-size: 11.5px; font-weight: 600; color: #0f172a; margin-top: 2px; word-break: break-word; }
    .content { padding: 24px 28px 30px; }
    .score-panel {
      display: grid;
      grid-template-columns: 220px 1fr;
      gap: 16px;
      padding: 16px;
      border: 1px solid #e2e8f0;
      border-radius: 10px;
      background: #ffffff;
      margin-bottom: 22px;
      break-inside: avoid;
    }
    .score-box {
      border-radius: 8px;
      padding: 14px;
      background: #0b0d2a;
      color: #ffffff;
      text-align: center;
      display: flex;
      flex-direction: column;
      justify-content: center;
    }
    .score-num { font-size: 32px; font-weight: 800; line-height: 1; color: #67e8f9; }
    .score-band {
      display: inline-block;
      margin: 8px auto 0;
      padding: 3px 9px;
      border-radius: 999px;
      font-size: 10.5px;
      font-weight: 700;
    }
    .kpi-grid { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 8px; margin-bottom: 10px; }
    .kpi-cell {
      padding: 9px 11px;
      border: 1px solid #e2e8f0;
      border-radius: 8px;
      background: #f8fafc;
    }
    .kpi-cell .k-num { font-size: 18px; font-weight: 800; font-variant-numeric: tabular-nums; line-height: 1.15; }
    .kpi-cell .k-lbl { font-size: 10px; color: #475569; text-transform: uppercase; letter-spacing: 0.04em; margin-top: 2px; }
    .score-meter {
      width: 100%;
      height: 6px;
      border-radius: 999px;
      background: rgba(255, 255, 255, 0.16);
      overflow: hidden;
      margin-top: 8px;
    }
    .score-meter-fill {
      height: 100%;
      border-radius: 999px;
      background: linear-gradient(90deg, #22d3ee, #818cf8);
    }
    h2.sec-title {
      font-size: 13.5px;
      font-weight: 800;
      text-transform: uppercase;
      letter-spacing: 0.04em;
      color: #1e1b4b;
      margin: 24px 0 10px;
      padding-bottom: 6px;
      border-bottom: 2px solid #cbd5e1;
      display: flex;
      align-items: center;
      justify-content: space-between;
      break-after: avoid;
      page-break-after: avoid;
    }
    h3.sub-title {
      font-size: 12px;
      font-weight: 700;
      margin: 14px 0 6px;
      color: #0f172a;
      break-after: avoid;
      page-break-after: avoid;
    }
    .source-box {
      padding: 12px 14px;
      border-left: 4px solid #4f46e5;
      background: #f8fafc;
      border-top: 1px solid #e2e8f0;
      border-right: 1px solid #e2e8f0;
      border-bottom: 1px solid #e2e8f0;
      border-radius: 0 8px 8px 0;
      white-space: pre-wrap;
      font-size: 12px;
      overflow-wrap: anywhere;
      break-inside: avoid;
    }
    table {
      width: 100%;
      table-layout: fixed;
      border-collapse: collapse;
      margin-bottom: 16px;
      font-size: 11.5px;
    }
    thead { display: table-header-group; }
    tr { break-inside: avoid; page-break-inside: avoid; }
    tbody tr:nth-child(even) td { background: #f8fafc; }
    th {
      background: #eef2ff;
      color: #1e1b4b;
      text-align: left;
      font-size: 10px;
      font-weight: 800;
      text-transform: uppercase;
      letter-spacing: 0.04em;
      padding: 8px 10px;
      border: 1px solid #cbd5e1;
      vertical-align: middle;
    }
    td {
      padding: 8px 10px;
      border: 1px solid #e2e8f0;
      vertical-align: top;
      overflow-wrap: break-word;
      word-wrap: break-word;
    }
    th.center, td.center { text-align: center; }
    .brief-grid {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 12px;
      align-items: stretch;
    }
    .brief-card {
      border: 1px solid #cbd5e1;
      border-radius: 8px;
      padding: 11px 13px;
      background: #ffffff;
      display: flex;
      flex-direction: column;
      break-inside: avoid;
      page-break-inside: avoid;
    }
    .brief-card-head {
      display: flex;
      align-items: flex-start;
      justify-content: space-between;
      gap: 8px;
      margin-bottom: 7px;
      padding-bottom: 6px;
      border-bottom: 1px solid #f1f5f9;
    }
    .brief-card-head h4 { margin: 0; font-size: 12px; font-weight: 700; color: #0f172a; }
    .brief-card-body { font-size: 11.5px; color: #334155; overflow-wrap: break-word; }
    .badge {
      display: inline-block;
      padding: 2px 7px;
      border-radius: 999px;
      font-size: 10px;
      font-weight: 700;
      border: 1px solid transparent;
      white-space: nowrap;
    }
    .badge-green { background: #ecfdf5; color: #065f46; border-color: #a7f3d0; }
    .badge-amber { background: #fffbeb; color: #92400e; border-color: #fde68a; }
    .badge-red { background: #fff1f2; color: #9f1239; border-color: #fecdd3; }
    .badge-indigo { background: #eef2ff; color: #3730a3; border-color: #c7d2fe; }
    .badge-slate { background: #f1f5f9; color: #334155; border-color: #cbd5e1; }
    .quote {
      display: inline-block;
      max-width: 100%;
      background: #f1f5f9;
      padding: 2px 6px;
      border-radius: 4px;
      font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
      font-size: 10.5px;
      overflow-wrap: anywhere;
    }
    .answer-box {
      margin-top: 5px;
      padding: 6px 9px;
      border-radius: 6px;
      background: #ecfdf5;
      border: 1px solid #a7f3d0;
      color: #065f46;
      font-size: 11px;
    }
    .muted { color: #64748b; font-size: 10.5px; margin-top: 2px; }
    .mono { font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 10.5px; font-variant-numeric: tabular-nums; overflow-wrap: anywhere; }
    .nowrap { white-space: nowrap; }
    .center { text-align: center; }
    .red-text { color: #be123c; font-weight: 700; }
    .disclaimer {
      margin-top: 8px;
      padding: 9px 12px;
      border-radius: 8px;
      background: #fffbeb;
      border: 1px solid #fde68a;
      color: #78350f;
      font-size: 11px;
    }
    .signoff {
      margin-top: 26px;
      padding-top: 16px;
      border-top: 2px solid #e2e8f0;
      display: grid;
      grid-template-columns: repeat(3, minmax(0, 1fr));
      gap: 18px;
      break-inside: avoid;
    }
    .sig-line {
      border-top: 1px solid #94a3b8;
      margin-top: 28px;
      padding-top: 5px;
      font-size: 10.5px;
      color: #475569;
    }
    .report-footer {
      padding: 12px 28px;
      background: #f8fafc;
      border-top: 1px solid #e2e8f0;
      display: flex;
      justify-content: space-between;
      align-items: center;
      font-size: 10.5px;
      color: #64748b;
    }
    @media print {
      body { background: #ffffff; }
      .no-print { display: none !important; }
      .page { margin: 0; border: 0; border-radius: 0; box-shadow: none; max-width: none; }
      .report-header, .score-box, .badge, th, .source-box, .answer-box, .disclaimer {
        -webkit-print-color-adjust: exact;
        print-color-adjust: exact;
      }
    }
    @media (max-width: 720px) {
      .meta-grid, .score-panel, .kpi-grid, .brief-grid, .signoff { grid-template-columns: 1fr; }
    }
  </style>
</head>
<body>
  <div class="toolbar no-print">
    <div class="toolbar-brand">
      <img src="${escapeHtml(logoSrc)}" alt="IntentLock Logo" />
      <span>IntentLock Standard Report · Ready for Review or PDF Export</span>
    </div>
    <button type="button" class="print-btn" onclick="window.print()">Print / Save as PDF</button>
  </div>

  <div class="page">
    <header class="report-header">
      <div class="header-top">
        <div class="brand-lockup">
          <img class="brand-logo" src="${escapeHtml(logoSrc)}" alt="IntentLock Logo" />
          <div>
            <div class="brand-name">IntentLock</div>
            <div class="brand-tag">Capture Intent. Eliminate Assumptions. · by Team Asterisk</div>
          </div>
        </div>
        <div class="doc-pill">
          <div class="doc-type">${escapeHtml(reportSubtitle)}</div>
          <div>Document ID: <span class="mono">${escapeHtml(docId)}</span></div>
          <div>Generated: ${escapeHtml(generatedAt)}</div>
        </div>
      </div>
      <div class="project-banner">
        <div>
          <div style="font-size:10.5px;text-transform:uppercase;letter-spacing:0.06em;color:#94a3b8;font-weight:700;">Project Brief Title</div>
          <h1 class="project-title">${escapeHtml(analysis.brief.project_title)}</h1>
        </div>
        <div style="font-size:11px;color:#cbd5e1;text-align:right;">
          Domain: <strong style="color:#ffffff;">${escapeHtml(analysis.brief.project_type)}</strong>
        </div>
      </div>
    </header>

    <section class="meta-grid">
      <div class="meta-item">
        <div class="label">Client Source</div>
        <div class="val">${escapeHtml(
          emailContext?.sender_email
            ? `${emailContext.sender_name ? `${emailContext.sender_name} ` : ''}(${emailContext.sender_email})`
            : 'Direct Client Request Intake'
        )}</div>
      </div>
      <div class="meta-item">
        <div class="label">Inference Engine</div>
        <div class="val">${escapeHtml(analysis.inference.mode)} (${escapeHtml(analysis.inference.model_name)})</div>
      </div>
      <div class="meta-item">
        <div class="label">NLP Verifier</div>
        <div class="val">${escapeHtml(analysis.inference.nlp_engine)}</div>
      </div>
      <div class="meta-item">
        <div class="label">Source Size</div>
        <div class="val">${analysis.ingested.sentences.length} sentence(s) · ${analysis.ingested.char_length} chars</div>
      </div>
    </section>

    <main class="content">
      <!-- Executive Scorecard -->
      <div class="score-panel">
        <div class="score-box">
          <div style="font-size:10px;text-transform:uppercase;letter-spacing:0.06em;color:#94a3b8;">Scope Readiness</div>
          <div class="score-num">${analysis.readiness.score}<span style="font-size:15px;color:#cbd5e1;"> / 100</span></div>
          <div class="score-meter"><div class="score-meter-fill" style="width:${Math.max(0, Math.min(100, analysis.readiness.score))}%;"></div></div>
          <span class="score-band" style="background:${bandColors.bg};color:${bandColors.fg};border:1px solid ${bandColors.border};">
            ${escapeHtml(analysis.readiness.band)}
          </span>
        </div>
        <div>
          <div class="kpi-grid">${kpiCardsHtml}</div>
          <div style="font-size:11.5px;color:#334155;">${escapeHtml(analysis.readiness.summary)}</div>
        </div>
      </div>

      <div class="disclaimer">
        <strong>Verification Policy:</strong> ${escapeHtml(analysis.readiness.disclaimer)}
      </div>

      ${
        reportScope === 'full'
          ? `
      ${
        includeSourceRequest
          ? `
      <h2 class="sec-title">1. Original Client Request (Immutable Source)</h2>
      <div class="source-box">${escapeHtml(analysis.ingested.raw_text)}</div>`
          : ''
      }

      <h2 class="sec-title">2. Tri-State Evidence Audit</h2>
      <h3 class="sub-title">Confirmed Requirements — Evidence-Locked (${analysis.confirmed_requirements.length})</h3>
      ${
        analysis.confirmed_requirements.length > 0
          ? `<table>
          <colgroup><col style="width:11%"/><col style="width:31%"/><col style="width:28%"/><col style="width:15%"/><col style="width:15%"/></colgroup>
          <thead><tr><th>ID</th><th>Requirement</th><th>Exact Verbatim Quote</th><th>Source Span</th><th class="center">Gate Status</th></tr></thead>
          <tbody>${confirmedRows}</tbody>
        </table>`
          : '<p class="muted">No requirements passed independent verbatim evidence verification yet.</p>'
      }

      <h3 class="sub-title">Unclear Requirements — Clarification Required (${analysis.unclear_requirements.length})</h3>
      ${
        analysis.unclear_requirements.length > 0
          ? `<table>
          <colgroup><col style="width:20%"/><col style="width:22%"/><col style="width:29%"/><col style="width:29%"/></colgroup>
          <thead><tr><th>Ambiguous Term</th><th>Source Context</th><th>Reason &amp; Impact</th><th>Targeted Client Question</th></tr></thead>
          <tbody>${unclearRows}</tbody>
        </table>`
          : '<p class="muted">No ambiguous expressions flagged.</p>'
      }

      <h3 class="sub-title">Missing Decisions — Never Silently Assumed (${analysis.missing_requirements.length})</h3>
      ${
        analysis.missing_requirements.length > 0
          ? `<table>
          <colgroup><col style="width:11%"/><col style="width:20%"/><col style="width:27%"/><col style="width:27%"/><col style="width:15%"/></colgroup>
          <thead><tr><th class="center">Priority</th><th>Missing Decision</th><th>Why Needed &amp; Dependency</th><th>Question to Ask Client</th><th>Status</th></tr></thead>
          <tbody>${missingRows}</tbody>
        </table>`
          : '<p class="muted">All applicable ontology decisions are accounted for.</p>'
      }

      <h2 class="sec-title">3. Structured Project Brief Sections (${sections.length})</h2>
      <div class="brief-grid">${briefBlocks}</div>

      <h2 class="sec-title">4. Deliverables Checklist (${deliverables.length})</h2>
      <table>
        <colgroup><col style="width:5%"/><col style="width:9%"/><col style="width:22%"/><col style="width:24%"/><col style="width:22%"/><col style="width:18%"/></colgroup>
        <thead><tr><th class="center">#</th><th class="center">Status</th><th>Deliverable</th><th>Requirement Source</th><th>Acceptance Criteria</th><th>Dependencies</th></tr></thead>
        <tbody>${deliverableRows}</tbody>
      </table>

      <h2 class="sec-title">5. Prioritized Client Clarification Questionnaire (${questions.length})</h2>
      <table>
        <colgroup><col style="width:6%"/><col style="width:13%"/><col style="width:15%"/><col style="width:66%"/></colgroup>
        <thead><tr><th class="center">#</th><th class="center">Priority</th><th>Impact</th><th>Clarification Question &amp; Recorded Answer</th></tr></thead>
        <tbody>${questionRows}</tbody>
      </table>

      ${
        includeScopeShield && activeClauses.length > 0
          ? `
      <h2 class="sec-title">6. Scope Shield &amp; Boundary Clauses (${activeClauses.length})</h2>
      <table>
        <colgroup><col style="width:20%"/><col style="width:24%"/><col style="width:56%"/></colgroup>
        <thead><tr><th>Topic</th><th>Approval Status</th><th>Boundary Clause &amp; Rationale</th></tr></thead>
        <tbody>${shieldRows}</tbody>
      </table>`
          : ''
      }

      ${
        analysis.readiness.deductions.length > 0
          ? `
      <h2 class="sec-title">7. Readiness Score Deductions Breakdown</h2>
      <table>
        <colgroup><col style="width:14%"/><col style="width:41%"/><col style="width:45%"/></colgroup>
        <thead><tr><th>Deduction</th><th>Reason</th><th>Recommended Action</th></tr></thead>
        <tbody>${deductionRows}</tbody>
      </table>`
          : ''
      }`
          : ''
      }

      ${
        reportScope === 'brief'
          ? `
      <h2 class="sec-title">1. Structured Project Brief Sections (${sections.length})</h2>
      <div class="brief-grid">${briefBlocks}</div>
      ${
        includeSourceRequest
          ? `
      <h2 class="sec-title">2. Original Client Request Reference (Immutable)</h2>
      <div class="source-box">${escapeHtml(analysis.ingested.raw_text)}</div>`
          : ''
      }`
          : ''
      }

      ${
        reportScope === 'deliverables'
          ? `
      <h2 class="sec-title">Deliverables Checklist &amp; Acceptance Criteria (${deliverables.length})</h2>
      ${
        deliverables.length > 0
          ? `<table>
          <colgroup><col style="width:5%"/><col style="width:9%"/><col style="width:22%"/><col style="width:24%"/><col style="width:22%"/><col style="width:18%"/></colgroup>
          <thead><tr><th class="center">#</th><th class="center">Status</th><th>Deliverable</th><th>Requirement Source</th><th>Acceptance Criteria</th><th>Dependencies</th></tr></thead>
          <tbody>${deliverableRows}</tbody>
        </table>`
          : '<p class="muted">No deliverables generated yet.</p>'
      }`
          : ''
      }

      ${
        reportScope === 'questions'
          ? `
      <h2 class="sec-title">Prioritized Client Clarification Questionnaire (${questions.length})</h2>
      ${
        questions.length > 0
          ? `<table>
          <colgroup><col style="width:6%"/><col style="width:13%"/><col style="width:15%"/><col style="width:66%"/></colgroup>
          <thead><tr><th class="center">#</th><th class="center">Priority</th><th>Impact</th><th>Clarification Question &amp; Recorded Answer</th></tr></thead>
          <tbody>${questionRows}</tbody>
        </table>`
          : '<p class="muted">No clarification questions generated yet.</p>'
      }`
          : ''
      }

      ${
        reportScope === 'scope_shield'
          ? `
      <h2 class="sec-title">Scope Shield &amp; Boundary Clauses (${activeClauses.length})</h2>
      ${
        activeClauses.length > 0
          ? `<table>
          <colgroup><col style="width:20%"/><col style="width:24%"/><col style="width:56%"/></colgroup>
          <thead><tr><th>Topic</th><th>Approval Status</th><th>Boundary Clause &amp; Rationale</th></tr></thead>
          <tbody>${shieldRows}</tbody>
        </table>`
          : '<p class="muted">No Scope Shield clauses currently selected for export.</p>'
      }
      ${
        analysis.risk_indicators.length > 0
          ? `
      <h2 class="sec-title">Active Scope Risk Indicators (${analysis.risk_indicators.length})</h2>
      <table>
        <thead><tr><th>Detected Risk Indicator</th></tr></thead>
        <tbody>${riskRows}</tbody>
      </table>`
          : ''
      }`
          : ''
      }

      <div class="signoff">
        <div><div class="sig-line">Prepared By (Developer / Agency)</div></div>
        <div><div class="sig-line">Client Review &amp; Approval</div></div>
        <div><div class="sig-line">Approval Date</div></div>
      </div>
    </main>

    <footer class="report-footer">
      <span>Generated by <strong>IntentLock</strong> (Team Asterisk) · Zero-Assumption Scope Intelligence</span>
      <span class="mono">${escapeHtml(docId)}</span>
    </footer>
  </div>
</body>
</html>`;
}

export async function downloadStandardReport(
  opts: Omit<StandardReportOptions, 'logoSrc'> & { filenamePrefix?: string }
): Promise<void> {
  const logoSrc = await getEmbeddedLogoSrc();
  const html = buildStandardHtmlReport({ ...opts, logoSrc });
  const slug = slugifyReportName(opts.analysis.brief.project_title);
  const prefix = opts.filenamePrefix || 'intentlock-report';
  downloadFile(`${prefix}-${slug}.html`, html, 'text/html;charset=utf-8');
}

export async function printStandardReport(opts: Omit<StandardReportOptions, 'logoSrc'>): Promise<void> {
  const logoSrc = await getEmbeddedLogoSrc();
  const html = buildStandardHtmlReport({ ...opts, logoSrc });

  const iframe = document.createElement('iframe');
  iframe.setAttribute('aria-hidden', 'true');
  iframe.style.position = 'fixed';
  iframe.style.right = '0';
  iframe.style.bottom = '0';
  iframe.style.width = '0';
  iframe.style.height = '0';
  iframe.style.border = '0';
  document.body.appendChild(iframe);

  const doc = iframe.contentWindow?.document;
  if (!doc || !iframe.contentWindow) {
    document.body.removeChild(iframe);
    window.print();
    return;
  }

  doc.open();
  doc.write(html);
  doc.close();

  const cleanup = () => {
    window.setTimeout(() => {
      if (iframe.parentNode) iframe.parentNode.removeChild(iframe);
    }, 500);
  };

  window.setTimeout(() => {
    try {
      iframe.contentWindow?.focus();
      iframe.contentWindow?.print();
    } finally {
      cleanup();
    }
  }, 250);
}
