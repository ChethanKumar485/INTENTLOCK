"""Feature 3: IntentTwin — Requirement Digital Twin, Three-Point PERT & Critical Path Simulation."""

from __future__ import annotations

import math
import re
from typing import Any, Dict, List, Optional, Tuple

from app.intelligence.conflict_dna import normalize_budget_values, normalize_durations_days


def _default_task_points(text: str) -> Tuple[float, float, float, List[str]]:
    """Return (optimistic_h, most_likely_h, pessimistic_h, tags) cleanly marked as editable defaults."""
    low = text.lower()
    if re.search(r"\b(payment|stripe|razorpay|checkout|billing|upi)\b", low):
        return (18.0, 28.0, 44.0, ["payments", "security"])
    if re.search(r"\b(auth|login|signup|oauth|rbac)\b", low):
        return (12.0, 20.0, 32.0, ["auth", "security"])
    if re.search(r"\b(delivery|tracking|courier|shipping|logistics)\b", low):
        return (14.0, 24.0, 40.0, ["integrations", "fulfillment"])
    if re.search(r"\b(product|catalog|inventory|cart|ecommerce|e-?commerce)\b", low):
        return (16.0, 26.0, 42.0, ["catalog", "data"])
    if re.search(r"\b(admin|dashboard|analytics|report)\b", low):
        return (10.0, 16.0, 26.0, ["admin"])
    return (8.0, 14.0, 22.0, ["core"])


