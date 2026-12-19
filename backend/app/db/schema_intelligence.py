"""Idempotent database schema additions for IntentGraph, ConflictDNA, FailureLens, IntentTwin & ProofChain."""

from __future__ import annotations

from typing import List

from app.db.database import TransactionHandle

INTELLIGENCE_SCHEMA_STATEMENTS: List[str] = [
    # --- FEATURE 1: IntentGraph (Requirement Dependency Knowledge Graph) ---
    """
    CREATE TABLE IF NOT EXISTS intent_graph_nodes (
        id TEXT PRIMARY KEY,
        user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
        node_key TEXT NOT NULL,
        node_type TEXT NOT NULL,
        label TEXT NOT NULL,
        description TEXT NOT NULL DEFAULT '',
        ontology_slot TEXT NOT NULL DEFAULT 'general',
        verification_status TEXT NOT NULL DEFAULT 'suggested',
        provenance TEXT NOT NULL DEFAULT 'system_derived',
        source_ref TEXT NOT NULL DEFAULT '',
        metadata_json TEXT NOT NULL DEFAULT '{}',
        created_at TEXT NOT NULL,
        UNIQUE (project_id, node_key)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS intent_graph_edges (
        id TEXT PRIMARY KEY,
        user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
        source_node_key TEXT NOT NULL,
        target_node_key TEXT NOT NULL,
        relationship_type TEXT NOT NULL,
        dependency_category TEXT NOT NULL DEFAULT 'technical',
        derivation_type TEXT NOT NULL DEFAULT 'logically_derived',
        explanation TEXT NOT NULL DEFAULT '',
        evidence_quote TEXT NOT NULL DEFAULT '',
        uncertainty TEXT NOT NULL DEFAULT 'medium',
        confidence REAL NOT NULL DEFAULT 0.75,
        review_status TEXT NOT NULL DEFAULT 'pending_review',
        recommended_action TEXT NOT NULL DEFAULT '',
        reviewed_by TEXT NOT NULL DEFAULT '',
        reviewed_at TEXT,
        created_at TEXT NOT NULL,
        UNIQUE (project_id, source_node_key, target_node_key, relationship_type)
    )
    """,
    # --- FEATURE 4: ConflictDNA (Multi-Source Documents & Cross-Document Conflicts) ---
    """
    CREATE TABLE IF NOT EXISTS project_documents (
        id TEXT PRIMARY KEY,
        user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
        title TEXT NOT NULL,
        doc_type TEXT NOT NULL DEFAULT 'proposal',
        filename TEXT NOT NULL DEFAULT '',
        mime_type TEXT NOT NULL DEFAULT 'text/plain',
        content_sha256 TEXT NOT NULL,
        source_authority INTEGER NOT NULL DEFAULT 40,
        source_author TEXT NOT NULL DEFAULT '',
        doc_date TEXT NOT NULL DEFAULT '',
        doc_version TEXT NOT NULL DEFAULT '1.0',
        extraction_status TEXT NOT NULL DEFAULT 'extracted',
        needs_ocr_or_manual INTEGER NOT NULL DEFAULT 0,
        sanitized_text_enc TEXT NOT NULL DEFAULT '',
        metadata_json TEXT NOT NULL DEFAULT '{}',
        created_at TEXT NOT NULL,
        UNIQUE (project_id, content_sha256)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS cross_document_conflicts (
        id TEXT PRIMARY KEY,
        user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
        conflict_category TEXT NOT NULL,
        classification TEXT NOT NULL,
        severity TEXT NOT NULL DEFAULT 'high',
        source_a_type TEXT NOT NULL,
        source_a_id TEXT NOT NULL,
        source_a_name TEXT NOT NULL,
        source_a_quote TEXT NOT NULL DEFAULT '',
        source_a_ref TEXT NOT NULL DEFAULT '',
        source_a_authority INTEGER NOT NULL DEFAULT 50,
        source_b_type TEXT NOT NULL,
        source_b_id TEXT NOT NULL,
        source_b_name TEXT NOT NULL,
        source_b_quote TEXT NOT NULL DEFAULT '',
        source_b_ref TEXT NOT NULL DEFAULT '',
        source_b_authority INTEGER NOT NULL DEFAULT 50,
        affected_slot TEXT NOT NULL DEFAULT 'general',
        normalized_a TEXT NOT NULL DEFAULT '',
        normalized_b TEXT NOT NULL DEFAULT '',
        description TEXT NOT NULL DEFAULT '',
        suggested_resolution TEXT NOT NULL DEFAULT '',
        is_verified_factual INTEGER NOT NULL DEFAULT 1,
        resolution_status TEXT NOT NULL DEFAULT 'open',
        resolution_note TEXT NOT NULL DEFAULT '',
        superseded_source TEXT NOT NULL DEFAULT '',
        attached_evidence_json TEXT NOT NULL DEFAULT '[]',
        resolved_by TEXT NOT NULL DEFAULT '',
        resolved_at TEXT,
        created_at TEXT NOT NULL
    )
    """,
    # --- FEATURE 2: FailureLens (Pre-Development Risk Intelligence) ---
    """
    CREATE TABLE IF NOT EXISTS risk_assessments (
        id TEXT PRIMARY KEY,
        user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
        brief_version_label TEXT NOT NULL DEFAULT 'draft',
        risk_score INTEGER NOT NULL DEFAULT 0,
        risk_band TEXT NOT NULL DEFAULT 'Low Risk',
        assessment_confidence TEXT NOT NULL DEFAULT 'Moderate',
        insufficient_inputs_json TEXT NOT NULL DEFAULT '[]',
        top_factors_json TEXT NOT NULL DEFAULT '[]',
        heatmap_json TEXT NOT NULL DEFAULT '{}',
        readiness_score_snapshot INTEGER NOT NULL DEFAULT 0,
        explanation_summary TEXT NOT NULL DEFAULT '',
        created_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS risk_factors (
        id TEXT PRIMARY KEY,
        assessment_id TEXT NOT NULL REFERENCES risk_assessments(id) ON DELETE CASCADE,
        user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
        title TEXT NOT NULL,
        category TEXT NOT NULL,
        severity TEXT NOT NULL DEFAULT 'moderate',
        score_contribution REAL NOT NULL DEFAULT 0.0,
        triggering_condition TEXT NOT NULL DEFAULT '',
        affected_requirements_json TEXT NOT NULL DEFAULT '[]',
        supporting_evidence_json TEXT NOT NULL DEFAULT '[]',
        potential_consequences TEXT NOT NULL DEFAULT '',
        recommended_mitigation TEXT NOT NULL DEFAULT '',
        stakeholder TEXT NOT NULL DEFAULT 'Project Owner',
        resolution_status TEXT NOT NULL DEFAULT 'open',
        residual_risk_accepted INTEGER NOT NULL DEFAULT 0,
        mitigation_note TEXT NOT NULL DEFAULT '',
        evidence_ref TEXT NOT NULL DEFAULT '',
        resolved_at TEXT,
        created_at TEXT NOT NULL
    )
    """,
    # --- FEATURE 3: IntentTwin (Digital Twin Snapshots & What-If Scenarios) ---
    """
    CREATE TABLE IF NOT EXISTS simulation_snapshots (
        id TEXT PRIMARY KEY,
        user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
        source_version_label TEXT NOT NULL DEFAULT 'draft',
        snapshot_json TEXT NOT NULL,
        created_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS simulation_scenarios (
        id TEXT PRIMARY KEY,
        user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
        snapshot_id TEXT REFERENCES simulation_snapshots(id) ON DELETE CASCADE,
        name TEXT NOT NULL,
        is_baseline INTEGER NOT NULL DEFAULT 0,
        parameters_json TEXT NOT NULL DEFAULT '{}',
        results_json TEXT NOT NULL DEFAULT '{}',
        assumptions_json TEXT NOT NULL DEFAULT '[]',
        status TEXT NOT NULL DEFAULT 'active',
        linked_change_request_id TEXT,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL
    )
    """,
    # --- FEATURE 5: ProofChain (Requirement-to-Delivery Traceability) ---
    """
    CREATE TABLE IF NOT EXISTS proof_tasks (
        id TEXT PRIMARY KEY,
        user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
        brief_version_label TEXT NOT NULL DEFAULT 'draft',
        requirement_id TEXT NOT NULL DEFAULT '',
        title TEXT NOT NULL,
        description TEXT NOT NULL DEFAULT '',
        expected_outcome TEXT NOT NULL DEFAULT '',
        dependencies_json TEXT NOT NULL DEFAULT '[]',
        priority TEXT NOT NULL DEFAULT 'medium',
        estimated_hours REAL,
        assigned_stakeholder TEXT NOT NULL DEFAULT 'Unassigned',
        completion_status TEXT NOT NULL DEFAULT 'todo',
        approval_status TEXT NOT NULL DEFAULT 'proposed',
        github_issue_ref TEXT NOT NULL DEFAULT '',
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS proof_acceptance_criteria (
        id TEXT PRIMARY KEY,
        user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
        requirement_id TEXT NOT NULL DEFAULT '',
        task_id TEXT REFERENCES proof_tasks(id) ON DELETE SET NULL,
        given_clause TEXT NOT NULL,
        when_clause TEXT NOT NULL,
        then_clause TEXT NOT NULL,
        criteria_source TEXT NOT NULL DEFAULT 'ai_suggested',
        approval_status TEXT NOT NULL DEFAULT 'pending_review',
        met_status TEXT NOT NULL DEFAULT 'unverified',
        created_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS proof_test_cases (
        id TEXT PRIMARY KEY,
        user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
        requirement_id TEXT NOT NULL DEFAULT '',
        task_id TEXT REFERENCES proof_tasks(id) ON DELETE SET NULL,
        criterion_id TEXT REFERENCES proof_acceptance_criteria(id) ON DELETE SET NULL,
        title TEXT NOT NULL,
        category TEXT NOT NULL DEFAULT 'functional',
        preconditions TEXT NOT NULL DEFAULT '',
        test_steps_json TEXT NOT NULL DEFAULT '[]',
        expected_result TEXT NOT NULL DEFAULT '',
        actual_result TEXT NOT NULL DEFAULT '',
        execution_status TEXT NOT NULL DEFAULT 'Not Executed',
        executed_at TEXT,
        environment TEXT NOT NULL DEFAULT '',
        evidence_summary TEXT NOT NULL DEFAULT '',
        evidence_type TEXT NOT NULL DEFAULT '',
        evidence_verification TEXT NOT NULL DEFAULT 'unverified',
        tester_identity TEXT NOT NULL DEFAULT '',
        github_pr_ref TEXT NOT NULL DEFAULT '',
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS proof_delivery_evidence (
        id TEXT PRIMARY KEY,
        user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
        requirement_id TEXT NOT NULL DEFAULT '',
        test_case_id TEXT REFERENCES proof_test_cases(id) ON DELETE SET NULL,
        evidence_kind TEXT NOT NULL DEFAULT 'automated_test_report',
        title TEXT NOT NULL,
        artifact_ref TEXT NOT NULL DEFAULT '',
        summary TEXT NOT NULL DEFAULT '',
        verification_mode TEXT NOT NULL DEFAULT 'manual_verification',
        submitted_by TEXT NOT NULL DEFAULT '',
        verified_status TEXT NOT NULL DEFAULT 'submitted',
        created_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS proof_delivery_acceptances (
        id TEXT PRIMARY KEY,
        user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
        requirement_id TEXT NOT NULL DEFAULT '',
        brief_version_label TEXT NOT NULL DEFAULT 'draft',
        decision TEXT NOT NULL,
        reviewer_email TEXT NOT NULL DEFAULT '',
        reviewer_name TEXT NOT NULL DEFAULT '',
        comments TEXT NOT NULL DEFAULT '',
        unmet_criteria_json TEXT NOT NULL DEFAULT '[]',
        scope_change_request_id TEXT,
        decided_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS project_github_links (
        id TEXT PRIMARY KEY,
        user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
        repo_full_name TEXT NOT NULL,
        default_branch TEXT NOT NULL DEFAULT 'main',
        commit_refs_json TEXT NOT NULL DEFAULT '[]',
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL,
        UNIQUE (project_id)
    )
    """,
    "CREATE INDEX IF NOT EXISTS idx_graph_nodes_proj ON intent_graph_nodes (user_id, project_id)",
    "CREATE INDEX IF NOT EXISTS idx_graph_edges_proj ON intent_graph_edges (user_id, project_id, review_status)",
    "CREATE INDEX IF NOT EXISTS idx_proj_docs_proj ON project_documents (user_id, project_id)",
    "CREATE INDEX IF NOT EXISTS idx_cross_conf_proj ON cross_document_conflicts (user_id, project_id, resolution_status)",
    "CREATE INDEX IF NOT EXISTS idx_risk_assess_proj ON risk_assessments (user_id, project_id, created_at)",
    "CREATE INDEX IF NOT EXISTS idx_risk_factors_assess ON risk_factors (assessment_id, resolution_status)",
    "CREATE INDEX IF NOT EXISTS idx_sim_scen_proj ON simulation_scenarios (user_id, project_id, created_at)",
    "CREATE INDEX IF NOT EXISTS idx_proof_tasks_proj ON proof_tasks (user_id, project_id, requirement_id)",
    "CREATE INDEX IF NOT EXISTS idx_proof_tests_proj ON proof_test_cases (user_id, project_id, requirement_id, execution_status)",
    "CREATE INDEX IF NOT EXISTS idx_proof_evid_proj ON proof_delivery_evidence (user_id, project_id, requirement_id)",
]


def apply_intelligence_schema(tx: TransactionHandle) -> None:
    """Create all Predictive Intelligence tables & indexes idempotently."""
    for stmt in INTELLIGENCE_SCHEMA_STATEMENTS:
        tx.execute(stmt)
