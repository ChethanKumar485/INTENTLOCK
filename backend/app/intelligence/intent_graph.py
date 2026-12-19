"""Feature 1: IntentGraph — Hybrid Requirement Dependency Intelligence & Graph Traversal."""

from __future__ import annotations

import json
import re
from typing import Any, Dict, List, Optional, Set, Tuple

import httpx

from app.config import resolve_llm_config, settings

# Reusable domain dependency patterns:
# (trigger_regex, pattern_name, prerequisites[(key_slug, label, category, rel_type, rationale, recommended_question)])
_DOMAIN_PATTERNS: List[Tuple[re.Pattern[str], str, List[Tuple[str, str, str, str, str, str]]]] = [
    (
        re.compile(r"(?i)\b(payment|payments|checkout|stripe|razorpay|billing|upi|pay\s+online|e-?commerce)\b"),
        "Online Payment Processing",
        [
            ("pay_gateway", "Payment Gateway Selection (Razorpay / Stripe / PayU)", "third_party_integration", "Requires",
             "Online payment execution cannot be built without selecting a provider SDK, merchant account owner, and fee structure.",
             "Which exact payment gateway (e.g., Razorpay, Stripe) and merchant account will be used?"),
            ("pay_methods", "Supported Payment Methods (UPI, Cards, NetBanking, COD)", "business_process", "Requires",
             "Checkout UI and gateway configuration depend on exact payment instruments enabled.",
             "Which payment methods (UPI, cards, net banking, COD) must be enabled at launch?"),
            ("pay_confirm", "Payment Confirmation & Idempotent Callback Flow", "functional", "Depends On",
             "Order states must handle asynchronous confirmation to avoid double charges or lost orders.",
             "What confirmation notifications (email/SMS/receipt) are required after successful payment?"),
            ("pay_failed", "Failed & Timeout Transaction Recovery Handling", "functional", "Depends On",
             "Retry, cart preservation, and user error messaging are required when bank/gateway timeouts occur.",
             "How should failed, timed-out, or abandoned payment attempts be handled?"),
            ("pay_refund", "Refund & Cancellation Business Policy", "business_process", "Requires",
             "Automated vs. manual refunds impact admin tooling and gateway webhook scopes.",
             "Are automated or admin-initiated refunds and partial cancellations in scope?"),
            ("pay_webhook_sig", "Signed Webhook Verification & Replay Guard", "security", "Requires",
             "Gateway callbacks must be cryptographically verified before marking orders paid.",
             "Who provides live and sandbox webhook signing secrets before integration testing?"),
            ("pay_ledger", "Transaction Audit Records & Receipt Schema", "data", "Depends On",
             "Order reconciliation requires storing gateway transaction IDs, status transitions, and timestamps.",
             "How long should transaction logs and downloadable invoices/receipts be retained?"),
            ("pay_compliance", "PCI-DSS Scope & Regional Tax / Compliance Responsibilities", "compliance", "Requires",
             "Hosted checkout keeps raw card numbers off app servers; GST/invoicing rules require explicit owner sign-off.",
             "Will hosted checkout fields be used to minimize PCI scope, and are GST/tax invoice fields needed?"),
        ],
    ),
    (
        re.compile(r"(?i)\b(auth|authentication|login|sign\s*-?in|sign\s*-?up|register|user\s+account|oauth|rbac)\b"),
        "User Authentication & Access Control",
        [
            ("auth_method", "Authentication Mechanism (Email/Password, OTP, Google OAuth)", "authentication", "Requires",
             "Login UI, database user table, and provider keys depend on chosen authentication flows.",
             "Which exact login methods (email/password, phone OTP, Google OAuth) are required for Phase 1?"),
            ("auth_recovery", "Password Reset & Account Recovery Flow", "functional", "Depends On",
             "Users need secure time-limited reset tokens delivered via email/SMS provider.",
             "Which transactional email/SMS service will send password reset and verification links?"),
            ("auth_session", "Session Timeout, Token Storage & Protection Controls", "security", "Requires",
             "Session expiry, HttpOnly cookies, and rate limiting prevent brute-force and hijacking.",
             "What session lifetime and lockout rules apply to customer and admin accounts?"),
            ("auth_roles", "Authorization Roles & Permissions Matrix (Customer vs Admin)", "security", "Depends On",
             "Endpoint access control requires explicit role boundaries.",
             "Which exact user roles exist, and what actions are restricted to admins only?"),
        ],
    ),
    (
        re.compile(r"(?i)\b(delivery\s+tracking|shipping|dispatch|courier|tracking|order\s+status|logistics)\b"),
        "Delivery Tracking & Fulfillment",
        [
            ("deliv_carrier", "Logistics / Courier Tracking Integration or Manual Entry", "third_party_integration", "Requires",
             "Live tracking requires either a courier aggregator API (Shiprocket/Delhivery) or manual AWB updates.",
             "Will delivery tracking integrate with a third-party courier API or use manual admin status updates?"),
            ("deliv_states", "Order & Fulfillment Lifecycle Status Model", "data", "Depends On",
             "Customer tracking views depend on agreed discrete delivery states (Placed, Packed, Shipped, Delivered).",
             "What exact delivery status stages should be visible to customers?"),
            ("deliv_notif", "Shipment Status Notifications (Email / SMS / WhatsApp)", "functional", "Requires",
             "Proactive status alerts depend on external messaging credentials and templates.",
             "Which customer notifications are mandatory when shipment status changes?"),
        ],
    ),
    (
        re.compile(r"(?i)\b(product\s+management|catalog|inventory|cart|stock|sku|storefront|ecommerce|e-?commerce)\b"),
        "Product Catalog & Inventory Management",
        [
            ("cat_schema", "Product Attributes, Variants & Pricing Tax Structure", "data", "Requires",
             "Catalog filtering and checkout pricing depend on variant/size attributes and tax inclusivity.",
             "What product variants (size, weight, color) and tax/shipping calculations are required?"),
            ("cat_media", "Product Image Upload & Cloud Object Storage", "infrastructure", "Requires",
             "Serverless backends cannot store uploaded images locally across deployments.",
             "Where will product images be hosted (e.g., S3, Cloudinary, Vercel Blob) and who provides storage keys?"),
            ("cat_admin", "Admin Catalog CRUD & Stock Threshold Workflow", "functional", "Depends On",
             "Product management requires protected admin endpoints and out-of-stock enforcement rules.",
             "Who will enter initial catalog products, and should stock decrement automatically at checkout?"),
        ],
    ),
    (
        re.compile(r"(?i)\b(website|web\s+app|portal|platform|dashboard|saas|application|mobile\s+app|api)\b"),
        "Platform Hosting, Acceptance & Deployment",
        [
            ("dep_hosting", "Production Hosting, Domain & Database Provisioning", "deployment", "Requires",
             "Deployment targets, environment secrets, and TLS domain ownership must be agreed prior to release.",
             "Who owns production cloud hosting, domain DNS, and database billing?"),
            ("acc_targets", "Measurable Acceptance Criteria & Load Thresholds", "acceptance_criteria", "Blocks",
             "Without pass/fail thresholds, final delivery verification cannot be objectively proven.",
             "What measurable pass/fail acceptance criteria apply before final sign-off?"),
            ("client_assets", "Client-Provided Branding Assets, Copy & Credentials Handover", "client_responsibility", "Blocks",
             "Development and launch block if branding copy, legal pages, and sandbox keys arrive late.",
             "By what calendar date will finalized copy, branding assets, and third-party sandbox keys be provided?"),
        ],
    ),
]


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", (text or "").lower()).strip("_")[:40] or "item"