def build_digital_twin_snapshot(
    *,
    project: Dict[str, Any],
    graph_data: Optional[Dict[str, Any]] = None,
    risk_data: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Capture an isolated Digital Twin representation from project requirements, deliverables, graph & risk."""
    reqs = [r for r in (project.get("requirements") or []) if r.get("status", "active") == "active"]
    confirmed = [r for r in reqs if r.get("state") == "confirmed"]
    deliverables = list(project.get("deliverables") or [])
    brief = project.get("brief") or {}

    combined = " ".join(
        [f"{r.get('title', '')} {r.get('description', '')} {r.get('evidence_quote', '')}" for r in reqs]
        + [str(brief)]
    )
    budgets = normalize_budget_values(combined)
    durations = normalize_durations_days(combined)

    target_budget = budgets[0][1] if budgets else None
    budget_currency = budgets[0][0] if budgets else "USD"
    target_deadline_days = min(d for d, _ in durations) if durations else None

    work_items: List[Dict[str, Any]] = []
    source_items = confirmed if confirmed else deliverables
    prev_id: Optional[str] = None
    for idx, item in enumerate(source_items):
        iid = str(item.get("id") or f"wi_{idx+1}")
        title = str(item.get("title") or item.get("name") or f"Work Item {idx+1}")
        desc = str(item.get("description") or item.get("evidence_quote") or title)
        o_h, m_h, p_h, tags = _default_task_points(f"{title} {desc}")
        deps: List[str] = []
        # Sequencing: auth before checkout/payments/delivery; catalog before payments/delivery
        if "payments" in tags or "fulfillment" in tags:
            for prior in work_items:
                if "auth" in prior["tags"] or "catalog" in prior["tags"]:
                    deps.append(prior["id"])
        if not deps and prev_id and idx > 0 and "security" in tags:
            deps.append(prev_id)

        work_items.append(
            {
                "id": iid,
                "title": title,
                "ontology_slot": item.get("ontology_slot", "functional_requirements"),
                "included": True,
                "optimistic_hours": o_h,
                "most_likely_hours": m_h,
                "pessimistic_hours": p_h,
                "depends_on": deps,
                "tags": tags,
                "effort_source": "default_configurable_heuristic",
            }
        )
        prev_id = iid

    if not work_items:
        work_items.append(
            {
                "id": "wi_core_1",
                "title": project.get("name") or "Core Project Scope",
                "ontology_slot": "project_objective",
                "included": True,
                "optimistic_hours": 16.0,
                "most_likely_hours": 24.0,
                "pessimistic_hours": 40.0,
                "depends_on": [],
                "tags": ["core"],
                "effort_source": "default_configurable_heuristic",
            }
        )

    return {
        "source_version_label": project.get("active_baseline_label") or f"draft-v{project.get('version', 1)}",
        "project_name": project.get("name", "Project"),
        "target_budget": target_budget,
        "currency": budget_currency,
        "target_deadline_days": target_deadline_days,
        "baseline_risk_score": int((risk_data or {}).get("risk_score") or 0),
        "unresolved_dependencies_count": len(((graph_data or {}).get("analytics") or {}).get("critical_prerequisites") or []),
        "work_items": work_items,
    }


def execute_simulation(
    *,
    snapshot: Dict[str, Any],
    parameters: Dict[str, Any],
) -> Dict[str, Any]:
    """Run isolated PERT + Critical Path Method (CPM) capacity & trade-off simulation."""
    assumptions: List[str] = []

    team_size = max(1, min(50, int(parameters.get("team_size") or 2)))
    hours_per_day = max(1.0, min(12.0, float(parameters.get("productive_hours_per_day") or 6.0)))
    qa_ratio = max(0.0, min(1.0, float(parameters.get("testing_overhead_ratio") if parameters.get("testing_overhead_ratio") is not None else 0.25)))
    approval_delay_days = max(0, min(60, int(parameters.get("client_approval_delay_days") or 0)))

    deadline_days = parameters.get("deadline_days")
    if deadline_days is None:
        deadline_days = snapshot.get("target_deadline_days")
    if deadline_days is None:
        assumptions.append("No project deadline supplied; feasibility against calendar cutoff marked Pending Input.")

    budget_cap = parameters.get("budget")
    if budget_cap is None:
        budget_cap = snapshot.get("target_budget")
    currency = str(parameters.get("currency") or snapshot.get("currency") or "USD")
    if budget_cap is None:
        assumptions.append("No fixed client budget supplied; budget variance comparison disabled until entered.")

    hourly_rate = parameters.get("hourly_rate")
    if hourly_rate is None or float(hourly_rate) <= 0:
        hourly_rate_val: Optional[float] = None
        assumptions.append("Developer hourly rate not supplied (never fabricated); enter hourly_rate to compute cost.")
    else:
        hourly_rate_val = float(hourly_rate)

    excluded_ids = set(parameters.get("excluded_feature_ids") or [])
    added_features = list(parameters.get("added_features") or [])
    extra_integrations = list(parameters.get("added_integrations") or [])
    tech_stack_change = str(parameters.get("technology_change") or "").strip()

    # Build active simulation DAG tasks
    tasks: List[Dict[str, Any]] = []
    for wi in snapshot.get("work_items") or []:
        if wi["id"] in excluded_ids:
            continue
        t_copy = dict(wi)
        if parameters.get("effort_overrides") and wi["id"] in parameters["effort_overrides"]:
            ov = parameters["effort_overrides"][wi["id"]]
            t_copy["optimistic_hours"] = float(ov.get("optimistic_hours", t_copy["optimistic_hours"]))
            t_copy["most_likely_hours"] = float(ov.get("most_likely_hours", t_copy["most_likely_hours"]))
            t_copy["pessimistic_hours"] = float(ov.get("pessimistic_hours", t_copy["pessimistic_hours"]))
            t_copy["effort_source"] = "user_override"
        else:
            assumptions.append(f"Task '{t_copy['title']}' uses editable default PERT baseline ({t_copy['optimistic_hours']}/{t_copy['most_likely_hours']}/{t_copy['pessimistic_hours']}h).")
        tasks.append(t_copy)

    for idx, af in enumerate(added_features):
        title = af.get("title") if isinstance(af, dict) else str(af)
        o_h = float(af.get("optimistic_hours", 12.0)) if isinstance(af, dict) else 12.0
        m_h = float(af.get("most_likely_hours", 20.0)) if isinstance(af, dict) else 20.0
        p_h = float(af.get("pessimistic_hours", 34.0)) if isinstance(af, dict) else 34.0
        tasks.append(
            {
                "id": f"sim_add_{idx+1}",
                "title": f"[Simulated Add] {title}",
                "optimistic_hours": o_h,
                "most_likely_hours": m_h,
                "pessimistic_hours": p_h,
                "depends_on": [tasks[0]["id"]] if tasks else [],
                "tags": ["simulated_add"],
                "effort_source": "what_if_scenario",
            }
        )

    for idx, integ in enumerate(extra_integrations):
        tasks.append(
            {
                "id": f"sim_int_{idx+1}",
                "title": f"[Simulated Integration] {integ}",
                "optimistic_hours": 10.0,
                "most_likely_hours": 16.0,
                "pessimistic_hours": 28.0,
                "depends_on": [tasks[0]["id"]] if tasks else [],
                "tags": ["integration"],
                "effort_source": "what_if_scenario",
            }
        )

    if tech_stack_change:
        tasks.append(
            {
                "id": "sim_tech_shift",
                "title": f"[Architecture Change] {tech_stack_change}",
                "optimistic_hours": 8.0,
                "most_likely_hours": 14.0,
                "pessimistic_hours": 24.0,
                "depends_on": [],
                "tags": ["architecture"],
                "effort_source": "what_if_scenario",
            }
        )

    active_ids = {t["id"] for t in tasks}
    task_map: Dict[str, Dict[str, Any]] = {}
    excluded_dep_conflict = False
    for t in tasks:
        o, m, p = float(t["optimistic_hours"]), float(t["most_likely_hours"]), float(t["pessimistic_hours"])
        expected = round((o + 4.0 * m + p) / 6.0, 2)
        sd = round((p - o) / 6.0, 2)
        raw_deps = [d for d in (t.get("depends_on") or []) if d != t["id"]]
        for d in raw_deps:
            if d in excluded_ids:
                excluded_dep_conflict = True
                assumptions.append(
                    f"Dependency conflict: '{t['title']}' depends on excluded prerequisite '{d}'."
                )
        deps = [d for d in raw_deps if d in active_ids]
        task_map[t["id"]] = {
            **t,
            "depends_on": deps,
            "expected_hours": expected,
            "std_dev_hours": sd,
        }

    # Critical Path Method (CPM) forward pass on DAG
    in_deg = {tid: len(td["depends_on"]) for tid, td in task_map.items()}
    children: Dict[str, List[str]] = {tid: [] for tid in task_map}
    for tid, td in task_map.items():
        for dep in td["depends_on"]:
            children[dep].append(tid)

    queue = [tid for tid, deg in in_deg.items() if deg == 0]
    topo_order: List[str] = []
    while queue:
        cur = queue.pop(0)
        topo_order.append(cur)
        for nxt in children.get(cur, []):
            in_deg[nxt] -= 1
            if in_deg[nxt] == 0:
                queue.append(nxt)

    # Append any cyclic leftovers safely if manual overrides introduced one, or excluded prerequisite broken
    dependency_conflict = excluded_dep_conflict or (len(topo_order) < len(task_map))
    for tid in task_map:
        if tid not in topo_order:
            topo_order.append(tid)

    early_start: Dict[str, float] = {}
    early_finish: Dict[str, float] = {}
    for tid in topo_order:
        es = max((early_finish.get(d, 0.0) for d in task_map[tid]["depends_on"]), default=0.0)
        early_start[tid] = es
        early_finish[tid] = es + task_map[tid]["expected_hours"]

    critical_path_hours = max(early_finish.values(), default=0.0)

    # Backward pass for slack & critical path tasks
    late_finish: Dict[str, float] = {}
    late_start: Dict[str, float] = {}
    for tid in reversed(topo_order):
        lf = min((late_start.get(c, critical_path_hours) for c in children.get(tid, [])), default=critical_path_hours)
        late_finish[tid] = lf
        late_start[tid] = lf - task_map[tid]["expected_hours"]

    schedule_items: List[Dict[str, Any]] = []
    critical_path_titles: List[str] = []
    for tid in topo_order:
        t = task_map[tid]
        slack = round(max(0.0, late_start[tid] - early_start[tid]), 2)
        is_crit = slack <= 0.1
        if is_crit:
            critical_path_titles.append(t["title"])
        schedule_items.append(
            {
                "id": tid,
                "title": t["title"],
                "expected_hours": t["expected_hours"],
                "optimistic_hours": t["optimistic_hours"],
                "pessimistic_hours": t["pessimistic_hours"],
                "depends_on": t["depends_on"],
                "early_start_h": round(early_start[tid], 1),
                "early_finish_h": round(early_finish[tid], 1),
                "slack_h": slack,
                "is_critical_path": is_crit,
            }
        )

    dev_expected_h = sum(t["expected_hours"] for t in task_map.values())
    dev_opt_h = sum(float(t["optimistic_hours"]) for t in task_map.values())
    dev_pess_h = sum(float(t["pessimistic_hours"]) for t in task_map.values())

    testing_hours = round(dev_expected_h * qa_ratio, 1)
    total_expected_h = round(dev_expected_h + testing_hours, 1)
    total_opt_h = round(dev_opt_h * (1.0 + qa_ratio), 1)
    total_pess_h = round(dev_pess_h * (1.0 + qa_ratio), 1)

    # Duration respects BOTH critical path floor (serial bottleneck) AND parallel capacity
    daily_team_cap = team_size * hours_per_day
    # Effective parallelism bounded at ~65% scaling efficiency beyond 1 dev
    effective_parallel_factor = 1.0 + max(0, team_size - 1) * 0.65
    serial_floor_days = (critical_path_hours * (1.0 + qa_ratio)) / max(1.0, hours_per_day * min(effective_parallel_factor, 1.5))
    capacity_days = total_expected_h / max(1.0, daily_team_cap * 0.85)
    expected_duration_days = round(max(serial_floor_days, capacity_days) + approval_delay_days, 1)
    opt_duration_days = round(max((total_opt_h / max(1.0, daily_team_cap)), expected_duration_days * 0.72) + approval_delay_days * 0.5, 1)
    pess_duration_days = round(max((total_pess_h / max(1.0, daily_team_cap * 0.75)), expected_duration_days * 1.35) + approval_delay_days, 1)

    utilization_pct = round(min(150.0, (total_expected_h / max(1.0, (deadline_days or expected_duration_days) * daily_team_cap)) * 100.0), 1)

    estimated_cost = round(total_expected_h * hourly_rate_val, 2) if hourly_rate_val is not None else None
    cost_min = round(total_opt_h * hourly_rate_val, 2) if hourly_rate_val is not None else None
    cost_max = round(total_pess_h * hourly_rate_val, 2) if hourly_rate_val is not None else None

    timeline_feasible: Optional[bool] = None
    if deadline_days is not None:
        timeline_feasible = expected_duration_days <= float(deadline_days)

    budget_feasible: Optional[bool] = None
    if budget_cap is not None and estimated_cost is not None:
        budget_feasible = estimated_cost <= float(budget_cap)

    # Simulated Risk Score Delta
    risk_score = int(snapshot.get("baseline_risk_score") or 30)
    risk_score += len(added_features) * 5 + len(extra_integrations) * 6 + approval_delay_days // 3
    risk_score -= min(15, len(excluded_ids) * 4)
    if team_size >= 3 and len(tasks) >= 3:
        risk_score -= 4
    if timeline_feasible is False:
        risk_score += 14
    if budget_feasible is False:
        risk_score += 14
    if dependency_conflict:
        risk_score += 12
    simulated_risk = max(0, min(100, risk_score))

    return {
        "is_estimate_notice": "Isolated What-If Simulation Output — Estimates depend on stated assumptions and are not guaranteed outcomes.",
        "included_feature_count": len(tasks),
        "excluded_feature_count": len(excluded_ids),
        "dev_effort_hours": round(dev_expected_h, 1),
        "testing_effort_hours": testing_hours,
        "total_effort_hours": total_expected_h,
        "optimistic_effort_hours": total_opt_h,
        "pessimistic_effort_hours": total_pess_h,
        "critical_path_hours": round(critical_path_hours, 1),
        "critical_path_tasks": critical_path_titles,
        "expected_duration_days": expected_duration_days,
        "optimistic_duration_days": opt_duration_days,
        "pessimistic_duration_days": pess_duration_days,
        "target_deadline_days": deadline_days,
        "timeline_feasible": timeline_feasible,
        "team_size": team_size,
        "resource_utilization_pct": utilization_pct,
        "currency": currency,
        "hourly_rate": hourly_rate_val,
        "estimated_cost": estimated_cost,
        "estimated_cost_range": [cost_min, cost_max] if estimated_cost is not None else None,
        "target_budget": budget_cap,
        "budget_feasible": budget_feasible,
        "simulated_risk_score": simulated_risk,
        "dependency_conflict": dependency_conflict,
        "schedule": schedule_items,
        "assumptions": list(dict.fromkeys(assumptions)),
    }


def compare_scenarios(scenarios: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Produce deterministic trade-off comparison across Baseline + saved What-If scenarios."""
    if not scenarios:
        return {"items": [], "tradeoffs": []}
    baseline = next((s for s in scenarios if s.get("is_baseline")), scenarios[0])
    b_res = baseline.get("results") or {}
    b_dur = float(b_res.get("expected_duration_days") or 0)
    b_eff = float(b_res.get("total_effort_hours") or 0)
    b_risk = int(b_res.get("simulated_risk_score") or 0)

    items = []
    tradeoffs = []
    for sc in scenarios:
        res = sc.get("results") or {}
        dur = float(res.get("expected_duration_days") or 0)
        eff = float(res.get("total_effort_hours") or 0)
        rsk = int(res.get("simulated_risk_score") or 0)
        items.append(
            {
                "id": sc["id"],
                "name": sc["name"],
                "is_baseline": sc.get("is_baseline", False),
                "included_feature_count": res.get("included_feature_count", 0),
                "total_effort_hours": eff,
                "testing_effort_hours": res.get("testing_effort_hours", 0),
                "expected_duration_days": dur,
                "estimated_cost": res.get("estimated_cost"),
                "currency": res.get("currency", "USD"),
                "simulated_risk_score": rsk,
                "timeline_feasible": res.get("timeline_feasible"),
                "budget_feasible": res.get("budget_feasible"),
                "delta_duration_days": round(dur - b_dur, 1),
                "delta_effort_hours": round(eff - b_eff, 1),
                "delta_risk_score": rsk - b_risk,
            }
        )
        if not sc.get("is_baseline"):
            tradeoffs.append(
                f"'{sc['name']}' vs Baseline: {round(dur - b_dur, 1):+g} days duration, "
                f"{round(eff - b_eff, 1):+g}h effort, {rsk - b_risk:+d} risk score."
            )
    return {"baseline_id": baseline["id"], "items": items, "tradeoffs": tradeoffs}
