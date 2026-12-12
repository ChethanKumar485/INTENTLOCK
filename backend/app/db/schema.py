"""Idempotent SQL schema with strict uniqueness constraints, foreign keys, and version control."""

from __future__ import annotations

from typing import List

from app.db.database import TransactionHandle

SCHEMA_STATEMENTS: List[str] = [
    """
    CREATE TABLE IF NOT EXISTS users (
        id TEXT PRIMARY KEY,
        primary_email TEXT UNIQUE,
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
]


def apply_schema(tx: TransactionHandle, dialect: str) -> None:
    """Create all tables and indexes idempotently."""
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
