"""Idempotent SQL schema with strict uniqueness constraints, foreign keys, and version control."""

from __future__ import annotations

from typing import List

from app.db.database import TransactionHandle
from app.db.schema_intelligence import apply_intelligence_schema

SCHEMA_STATEMENTS: List[str] = [
    """
    CREATE TABLE IF NOT EXISTS users (
        id TEXT PRIMARY KEY,
        primary_email TEXT,
        display_name TEXT NOT NULL DEFAULT 'Workspace User',
        created_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS user_sessions (
        session_id TEXT PRIMARY KEY,
        user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        created_at TEXT NOT NULL,
        expires_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS oauth_states (
        state TEXT PRIMARY KEY,
        user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        provider TEXT NOT NULL,
        email_hint TEXT NOT NULL DEFAULT '',
        code_verifier TEXT NOT NULL,
        redirect_uri TEXT NOT NULL,
        created_at TEXT NOT NULL,
        expires_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS email_accounts (
        id TEXT PRIMARY KEY,
        user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        provider TEXT NOT NULL,
        email_address TEXT NOT NULL,
        display_name TEXT NOT NULL DEFAULT '',
        scopes_json TEXT NOT NULL,
        access_token_enc TEXT NOT NULL,
        refresh_token_enc TEXT NOT NULL DEFAULT '',
        token_expires_at TEXT,
        status TEXT NOT NULL DEFAULT 'connected',
        last_error TEXT,
        last_synced_at TEXT,
        sync_cursor_json TEXT NOT NULL DEFAULT '{}',
        filter_date_from TEXT,
        filter_date_to TEXT,
        filter_senders_json TEXT NOT NULL DEFAULT '[]',
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL,
        UNIQUE (user_id, provider, email_address)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS projects (
        id TEXT PRIMARY KEY,
        user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        name TEXT NOT NULL,
        client_name TEXT NOT NULL DEFAULT '',
        client_email TEXT NOT NULL DEFAULT '',
        project_type TEXT NOT NULL DEFAULT 'general_software',
        status TEXT NOT NULL DEFAULT 'active',
        current_brief_json TEXT NOT NULL DEFAULT '{}',
        deliverables_json TEXT NOT NULL DEFAULT '[]',
        questions_json TEXT NOT NULL DEFAULT '[]',
        scope_changes_json TEXT NOT NULL DEFAULT '[]',
        readiness_score INTEGER NOT NULL DEFAULT 0,
        readiness_band TEXT NOT NULL DEFAULT 'Not Ready',
        version INTEGER NOT NULL DEFAULT 1,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS sync_jobs (
        id TEXT PRIMARY KEY,
        user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        account_id TEXT NOT NULL REFERENCES email_accounts(id) ON DELETE CASCADE,
        idempotency_key TEXT NOT NULL,
        status TEXT NOT NULL,
        total_scanned INTEGER NOT NULL DEFAULT 0,
        relevant_count INTEGER NOT NULL DEFAULT 0,
        ignored_count INTEGER NOT NULL DEFAULT 0,
        new_projects_count INTEGER NOT NULL DEFAULT 0,
        updates_count INTEGER NOT NULL DEFAULT 0,
        failed_items_count INTEGER NOT NULL DEFAULT 0,
        checkpoint_json TEXT NOT NULL DEFAULT '{}',
        retry_count INTEGER NOT NULL DEFAULT 0,
        error_message TEXT,
        started_at TEXT NOT NULL,
        finished_at TEXT,
        created_at TEXT NOT NULL,
        UNIQUE (account_id, idempotency_key)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS email_threads (
        id TEXT PRIMARY KEY,
        user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        account_id TEXT NOT NULL REFERENCES email_accounts(id) ON DELETE CASCADE,
        provider_thread_id TEXT NOT NULL,
        subject TEXT NOT NULL DEFAULT '',
        participant_emails_json TEXT NOT NULL DEFAULT '[]',
        matched_project_id TEXT REFERENCES projects(id) ON DELETE SET NULL,
        match_status TEXT NOT NULL DEFAULT 'unmatched',
        last_message_at TEXT NOT NULL,
        created_at TEXT NOT NULL,
        UNIQUE (account_id, provider_thread_id)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS synced_emails (
        id TEXT PRIMARY KEY,
        user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        account_id TEXT NOT NULL REFERENCES email_accounts(id) ON DELETE CASCADE,
        thread_row_id TEXT REFERENCES email_threads(id) ON DELETE CASCADE,
        provider_thread_id TEXT NOT NULL DEFAULT '',
        provider_message_id TEXT NOT NULL,
        internet_message_id TEXT NOT NULL DEFAULT '',
        content_sha256 TEXT NOT NULL,
        sender_email TEXT NOT NULL,
        sender_name TEXT NOT NULL DEFAULT '',
        recipients_json TEXT NOT NULL DEFAULT '[]',
        subject TEXT NOT NULL DEFAULT '',
        sent_at TEXT NOT NULL,
        sanitized_body_enc TEXT NOT NULL DEFAULT '',
        classification TEXT NOT NULL,
        classification_confidence REAL NOT NULL DEFAULT 0.0,
        classification_evidence_json TEXT NOT NULL DEFAULT '[]',
        classification_rationale TEXT NOT NULL DEFAULT '',
        needs_manual_review INTEGER NOT NULL DEFAULT 0,
        injection_alerts_json TEXT NOT NULL DEFAULT '[]',
        matched_project_id TEXT REFERENCES projects(id) ON DELETE SET NULL,
        candidate_project_ids_json TEXT NOT NULL DEFAULT '[]',
        match_confidence REAL NOT NULL DEFAULT 0.0,
        match_reason TEXT NOT NULL DEFAULT '',
        match_status TEXT NOT NULL DEFAULT 'unmatched',
        processing_status TEXT NOT NULL DEFAULT 'queued',
        approval_status TEXT NOT NULL DEFAULT 'pending',
        analysis_json TEXT NOT NULL DEFAULT '{}',
        conflicts_json TEXT NOT NULL DEFAULT '[]',
        scope_change_report_json TEXT NOT NULL DEFAULT '{}',
        sync_job_id TEXT REFERENCES sync_jobs(id) ON DELETE SET NULL,
        processed_at TEXT,
        created_at TEXT NOT NULL,
        UNIQUE (account_id, provider_message_id)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS project_requirements (
        id TEXT PRIMARY KEY,
        project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
        user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        source_email_id TEXT REFERENCES synced_emails(id) ON DELETE SET NULL,
        ontology_slot TEXT NOT NULL,
        state TEXT NOT NULL,
        title TEXT NOT NULL,
        description TEXT NOT NULL,
        evidence_quote TEXT NOT NULL DEFAULT '',
        sender_email TEXT NOT NULL DEFAULT '',
        sent_at TEXT NOT NULL DEFAULT '',
        source_reference TEXT NOT NULL DEFAULT '',
        start_offset INTEGER NOT NULL DEFAULT 0,
        end_offset INTEGER NOT NULL DEFAULT 0,
        status TEXT NOT NULL DEFAULT 'active',
        version INTEGER NOT NULL DEFAULT 1,
        created_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS requirement_conflicts (
        id TEXT PRIMARY KEY,
        project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
        user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        existing_requirement_id TEXT REFERENCES project_requirements(id) ON DELETE SET NULL,
        source_email_id TEXT REFERENCES synced_emails(id) ON DELETE CASCADE,
        ontology_slot TEXT NOT NULL,
        title TEXT NOT NULL,
        description TEXT NOT NULL,
        existing_quote TEXT NOT NULL DEFAULT '',
        new_quote TEXT NOT NULL DEFAULT '',
        resolution_status TEXT NOT NULL DEFAULT 'open',
        resolution_note TEXT NOT NULL DEFAULT '',
        resolved_at TEXT,
        created_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS requirement_versions (
        id TEXT PRIMARY KEY,
        project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
        user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        version_number INTEGER NOT NULL,
        source_email_id TEXT REFERENCES synced_emails(id) ON DELETE SET NULL,
        change_summary TEXT NOT NULL,
        snapshot_json TEXT NOT NULL,
        created_by TEXT NOT NULL,
        created_at TEXT NOT NULL,
        UNIQUE (project_id, version_number)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS failed_email_jobs (
        id TEXT PRIMARY KEY,
        user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        account_id TEXT NOT NULL REFERENCES email_accounts(id) ON DELETE CASCADE,
        sync_job_id TEXT REFERENCES sync_jobs(id) ON DELETE SET NULL,
        provider_message_id TEXT NOT NULL,
        payload_json TEXT NOT NULL,
        error_message TEXT NOT NULL,
        attempt_count INTEGER NOT NULL DEFAULT 1,
        status TEXT NOT NULL DEFAULT 'failed',
        last_attempt_at TEXT NOT NULL,
        created_at TEXT NOT NULL,
        UNIQUE (account_id, provider_message_id)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS audit_logs (
        id TEXT PRIMARY KEY,
        user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        actor TEXT NOT NULL,
        action TEXT NOT NULL,
        resource_type TEXT NOT NULL,
        resource_id TEXT NOT NULL,
        details_json TEXT NOT NULL DEFAULT '{}',
        created_at TEXT NOT NULL
    )
    """,
    "CREATE INDEX IF NOT EXISTS idx_synced_emails_user_account ON synced_emails (user_id, account_id, sent_at)",
    "CREATE INDEX IF NOT EXISTS idx_synced_emails_dedup_hash ON synced_emails (account_id, content_sha256)",
    "CREATE INDEX IF NOT EXISTS idx_projects_user ON projects (user_id, updated_at)",
    "CREATE INDEX IF NOT EXISTS idx_req_project ON project_requirements (project_id, user_id, status)",
    "CREATE INDEX IF NOT EXISTS idx_conflicts_user ON requirement_conflicts (user_id, project_id, resolution_status)",
    "CREATE INDEX IF NOT EXISTS idx_sync_jobs_account ON sync_jobs (account_id, status, started_at)",
    "CREATE INDEX IF NOT EXISTS idx_audit_logs_user ON audit_logs (user_id, created_at)",
    # --- Improvement 1: AI Inference Logs, Email/Project Embeddings & Semantic Matching Records ---
    """
    CREATE TABLE IF NOT EXISTS ai_inference_logs (
        id TEXT PRIMARY KEY,
        user_id TEXT,
        provider TEXT NOT NULL,
        model TEXT NOT NULL,
        prompt_tokens INTEGER NOT NULL DEFAULT 0,
        completion_tokens INTEGER NOT NULL DEFAULT 0,
        latency_ms INTEGER NOT NULL DEFAULT 0,
        status TEXT NOT NULL,
        error_code TEXT NOT NULL DEFAULT '',
        created_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS email_embeddings (
        id TEXT PRIMARY KEY,
        user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        resource_type TEXT NOT NULL,
        resource_id TEXT NOT NULL,
        model TEXT NOT NULL,
        vector_json TEXT NOT NULL,
        text_sha256 TEXT NOT NULL,
        created_at TEXT NOT NULL,
        UNIQUE (user_id, resource_type, resource_id, model)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS project_matching_records (
        id TEXT PRIMARY KEY,
        user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        synced_email_id TEXT NOT NULL REFERENCES synced_emails(id) ON DELETE CASCADE,
        suggested_project_id TEXT REFERENCES projects(id) ON DELETE SET NULL,
        confidence REAL NOT NULL DEFAULT 0.0,
        explanation_json TEXT NOT NULL DEFAULT '[]',
        signals_json TEXT NOT NULL DEFAULT '{}',
        candidates_json TEXT NOT NULL DEFAULT '[]',
        decision_status TEXT NOT NULL DEFAULT 'pending_confirmation',
        reviewed_by TEXT NOT NULL DEFAULT '',
        reviewed_at TEXT,
        created_at TEXT NOT NULL,
        UNIQUE (user_id, synced_email_id)
    )
    """,
    # --- Improvement 2: Webhook Subscriptions, Events, Durable Processing Jobs & Reconciliation ---
    """
    CREATE TABLE IF NOT EXISTS webhook_subscriptions (
        id TEXT PRIMARY KEY,
        user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        account_id TEXT NOT NULL REFERENCES email_accounts(id) ON DELETE CASCADE,
        provider TEXT NOT NULL,
        external_subscription_id TEXT NOT NULL DEFAULT '',
        resource_topic TEXT NOT NULL DEFAULT '',
        client_state_hash TEXT NOT NULL DEFAULT '',
        history_id TEXT NOT NULL DEFAULT '',
        status TEXT NOT NULL DEFAULT 'active',
        expires_at TEXT NOT NULL,
        last_notification_at TEXT,
        last_error TEXT,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL,
        UNIQUE (account_id, provider)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS webhook_events (
        id TEXT PRIMARY KEY,
        user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        account_id TEXT NOT NULL REFERENCES email_accounts(id) ON DELETE CASCADE,
        provider TEXT NOT NULL,
        subscription_id TEXT REFERENCES webhook_subscriptions(id) ON DELETE SET NULL,
        idempotency_key TEXT NOT NULL,
        external_event_id TEXT NOT NULL DEFAULT '',
        history_id TEXT NOT NULL DEFAULT '',
        payload_json TEXT NOT NULL DEFAULT '{}',
        status TEXT NOT NULL DEFAULT 'queued',
        retry_count INTEGER NOT NULL DEFAULT 0,
        error_message TEXT,
        received_at TEXT NOT NULL,
        processed_at TEXT,
        UNIQUE (provider, idempotency_key)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS processing_jobs (
        id TEXT PRIMARY KEY,
        user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        job_type TEXT NOT NULL,
        resource_id TEXT NOT NULL,
        idempotency_key TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'queued',
        attempts INTEGER NOT NULL DEFAULT 0,
        max_attempts INTEGER NOT NULL DEFAULT 3,
        last_error TEXT,
        next_retry_at TEXT,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL,
        UNIQUE (job_type, idempotency_key)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS evidence_reconciliation_records (
        id TEXT PRIMARY KEY,
        user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
        synced_email_id TEXT REFERENCES synced_emails(id) ON DELETE SET NULL,
        question_id TEXT NOT NULL,
        question_text TEXT NOT NULL,
        linked_slot TEXT NOT NULL,
        previous_status TEXT NOT NULL,
        new_status TEXT NOT NULL,
        extracted_answer TEXT NOT NULL DEFAULT '',
        evidence_quote TEXT NOT NULL DEFAULT '',
        verified_by_gate INTEGER NOT NULL DEFAULT 0,
        contradiction_id TEXT,
        readiness_before INTEGER NOT NULL DEFAULT 0,
        readiness_after INTEGER NOT NULL DEFAULT 0,
        reason TEXT NOT NULL DEFAULT '',
        created_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS readiness_history (
        id TEXT PRIMARY KEY,
        user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
        score_before INTEGER NOT NULL DEFAULT 0,
        score_after INTEGER NOT NULL DEFAULT 0,
        band_before TEXT NOT NULL DEFAULT '',
        band_after TEXT NOT NULL DEFAULT '',
        reason TEXT NOT NULL DEFAULT '',
        source_type TEXT NOT NULL DEFAULT 'sync',
        source_id TEXT NOT NULL DEFAULT '',
        created_at TEXT NOT NULL
    )
    """,
    # --- Improvement 3: Client Portal Links, Clause Approvals, Immutable Baselines & Scope Diff Ledger ---
    """
    CREATE TABLE IF NOT EXISTS client_access_tokens (
        id TEXT PRIMARY KEY,
        user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
        brief_version_id TEXT,
        target_version_label TEXT NOT NULL DEFAULT 'draft',
        token_hash TEXT NOT NULL UNIQUE,
        client_email TEXT NOT NULL,
        client_name TEXT NOT NULL DEFAULT '',
        require_otp INTEGER NOT NULL DEFAULT 0,
        otp_hash TEXT NOT NULL DEFAULT '',
        otp_expires_at TEXT,
        otp_verified_at TEXT,
        expires_at TEXT NOT NULL,
        revoked_at TEXT,
        last_accessed_at TEXT,
        access_count INTEGER NOT NULL DEFAULT 0,
        created_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS clause_approvals (
        id TEXT PRIMARY KEY,
        user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
        brief_version_label TEXT NOT NULL DEFAULT 'draft',
        clause_id TEXT NOT NULL,
        clause_topic TEXT NOT NULL DEFAULT '',
        clause_text TEXT NOT NULL DEFAULT '',
        decision TEXT NOT NULL,
        alternative_wording TEXT NOT NULL DEFAULT '',
        client_comment TEXT NOT NULL DEFAULT '',
        actor_email TEXT NOT NULL DEFAULT '',
        actor_type TEXT NOT NULL DEFAULT 'client_portal',
        audit_ref TEXT NOT NULL DEFAULT '',
        decided_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS client_portal_responses (
        id TEXT PRIMARY KEY,
        user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
        token_id TEXT REFERENCES client_access_tokens(id) ON DELETE SET NULL,
        question_id TEXT NOT NULL,
        linked_slot TEXT NOT NULL,
        response_type TEXT NOT NULL DEFAULT 'text',
        response_value TEXT NOT NULL,
        comment TEXT NOT NULL DEFAULT '',
        verification_status TEXT NOT NULL DEFAULT 'Client Clarification',
        contradiction_flagged INTEGER NOT NULL DEFAULT 0,
        actor_email TEXT NOT NULL DEFAULT '',
        created_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS brief_versions (
        id TEXT PRIMARY KEY,
        user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
        version_label TEXT NOT NULL,
        version_number INTEGER NOT NULL,
        status TEXT NOT NULL DEFAULT 'approved',
        is_immutable INTEGER NOT NULL DEFAULT 1,
        brief_snapshot_json TEXT NOT NULL,
        requirements_snapshot_json TEXT NOT NULL,
        deliverables_snapshot_json TEXT NOT NULL,
        clauses_snapshot_json TEXT NOT NULL,
        questions_snapshot_json TEXT NOT NULL DEFAULT '[]',
        exclusions_json TEXT NOT NULL DEFAULT '[]',
        document_sha256 TEXT NOT NULL,
        approver_email TEXT NOT NULL,
        approver_name TEXT NOT NULL DEFAULT '',
        approval_statement TEXT NOT NULL,
        approved_at_utc TEXT NOT NULL,
        parent_version_id TEXT,
        created_at TEXT NOT NULL,
        UNIQUE (project_id, version_label)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS scope_change_requests (
        id TEXT PRIMARY KEY,
        user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
        base_version_id TEXT REFERENCES brief_versions(id) ON DELETE SET NULL,
        base_version_label TEXT NOT NULL DEFAULT 'draft',
        source_type TEXT NOT NULL DEFAULT 'manual',
        source_email_id TEXT REFERENCES synced_emails(id) ON DELETE SET NULL,
        title TEXT NOT NULL,
        description TEXT NOT NULL DEFAULT '',
        lifecycle_status TEXT NOT NULL DEFAULT 'Draft',
        diff_json TEXT NOT NULL DEFAULT '{}',
        impact_json TEXT NOT NULL DEFAULT '{}',
        developer_comment TEXT NOT NULL DEFAULT '',
        client_comment TEXT NOT NULL DEFAULT '',
        proposed_brief_json TEXT NOT NULL DEFAULT '{}',
        proposed_requirements_json TEXT NOT NULL DEFAULT '[]',
        proposed_deliverables_json TEXT NOT NULL DEFAULT '[]',
        proposed_clauses_json TEXT NOT NULL DEFAULT '[]',
        resulting_version_id TEXT,
        history_json TEXT NOT NULL DEFAULT '[]',
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS rate_limit_buckets (
        bucket_key TEXT PRIMARY KEY,
        hits INTEGER NOT NULL DEFAULT 0,
        window_start REAL NOT NULL DEFAULT 0
    )
    """,
    "CREATE INDEX IF NOT EXISTS idx_embeddings_user_res ON email_embeddings (user_id, resource_type, resource_id)",
    "CREATE INDEX IF NOT EXISTS idx_match_records_proj ON project_matching_records (user_id, suggested_project_id, decision_status)",
    "CREATE INDEX IF NOT EXISTS idx_webhook_events_status ON webhook_events (user_id, status, received_at)",
    "CREATE INDEX IF NOT EXISTS idx_proc_jobs_status ON processing_jobs (status, job_type, created_at)",
    "CREATE INDEX IF NOT EXISTS idx_reconcile_proj ON evidence_reconciliation_records (user_id, project_id, created_at)",
    "CREATE INDEX IF NOT EXISTS idx_readiness_hist_proj ON readiness_history (user_id, project_id, created_at)",
    "CREATE INDEX IF NOT EXISTS idx_portal_tokens_proj ON client_access_tokens (user_id, project_id)",
    "CREATE INDEX IF NOT EXISTS idx_brief_versions_proj ON brief_versions (user_id, project_id, version_number)",
    "CREATE INDEX IF NOT EXISTS idx_change_req_proj ON scope_change_requests (user_id, project_id, lifecycle_status)",
]


