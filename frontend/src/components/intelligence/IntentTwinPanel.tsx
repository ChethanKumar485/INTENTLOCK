import React, { useState } from 'react';
import {
  Cpu,
  Download,
  GitPullRequest,
  Layers,
  Play,
  Plus,
  RotateCcw,
} from 'lucide-react';
import { SimulationScenarioItem, SyncedProjectDetail } from '../../types';
import { downloadFile } from '../../utils/exporters';

interface IntentTwinPanelProps {
  project: SyncedProjectDetail;
  scenarios: SimulationScenarioItem[];
  busy: boolean;
  onCreateSnapshot: () => Promise<void>;
  onSaveScenario: (name: string, params: Record<string, unknown>) => Promise<void>;
  onConvertToScr: (scenarioId: string, title?: string) => Promise<void>;
}

export const IntentTwinPanel: React.FC<IntentTwinPanelProps> = ({
  project,
  scenarios,
  busy,
  onCreateSnapshot,
  onSaveScenario,
  onConvertToScr,
}) => {
  const [name, setName] = useState('Scenario A — Phased Scope & Team +1');
  const [teamSize, setTeamSize] = useState(3);
  const [hoursPerDay, setHoursPerDay] = useState(6);
  const [deadlineDays, setDeadlineDays] = useState<string>('45');
  const [budget, setBudget] = useState<string>('85000');
  const [currency, setCurrency] = useState('INR');
  const [hourlyRate, setHourlyRate] = useState<string>('');
  const [qaRatio, setQaRatio] = useState(0.25);
  const [approvalDelay, setApprovalDelay] = useState(2);
  const [addedFeatureInput, setAddedFeatureInput] = useState('');
  const [addedFeatures, setAddedFeatures] = useState<string[]>([]);
  const [excludedIds, setExcludedIds] = useState<string[]>([]);

  const confirmedReqs = (project.requirements || []).filter((r) => r.state === 'confirmed' && r.status === 'active');

  const handleRunScenario = async () => {
    await onSaveScenario(name.trim() || 'What-If Scenario', {
      team_size: teamSize,
      productive_hours_per_day: hoursPerDay,
      deadline_days: deadlineDays ? Number(deadlineDays) : null,
      budget: budget ? Number(budget) : null,
      currency,
      hourly_rate: hourlyRate ? Number(hourlyRate) : null,
      testing_overhead_ratio: qaRatio,
      client_approval_delay_days: approvalDelay,
      excluded_feature_ids: excludedIds,
      added_features: addedFeatures.map((t) => ({ title: t })),
      added_integrations: [],
    });
  };

  const exportReport = () => {
    const md = [
      `# IntentTwin Simulation Comparison — ${project.name}`,
      '',
      ...scenarios.map(
        (s) =>
          `## ${s.name} ${s.is_baseline ? '(Baseline)' : ''}\n` +
          `- Effort: ${s.results.total_effort_hours}h (Dev ${s.results.dev_effort_hours}h + QA ${s.results.testing_effort_hours}h)\n` +
          `- Expected Duration (CPM + PERT): ${s.results.expected_duration_days} days (Range: ${s.results.optimistic_duration_days}–${s.results.pessimistic_duration_days}d)\n` +
          `- Simulated Risk Score: ${s.results.simulated_risk_score}/100\n` +
          `- Estimated Cost: ${s.results.estimated_cost != null ? `${s.results.currency} ${s.results.estimated_cost}` : 'Not Computed (Hourly rate not supplied)'}\n`
      ),
    ].join('\n');
    downloadFile(`intenttwin-${project.id}.md`, md, 'text/markdown');
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h3 className="text-sm font-bold flex items-center gap-2">
            <Layers className="w-4 h-4 text-violet-500" />
            IntentTwin — Requirement Digital Twin &amp; What-If Simulation
          </h3>
          <p className="text-xs text-slate-500">
            Isolated PERT + Critical Path Method (CPM) simulation workspace. Approved project baselines remain strictly untouched.
          </p>
        </div>
        <div className="flex gap-2">
          {scenarios.length > 0 && (
            <button
              type="button"
              onClick={exportReport}
              className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg text-xs border border-slate-300 dark:border-slate-700"
            >
              <Download className="w-3.5 h-3.5" /> Export Simulation Report
            </button>
          )}
          <button
            type="button"
            disabled={busy}
            onClick={onCreateSnapshot}
            className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg text-xs font-semibold bg-violet-600 hover:bg-violet-500 text-white disabled:opacity-50"
          >
            <Cpu className="w-3.5 h-3.5" />
            Initialize / Refresh Baseline Twin
          </button>
        </div>
      </div>

      {/* Interactive Scenario Builder */}
      <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-navy-900 p-4 space-y-3 text-xs">
        <div className="flex items-center justify-between">
          <span className="font-bold">What-If Scenario Parameters (Isolated Sandbox)</span>
          <button
            type="button"
            onClick={() => {
              setAddedFeatures([]);
              setExcludedIds([]);
              setTeamSize(2);
              setApprovalDelay(0);
            }}
            className="inline-flex items-center gap-1 text-[11px] text-slate-500 hover:text-cyan-500"
          >
            <RotateCcw className="w-3 h-3" /> Reset Parameters
          </button>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-2.5">
          <div>
            <label className="block text-[10px] font-mono text-slate-500 mb-1">Scenario Name</label>
            <input
              type="text"
              value={name}
              onChange={(e) => setName(e.target.value)}
              className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-navy-950 px-2.5 py-1.5"
            />
          </div>
          <div>
            <label className="block text-[10px] font-mono text-slate-500 mb-1">Team Size / Hours Day</label>
            <div className="flex gap-1.5">
              <input
                type="number"
                min={1}
                max={25}
                value={teamSize}
                onChange={(e) => setTeamSize(Number(e.target.value) || 1)}
                className="w-1/2 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-navy-950 px-2 py-1.5"
              />
              <input
                type="number"
                min={2}
                max={12}
                value={hoursPerDay}
                onChange={(e) => setHoursPerDay(Number(e.target.value) || 6)}
                className="w-1/2 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-navy-950 px-2 py-1.5"
              />
            </div>
          </div>
          <div>
            <label className="block text-[10px] font-mono text-slate-500 mb-1">Deadline (Days) / QA %</label>
            <div className="flex gap-1.5">
              <input
                type="number"
                value={deadlineDays}
                onChange={(e) => setDeadlineDays(e.target.value)}
                placeholder="Days"
                className="w-1/2 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-navy-950 px-2 py-1.5"
              />
              <input
                type="number"
                step="0.05"
                min={0}
                max={1}
                value={qaRatio}
                onChange={(e) => setQaRatio(Number(e.target.value))}
                className="w-1/2 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-navy-950 px-2 py-1.5"
              />
            </div>
          </div>
          <div>
            <label className="block text-[10px] font-mono text-slate-500 mb-1">Budget &amp; Hourly Rate (Optional)</label>
            <div className="flex gap-1">
              <select
                value={currency}
                onChange={(e) => setCurrency(e.target.value)}
                className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-navy-950 px-1.5 py-1.5"
              >
                <option value="INR">INR</option>
                <option value="USD">USD</option>
                <option value="EUR">EUR</option>
              </select>
              <input
                type="number"
                value={budget}
                onChange={(e) => setBudget(e.target.value)}
                placeholder="Budget"
                className="w-24 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-navy-950 px-2 py-1.5"
              />
              <input
                type="number"
                value={hourlyRate}
                onChange={(e) => setHourlyRate(e.target.value)}
                placeholder="Rate/hr"
                className="w-20 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-navy-950 px-2 py-1.5"
              />
            </div>
          </div>
        </div>

        {/* Toggle Feature Exclusion & Additions */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-3 pt-1">
          <div className="space-y-1">
            <div className="text-[10px] font-mono uppercase text-slate-500">Include / Exclude Existing Verified Features</div>
            <div className="flex flex-wrap gap-1.5 max-h-24 overflow-y-auto">
              {confirmedReqs.map((r) => {
                const excluded = excludedIds.includes(r.id);
                return (
                  <button
                    key={r.id}
                    type="button"
                    onClick={() =>
                      setExcludedIds((prev) => (excluded ? prev.filter((x) => x !== r.id) : [...prev, r.id]))
                    }
                    className={`px-2 py-1 rounded-lg border text-[11px] ${
                      excluded
                        ? 'border-red-500/40 bg-red-500/10 text-red-500 line-through'
                        : 'border-emerald-500/30 bg-emerald-500/10 text-emerald-600 dark:text-emerald-300'
                    }`}
                  >
                    {r.title.slice(0, 34)}
                  </button>
                );
              })}
            </div>
          </div>
          <div className="space-y-1">
            <div className="text-[10px] font-mono uppercase text-slate-500">Simulate New Features &amp; Approval Delay (Days)</div>
            <div className="flex gap-2">
              <input
                type="text"
                value={addedFeatureInput}
                onChange={(e) => setAddedFeatureInput(e.target.value)}
                placeholder="Add hypothetical feature..."
                className="flex-1 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-navy-950 px-2.5 py-1"
              />
              <button
                type="button"
                onClick={() => {
                  if (addedFeatureInput.trim()) {
                    setAddedFeatures((p) => [...p, addedFeatureInput.trim()]);
                    setAddedFeatureInput('');
                  }
                }}
                className="px-2.5 py-1 rounded-lg border border-slate-300 dark:border-slate-700 inline-flex items-center gap-1"
              >
                <Plus className="w-3 h-3" /> Add
              </button>
              <input
                type="number"
                min={0}
                max={30}
                value={approvalDelay}
                onChange={(e) => setApprovalDelay(Number(e.target.value) || 0)}
                title="Client Approval Delay (Days)"
                className="w-20 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-navy-950 px-2 py-1"
              />
            </div>
            {addedFeatures.length > 0 && (
              <div className="flex flex-wrap gap-1 pt-1">
                {addedFeatures.map((af, idx) => (
                  <span key={idx} className="text-[10px] font-mono px-2 py-0.5 rounded bg-violet-500/15 text-violet-400">
                    +{af}
                  </span>
                ))}
              </div>
            )}
          </div>
        </div>

        <button
          type="button"
          disabled={busy}
          onClick={handleRunScenario}
          className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-cyan-600 hover:bg-cyan-500 text-white font-semibold disabled:opacity-50"
        >
          <Play className="w-3.5 h-3.5" />
          Run PERT + Critical Path Simulation &amp; Save Scenario
        </button>
      </div>

      {/* Scenario Comparison Table & Trade-offs */}
      {scenarios.length > 0 && (
        <div className="space-y-3">
          <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-navy-900 overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-50 dark:bg-navy-950 font-mono text-[10px] uppercase text-slate-500 border-b border-slate-200 dark:border-slate-800">
                <tr>
                  <th className="px-3 py-2.5">Scenario</th>
                  <th className="px-3 py-2.5">Total Effort (PERT)</th>
                  <th className="px-3 py-2.5">Expected Duration (CPM)</th>
                  <th className="px-3 py-2.5">Cost Estimate</th>
                  <th className="px-3 py-2.5">Simulated Risk</th>
                  <th className="px-3 py-2.5">Feasibility</th>
                  <th className="px-3 py-2.5">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                {scenarios.map((sc) => {
                  const r = sc.results;
                  return (
                    <tr key={sc.id}>
                      <td className="px-3 py-2.5 font-semibold">
                        {sc.name}{' '}
                        {sc.is_baseline && (
                          <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-slate-200 dark:bg-slate-800">
                            BASELINE
                          </span>
                        )}
                      </td>
                      <td className="px-3 py-2.5 font-mono">
                        {r.total_effort_hours}h{' '}
                        <span className="text-[10px] text-slate-500">
                          (Dev {r.dev_effort_hours}h + QA {r.testing_effort_hours}h)
                        </span>
                      </td>
                      <td className="px-3 py-2.5 font-mono">
                        {r.expected_duration_days}d{' '}
                        <span className="text-[10px] text-slate-500">
                          ({r.optimistic_duration_days}–{r.pessimistic_duration_days}d)
                        </span>
                      </td>
                      <td className="px-3 py-2.5 font-mono">
                        {r.estimated_cost != null ? `${r.currency} ${r.estimated_cost}` : 'Pending Hourly Rate'}
                      </td>
                      <td className="px-3 py-2.5 font-mono font-bold text-rose-500">
                        {r.simulated_risk_score} / 100
                      </td>
                      <td className="px-3 py-2.5 text-[11px]">
                        {r.timeline_feasible === false
                          ? 'Exceeds Deadline'
                          : r.timeline_feasible === true
                          ? 'Within Deadline'
                          : 'Deadline Unspecified'}
                      </td>
                      <td className="px-3 py-2.5">
                        {!sc.is_baseline && (
                          <button
                            type="button"
                            disabled={busy}
                            onClick={() => onConvertToScr(sc.id)}
                            className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-amber-600 hover:bg-amber-500 text-white text-[11px] font-semibold"
                          >
                            <GitPullRequest className="w-3 h-3" /> Convert to Change Request
                          </button>
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>

          {scenarios[scenarios.length - 1]?.assumptions.length > 0 && (
            <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-navy-950 p-3 text-[11px] space-y-1">
              <div className="font-bold text-slate-500">Disclosed Simulation Assumptions (Never Auto-Confirmed):</div>
              <ul className="list-disc pl-5 text-slate-500">
                {scenarios[scenarios.length - 1].assumptions.slice(0, 6).map((a, i) => (
                  <li key={i}>{a}</li>
                ))}
              </ul>
            </div>
          )}
        </div>
      )}
    </div>
  );
};
