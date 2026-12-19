import React, { useMemo, useState } from 'react';
import {
  AlertTriangle,
  CheckCircle2,
  GitFork,
  HelpCircle,
  Maximize2,
  RefreshCw,
  Search,
  Table as TableIcon,
  XCircle,
  ZoomIn,
  ZoomOut,
} from 'lucide-react';
import { IntentGraphAnalytics, IntentGraphEdge, IntentGraphNode } from '../../types';

interface IntentGraphPanelProps {
  nodes: IntentGraphNode[];
  edges: IntentGraphEdge[];
  analytics: IntentGraphAnalytics;
  busy: boolean;
  onAnalyzeGraph: () => Promise<void>;
  onReviewEdge: (
    edgeId: string,
    decision: 'approved' | 'rejected' | 'converted_to_question',
    createQuestion?: boolean,
    questionText?: string,
    linkedSlot?: string
  ) => Promise<void>;
}

const NODE_COLORS: Record<string, { fill: string; stroke: string; badge: string }> = {
  confirmed_requirement: { fill: '#064e3b', stroke: '#10b981', badge: 'VERIFIED' },
  suggested_requirement: { fill: '#451a03', stroke: '#f59e0b', badge: 'UNCLEAR' },
  blocking_question: { fill: '#450a0a', stroke: '#ef4444', badge: 'BLOCKING' },
  missing_decision: { fill: '#3b0764', stroke: '#a855f7', badge: 'MISSING' },
  dependency: { fill: '#083344', stroke: '#06b6d4', badge: 'PREREQUISITE' },
  technical_component: { fill: '#0f172a', stroke: '#38bdf8', badge: 'COMPONENT' },
  deliverable: { fill: '#1e1b4b', stroke: '#6366f1', badge: 'DELIVERABLE' },
  evidence_source: { fill: '#172554', stroke: '#3b82f6', badge: 'EVIDENCE' },
  project_risk: { fill: '#4c0519', stroke: '#f43f5e', badge: 'RISK' },
};