def _ensure_column(tx: TransactionHandle, dialect: str, table: str, column: str, ddl_type: str) -> None:
    """Safely add backward-compatible columns to existing tables without destructive changes."""
    if dialect == "sqlite":
        cols = [r["name"] for r in tx.fetchall(f"PRAGMA table_info({table})")]
    else:
        rows = tx.fetchall(
            "SELECT column_name FROM information_schema.columns WHERE table_name = ?",
            (table,),
        )
        cols = [r["column_name"] for r in rows]
    if column not in cols:
        tx.execute(f"ALTER TABLE {table} ADD COLUMN {column} {ddl_type}")


def apply_schema(tx: TransactionHandle, dialect: str) -> None:
    """Create all tables and indexes idempotently and migrate existing tables safely."""
    for stmt in SCHEMA_STATEMENTS:
        tx.execute(stmt)
    if dialect == "sqlite":
        tx.execute(
            "CREATE UNIQUE INDEX IF NOT EXISTS idx_synced_emails_rfc_msgid "
            "ON synced_emails (account_id, internet_message_id) "
            "WHERE internet_message_id != ''"
        )
    else:
        tx.execute(
            "CREATE UNIQUE INDEX IF NOT EXISTS idx_synced_emails_rfc_msgid "
            "ON synced_emails (account_id, internet_message_id) "
            "WHERE internet_message_id <> ''"
        )
        # Allow the same OAuth email address to connect cleanly from a new browser/incognito session
        tx.execute("ALTER TABLE users DROP CONSTRAINT IF EXISTS users_primary_email_key")

    # Backward-compatible non-destructive column migrations
    _ensure_column(tx, dialect, "synced_emails", "in_reply_to", "TEXT NOT NULL DEFAULT ''")
    _ensure_column(tx, dialect, "synced_emails", "references_header", "TEXT NOT NULL DEFAULT ''")
    _ensure_column(tx, dialect, "projects", "active_baseline_version_id", "TEXT")
    _ensure_column(tx, dialect, "projects", "active_baseline_label", "TEXT NOT NULL DEFAULT ''")
    _ensure_column(tx, dialect, "email_accounts", "last_history_id", "TEXT NOT NULL DEFAULT ''")
    _ensure_column(tx, dialect, "email_accounts", "watch_expiration", "TEXT")
    apply_intelligence_schema(tx)
