import { AnalysisResponse, BriefSection, ClarificationQuestion, DeliverableItem, ScopeShieldClause } from '../types';

export function buildMarkdownBrief(
  data: AnalysisResponse,
  sections: BriefSection[],
  deliverables: DeliverableItem[],
  questions: ClarificationQuestion[],
  scopeShield: ScopeShieldClause[]
): string {
  const lines: string[] = [];
  lines.push(`# IntentLock — Standard Project Brief Report: ${data.brief.project_title}`);
  lines.push('');
  lines.push(`> **Prepared by:** IntentLock (Team Asterisk) — *Capture Intent. Eliminate Assumptions.*`);
  lines.push(`> **Generated:** ${new Date().toISOString()} | **Domain:** \`${data.brief.project_type}\` | **Readiness:** **${data.readiness.score}/100 (${data.readiness.band})**`);
  lines.push(`> **Engine:** \`${data.inference.mode}\` (${data.inference.model_name}) | **Verified Confirmed:** ${data.confirmed_requirements.length} | **Unclear:** ${data.unclear_requirements.length} | **Missing:** ${data.missing_requirements.length}`);
  lines.push('');
  lines.push('## Original Client Request (Immutable Source)');
  lines.push('```text');
  lines.push(data.ingested.raw_text);
  lines.push('```');
  lines.push('');

  for (const sec of sections) {
    lines.push(`## ${sec.title}`);
    lines.push(`*Provenance: ${sec.provenance}*`);
    lines.push('');
    lines.push(sec.content);
    lines.push('');
  }

  lines.push('## Deliverables Checklist');
  for (const d of deliverables) {
    const chk = d.completed ? 'x' : ' ';
    lines.push(`- [${chk}] **${d.name}** — *${d.provenance}*`);
    lines.push(`  - Source: ${d.requirement_source}${d.evidence_quote ? ` (\`"${d.evidence_quote}"\`)` : ''}`);
    lines.push(`  - Acceptance Criteria: ${d.acceptance_criteria}`);
    lines.push(`  - Dependencies: ${d.dependencies}`);
  }
  lines.push('');

  lines.push('## Scope Shield (Boundary Clauses)');
  for (const s of scopeShield.filter((c) => c.included)) {
    const tag = s.client_confirmed ? 'Client Confirmed' : s.label;
    lines.push(`- **[${tag}] ${s.topic}:** ${s.clause_text}`);
  }
  lines.push('');

  lines.push('## Prioritized Client Clarification Questions');
  for (const q of questions) {
    lines.push(`- **[${q.priority.toUpperCase()} · ${q.impact_area}]** ${q.question}`);
    if (q.answer?.trim()) {
      lines.push(`  - *Client Clarification:* ${q.answer.trim()}`);
    }
  }
  lines.push('');
  lines.push(`---`);
  lines.push(`*${data.readiness.disclaimer}*`);
  return lines.join('\n');
}

export function buildQuestionnaireText(questions: ClarificationQuestion[]): string {
  const groups: Array<{ key: ClarificationQuestion['priority']; label: string }> = [
    { key: 'blocking', label: 'BLOCKING QUESTIONS (Required before quoting/kickoff)' },
    { key: 'important', label: 'IMPORTANT CLARIFICATIONS' },
    { key: 'optional', label: 'OPTIONAL CLARIFICATIONS' },
  ];

  const out: string[] = ['Hi! Before we finalize the project scope and timeline, could you please confirm a few quick details?', ''];
  let n = 1;
  for (const g of groups) {
    const items = questions.filter((q) => q.priority === g.key);
    if (items.length === 0) continue;
    out.push(`*${g.label}*`);
    for (const q of items) {
      out.push(`${n}. ${q.question}`);
      if (q.answer?.trim()) {
        out.push(`   -> Recorded Answer: ${q.answer.trim()}`);
      }
      n++;
    }
    out.push('');
  }
  return out.join('\n').trim();
}

export function buildQuestionnaireEmailBody(
  questions: ClarificationQuestion[],
  options?: {
    clientName?: string;
    projectTitle?: string;
    priorityFilter?: 'all' | 'blocking' | 'blocking_important';
    onlyUnanswered?: boolean;
  }
): string {
  const onlyUnanswered = options?.onlyUnanswered ?? true;
  const filter = options?.priorityFilter ?? 'all';
  const filtered = questions.filter((q) => {
    if (onlyUnanswered && q.answer && q.answer.trim().length > 0) return false;
    if (filter === 'blocking') return q.priority === 'blocking';
    if (filter === 'blocking_important') return q.priority === 'blocking' || q.priority === 'important';
    return true;
  });

  const greetingName = options?.clientName?.trim() ? ` ${options.clientName.trim()}` : '';
  const subjNote = options?.projectTitle?.trim() ? ` regarding "${options.projectTitle.trim()}"` : '';

  const lines: string[] = [
    `Hi${greetingName},`,
    '',
    `Thank you for sharing your requirements${subjNote}. To avoid making any assumptions and ensure an accurate scope and timeline, could you please clarify the items below?`,
    '',
  ];

  const groups: Array<{ key: ClarificationQuestion['priority']; label: string }> = [
    { key: 'blocking', label: 'BLOCKING QUESTIONS (Required before quoting / kickoff)' },
    { key: 'important', label: 'IMPORTANT CLARIFICATIONS' },
    { key: 'optional', label: 'OPTIONAL CLARIFICATIONS' },
  ];

  let idx = 1;
  for (const g of groups) {
    const items = filtered.filter((q) => q.priority === g.key);
    if (items.length === 0) continue;
    lines.push(g.label);
    for (const q of items) {
      lines.push(`${idx}. ${q.question}`);
      idx++;
    }
    lines.push('');
  }

  if (idx === 1) {
    lines.push('All currently listed questions already have recorded answers.');
    lines.push('');
  }

  lines.push('You can reply directly to this email with your answers.');
  lines.push('');
  lines.push('Best regards,');
  return lines.join('\n').trim();
}

export function buildScopedMarkdownReport(
  scope: 'brief' | 'deliverables' | 'questions' | 'scope_shield',
  data: AnalysisResponse,
  sections: BriefSection[],
  deliverables: DeliverableItem[],
  questions: ClarificationQuestion[],
  scopeShield: ScopeShieldClause[]
): string {
  const header = [
    `# IntentLock — ${
      scope === 'brief'
        ? 'Project Brief Report'
        : scope === 'deliverables'
        ? 'Deliverables Checklist Report'
        : scope === 'questions'
        ? 'Client Clarification Questionnaire Report'
        : 'Scope Shield & Boundaries Report'
    }: ${data.brief.project_title}`,
    '',
    `> **Prepared by:** IntentLock (Team Asterisk) | **Generated:** ${new Date().toISOString()} | **Readiness:** ${data.readiness.score}/100 (${data.readiness.band})`,
    '',
  ];

  if (scope === 'brief') {
    for (const sec of sections) {
      header.push(`## ${sec.title}`);
      header.push(`*Provenance: ${sec.provenance}*`);
      header.push('');
      header.push(sec.content);
      header.push('');
    }
  } else if (scope === 'deliverables') {
    header.push(`## Deliverables Checklist (${deliverables.length})`);
    header.push('');
    for (const d of deliverables) {
      const chk = d.completed ? 'x' : ' ';
      header.push(`- [${chk}] **${d.name}** — *${d.provenance}*`);
      header.push(`  - Source: ${d.requirement_source}${d.evidence_quote ? ` (\`"${d.evidence_quote}"\`)` : ''}`);
      header.push(`  - Acceptance Criteria: ${d.acceptance_criteria}`);
      header.push(`  - Dependencies: ${d.dependencies}`);
    }
  } else if (scope === 'questions') {
    header.push(`## Prioritized Client Clarification Questions (${questions.length})`);
    header.push('');
    for (const q of questions) {
      header.push(`- **[${q.priority.toUpperCase()} · ${q.impact_area}]** ${q.question}`);
      if (q.answer?.trim()) {
        header.push(`  - *Client Clarification:* ${q.answer.trim()}`);
      }
    }
  } else {
    header.push('## Scope Shield (Boundary Clauses)');
    header.push('');
    for (const s of scopeShield.filter((c) => c.included)) {
      const tag = s.client_confirmed ? 'Client Confirmed' : s.label;
      header.push(`- **[${tag}] ${s.topic}:** ${s.clause_text}`);
      header.push(`  - *Rationale:* ${s.rationale}`);
    }
  }

  header.push('', '---', `*${data.readiness.disclaimer}*`);
  return header.join('\n');
}

export function buildDeliverablesText(deliverables: DeliverableItem[]): string {
  return deliverables
    .map(
      (d, idx) =>
        `${idx + 1}. [${d.completed ? 'DONE' : 'OPEN'}] ${d.name} (${d.provenance})\n   Source: ${d.requirement_source}\n   Acceptance: ${d.acceptance_criteria}`
    )
    .join('\n\n');
}

export function downloadFile(filename: string, content: string, mimeType: string): void {
  const blob = new Blob([content], { type: mimeType });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  URL.revokeObjectURL(url);
}