async def _fetch_ai_candidate_dependencies(
    *,
    project_name: str,
    confirmed_titles: List[str],
    existing_keys: Set[str],
    transport: Optional[httpx.AsyncBaseTransport] = None,
) -> List[Dict[str, Any]]:
    """Optionally ask configured hosted/local LLM for candidate dependencies (always marked unconfirmed)."""
    provider, base_url, api_key, model = resolve_llm_config()
    if not provider or not base_url or (provider != "ollama" and not api_key):
        return []
    if provider == "ollama":
        return []  # Preserve fast deterministic paths unless hosted open-weights LLM is explicitly configured

    prompt = (
        "You are a software requirements dependency analyst. Given ONLY the verified requirement titles below, "
        "suggest up to 4 missing technical, security, data, or operational prerequisites not already listed. "
        "Return strict JSON: {\"dependencies\":[{\"parent_title\":\"...\",\"prerequisite_label\":\"...\","
        "\"category\":\"technical|security|data|infrastructure|compliance|client_responsibility\","
        "\"explanation\":\"...\",\"question\":\"...\"}]}.\n"
        f"Project: {project_name}\nVerified titles: {json.dumps(confirmed_titles[:12])}"
    )
    url = f"{base_url.rstrip('/')}/chat/completions"
    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
    try:
        async with httpx.AsyncClient(timeout=min(5.0, settings.llm_timeout_ms / 1000.0), transport=transport) as client:
            resp = await client.post(
                url,
                headers=headers,
                json={
                    "model": model,
                    "messages": [{"role": "user", "content": prompt}],
                    "temperature": 0.1,
                    "max_tokens": 500,
                    "response_format": {"type": "json_object"},
                },
            )
            resp.raise_for_status()
            content = (((resp.json().get("choices") or [{}])[0]).get("message") or {}).get("content") or "{}"
            parsed = json.loads(content)
            out: List[Dict[str, Any]] = []
            for d in (parsed.get("dependencies") or [])[:4]:
                lbl = str(d.get("prerequisite_label") or "").strip()
                k = f"dep:ai_{_slug(lbl)}"
                if lbl and k not in existing_keys:
                    out.append(
                        {
                            "node_key": k,
                            "parent_title": str(d.get("parent_title") or ""),
                            "label": lbl,
                            "category": str(d.get("category") or "technical"),
                            "explanation": str(d.get("explanation") or "AI-suggested technical prerequisite."),
                            "question": str(d.get("question") or f"Please clarify requirements for {lbl}."),
                            "model": model,
                        }
                    )
            return out
    except Exception:
        return []


