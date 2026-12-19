"""Repository mixin extending WorkspaceRepository for IntentGraph, ConflictDNA, FailureLens, IntentTwin & ProofChain."""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from app.email.security import SecretDecryptionError, decrypt_secret, encrypt_secret


def _intel_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _intel_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:14]}"


class WorkspaceIntelligenceMixin:
    """Tenant-isolated ACID repository methods for the 5 Predictive Intelligence modules."""

    # ------------------------------------------------------------------
    # Feature 1: IntentGraph Persistence & Edge Review
    # ------------------------------------------------------------------
    def replace_project_graph(
        self,
        *,
        user_id: str,
        project_id: str,
        nodes: List[Dict[str, Any]],
        edges: List[Dict[str, Any]],
    ) -> Dict[str, Any]:
        """Store analyzed IntentGraph nodes and edges while preserving prior human reviews."""
        now = _intel_now()
        with self.db.transaction() as tx:  # type: ignore[attr-defined]
            existing_reviews = {
                (r["source_node_key"], r["target_node_key"], r["relationship_type"]): {
                    "review_status": r["review_status"],
                    "reviewed_by": r["reviewed_by"],
                    "reviewed_at": r["reviewed_at"],
                }
                for r in tx.fetchall(
                    "SELECT source_node_key, target_node_key, relationship_type, review_status, reviewed_by, reviewed_at "
                    "FROM intent_graph_edges WHERE user_id = ? AND project_id = ?",
                    (user_id, project_id),
                )
            }
            tx.execute("DELETE FROM intent_graph_edges WHERE user_id = ? AND project_id = ?", (user_id, project_id))
            tx.execute("DELETE FROM intent_graph_nodes WHERE user_id = ? AND project_id = ?", (user_id, project_id))

            for n in nodes:
                tx.execute(
                    "INSERT INTO intent_graph_nodes (id, user_id, project_id, node_key, node_type, label, "
                    "description, ontology_slot, verification_status, provenance, source_ref, metadata_json, created_at) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (
                        _intel_id("ign"),
                        user_id,
                        project_id,
                        n["node_key"],
                        n["node_type"],
                        n["label"][:180],
                        n.get("description", ""),
                        n.get("ontology_slot", "general"),
                        n.get("verification_status", "suggested"),
                        n.get("provenance", "system_derived"),
                        n.get("source_ref", ""),
                        json.dumps(n.get("metadata") or {}),
                        now,
                    ),
                )

            for e in edges:
                prev = existing_reviews.get((e["source_node_key"], e["target_node_key"], e["relationship_type"]))
                rev_status = (
                    prev["review_status"]
                    if prev and prev["review_status"] in ("approved", "rejected", "converted_to_question")
                    else e.get("review_status", "pending_review")
                )
                tx.execute(
                    "INSERT INTO intent_graph_edges (id, user_id, project_id, source_node_key, target_node_key, "
                    "relationship_type, dependency_category, derivation_type, explanation, evidence_quote, "
                    "uncertainty, confidence, review_status, recommended_action, reviewed_by, reviewed_at, created_at) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (
                        _intel_id("ige"),
                        user_id,
                        project_id,
                        e["source_node_key"],
                        e["target_node_key"],
                        e["relationship_type"],
                        e.get("dependency_category", "technical"),
                        e.get("derivation_type", "logically_derived"),
                        e.get("explanation", ""),
                        e.get("evidence_quote", ""),
                        e.get("uncertainty", "medium"),
                        float(e.get("confidence", 0.75)),
                        rev_status,
                        e.get("recommended_action", ""),
                        prev["reviewed_by"] if prev else "",
                        prev["reviewed_at"] if prev else None,
                        now,
                    ),
                )

            self._write_audit_tx(  # type: ignore[attr-defined]
                tx,
                user_id=user_id,
                actor=user_id,
                action="INTENTGRAPH_GENERATED",
                resource_type="project",
                resource_id=project_id,
                details={"nodes": len(nodes), "edges": len(edges)},
            )
        return self.get_project_graph(user_id, project_id)

    def get_project_graph(self, user_id: str, project_id: str) -> Dict[str, Any]:
        with self.db.read() as tx:  # type: ignore[attr-defined]
            nodes = tx.fetchall(
                "SELECT * FROM intent_graph_nodes WHERE user_id = ? AND project_id = ? ORDER BY created_at ASC",
                (user_id, project_id),
            )
            edges = tx.fetchall(
                "SELECT * FROM intent_graph_edges WHERE user_id = ? AND project_id = ? ORDER BY confidence DESC, created_at ASC",
                (user_id, project_id),
            )
        return {
            "nodes": [{**n, "metadata": json.loads(n.get("metadata_json") or "{}")} for n in nodes],
            "edges": edges,
        }

    def review_graph_edge(
        self,
        *,
        user_id: str,
        project_id: str,
        edge_id: str,
        decision: str,
    ) -> Optional[Dict[str, Any]]:
        if decision not in ("approved", "rejected", "converted_to_question", "pending_review"):
            raise ValueError("Invalid edge review decision.")
        now = _intel_now()
        with self.db.transaction() as tx:  # type: ignore[attr-defined]
            row = tx.fetchone(
                "SELECT * FROM intent_graph_edges WHERE id = ? AND project_id = ? AND user_id = ?",
                (edge_id, project_id, user_id),
            )
            if not row:
                return None
            tx.execute(
                "UPDATE intent_graph_edges SET review_status = ?, reviewed_by = ?, reviewed_at = ? "
                "WHERE id = ? AND project_id = ? AND user_id = ?",
                (decision, user_id, now, edge_id, project_id, user_id),
            )
            self._write_audit_tx(  # type: ignore[attr-defined]
                tx,
                user_id=user_id,
                actor=user_id,
                action="INTENTGRAPH_EDGE_REVIEWED",
                resource_type="intent_graph_edge",
                resource_id=edge_id,
                details={"decision": decision, "project_id": project_id},
            )
            updated = tx.fetchone("SELECT * FROM intent_graph_edges WHERE id = ?", (edge_id,))
        return updated

    # ------------------------------------------------------------------
    # Feature 4: ConflictDNA Documents & Cross-Document Conflicts
    # ------------------------------------------------------------------
    def save_project_document(
        self,
        *,
        user_id: str,
        project_id: str,
        title: str,
        doc_type: str,
        filename: str,
        mime_type: str,
        content_sha256: str,
        source_authority: int,
        source_author: str,
        doc_date: str,
        doc_version: str,
        extraction_status: str,
        needs_ocr_or_manual: bool,
        sanitized_text: str,
        metadata: Dict[str, Any],
    ) -> Dict[str, Any]:
        now = _intel_now()
        doc_id = _intel_id("doc")
        enc = encrypt_secret(sanitized_text) if sanitized_text else ""
        with self.db.transaction() as tx:  # type: ignore[attr-defined]
            existing = tx.fetchone(
                "SELECT * FROM project_documents WHERE project_id = ? AND content_sha256 = ? AND user_id = ?",
                (project_id, content_sha256, user_id),
            )
            if existing:
                return self._public_doc_row(existing, include_text=True)
            tx.execute(
                "INSERT INTO project_documents (id, user_id, project_id, title, doc_type, filename, mime_type, "
                "content_sha256, source_authority, source_author, doc_date, doc_version, extraction_status, "
                "needs_ocr_or_manual, sanitized_text_enc, metadata_json, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    doc_id,
                    user_id,
                    project_id,
                    title[:160],
                    doc_type,
                    filename[:180],
                    mime_type[:120],
                    content_sha256,
                    int(source_authority),
                    source_author[:120],
                    doc_date[:40],
                    doc_version[:30],
                    extraction_status,
                    1 if needs_ocr_or_manual else 0,
                    enc,
                    json.dumps(metadata),
                    now,
                ),
            )
            self._write_audit_tx(  # type: ignore[attr-defined]
                tx,
                user_id=user_id,
                actor=user_id,
                action="CONFLICTDNA_DOCUMENT_ADDED",
                resource_type="project_document",
                resource_id=doc_id,
                details={"project_id": project_id, "doc_type": doc_type, "extraction_status": extraction_status},
            )
            row = tx.fetchone("SELECT * FROM project_documents WHERE id = ?", (doc_id,))
        return self._public_doc_row(row, include_text=True)  # type: ignore

    def _public_doc_row(self, row: Dict[str, Any], include_text: bool = False) -> Dict[str, Any]:
        out = {
            "id": row["id"],
            "project_id": row["project_id"],
            "title": row["title"],
            "doc_type": row["doc_type"],
            "filename": row["filename"],
            "mime_type": row["mime_type"],
            "content_sha256": row["content_sha256"],
            "source_authority": row["source_authority"],
            "source_author": row["source_author"],
            "doc_date": row["doc_date"],
            "doc_version": row["doc_version"],
            "extraction_status": row["extraction_status"],
            "needs_ocr_or_manual": bool(row["needs_ocr_or_manual"]),
            "metadata": json.loads(row.get("metadata_json") or "{}"),
            "created_at": row["created_at"],
        }
        if include_text:
            try:
                out["sanitized_text"] = decrypt_secret(row["sanitized_text_enc"]) if row.get("sanitized_text_enc") else ""
            except SecretDecryptionError:
                out["sanitized_text"] = "[Unable to decrypt document text with current key]"
        return out

    def list_project_documents(self, user_id: str, project_id: str, include_text: bool = False) -> List[Dict[str, Any]]:
        with self.db.read() as tx:  # type: ignore[attr-defined]
            rows = tx.fetchall(
                "SELECT * FROM project_documents WHERE user_id = ? AND project_id = ? ORDER BY source_authority DESC, created_at DESC",
                (user_id, project_id),
            )
        return [self._public_doc_row(r, include_text=include_text) for r in rows]

    def replace_open_cross_conflicts(
        self,
        *,
        user_id: str,
        project_id: str,
        conflicts: List[Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        now = _intel_now()
        with self.db.transaction() as tx:  # type: ignore[attr-defined]
            resolved_sigs = {
                (r["affected_slot"], r["source_a_quote"], r["source_b_quote"])
                for r in tx.fetchall(
                    "SELECT affected_slot, source_a_quote, source_b_quote FROM cross_document_conflicts "
                    "WHERE user_id = ? AND project_id = ? AND resolution_status != 'open'",
                    (user_id, project_id),
                )
            }
            tx.execute(
                "DELETE FROM cross_document_conflicts WHERE user_id = ? AND project_id = ? AND resolution_status = 'open'",
                (user_id, project_id),
            )
            for c in conflicts:
                sig = (c.get("affected_slot", "general"), c.get("source_a_quote", ""), c.get("source_b_quote", ""))
                rev_sig = (c.get("affected_slot", "general"), c.get("source_b_quote", ""), c.get("source_a_quote", ""))
                if sig in resolved_sigs or rev_sig in resolved_sigs:
                    continue
                tx.execute(
                    "INSERT INTO cross_document_conflicts (id, user_id, project_id, conflict_category, classification, "
                    "severity, source_a_type, source_a_id, source_a_name, source_a_quote, source_a_ref, source_a_authority, "
                    "source_b_type, source_b_id, source_b_name, source_b_quote, source_b_ref, source_b_authority, "
                    "affected_slot, normalized_a, normalized_b, description, suggested_resolution, is_verified_factual, "
                    "resolution_status, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'open', ?)",
                    (
                        _intel_id("cdc"),
                        user_id,
                        project_id,
                        c["conflict_category"],
                        c["classification"],
                        c.get("severity", "high"),
                        c["source_a_type"],
                        c.get("source_a_id", ""),
                        c["source_a_name"],
                        c.get("source_a_quote", ""),
                        c.get("source_a_ref", ""),
                        int(c.get("source_a_authority", 50)),
                        c["source_b_type"],
                        c.get("source_b_id", ""),
                        c["source_b_name"],
                        c.get("source_b_quote", ""),
                        c.get("source_b_ref", ""),
                        int(c.get("source_b_authority", 50)),
                        c.get("affected_slot", "general"),
                        str(c.get("normalized_a", "")),
                        str(c.get("normalized_b", "")),
                        c.get("description", ""),
                        c.get("suggested_resolution", ""),
                        1 if c.get("is_verified_factual", True) else 0,
                        now,
                    ),
                )
        return self.list_cross_conflicts(user_id, project_id)

    def list_cross_conflicts(self, user_id: str, project_id: str) -> List[Dict[str, Any]]:
        with self.db.read() as tx:  # type: ignore[attr-defined]
            rows = tx.fetchall(
                "SELECT * FROM cross_document_conflicts WHERE user_id = ? AND project_id = ? ORDER BY created_at DESC",
                (user_id, project_id),
            )
        return [
            {
                **r,
                "is_verified_factual": bool(r["is_verified_factual"]),
                "attached_evidence": json.loads(r.get("attached_evidence_json") or "[]"),
            }
            for r in rows
        ]

    def resolve_cross_conflict(
        self,
        *,
        user_id: str,
        project_id: str,
        conflict_id: str,
        resolution_status: str,
        note: str = "",
        superseded_source: str = "",
        attached_evidence: Optional[List[str]] = None,
    ) -> Optional[Dict[str, Any]]:
        valid = {"confirmed", "false_positive", "clarification_requested", "superseded", "scr_created", "resolved"}
        if resolution_status not in valid:
            raise ValueError(f"Unsupported conflict resolution status '{resolution_status}'.")
        now = _intel_now()
        with self.db.transaction() as tx:  # type: ignore[attr-defined]
            row = tx.fetchone(
                "SELECT * FROM cross_document_conflicts WHERE id = ? AND project_id = ? AND user_id = ?",
                (conflict_id, project_id, user_id),
            )
            if not row:
                return None
            existing_att = json.loads(row.get("attached_evidence_json") or "[]")
            merged_att = existing_att + (attached_evidence or [])
            tx.execute(
                "UPDATE cross_document_conflicts SET resolution_status = ?, resolution_note = ?, "
                "superseded_source = ?, attached_evidence_json = ?, resolved_by = ?, resolved_at = ? "
                "WHERE id = ? AND project_id = ? AND user_id = ?",
                (
                    resolution_status,
                    note.strip(),
                    superseded_source.strip(),
                    json.dumps(merged_att),
                    user_id,
                    now,
                    conflict_id,
                    project_id,
                    user_id,
                ),
            )
            self._write_audit_tx(  # type: ignore[attr-defined]
                tx,
                user_id=user_id,
                actor=user_id,
                action="CONFLICTDNA_CONFLICT_RESOLVED",
                resource_type="cross_document_conflict",
                resource_id=conflict_id,
                details={"status": resolution_status, "project_id": project_id},
            )
            updated = tx.fetchone("SELECT * FROM cross_document_conflicts WHERE id = ?", (conflict_id,))
        return updated

    # ------------------------------------------------------------------
    # Feature 2: FailureLens Risk Assessments & Factors
    # ------------------------------------------------------------------
    def save_risk_assessment(
        self,
        *,
        user_id: str,
        project_id: str,
        brief_version_label: str,
        risk_score: int,
        risk_band: str,
        assessment_confidence: str,
        insufficient_inputs: List[str],
        top_factors: List[str],
        heatmap: Dict[str, Any],
        readiness_score_snapshot: int,
        explanation_summary: str,
        factors: List[Dict[str, Any]],
    ) -> Dict[str, Any]:
        now = _intel_now()
        assess_id = _intel_id("rsk")
        with self.db.transaction() as tx:  # type: ignore[attr-defined]
            tx.execute(
                "INSERT INTO risk_assessments (id, user_id, project_id, brief_version_label, risk_score, risk_band, "
                "assessment_confidence, insufficient_inputs_json, top_factors_json, heatmap_json, readiness_score_snapshot, "
                "explanation_summary, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    assess_id,
                    user_id,
                    project_id,
                    brief_version_label,
                    int(risk_score),
                    risk_band,
                    assessment_confidence,
                    json.dumps(insufficient_inputs),
                    json.dumps(top_factors),
                    json.dumps(heatmap),
                    int(readiness_score_snapshot),
                    explanation_summary,
                    now,
                ),
            )
            for f in factors:
                tx.execute(
                    "INSERT INTO risk_factors (id, assessment_id, user_id, project_id, title, category, severity, "
                    "score_contribution, triggering_condition, affected_requirements_json, supporting_evidence_json, "
                    "potential_consequences, recommended_mitigation, stakeholder, resolution_status, residual_risk_accepted, created_at) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (
                        _intel_id("rf"),
                        assess_id,
                        user_id,
                        project_id,
                        f["title"],
                        f["category"],
                        f["severity"],
                        float(f["score_contribution"]),
                        f.get("triggering_condition", ""),
                        json.dumps(f.get("affected_requirements") or []),
                        json.dumps(f.get("supporting_evidence") or []),
                        f.get("potential_consequences", ""),
                        f.get("recommended_mitigation", ""),
                        f.get("stakeholder", "Project Owner"),
                        f.get("resolution_status", "open"),
                        1 if f.get("residual_risk_accepted") else 0,
                        now,
                    ),
                )
            self._write_audit_tx(  # type: ignore[attr-defined]
                tx,
                user_id=user_id,
                actor="failure_lens",
                action="FAILURELENS_ASSESSMENT_SAVED",
                resource_type="risk_assessment",
                resource_id=assess_id,
                details={"project_id": project_id, "risk_score": risk_score, "risk_band": risk_band},
            )
        return self.get_latest_risk_assessment(user_id, project_id) or {}

    def get_latest_risk_assessment(self, user_id: str, project_id: str) -> Optional[Dict[str, Any]]:
        with self.db.read() as tx:  # type: ignore[attr-defined]
            row = tx.fetchone(
                "SELECT * FROM risk_assessments WHERE user_id = ? AND project_id = ? ORDER BY created_at DESC LIMIT 1",
                (user_id, project_id),
            )
            if not row:
                return None
            factors = tx.fetchall(
                "SELECT * FROM risk_factors WHERE assessment_id = ? AND user_id = ? ORDER BY score_contribution DESC",
                (row["id"], user_id),
            )
        return {
            "id": row["id"],
            "project_id": row["project_id"],
            "brief_version_label": row["brief_version_label"],
            "risk_score": row["risk_score"],
            "risk_band": row["risk_band"],
            "assessment_confidence": row["assessment_confidence"],
            "insufficient_inputs": json.loads(row.get("insufficient_inputs_json") or "[]"),
            "top_factors": json.loads(row.get("top_factors_json") or "[]"),
            "heatmap": json.loads(row.get("heatmap_json") or "{}"),
            "readiness_score_snapshot": row["readiness_score_snapshot"],
            "explanation_summary": row["explanation_summary"],
            "created_at": row["created_at"],
            "factors": [
                {
                    **f,
                    "affected_requirements": json.loads(f.get("affected_requirements_json") or "[]"),
                    "supporting_evidence": json.loads(f.get("supporting_evidence_json") or "[]"),
                    "residual_risk_accepted": bool(f["residual_risk_accepted"]),
                }
                for f in factors
            ],
        }

    def list_risk_history(self, user_id: str, project_id: str) -> List[Dict[str, Any]]:
        with self.db.read() as tx:  # type: ignore[attr-defined]
            rows = tx.fetchall(
                "SELECT id, brief_version_label, risk_score, risk_band, assessment_confidence, "
                "readiness_score_snapshot, explanation_summary, created_at "
                "FROM risk_assessments WHERE user_id = ? AND project_id = ? ORDER BY created_at DESC LIMIT 25",
                (user_id, project_id),
            )
        return rows

    def update_risk_factor(
        self,
        *,
        user_id: str,
        project_id: str,
        factor_id: str,
        resolution_status: str,
        stakeholder: Optional[str] = None,
        mitigation_note: str = "",
        evidence_ref: str = "",
        residual_risk_accepted: bool = False,
    ) -> Optional[Dict[str, Any]]:
        if resolution_status not in ("open", "mitigating", "resolved_with_evidence", "residual_accepted"):
            raise ValueError("Invalid risk resolution status.")
        if resolution_status == "resolved_with_evidence" and not evidence_ref.strip():
            raise ValueError("Resolving a risk requires an evidence reference or verification note.")
        now = _intel_now()
        with self.db.transaction() as tx:  # type: ignore[attr-defined]
            row = tx.fetchone(
                "SELECT * FROM risk_factors WHERE id = ? AND project_id = ? AND user_id = ?",
                (factor_id, project_id, user_id),
            )
            if not row:
                return None
            tx.execute(
                "UPDATE risk_factors SET resolution_status = ?, stakeholder = COALESCE(?, stakeholder), "
                "mitigation_note = ?, evidence_ref = ?, residual_risk_accepted = ?, resolved_at = ? "
                "WHERE id = ? AND project_id = ? AND user_id = ?",
                (
                    resolution_status,
                    stakeholder,
                    mitigation_note.strip(),
                    evidence_ref.strip(),
                    1 if (residual_risk_accepted or resolution_status == "residual_accepted") else 0,
                    now if resolution_status in ("resolved_with_evidence", "residual_accepted") else None,
                    factor_id,
                    project_id,
                    user_id,
                ),
            )
            # Recompute latest assessment score after mitigation changes
            assess_id = row["assessment_id"]
            all_factors = tx.fetchall("SELECT * FROM risk_factors WHERE assessment_id = ?", (assess_id,))
            open_contrib = sum(
                float(f["score_contribution"])
                for f in all_factors
                if f["resolution_status"] in ("open", "mitigating")
            )
            new_score = max(0, min(100, round(open_contrib)))
            new_band = (
                "Low Risk" if new_score <= 25 else "Moderate Risk" if new_score <= 50 else "High Risk" if new_score <= 75 else "Critical Risk"
            )
            tx.execute(
                "UPDATE risk_assessments SET risk_score = ?, risk_band = ? WHERE id = ?",
                (new_score, new_band, assess_id),
            )
            self._write_audit_tx(  # type: ignore[attr-defined]
                tx,
                user_id=user_id,
                actor=user_id,
                action="FAILURELENS_FACTOR_UPDATED",
                resource_type="risk_factor",
                resource_id=factor_id,
                details={"status": resolution_status, "new_score": new_score},
            )
            updated = tx.fetchone("SELECT * FROM risk_factors WHERE id = ?", (factor_id,))
        return updated

    # ------------------------------------------------------------------
    # Feature 3: IntentTwin Snapshots & What-If Scenarios
    # ------------------------------------------------------------------
    def create_simulation_snapshot(
        self,
        *,
        user_id: str,
        project_id: str,
        source_version_label: str,
        snapshot: Dict[str, Any],
    ) -> Dict[str, Any]:
        now = _intel_now()
        snap_id = _intel_id("snp")
        with self.db.transaction() as tx:  # type: ignore[attr-defined]
            tx.execute(
                "INSERT INTO simulation_snapshots (id, user_id, project_id, source_version_label, snapshot_json, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (snap_id, user_id, project_id, source_version_label, json.dumps(snapshot), now),
            )
        return {"id": snap_id, "project_id": project_id, "source_version_label": source_version_label, "snapshot": snapshot, "created_at": now}

    def get_latest_simulation_snapshot(self, user_id: str, project_id: str) -> Optional[Dict[str, Any]]:
        with self.db.read() as tx:  # type: ignore[attr-defined]
            row = tx.fetchone(
                "SELECT * FROM simulation_snapshots WHERE user_id = ? AND project_id = ? ORDER BY created_at DESC LIMIT 1",
                (user_id, project_id),
            )
        if not row:
            return None
        return {
            "id": row["id"],
            "project_id": row["project_id"],
            "source_version_label": row["source_version_label"],
            "snapshot": json.loads(row.get("snapshot_json") or "{}"),
            "created_at": row["created_at"],
        }

    def save_simulation_scenario(
        self,
        *,
        user_id: str,
        project_id: str,
        snapshot_id: Optional[str],
        name: str,
        is_baseline: bool,
        parameters: Dict[str, Any],
        results: Dict[str, Any],
        assumptions: List[str],
        scenario_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        now = _intel_now()
        with self.db.transaction() as tx:  # type: ignore[attr-defined]
            if scenario_id:
                existing = tx.fetchone(
                    "SELECT id FROM simulation_scenarios WHERE id = ? AND project_id = ? AND user_id = ?",
                    (scenario_id, project_id, user_id),
                )
                if not existing:
                    raise ValueError("Simulation scenario not found.")
                tx.execute(
                    "UPDATE simulation_scenarios SET name = ?, parameters_json = ?, results_json = ?, assumptions_json = ?, updated_at = ? "
                    "WHERE id = ? AND project_id = ? AND user_id = ?",
                    (name[:120], json.dumps(parameters), json.dumps(results), json.dumps(assumptions), now, scenario_id, project_id, user_id),
                )
                sid = scenario_id
            else:
                sid = _intel_id("scn")
                tx.execute(
                    "INSERT INTO simulation_scenarios (id, user_id, project_id, snapshot_id, name, is_baseline, "
                    "parameters_json, results_json, assumptions_json, status, created_at, updated_at) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'active', ?, ?)",
                    (
                        sid,
                        user_id,
                        project_id,
                        snapshot_id,
                        name[:120],
                        1 if is_baseline else 0,
                        json.dumps(parameters),
                        json.dumps(results),
                        json.dumps(assumptions),
                        now,
                        now,
                    ),
                )
            row = tx.fetchone("SELECT * FROM simulation_scenarios WHERE id = ?", (sid,))
        return self._serialize_scenario(row)  # type: ignore

    def list_simulation_scenarios(self, user_id: str, project_id: str) -> List[Dict[str, Any]]:
        with self.db.read() as tx:  # type: ignore[attr-defined]
            rows = tx.fetchall(
                "SELECT * FROM simulation_scenarios WHERE user_id = ? AND project_id = ? ORDER BY is_baseline DESC, created_at ASC",
                (user_id, project_id),
            )
        return [self._serialize_scenario(r) for r in rows]

    def link_scenario_change_request(self, user_id: str, project_id: str, scenario_id: str, scr_id: str) -> None:
        now = _intel_now()
        with self.db.transaction() as tx:  # type: ignore[attr-defined]
            tx.execute(
                "UPDATE simulation_scenarios SET linked_change_request_id = ?, updated_at = ? WHERE id = ? AND project_id = ? AND user_id = ?",
                (scr_id, now, scenario_id, project_id, user_id),
            )

    def _serialize_scenario(self, row: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "id": row["id"],
            "project_id": row["project_id"],
            "snapshot_id": row["snapshot_id"],
            "name": row["name"],
            "is_baseline": bool(row["is_baseline"]),
            "parameters": json.loads(row.get("parameters_json") or "{}"),
            "results": json.loads(row.get("results_json") or "{}"),
            "assumptions": json.loads(row.get("assumptions_json") or "[]"),
            "status": row["status"],
            "linked_change_request_id": row.get("linked_change_request_id"),
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
        }

    # ------------------------------------------------------------------
    # Feature 5: ProofChain Traceability Persistence
    # ------------------------------------------------------------------
    def save_proofchain_bundle(
        self,
        *,
        user_id: str,
        project_id: str,
        tasks: List[Dict[str, Any]],
        criteria: List[Dict[str, Any]],
        tests: List[Dict[str, Any]],
    ) -> Dict[str, Any]:
        now = _intel_now()
        with self.db.transaction() as tx:  # type: ignore[attr-defined]
            existing_req_tasks = {
                (r["requirement_id"], r["title"])
                for r in tx.fetchall("SELECT requirement_id, title FROM proof_tasks WHERE user_id = ? AND project_id = ?", (user_id, project_id))
            }
            for t in tasks:
                if (t.get("requirement_id", ""), t["title"]) in existing_req_tasks:
                    continue
                tx.execute(
                    "INSERT INTO proof_tasks (id, user_id, project_id, brief_version_label, requirement_id, title, "
                    "description, expected_outcome, dependencies_json, priority, estimated_hours, assigned_stakeholder, "
                    "completion_status, approval_status, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'todo', 'proposed', ?, ?)",
                    (
                        t["id"],
                        user_id,
                        project_id,
                        t.get("brief_version_label", "draft"),
                        t.get("requirement_id", ""),
                        t["title"][:180],
                        t.get("description", ""),
                        t.get("expected_outcome", ""),
                        json.dumps(t.get("dependencies") or []),
                        t.get("priority", "medium"),
                        t.get("estimated_hours"),
                        t.get("assigned_stakeholder", "Developer"),
                        now,
                        now,
                    ),
                )

            existing_ac = {
                (r["requirement_id"], r["then_clause"])
                for r in tx.fetchall("SELECT requirement_id, then_clause FROM proof_acceptance_criteria WHERE user_id = ? AND project_id = ?", (user_id, project_id))
            }
            for ac in criteria:
                if (ac.get("requirement_id", ""), ac["then_clause"]) in existing_ac:
                    continue
                tx.execute(
                    "INSERT INTO proof_acceptance_criteria (id, user_id, project_id, requirement_id, task_id, "
                    "given_clause, when_clause, then_clause, criteria_source, approval_status, met_status, created_at) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'unverified', ?)",
                    (
                        ac["id"],
                        user_id,
                        project_id,
                        ac.get("requirement_id", ""),
                        ac.get("task_id"),
                        ac["given_clause"],
                        ac["when_clause"],
                        ac["then_clause"],
                        ac.get("criteria_source", "ai_suggested"),
                        ac.get("approval_status", "pending_review"),
                        now,
                    ),
                )

            existing_tc = {
                (r["requirement_id"], r["title"])
                for r in tx.fetchall("SELECT requirement_id, title FROM proof_test_cases WHERE user_id = ? AND project_id = ?", (user_id, project_id))
            }
            for tc in tests:
                if (tc.get("requirement_id", ""), tc["title"]) in existing_tc:
                    continue
                # Non-negotiable rule: generated tests must start strictly 'Not Executed'
                tx.execute(
                    "INSERT INTO proof_test_cases (id, user_id, project_id, requirement_id, task_id, criterion_id, "
                    "title, category, preconditions, test_steps_json, expected_result, execution_status, created_at, updated_at) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'Not Executed', ?, ?)",
                    (
                        tc["id"],
                        user_id,
                        project_id,
                        tc.get("requirement_id", ""),
                        tc.get("task_id"),
                        tc.get("criterion_id"),
                        tc["title"][:180],
                        tc.get("category", "functional"),
                        tc.get("preconditions", ""),
                        json.dumps(tc.get("steps") or []),
                        tc.get("expected_result", ""),
                        now,
                        now,
                    ),
                )
        return self.get_proofchain_state(user_id, project_id)

    def get_proofchain_state(self, user_id: str, project_id: str) -> Dict[str, Any]:
        with self.db.read() as tx:  # type: ignore[attr-defined]
            tasks = tx.fetchall("SELECT * FROM proof_tasks WHERE user_id = ? AND project_id = ? ORDER BY created_at ASC", (user_id, project_id))
            criteria = tx.fetchall("SELECT * FROM proof_acceptance_criteria WHERE user_id = ? AND project_id = ? ORDER BY created_at ASC", (user_id, project_id))
            tests = tx.fetchall("SELECT * FROM proof_test_cases WHERE user_id = ? AND project_id = ? ORDER BY created_at ASC", (user_id, project_id))
            evidence = tx.fetchall("SELECT * FROM proof_delivery_evidence WHERE user_id = ? AND project_id = ? ORDER BY created_at DESC", (user_id, project_id))
            acceptances = tx.fetchall("SELECT * FROM proof_delivery_acceptances WHERE user_id = ? AND project_id = ? ORDER BY decided_at DESC", (user_id, project_id))
            gh = tx.fetchone("SELECT * FROM project_github_links WHERE user_id = ? AND project_id = ?", (user_id, project_id))
        return {
            "tasks": [{**t, "dependencies": json.loads(t.get("dependencies_json") or "[]")} for t in tasks],
            "criteria": criteria,
            "tests": [{**tc, "steps": json.loads(tc.get("test_steps_json") or "[]")} for tc in tests],
            "evidence": evidence,
            "acceptances": [{**a, "unmet_criteria": json.loads(a.get("unmet_criteria_json") or "[]")} for a in acceptances],
            "github_link": {**gh, "commit_refs": json.loads(gh.get("commit_refs_json") or "[]")} if gh else None,
        }

    def update_proof_task(
        self,
        *,
        user_id: str,
        project_id: str,
        task_id: str,
        completion_status: Optional[str] = None,
        approval_status: Optional[str] = None,
        assigned_stakeholder: Optional[str] = None,
        github_issue_ref: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        now = _intel_now()
        with self.db.transaction() as tx:  # type: ignore[attr-defined]
            row = tx.fetchone("SELECT * FROM proof_tasks WHERE id = ? AND project_id = ? AND user_id = ?", (task_id, project_id, user_id))
            if not row:
                return None
            tx.execute(
                "UPDATE proof_tasks SET completion_status = ?, approval_status = ?, assigned_stakeholder = ?, "
                "github_issue_ref = ?, updated_at = ? WHERE id = ? AND project_id = ? AND user_id = ?",
                (
                    completion_status or row["completion_status"],
                    approval_status or row["approval_status"],
                    assigned_stakeholder or row["assigned_stakeholder"],
                    github_issue_ref if github_issue_ref is not None else row["github_issue_ref"],
                    now,
                    task_id,
                    project_id,
                    user_id,
                ),
            )
            return tx.fetchone("SELECT * FROM proof_tasks WHERE id = ?", (task_id,))

    def review_acceptance_criterion(
        self,
        *,
        user_id: str,
        project_id: str,
        criterion_id: str,
        approval_status: str,
        met_status: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        if approval_status not in ("pending_review", "developer_approved", "client_approved", "rejected"):
            raise ValueError("Invalid acceptance criterion approval status.")
        with self.db.transaction() as tx:  # type: ignore[attr-defined]
            row = tx.fetchone("SELECT * FROM proof_acceptance_criteria WHERE id = ? AND project_id = ? AND user_id = ?", (criterion_id, project_id, user_id))
            if not row:
                return None
            tx.execute(
                "UPDATE proof_acceptance_criteria SET approval_status = ?, met_status = ? WHERE id = ? AND project_id = ? AND user_id = ?",
                (approval_status, met_status or row["met_status"], criterion_id, project_id, user_id),
            )
            return tx.fetchone("SELECT * FROM proof_acceptance_criteria WHERE id = ?", (criterion_id,))

    def record_test_execution(
        self,
        *,
        user_id: str,
        project_id: str,
        test_case_id: str,
        execution_status: str,
        actual_result: str,
        environment: str,
        tester_identity: str,
        evidence_summary: str,
        evidence_type: str,
        evidence_verification: str,
    ) -> Optional[Dict[str, Any]]:
        if execution_status not in ("Not Executed", "Passed", "Failed", "Blocked"):
            raise ValueError("Invalid test execution status.")
        if execution_status in ("Passed", "Failed") and not actual_result.strip():
            raise ValueError("Recording a Passed/Failed execution requires actual_result observations.")
        now = _intel_now()
        with self.db.transaction() as tx:  # type: ignore[attr-defined]
            row = tx.fetchone("SELECT * FROM proof_test_cases WHERE id = ? AND project_id = ? AND user_id = ?", (test_case_id, project_id, user_id))
            if not row:
                return None
            tx.execute(
                "UPDATE proof_test_cases SET execution_status = ?, actual_result = ?, environment = ?, "
                "tester_identity = ?, evidence_summary = ?, evidence_type = ?, evidence_verification = ?, "
                "executed_at = ?, updated_at = ? WHERE id = ? AND project_id = ? AND user_id = ?",
                (
                    execution_status,
                    actual_result.strip(),
                    environment.strip() or "staging",
                    tester_identity.strip() or user_id,
                    evidence_summary.strip(),
                    evidence_type.strip(),
                    evidence_verification.strip() or "manual_verification",
                    now,
                    now,
                    test_case_id,
                    project_id,
                    user_id,
                ),
            )
            updated = tx.fetchone("SELECT * FROM proof_test_cases WHERE id = ?", (test_case_id,))
        return updated

    def add_delivery_evidence(
        self,
        *,
        user_id: str,
        project_id: str,
        requirement_id: str,
        test_case_id: Optional[str],
        evidence_kind: str,
        title: str,
        artifact_ref: str,
        summary: str,
        verification_mode: str,
        submitted_by: str,
    ) -> Dict[str, Any]:
        now = _intel_now()
        ev_id = _intel_id("evd")
        v_status = "verified_automated" if verification_mode == "automated_verification" else (
            "verified_manual" if verification_mode == "manual_verification" else "unverified"
        )
        with self.db.transaction() as tx:  # type: ignore[attr-defined]
            tx.execute(
                "INSERT INTO proof_delivery_evidence (id, user_id, project_id, requirement_id, test_case_id, "
                "evidence_kind, title, artifact_ref, summary, verification_mode, submitted_by, verified_status, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    ev_id,
                    user_id,
                    project_id,
                    requirement_id,
                    test_case_id,
                    evidence_kind,
                    title[:160],
                    artifact_ref[:400],
                    summary[:1000],
                    verification_mode,
                    submitted_by[:120] or user_id,
                    v_status,
                    now,
                ),
            )
            row = tx.fetchone("SELECT * FROM proof_delivery_evidence WHERE id = ?", (ev_id,))
        return row or {}

    def record_delivery_acceptance(
        self,
        *,
        user_id: str,
        project_id: str,
        requirement_id: str,
        brief_version_label: str,
        decision: str,
        reviewer_email: str,
        reviewer_name: str,
        comments: str,
        unmet_criteria: List[str],
        scope_change_request_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        if decision not in ("Accepted", "Rejected", "Corrections Requested"):
            raise ValueError("Decision must be Accepted, Rejected, or Corrections Requested.")
        now = _intel_now()
        acc_id = _intel_id("dac")
        with self.db.transaction() as tx:  # type: ignore[attr-defined]
            tx.execute(
                "INSERT INTO proof_delivery_acceptances (id, user_id, project_id, requirement_id, brief_version_label, "
                "decision, reviewer_email, reviewer_name, comments, unmet_criteria_json, scope_change_request_id, decided_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    acc_id,
                    user_id,
                    project_id,
                    requirement_id,
                    brief_version_label,
                    decision,
                    reviewer_email,
                    reviewer_name,
                    comments,
                    json.dumps(unmet_criteria),
                    scope_change_request_id,
                    now,
                ),
            )
            self._write_audit_tx(  # type: ignore[attr-defined]
                tx,
                user_id=user_id,
                actor=reviewer_email or user_id,
                action="PROOFCHAIN_DELIVERY_ACCEPTANCE",
                resource_type="proof_delivery_acceptance",
                resource_id=acc_id,
                details={"project_id": project_id, "requirement_id": requirement_id, "decision": decision},
            )
            row = tx.fetchone("SELECT * FROM proof_delivery_acceptances WHERE id = ?", (acc_id,))
        return row or {}

    def save_github_link(
        self,
        *,
        user_id: str,
        project_id: str,
        repo_full_name: str,
        default_branch: str = "main",
        commit_refs: Optional[List[Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        now = _intel_now()
        with self.db.transaction() as tx:  # type: ignore[attr-defined]
            existing = tx.fetchone("SELECT id FROM project_github_links WHERE project_id = ? AND user_id = ?", (project_id, user_id))
            if existing:
                tx.execute(
                    "UPDATE project_github_links SET repo_full_name = ?, default_branch = ?, commit_refs_json = ?, updated_at = ? "
                    "WHERE id = ?",
                    (repo_full_name.strip(), default_branch.strip() or "main", json.dumps(commit_refs or []), now, existing["id"]),
                )
            else:
                tx.execute(
                    "INSERT INTO project_github_links (id, user_id, project_id, repo_full_name, default_branch, commit_refs_json, created_at, updated_at) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                    (_intel_id("ghl"), user_id, project_id, repo_full_name.strip(), default_branch.strip() or "main", json.dumps(commit_refs or []), now, now),
                )
            row = tx.fetchone("SELECT * FROM project_github_links WHERE project_id = ? AND user_id = ?", (project_id, user_id))
        return {**(row or {}), "commit_refs": json.loads((row or {}).get("commit_refs_json") or "[]")}