export const IntentGraphPanel: React.FC<IntentGraphPanelProps> = ({
  nodes,
  edges,
  analytics,
  busy,
  onAnalyzeGraph,
  onReviewEdge,
}) => {
  const [viewMode, setViewMode] = useState<'graph' | 'table'>('graph');
  const [search, setSearch] = useState('');
  const [categoryFilter, setCategoryFilter] = useState('');
  const [selectedNodeKey, setSelectedNodeKey] = useState<string | null>(null);
  const [zoom, setZoom] = useState(1);
  const [pan, setPan] = useState({ x: 0, y: 0 });
  const [dragging, setDragging] = useState(false);
  const [dragOrigin, setDragOrigin] = useState({ x: 0, y: 0 });

  const filteredNodes = useMemo(() => {
    const q = search.trim().toLowerCase();
    return nodes.filter(
      (n) =>
        (!q || n.label.toLowerCase().includes(q) || n.description.toLowerCase().includes(q)) &&
        (!categoryFilter || n.ontology_slot === categoryFilter)
    );
  }, [nodes, search, categoryFilter]);

  const filteredEdges = useMemo(() => {
    const visibleKeys = new Set(filteredNodes.map((n) => n.node_key));
    return edges.filter(
      (e) =>
        (!categoryFilter || e.dependency_category === categoryFilter) &&
        (visibleKeys.has(e.source_node_key) || visibleKeys.has(e.target_node_key))
    );
  }, [edges, filteredNodes, categoryFilter]);

  // Layered layout coordinates for SVG graph
  const layout = useMemo(() => {
    const columns: Record<string, number> = {
      evidence_source: 0,
      confirmed_requirement: 1,
      suggested_requirement: 1,
      deliverable: 2,
      technical_component: 2,
      dependency: 3,
      blocking_question: 4,
      missing_decision: 4,
      project_risk: 4,
    };
    const buckets: Record<number, IntentGraphNode[]> = { 0: [], 1: [], 2: [], 3: [], 4: [] };
    filteredNodes.forEach((n) => {
      const col = columns[n.node_type] ?? 3;
      buckets[col].push(n);
    });
    const pos: Record<string, { x: number; y: number; node: IntentGraphNode }> = {};
    const colX = [110, 320, 540, 770, 990];
    Object.entries(buckets).forEach(([colIdx, list]) => {
      const c = Number(colIdx);
      list.forEach((n, idx) => {
        pos[n.node_key] = {
          x: colX[c] ?? 540,
          y: 70 + idx * 88,
          node: n,
        };
      });
    });
    const maxRows = Math.max(1, ...Object.values(buckets).map((b) => b.length));
    return { pos, width: 1140, height: Math.max(420, maxRows * 92 + 60) };
  }, [filteredNodes]);

  const selectedNode = selectedNodeKey ? nodes.find((n) => n.node_key === selectedNodeKey) : null;
  const connectedEdges = useMemo(
    () =>
      selectedNodeKey
        ? edges.filter(
            (e) => e.source_node_key === selectedNodeKey || e.target_node_key === selectedNodeKey
          )
        : [],
    [edges, selectedNodeKey]
  );

  const categories = Array.from(new Set(edges.map((e) => e.dependency_category))).sort();

  return (
    <div className="space-y-4">
      {/* Header Controls */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h3 className="text-sm font-bold flex items-center gap-2">
            <GitFork className="w-4 h-4 text-cyan-500" />
            IntentGraph — Requirement Dependency Intelligence
          </h3>
          <p className="text-xs text-slate-500">
            Explicitly documented, logically derived, and AI-suggested dependencies. Unapproved suggestions stay unconfirmed.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => setViewMode(viewMode === 'graph' ? 'table' : 'graph')}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs border border-slate-300 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800"
          >
            {viewMode === 'graph' ? <TableIcon className="w-3.5 h-3.5" /> : <GitFork className="w-3.5 h-3.5" />}
            {viewMode === 'graph' ? 'Accessible Table View' : 'Interactive Graph View'}
          </button>
          <button
            type="button"
            disabled={busy}
            onClick={onAnalyzeGraph}
            className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg text-xs font-semibold bg-cyan-600 hover:bg-cyan-500 text-white disabled:opacity-50"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${busy ? 'animate-spin' : ''}`} />
            Run Dependency Scan
          </button>
        </div>
      </div>

      {/* Circular Dependency Alert */}
      {analytics.has_circular_dependency && (
        <div className="rounded-xl border border-red-500/40 bg-red-500/10 p-3 text-xs text-red-700 dark:text-red-200 flex items-center gap-2">
          <AlertTriangle className="w-4 h-4 shrink-0" />
          <span>
            <strong>Circular Dependency Detected:</strong> {analytics.cycles.map((c) => c.join(' → ')).join(' | ')}
          </span>
        </div>
      )}

      {/* Search & Filter */}
      <div className="flex flex-wrap items-center gap-2.5">
        <div className="relative flex-1 min-w-[200px]">
          <Search className="w-3.5 h-3.5 text-slate-400 absolute left-3 top-2.5" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Filter requirement nodes, dependencies, prerequisites..."
            className="w-full rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-navy-950 pl-8 pr-3 py-1.5 text-xs"
          />
        </div>
        <select
          value={categoryFilter}
          onChange={(e) => setCategoryFilter(e.target.value)}
          aria-label="Filter dependency category"
          className="rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-navy-950 px-3 py-1.5 text-xs"
        >
          <option value="">All Dependency Categories ({edges.length})</option>
          {categories.map((c) => (
            <option key={c} value={c}>
              {c.replace('_', ' ')}
            </option>
          ))}
        </select>
        <div className="text-[11px] font-mono text-slate-500">
          {analytics.summary_counts?.explicitly_documented ?? 0} Explicit ·{' '}
          {analytics.summary_counts?.logically_derived ?? 0} Derived ·{' '}
          {analytics.summary_counts?.ai_suggested ?? 0} AI Suggested ·{' '}
          <span className="text-amber-500">{analytics.summary_counts?.unresolved_prerequisites ?? 0} Unresolved</span>
        </div>
      </div>

      {nodes.length === 0 ? (
        <div className="rounded-2xl border border-dashed border-slate-300 dark:border-slate-700 p-10 text-center text-xs text-slate-500">
          Click <strong>Run Dependency Scan</strong> to build the Requirement Knowledge Graph and uncover hidden technical, security, and operational dependencies.
        </div>
      ) : viewMode === 'graph' ? (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
          <div className="lg:col-span-8 rounded-2xl border border-slate-200 dark:border-slate-800 bg-slate-950 text-slate-100 overflow-hidden relative">
            <div className="flex items-center justify-between px-3 py-2 border-b border-slate-800 bg-slate-900/90 text-[11px]">
              <span className="font-mono text-slate-400">
                Drag canvas to pan · Click node to inspect dependency chains &amp; evidence
              </span>
              <div className="flex items-center gap-1">
                <button
                  type="button"
                  onClick={() => setZoom((z) => Math.max(0.5, Number((z - 0.15).toFixed(2))))}
                  className="p-1 rounded hover:bg-slate-800"
                  aria-label="Zoom out"
                >
                  <ZoomOut className="w-3.5 h-3.5" />
                </button>
                <span className="font-mono w-10 text-center">{Math.round(zoom * 100)}%</span>
                <button
                  type="button"
                  onClick={() => setZoom((z) => Math.min(2, Number((z + 0.15).toFixed(2))))}
                  className="p-1 rounded hover:bg-slate-800"
                  aria-label="Zoom in"
                >
                  <ZoomIn className="w-3.5 h-3.5" />
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setZoom(1);
                    setPan({ x: 0, y: 0 });
                  }}
                  className="p-1 rounded hover:bg-slate-800"
                  aria-label="Reset view"
                >
                  <Maximize2 className="w-3.5 h-3.5" />
                </button>
              </div>
            </div>

            <div
              className="h-[440px] cursor-grab active:cursor-grabbing overflow-hidden"
              onMouseDown={(e) => {
                setDragging(true);
                setDragOrigin({ x: e.clientX - pan.x, y: e.clientY - pan.y });
              }}
              onMouseMove={(e) => {
                if (dragging) setPan({ x: e.clientX - dragOrigin.x, y: e.clientY - dragOrigin.y });
              }}
              onMouseUp={() => setDragging(false)}
              onMouseLeave={() => setDragging(false)}
            >
              <svg width="100%" height="100%" viewBox={`0 0 ${layout.width} ${layout.height}`}>
                <defs>
                  <marker id="arrow-cyan" markerWidth="8" markerHeight="8" refX="7" refY="3" orient="auto">
                    <path d="M0,0 L0,6 L8,3 z" fill="#22d3ee" />
                  </marker>
                  <marker id="arrow-red" markerWidth="8" markerHeight="8" refX="7" refY="3" orient="auto">
                    <path d="M0,0 L0,6 L8,3 z" fill="#f43f5e" />
                  </marker>
                </defs>
                <g transform={`translate(${pan.x}, ${pan.y}) scale(${zoom})`}>
                  {/* Edges */}
                  {filteredEdges.map((e) => {
                    const p1 = layout.pos[e.source_node_key];
                    const p2 = layout.pos[e.target_node_key];
                    if (!p1 || !p2) return null;
                    const highlighted =
                      selectedNodeKey &&
                      (e.source_node_key === selectedNodeKey || e.target_node_key === selectedNodeKey);
                    const isDanger = e.relationship_type === 'Conflicts With' || e.relationship_type === 'Blocks';
                    return (
                      <g key={e.id} opacity={selectedNodeKey && !highlighted ? 0.25 : 0.9}>
                        <line
                          x1={p1.x + 88}
                          y1={p1.y + 24}
                          x2={p2.x - 88}
                          y2={p2.y + 24}
                          stroke={isDanger ? '#f43f5e' : e.review_status === 'approved' ? '#10b981' : '#22d3ee'}
                          strokeWidth={highlighted ? 2.6 : 1.4}
                          strokeDasharray={e.derivation_type === 'logically_derived' ? '5 3' : undefined}
                          markerEnd={isDanger ? 'url(#arrow-red)' : 'url(#arrow-cyan)'}
                        />
                        <text
                          x={(p1.x + p2.x) / 2}
                          y={(p1.y + p2.y) / 2 + 18}
                          fill="#94a3b8"
                          fontSize="9"
                          textAnchor="middle"
                        >
                          {e.relationship_type}
                        </text>
                      </g>
                    );
                  })}

                  {/* Nodes */}
                  {Object.values(layout.pos).map(({ x, y, node }) => {
                    const palette = NODE_COLORS[node.node_type] || NODE_COLORS.dependency;
                    const selected = selectedNodeKey === node.node_key;
                    return (
                      <g
                        key={node.node_key}
                        transform={`translate(${x - 88}, ${y})`}
                        onClick={() => setSelectedNodeKey(node.node_key)}
                        className="cursor-pointer"
                      >
                        <rect
                          width="176"
                          height="52"
                          rx="10"
                          fill={palette.fill}
                          stroke={selected ? '#ffffff' : palette.stroke}
                          strokeWidth={selected ? 2.5 : 1.3}
                        />
                        <text x="10" y="16" fill={palette.stroke} fontSize="8" fontWeight="700">
                          {palette.badge}
                        </text>
                        <text x="10" y="34" fill="#f8fafc" fontSize="10.5" fontWeight="600">
                          {node.label.length > 24 ? `${node.label.slice(0, 23)}…` : node.label}
                        </text>
                      </g>
                    );
                  })}
                </g>
              </svg>
            </div>
          </div>

          {/* Selected Node & Dependency Chain Inspector */}
          <div className="lg:col-span-4 rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-navy-900 p-4 space-y-3 text-xs">
            <h4 className="font-bold text-xs uppercase text-slate-500">Node &amp; Dependency Inspector</h4>
            {!selectedNode ? (
              <div className="space-y-2 text-slate-500">
                <p>Select any node on the graph to inspect its verification status, downstream dependency chain, and evidence.</p>
                {analytics.critical_prerequisites.length > 0 && (
                  <div className="pt-2 border-t border-slate-200 dark:border-slate-800 space-y-1.5">
                    <div className="font-semibold text-amber-500">Critical Missing Prerequisites:</div>
                    {analytics.critical_prerequisites.slice(0, 5).map((cp) => (
                      <button
                        key={cp.node_key}
                        type="button"
                        onClick={() => setSelectedNodeKey(cp.node_key)}
                        className="w-full text-left px-2.5 py-1.5 rounded-lg bg-amber-500/10 border border-amber-500/25 hover:bg-amber-500/15"
                      >
                        <div className="font-semibold">{cp.label}</div>
                        <div className="text-[10px] font-mono text-slate-500">
                          {cp.verification_status} · Blocks/Required by {cp.dependent_count}
                        </div>
                      </button>
                    ))}
                  </div>
                )}
              </div>
            ) : (
              <div className="space-y-3">
                <div>
                  <div className="text-[10px] font-mono uppercase text-cyan-500">{selectedNode.node_type}</div>
                  <div className="font-bold text-sm mt-0.5">{selectedNode.label}</div>
                  <p className="text-slate-600 dark:text-slate-300 mt-1">{selectedNode.description}</p>
                  <div className="mt-1.5 text-[10px] font-mono text-slate-500">
                    Status: {selectedNode.verification_status} · Provenance: {selectedNode.provenance}
                  </div>
                </div>
                <div className="space-y-2 border-t border-slate-200 dark:border-slate-800 pt-2.5 max-h-72 overflow-y-auto">
                  <div className="font-semibold">Connected Relationships ({connectedEdges.length})</div>
                  {connectedEdges.map((edge) => (
                    <div key={edge.id} className="rounded-lg border border-slate-200 dark:border-slate-800 p-2.5 space-y-1.5">
                      <div className="flex justify-between gap-2 font-mono text-[10px]">
                        <span className="text-cyan-500 font-bold">{edge.relationship_type}</span>
                        <span>{edge.derivation_type} · {edge.review_status}</span>
                      </div>
                      <div className="text-[11px]">{edge.explanation}</div>
                      {edge.review_status === 'pending_review' && (
                        <div className="flex flex-wrap gap-1 pt-1">
                          <button
                            type="button"
                            disabled={busy}
                            onClick={() => onReviewEdge(edge.id, 'approved')}
                            className="inline-flex items-center gap-1 px-2 py-0.5 rounded bg-emerald-600 text-white text-[10px] font-semibold"
                          >
                            <CheckCircle2 className="w-3 h-3" /> Approve
                          </button>
                          <button
                            type="button"
                            disabled={busy}
                            onClick={() =>
                              onReviewEdge(
                                edge.id,
                                'converted_to_question',
                                true,
                                edge.recommended_action.replace('Convert to clarification question: ', ''),
                                edge.dependency_category
                              )
                            }
                            className="inline-flex items-center gap-1 px-2 py-0.5 rounded bg-amber-600 text-white text-[10px] font-semibold"
                          >
                            <HelpCircle className="w-3 h-3" /> Ask Client
                          </button>
                          <button
                            type="button"
                            disabled={busy}
                            onClick={() => onReviewEdge(edge.id, 'rejected')}
                            className="inline-flex items-center gap-1 px-2 py-0.5 rounded border border-red-500/40 text-red-500 text-[10px]"
                          >
                            <XCircle className="w-3 h-3" /> Reject
                          </button>
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        </div>
      ) : (
        /* Accessible Dependency Table View */
        <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-navy-900 overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-50 dark:bg-navy-950 font-mono text-[10px] uppercase text-slate-500 border-b border-slate-200 dark:border-slate-800">
              <tr>
                <th className="px-3 py-2.5">Source → Target Prerequisite</th>
                <th className="px-3 py-2.5">Relation &amp; Category</th>
                <th className="px-3 py-2.5">Derivation / Uncertainty</th>
                <th className="px-3 py-2.5">Explanation &amp; Recommended Action</th>
                <th className="px-3 py-2.5">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
              {filteredEdges.map((e) => {
                const src = nodes.find((n) => n.node_key === e.source_node_key)?.label || e.source_node_key;
                const tgt = nodes.find((n) => n.node_key === e.target_node_key)?.label || e.target_node_key;
                return (
                  <tr key={e.id}>
                    <td className="px-3 py-2.5 font-medium">
                      <div>{src}</div>
                      <div className="text-[11px] text-cyan-600 dark:text-cyan-400">→ {tgt}</div>
                    </td>
                    <td className="px-3 py-2.5 font-mono text-[11px]">
                      <div>{e.relationship_type}</div>
                      <div className="text-slate-500">{e.dependency_category}</div>
                    </td>
                    <td className="px-3 py-2.5 font-mono text-[11px]">
                      <div>{e.derivation_type}</div>
                      <div className="text-slate-500">Confidence {Math.round(e.confidence * 100)}% ({e.uncertainty})</div>
                    </td>
                    <td className="px-3 py-2.5 max-w-md">
                      <div>{e.explanation}</div>
                      {e.recommended_action && <div className="text-[11px] text-slate-500 mt-0.5">{e.recommended_action}</div>}
                    </td>
                    <td className="px-3 py-2.5 space-x-1 whitespace-nowrap">
                      <span className="font-mono text-[10px] px-1.5 py-0.5 rounded bg-slate-100 dark:bg-slate-800 mr-1">
                        {e.review_status}
                      </span>
                      {e.review_status === 'pending_review' && (
                        <>
                          <button
                            type="button"
                            disabled={busy}
                            onClick={() => onReviewEdge(e.id, 'approved')}
                            className="px-2 py-1 rounded bg-emerald-600 text-white text-[10px]"
                          >
                            Approve
                          </button>
                          <button
                            type="button"
                            disabled={busy}
                            onClick={() =>
                              onReviewEdge(e.id, 'converted_to_question', true, e.recommended_action, e.dependency_category)
                            }
                            className="px-2 py-1 rounded bg-amber-600 text-white text-[10px]"
                          >
                            Ask Client
                          </button>
                          <button
                            type="button"
                            disabled={busy}
                            onClick={() => onReviewEdge(e.id, 'rejected')}
                            className="px-2 py-1 rounded border border-red-500/40 text-red-500 text-[10px]"
                          >
                            Reject
                          </button>
                        </>
                      )}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
};