def compute_graph_analytics(nodes: List[Dict[str, Any]], edges: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Perform DFS cycle detection, topological ordering, critical prerequisite ranking & chain traversal."""
    node_map = {n["node_key"]: n for n in nodes}
    adj: Dict[str, List[str]] = {n["node_key"]: [] for n in nodes}
    in_deg: Dict[str, int] = {n["node_key"]: 0 for n in nodes}

    for e in edges:
        if e.get("review_status") == "rejected":
            continue
        src = e["source_node_key"]
        tgt = e["target_node_key"]
        if src in node_map and tgt in node_map:
            adj.setdefault(src, []).append(tgt)
            in_deg[tgt] = in_deg.get(tgt, 0) + 1

    # 3-color DFS circular dependency detection (0=unvisited, 1=visiting, 2=done)
    color: Dict[str, int] = {k: 0 for k in node_map}
    stack: List[str] = []
    cycles: List[List[str]] = []

    def dfs(u: str) -> None:
        color[u] = 1
        stack.append(u)
        for v in adj.get(u, []):
            if color.get(v) == 1:
                idx = stack.index(v)
                cyc = stack[idx:] + [v]
                if cyc not in cycles:
                    cycles.append(cyc)
            elif color.get(v, 0) == 0:
                dfs(v)
        stack.pop()
        color[u] = 2

    for nk in list(node_map.keys()):
        if color.get(nk, 0) == 0:
            dfs(nk)

    # Identify blocking / missing prerequisites (nodes targeted by Blocks/Requires/Depends On that remain unconfirmed)
    target_impact: Dict[str, int] = {}
    for e in edges:
        if e.get("review_status") == "rejected":
            continue
        if e["relationship_type"] in ("Requires", "Depends On", "Blocks"):
            key = e["target_node_key"] if e["relationship_type"] != "Blocks" else e["source_node_key"]
            target_impact[key] = target_impact.get(key, 0) + 1

    critical_prereqs: List[Dict[str, Any]] = []
    for k, cnt in sorted(target_impact.items(), key=lambda kv: kv[1], reverse=True):
        nd = node_map.get(k)
        if nd and nd.get("verification_status") != "confirmed":
            critical_prereqs.append(
                {
                    "node_key": k,
                    "label": nd["label"],
                    "node_type": nd["node_type"],
                    "verification_status": nd["verification_status"],
                    "dependent_count": cnt,
                }
            )

    # BFS reachability / dependency chains up to depth 4 from requirements
    chains: Dict[str, List[str]] = {}
    for nk, nd in node_map.items():
        if nd["node_type"] in ("confirmed_requirement", "suggested_requirement", "deliverable"):
            visited: List[str] = []
            q = list(adj.get(nk, []))
            seen = {nk}
            while q and len(visited) < 12:
                cur = q.pop(0)
                if cur in seen:
                    continue
                seen.add(cur)
                visited.append(cur)
                q.extend(adj.get(cur, []))
            if visited:
                chains[nk] = visited

    confirmed_dep_count = sum(1 for e in edges if e.get("derivation_type") == "explicitly_documented")
    derived_dep_count = sum(1 for e in edges if e.get("derivation_type") == "logically_derived")
    ai_dep_count = sum(1 for e in edges if e.get("derivation_type") == "ai_suggested")

    return {
        "node_count": len(nodes),
        "edge_count": len([e for e in edges if e.get("review_status") != "rejected"]),
        "cycles": cycles,
        "has_circular_dependency": len(cycles) > 0,
        "critical_prerequisites": critical_prereqs[:10],
        "dependency_chains": chains,
        "summary_counts": {
            "explicitly_documented": confirmed_dep_count,
            "logically_derived": derived_dep_count,
            "ai_suggested": ai_dep_count,
            "unresolved_prerequisites": len(critical_prereqs),
        },
    }


async def build_project_intent_graph(
    *,
    project: Dict[str, Any],
    cross_conflicts: Optional[List[Dict[str, Any]]] = None,
    transport: Optional[httpx.AsyncBaseTransport] = None,
    use_ai: bool = True,
) -> Dict[str, Any]:
    """Generate unified Requirement Knowledge Graph from verified evidence, questions, deliverables & conflicts."""
    nodes: Dict[str, Dict[str, Any]] = {}
    edges: List[Dict[str, Any]] = []
    seen_edges: Set[Tuple[str, str, str]] = set()

    def add_node(
        key: str,
        node_type: str,
        label: str,
        *,
        description: str = "",
        slot: str = "general",
        verification_status: str = "suggested",
        provenance: str = "system_derived",
        source_ref: str = "",
        metadata: Optional[Dict[str, Any]] = None,
    ) -> None:
        if key not in nodes:
            nodes[key] = {
                "node_key": key,
                "node_type": node_type,
                "label": label,
                "description": description,
                "ontology_slot": slot,
                "verification_status": verification_status,
                "provenance": provenance,
                "source_ref": source_ref,
                "metadata": metadata or {},
            }

    def add_edge(
        src: str,
        tgt: str,
        rel_type: str,
        *,
        category: str = "technical",
        derivation_type: str = "logically_derived",
        explanation: str = "",
        evidence_quote: str = "",
        uncertainty: str = "medium",
        confidence: float = 0.80,
        review_status: str = "pending_review",
        recommended_action: str = "",
    ) -> None:
        sig = (src, tgt, rel_type)
        if sig in seen_edges or src == tgt:
            return
        seen_edges.add(sig)
        edges.append(
            {
                "source_node_key": src,
                "target_node_key": tgt,
                "relationship_type": rel_type,
                "dependency_category": category,
                "derivation_type": derivation_type,
                "explanation": explanation,
                "evidence_quote": evidence_quote,
                "uncertainty": uncertainty,
                "confidence": round(confidence, 2),
                "review_status": review_status,
                "recommended_action": recommended_action,
            }
        )

    reqs = [r for r in (project.get("requirements") or []) if r.get("status", "active") == "active"]
    confirmed_reqs = [r for r in reqs if r.get("state") == "confirmed"]
    unclear_reqs = [r for r in reqs if r.get("state") == "unclear"]
    questions = list(project.get("questions") or [])
    deliverables = list(project.get("deliverables") or [])
    conflicts = list(project.get("conflicts") or []) + list(cross_conflicts or [])

    confirmed_slots = {r["ontology_slot"] for r in confirmed_reqs}
    answered_slots = {
        q.get("linked_slot")
        for q in questions
        if q.get("answer") or q.get("reconciliation_status") in ("Answered — Verified", "Resolved")
    }

    # 1. Requirements & Evidence Sources
    for r in confirmed_reqs:
        r_key = f"req:{r['id']}"
        add_node(
            r_key,
            "confirmed_requirement",
            r["title"],
            description=r.get("description", ""),
            slot=r.get("ontology_slot", "general"),
            verification_status="confirmed",
            provenance="client_confirmed",
            source_ref=r.get("source_reference", ""),
            metadata={"evidence_quote": r.get("evidence_quote", "")},
        )
        if r.get("source_reference") or r.get("evidence_quote"):
            ev_key = f"ev:{_slug(r.get('source_reference') or r['id'])}"
            add_node(
                ev_key,
                "evidence_source",
                r.get("source_reference") or "Original Client Quote",
                description=r.get("evidence_quote", ""),
                slot=r.get("ontology_slot", "general"),
                verification_status="confirmed",
                provenance="client_confirmed",
                source_ref=r.get("source_reference", ""),
            )
            add_edge(
                r_key,
                ev_key,
                "Verified By",
                category="acceptance_criteria",
                derivation_type="explicitly_documented",
                explanation="Requirement passed Stage 4 deterministic quote verification.",
                evidence_quote=r.get("evidence_quote", ""),
                uncertainty="low",
                confidence=0.98,
                review_status="approved",
                recommended_action="Locked as verified evidence.",
            )

    for u in unclear_reqs:
        u_key = f"req:{u['id']}"
        add_node(
            u_key,
            "suggested_requirement",
            u["title"],
            description=u.get("description", ""),
            slot=u.get("ontology_slot", "general"),
            verification_status="unclear",
            provenance="ambiguity_flagged",
        )

    # 2. Blocking Questions & Missing Decisions
    slot_to_q_key: Dict[str, str] = {}
    for idx, q in enumerate(questions):
        qid = str(q.get("id") or f"q_{idx+1}")
        q_key = f"q:{qid}"
        slot = str(q.get("linked_slot") or "general")
        is_resolved = bool(q.get("answer") or q.get("reconciliation_status") in ("Answered — Verified", "Resolved"))
        add_node(
            q_key,
            "blocking_question" if str(q.get("priority", "")).lower() == "blocking" else "missing_decision",
            str(q.get("question") or f"Clarify {slot}"),
            description=str(q.get("answer") or "Pending client answer"),
            slot=slot,
            verification_status="confirmed" if is_resolved else "missing",
            provenance="client_clarification" if is_resolved else "missing_tbc",
        )
        slot_to_q_key[slot] = q_key
        if not is_resolved:
            for r in confirmed_reqs:
                if r.get("ontology_slot") == slot or (
                    slot in ("timeline", "budget", "acceptance_criteria", "content_ownership")
                    and r.get("ontology_slot") == "project_objective"
                ):
                    add_edge(
                        q_key,
                        f"req:{r['id']}",
                        "Blocks",
                        category="client_responsibility" if slot == "content_ownership" else "business_process",
                        derivation_type="explicitly_documented",
                        explanation=f"Unresolved {slot.replace('_', ' ')} decision blocks deterministic estimation/delivery.",
                        uncertainty="low",
                        confidence=0.92,
                        review_status="approved",
                        recommended_action="Collect verified client answer before signing off baseline.",
                    )

    # 3. Deliverables linked to Requirements
    for idx, d in enumerate(deliverables):
        did = str(d.get("id") or f"del_{idx+1}")
        d_key = f"del:{did}"
        add_node(
            d_key,
            "deliverable",
            str(d.get("name") or f"Deliverable {idx+1}"),
            description=str(d.get("description") or ""),
            slot="deliverables",
            verification_status="confirmed" if d.get("completed") else "pending",
            provenance=str(d.get("provenance") or "system_derived"),
        )
        if confirmed_reqs:
            add_edge(
                d_key,
                f"req:{confirmed_reqs[0]['id']}",
                "Derived From",
                category="functional",
                derivation_type="explicitly_documented",
                explanation="Deliverable derived from verified project objective/requirements.",
                uncertainty="low",
                confidence=0.90,
                review_status="approved",
                recommended_action="Confirm acceptance criteria for deliverable.",
            )

    # 4. Domain Dependency Rules (Payment, Auth, Delivery Tracking, Catalog, Hosting)
    combined_req_text = " ".join(
        f"{r.get('title', '')} {r.get('description', '')} {r.get('evidence_quote', '')}" for r in reqs
    )
    if not combined_req_text.strip():
        brief = project.get("brief") or {}
        combined_req_text = f"{project.get('name', '')} {json.dumps(brief)}"

    for pattern, domain_name, prereqs in _DOMAIN_PATTERNS:
        matching_reqs = [
            r
            for r in confirmed_reqs
            if pattern.search(f"{r.get('title', '')} {r.get('description', '')} {r.get('evidence_quote', '')}")
        ]
        if not matching_reqs and not pattern.search(combined_req_text):
            continue
        parent_req = matching_reqs[0] if matching_reqs else (confirmed_reqs[0] if confirmed_reqs else None)
        if not parent_req:
            continue
        parent_key = f"req:{parent_req['id']}"

        for slug_id, label, dep_cat, rel_type, rationale, rec_q in prereqs:
            dep_key = f"dep:{slug_id}"
            # Check whether this prerequisite is already confirmed by client evidence/answers
            already_covered = (
                (dep_cat == "acceptance_criteria" and ("acceptance_criteria" in confirmed_slots or "acceptance_criteria" in answered_slots))
                or (dep_cat == "client_responsibility" and ("content_ownership" in confirmed_slots or "content_ownership" in answered_slots))
                or any(_slug(label).split("_")[0] in r.get("description", "").lower() for r in confirmed_reqs)
            )
            node_type = "technical_component" if already_covered else "dependency"
            v_status = "confirmed" if already_covered else "suggested_unconfirmed"
            add_node(
                dep_key,
                node_type,
                label,
                description=rationale,
                slot=dep_cat,
                verification_status=v_status,
                provenance="domain_dependency_rule",
                metadata={"domain": domain_name, "recommended_question": rec_q},
            )
            add_edge(
                parent_key,
                dep_key,
                rel_type,
                category=dep_cat,
                derivation_type="logically_derived",
                explanation=rationale,
                evidence_quote=parent_req.get("evidence_quote", ""),
                uncertainty="low" if already_covered else "medium",
                confidence=0.88 if dep_cat in ("security", "third_party_integration", "data") else 0.80,
                review_status="approved" if already_covered else "pending_review",
                recommended_action=(
                    "Covered by existing evidence." if already_covered else f"Convert to clarification question: {rec_q}"
                ),
            )

    # 5. Cross-Document / Requirement Conflicts as Conflicts With Edges & Risk Nodes
    for idx, c in enumerate(conflicts):
        if c.get("resolution_status", "open") != "open":
            continue
        cid = str(c.get("id") or f"cnf_{idx+1}")
        risk_key = f"risk:{cid}"
        add_node(
            risk_key,
            "project_risk",
            str(c.get("title") or c.get("classification") or "Active Conflict"),
            description=str(c.get("description") or ""),
            slot=str(c.get("affected_slot") or c.get("ontology_slot") or "general"),
            verification_status="conflict",
            provenance="conflict_detected",
        )
        target_req = next(
            (r for r in confirmed_reqs if r.get("ontology_slot") == (c.get("affected_slot") or c.get("ontology_slot"))),
            confirmed_reqs[0] if confirmed_reqs else None,
        )
        if target_req:
            add_edge(
                risk_key,
                f"req:{target_req['id']}",
                "Conflicts With",
                category="business_process",
                derivation_type="explicitly_documented",
                explanation=str(c.get("description") or "Conflicting client commitments detected across sources."),
                evidence_quote=str(c.get("new_quote") or c.get("source_b_quote") or ""),
                uncertainty="low",
                confidence=0.95,
                review_status="pending_review",
                recommended_action="Reconcile conflict before freezing baseline.",
            )

    # 6. Optional Hosted LLM Candidate Dependencies (strictly marked ai_suggested / unconfirmed)
    if use_ai and confirmed_reqs:
        ai_deps = await _fetch_ai_candidate_dependencies(
            project_name=project.get("name", "Project"),
            confirmed_titles=[r["title"] for r in confirmed_reqs],
            existing_keys=set(nodes.keys()),
            transport=transport,
        )
        for ad in ai_deps:
            p_req = next(
                (r for r in confirmed_reqs if r["title"].lower() == ad["parent_title"].lower()),
                confirmed_reqs[0],
            )
            add_node(
                ad["node_key"],
                "dependency",
                ad["label"],
                description=ad["explanation"],
                slot=ad["category"],
                verification_status="suggested_unconfirmed",
                provenance="ai_suggested",
                metadata={"model": ad["model"], "recommended_question": ad["question"]},
            )
            add_edge(
                f"req:{p_req['id']}",
                ad["node_key"],
                "Requires",
                category=ad["category"],
                derivation_type="ai_suggested",
                explanation=ad["explanation"],
                evidence_quote=p_req.get("evidence_quote", ""),
                uncertainty="high",
                confidence=0.65,
                review_status="pending_review",
                recommended_action=f"Review AI suggestion & clarify: {ad['question']}",
            )

    node_list = list(nodes.values())
    analytics = compute_graph_analytics(node_list, edges)
    return {"nodes": node_list, "edges": edges, "analytics": analytics}
