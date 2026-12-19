"""User-isolated, transactional database repository for Email Sync & Project Synchronization."""

from __future__ import annotations

import hashlib
import json
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

from app.db.database import DatabaseManager, DuplicateRecordError, TransactionHandle, get_db
from app.db.repo_extensions import WorkspaceExtensionsMixin
from app.db.repo_intelligence import WorkspaceIntelligenceMixin
from app.email.security import (
    SecretDecryptionError,
    decrypt_secret,
    encrypt_secret,
    hash_session_token,
    needs_re_encryption,
)


def utcnow_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _new_id(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:12]}"


class WorkspaceRepository(WorkspaceExtensionsMixin, WorkspaceIntelligenceMixin):
    """High-integrity repository enforcing user-level isolation, ACID updates & version history."""

    def __init__(self, db: Optional[DatabaseManager] = None) -> None:
        self.db = db or get_db()

    # ------------------------------------------------------------------
    # Users & Isolated Sessions
    # ------------------------------------------------------------------
    def create_session(self, display_name: str = "Workspace User") -> Tuple[str, str]:
        """Create a brand new isolated user + hashed session token. Returns (raw_token, user_id)."""
        raw_token = secrets.token_urlsafe(32)
        sess_id = hash_session_token(raw_token)
        user_id = _new_id("usr")
        now = utcnow_iso()
        exp = (datetime.now(timezone.utc) + timedelta(days=30)).isoformat()
        with self.db.transaction() as tx:
            tx.execute(
                "INSERT INTO users (id, primary_email, display_name, created_at) VALUES (?, NULL, ?, ?)",
                (user_id, display_name, now),
            )
            tx.execute(
                "INSERT INTO user_sessions (session_id, user_id, created_at, expires_at) VALUES (?, ?, ?, ?)",
                (sess_id, user_id, now, exp),
            )
        return raw_token, user_id

    def resolve_user_by_session(self, raw_token: Optional[str]) -> Optional[str]:
        if not raw_token:
            return None
        sess_id = hash_session_token(raw_token)
        now = utcnow_iso()
        with self.db.read() as tx:
            row = tx.fetchone(
                "SELECT user_id, expires_at FROM user_sessions WHERE session_id = ?",
                (sess_id,),
            )
            if not row:
                return None
            if row["expires_at"] < now:
                return None
            return row["user_id"]

    # ------------------------------------------------------------------
    # OAuth State & Connected Email Accounts
    # ------------------------------------------------------------------
    def save_oauth_state(
        self,
        *,
        state: str,
        user_id: str,
        provider: str,
        email_hint: str,
        code_verifier: str,
        redirect_uri: str,
    ) -> None:
        now = utcnow_iso()
        exp = (datetime.now(timezone.utc) + timedelta(minutes=15)).isoformat()
        with self.db.transaction() as tx:
            tx.execute(
                "INSERT INTO oauth_states (state, user_id, provider, email_hint, code_verifier, redirect_uri, created_at, expires_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (state, user_id, provider, email_hint, code_verifier, redirect_uri, now, exp),
            )

    def consume_oauth_state(self, state: str, user_id: Optional[str] = None) -> Optional[Dict[str, Any]]:
        now = utcnow_iso()
        with self.db.transaction() as tx:
            row = tx.fetchone("SELECT * FROM oauth_states WHERE state = ?", (state,))
            if not row:
                return None
            tx.execute("DELETE FROM oauth_states WHERE state = ?", (state,))
            if user_id and row["user_id"] != user_id:
                return None
            if row["expires_at"] < now:
                return None
            return row

    def upsert_email_account(
        self,
        *,
        user_id: str,
        provider: str,
        email_address: str,
        display_name: str,
        scopes: List[str],
        access_token: str,
        refresh_token: str,
        token_expires_at: Optional[str],
    ) -> Dict[str, Any]:
        """Insert or reconnect an email account inside an atomic transaction without duplicating history."""
        now = utcnow_iso()
        norm_email = email_address.lower().strip()
        enc_access = encrypt_secret(access_token)
        enc_refresh = encrypt_secret(refresh_token) if refresh_token else ""
        scopes_json = json.dumps(scopes)

        with self.db.transaction() as tx:
            existing = tx.fetchone(
                "SELECT id, refresh_token_enc FROM email_accounts WHERE user_id = ? AND provider = ? AND email_address = ?",
                (user_id, provider, norm_email),
            )
            if existing:
                final_refresh = enc_refresh or existing["refresh_token_enc"]
                tx.execute(
                    "UPDATE email_accounts SET display_name = ?, scopes_json = ?, access_token_enc = ?, "
                    "refresh_token_enc = ?, token_expires_at = ?, status = 'connected', last_error = NULL, updated_at = ? "
                    "WHERE id = ? AND user_id = ?",
                    (display_name, scopes_json, enc_access, final_refresh, token_expires_at, now, existing["id"], user_id),
                )
                acc_id = existing["id"]
                action = "EMAIL_ACCOUNT_RECONNECTED"
            else:
                acc_id = _new_id("acc")
                tx.execute(
                    "INSERT INTO email_accounts (id, user_id, provider, email_address, display_name, scopes_json, "
                    "access_token_enc, refresh_token_enc, token_expires_at, status, last_error, last_synced_at, "
                    "sync_cursor_json, filter_senders_json, created_at, updated_at) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'connected', NULL, NULL, '{}', '[]', ?, ?)",
                    (acc_id, user_id, provider, norm_email, display_name, scopes_json, enc_access, enc_refresh, token_expires_at, now, now),
                )
                action = "EMAIL_ACCOUNT_CONNECTED"

            # Attach primary_email to user row if unset and not held by another legacy session row
            existing_primary = tx.fetchone(
                "SELECT id FROM users WHERE primary_email = ? AND id <> ?",
                (norm_email, user_id),
            )
            if not existing_primary:
                tx.execute(
                    "UPDATE users SET primary_email = COALESCE(primary_email, ?) WHERE id = ?",
                    (norm_email, user_id),
                )
            self._write_audit_tx(
                tx,
                user_id=user_id,
                actor=user_id,
                action=action,
                resource_type="email_account",
                resource_id=acc_id,
                details={"provider": provider, "email_address": norm_email, "scopes": scopes},
            )
        return self.get_email_account(user_id, acc_id)  # type: ignore

    def _public_account_row(self, row: Dict[str, Any]) -> Dict[str, Any]:
        scopes = json.loads(row.get("scopes_json") or "[]")
        provider = row["provider"]
        lowered_scopes = {str(s).strip().lower() for s in scopes}
        can_send = (
            any("gmail.send" in s for s in lowered_scopes)
            if provider == "google"
            else any(s == "mail.send" or s.endswith("/mail.send") for s in lowered_scopes)
        )
        return {
            "id": row["id"],
            "provider": provider,
            "email_address": row["email_address"],
            "display_name": row["display_name"],
            "scopes": scopes,
            "can_send": can_send,
            "status": row["status"],
            "last_error": row["last_error"],
            "last_synced_at": row["last_synced_at"],
            "token_expires_at": row["token_expires_at"],
            "filter_date_from": row.get("filter_date_from"),
            "filter_date_to": row.get("filter_date_to"),
            "filter_senders": json.loads(row.get("filter_senders_json") or "[]"),
            "sync_cursor": json.loads(row.get("sync_cursor_json") or "{}"),
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
        }

    def list_email_accounts(self, user_id: str) -> List[Dict[str, Any]]:
        with self.db.read() as tx:
            rows = tx.fetchall(
                "SELECT * FROM email_accounts WHERE user_id = ? ORDER BY created_at DESC",
                (user_id,),
            )
        return [self._public_account_row(r) for r in rows]

    def get_email_account(self, user_id: str, account_id: str, include_secrets: bool = False) -> Optional[Dict[str, Any]]:
        with self.db.read() as tx:
            row = tx.fetchone(
                "SELECT * FROM email_accounts WHERE id = ? AND user_id = ?",
                (account_id, user_id),
            )
        if not row:
            return None
        pub = self._public_account_row(row)
        if include_secrets:
            try:
                access_tok = decrypt_secret(row["access_token_enc"])
                refresh_tok = decrypt_secret(row["refresh_token_enc"]) if row["refresh_token_enc"] else ""
            except SecretDecryptionError as exc:
                self.update_account_status(
                    user_id,
                    account_id,
                    "expired",
                    f"Stored OAuth token could not be decrypted with the active encryption key: {exc}",
                )
                raise
            # Automatically re-encrypt legacy enc:v1 or rotated-key secrets under active primary key
            if needs_re_encryption(row["access_token_enc"]) or (
                row["refresh_token_enc"] and needs_re_encryption(row["refresh_token_enc"])
            ):
                self.update_account_tokens(
                    user_id=user_id,
                    account_id=account_id,
                    access_token=access_tok,
                    refresh_token=refresh_tok or None,
                    token_expires_at=row.get("token_expires_at") or utcnow_iso(),
                )
            pub["access_token"] = access_tok
            pub["refresh_token"] = refresh_tok
        return pub

    def update_account_tokens(
        self,
        *,
        user_id: str,
        account_id: str,
        access_token: str,
        refresh_token: Optional[str],
        token_expires_at: str,
    ) -> None:
        now = utcnow_iso()
        enc_acc = encrypt_secret(access_token)
        with self.db.transaction() as tx:
            if refresh_token:
                enc_ref = encrypt_secret(refresh_token)
                tx.execute(
                    "UPDATE email_accounts SET access_token_enc = ?, refresh_token_enc = ?, token_expires_at = ?, "
                    "status = 'connected', last_error = NULL, updated_at = ? WHERE id = ? AND user_id = ?",
                    (enc_acc, enc_ref, token_expires_at, now, account_id, user_id),
                )
            else:
                tx.execute(
                    "UPDATE email_accounts SET access_token_enc = ?, token_expires_at = ?, "
                    "status = 'connected', last_error = NULL, updated_at = ? WHERE id = ? AND user_id = ?",
                    (enc_acc, token_expires_at, now, account_id, user_id),
                )

    def update_account_status(self, user_id: str, account_id: str, status: str, last_error: Optional[str] = None) -> None:
        with self.db.transaction() as tx:
            tx.execute(
                "UPDATE email_accounts SET status = ?, last_error = ?, updated_at = ? WHERE id = ? AND user_id = ?",
                (status, last_error, utcnow_iso(), account_id, user_id),
            )

    def update_account_filters(
        self,
        *,
        user_id: str,
        account_id: str,
        date_from: Optional[str],
        date_to: Optional[str],
        senders: List[str],
    ) -> None:
        with self.db.transaction() as tx:
            tx.execute(
                "UPDATE email_accounts SET filter_date_from = ?, filter_date_to = ?, filter_senders_json = ?, updated_at = ? "
                "WHERE id = ? AND user_id = ?",
                (date_from, date_to, json.dumps(senders), utcnow_iso(), account_id, user_id),
            )

    def delete_account_and_data(self, user_id: str, account_id: str) -> Optional[Dict[str, Any]]:
        """Disconnect mailbox and purge all synced emails, threads, failed jobs, and sync jobs for that account."""
        with self.db.transaction() as tx:
            row = tx.fetchone(
                "SELECT * FROM email_accounts WHERE id = ? AND user_id = ?",
                (account_id, user_id),
            )
            if not row:
                return None
            try:
                access_token = decrypt_secret(row["access_token_enc"]) if row["access_token_enc"] else ""
            except SecretDecryptionError:
                access_token = ""
            # Cascade deletes synced_emails, email_threads, sync_jobs, failed_email_jobs
            tx.execute("DELETE FROM email_accounts WHERE id = ? AND user_id = ?", (account_id, user_id))
            self._write_audit_tx(
                tx,
                user_id=user_id,
                actor=user_id,
                action="EMAIL_ACCOUNT_DISCONNECTED_AND_PURGED",
                resource_type="email_account",
                resource_id=account_id,
                details={"provider": row["provider"], "email_address": row["email_address"]},
            )
            return {"provider": row["provider"], "access_token": access_token, "email_address": row["email_address"]}

    # ------------------------------------------------------------------
    # Sync Jobs, Checkpoints, Deduplication & Concurrency
    # ------------------------------------------------------------------
    def create_or_get_sync_job(
        self, *, user_id: str, account_id: str, idempotency_key: str
    ) -> Tuple[Dict[str, Any], bool]:
        """Claim or reuse a sync job idempotently, refusing concurrent active syncs."""
        now = utcnow_iso()
        job_id = _new_id("job")
        with self.db.transaction() as tx:
            # Check idempotency key first
            existing = tx.fetchone(
                "SELECT * FROM sync_jobs WHERE account_id = ? AND idempotency_key = ? AND user_id = ?",
                (account_id, idempotency_key, user_id),
            )
            if existing:
                return self._public_job(existing), False

            # Reject if another job for the same account is currently running (stale > 5m auto-recovered)
            stale_cutoff = (datetime.now(timezone.utc) - timedelta(minutes=5)).isoformat()
            tx.execute(
                "UPDATE sync_jobs SET status = 'failed', error_message = 'Recovered stale lock after timeout', "
                "finished_at = ? WHERE account_id = ? AND status IN ('queued', 'running') AND started_at < ?",
                (now, account_id, stale_cutoff),
            )
            running = tx.fetchone(
                "SELECT * FROM sync_jobs WHERE account_id = ? AND user_id = ? AND status IN ('queued', 'running')",
                (account_id, user_id),
            )
            if running:
                return self._public_job(running), False

            tx.execute(
                "INSERT INTO sync_jobs (id, user_id, account_id, idempotency_key, status, checkpoint_json, started_at, created_at) "
                "VALUES (?, ?, ?, ?, 'running', '{}', ?, ?)",
                (job_id, user_id, account_id, idempotency_key, now, now),
            )
            created = tx.fetchone("SELECT * FROM sync_jobs WHERE id = ?", (job_id,))
            return self._public_job(created), True  # type: ignore

    def _public_job(self, row: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "id": row["id"],
            "account_id": row["account_id"],
            "idempotency_key": row["idempotency_key"],
            "status": row["status"],
            "total_scanned": row["total_scanned"],
            "relevant_count": row["relevant_count"],
            "ignored_count": row["ignored_count"],
            "new_projects_count": row["new_projects_count"],
            "updates_count": row["updates_count"],
            "failed_items_count": row["failed_items_count"],
            "checkpoint": json.loads(row.get("checkpoint_json") or "{}"),
            "retry_count": row["retry_count"],
            "error_message": row["error_message"],
            "started_at": row["started_at"],
            "finished_at": row["finished_at"],
        }

    def get_sync_job(self, user_id: str, job_id: str) -> Optional[Dict[str, Any]]:
        with self.db.read() as tx:
            row = tx.fetchone("SELECT * FROM sync_jobs WHERE id = ? AND user_id = ?", (job_id, user_id))
        return self._public_job(row) if row else None

    def is_email_already_processed(
        self,
        *,
        user_id: str,
        account_id: str,
        provider_message_id: str,
        internet_message_id: str,
        content_sha256: str,
    ) -> bool:
        """Duplicate detection by provider ID, RFC Message-ID, or SHA-256 content signature."""
        with self.db.read() as tx:
            if internet_message_id.strip():
                row = tx.fetchone(
                    "SELECT id, processing_status FROM synced_emails "
                    "WHERE user_id = ? AND account_id = ? AND ("
                    "  provider_message_id = ? OR internet_message_id = ? OR content_sha256 = ?"
                    ") AND processing_status IN ('processed', 'ignored')",
                    (user_id, account_id, provider_message_id, internet_message_id, content_sha256),
                )
            else:
                row = tx.fetchone(
                    "SELECT id, processing_status FROM synced_emails "
                    "WHERE user_id = ? AND account_id = ? AND ("
                    "  provider_message_id = ? OR content_sha256 = ?"
                    ") AND processing_status IN ('processed', 'ignored')",
                    (user_id, account_id, provider_message_id, content_sha256),
                )
            return row is not None

    def get_thread_project_link(self, user_id: str, account_id: str, provider_thread_id: str) -> Optional[str]:
        with self.db.read() as tx:
            row = tx.fetchone(
                "SELECT matched_project_id FROM email_threads "
                "WHERE user_id = ? AND account_id = ? AND provider_thread_id = ?",
                (user_id, account_id, provider_thread_id),
            )
        return row["matched_project_id"] if row else None

    def commit_processed_email_tx(
        self,
        *,
        user_id: str,
        account_id: str,
        sync_job_id: str,
        provider_thread_id: str,
        provider_message_id: str,
        internet_message_id: str,
        content_sha256: str,
        sender_email: str,
        sender_name: str,
        recipients: List[str],
        subject: str,
        sent_at: str,
        sanitized_body_text: str,
        classification: str,
        classification_confidence: float,
        classification_evidence: List[str],
        classification_rationale: str,
        needs_manual_review: bool,
        injection_alerts: List[Dict[str, Any]],
        matched_project_id: Optional[str],
        candidate_project_ids: List[str],
        match_confidence: float,
        match_reason: str,
        match_status: str,
        processing_status: str,
        approval_status: str,
        analysis_dict: Dict[str, Any],
        conflicts_list: List[Dict[str, Any]],
        scope_change_report: Dict[str, Any],
        checkpoint: Dict[str, Any],
        counters: Dict[str, int],
        in_reply_to: str = "",
        references_header: str = "",
        match_record: Optional[Dict[str, Any]] = None,
    ) -> Optional[str]:
        """Atomically persist thread, email, checkpoint, and audit inside one ACID transaction."""
        now = utcnow_iso()
        is_ignored = processing_status == "ignored"
        # Privacy rule: never retain irrelevant personal email body content!
        enc_body = "" if is_ignored else encrypt_secret(sanitized_body_text)
        stored_sender = sender_email if not is_ignored else ("@" + sender_email.split("@")[-1] if "@" in sender_email else "filtered")
        stored_subject = subject if not is_ignored else "[Ignored Non-Project Email]"

        with self.db.transaction() as tx:
            # Upsert email thread inside the same transaction
            thread_row = tx.fetchone(
                "SELECT id, matched_project_id, match_status FROM email_threads WHERE account_id = ? AND provider_thread_id = ? AND user_id = ?",
                (account_id, provider_thread_id, user_id),
            )
            if thread_row:
                thread_row_id = thread_row["id"]
                next_proj_id = thread_row["matched_project_id"] or matched_project_id
                next_match_status = (
                    match_status
                    if (thread_row["matched_project_id"] is None and matched_project_id is not None)
                    else thread_row.get("match_status", match_status)
                )
                tx.execute(
                    "UPDATE email_threads SET last_message_at = ?, matched_project_id = ?, match_status = ? "
                    "WHERE id = ? AND user_id = ?",
                    (sent_at, next_proj_id, next_match_status, thread_row_id, user_id),
                )
            else:
                thread_row_id = _new_id("thr")
                tx.execute(
                    "INSERT INTO email_threads (id, user_id, account_id, provider_thread_id, subject, "
                    "participant_emails_json, matched_project_id, match_status, last_message_at, created_at) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (
                        thread_row_id,
                        user_id,
                        account_id,
                        provider_thread_id,
                        stored_subject,
                        json.dumps([stored_sender] + ([] if is_ignored else recipients)),
                        matched_project_id,
                        match_status,
                        sent_at,
                        now,
                    ),
                )

            email_id = _new_id("eml")
            try:
                tx.execute(
                    "INSERT INTO synced_emails (id, user_id, account_id, thread_row_id, provider_thread_id, "
                    "provider_message_id, internet_message_id, in_reply_to, references_header, content_sha256, sender_email, sender_name, "
                    "recipients_json, subject, sent_at, sanitized_body_enc, classification, "
                    "classification_confidence, classification_evidence_json, classification_rationale, "
                    "needs_manual_review, injection_alerts_json, matched_project_id, candidate_project_ids_json, "
                    "match_confidence, match_reason, match_status, processing_status, approval_status, "
                    "analysis_json, conflicts_json, scope_change_report_json, sync_job_id, processed_at, created_at) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (
                        email_id,
                        user_id,
                        account_id,
                        thread_row_id,
                        provider_thread_id,
                        provider_message_id,
                        internet_message_id,
                        "" if is_ignored else in_reply_to,
                        "" if is_ignored else references_header,
                        content_sha256,
                        stored_sender,
                        "" if is_ignored else sender_name,
                        "[]" if is_ignored else json.dumps(recipients),
                        stored_subject,
                        sent_at,
                        enc_body,
                        classification,
                        classification_confidence,
                        json.dumps(classification_evidence),
                        classification_rationale,
                        1 if needs_manual_review else 0,
                        json.dumps(injection_alerts),
                        matched_project_id,
                        json.dumps(candidate_project_ids),
                        match_confidence,
                        match_reason,
                        match_status,
                        processing_status,
                        approval_status,
                        json.dumps(analysis_dict),
                        json.dumps(conflicts_list),
                        json.dumps(scope_change_report),
                        sync_job_id,
                        now,
                        now,
                    ),
                )
            except DuplicateRecordError:
                return None

            if match_record and not is_ignored:
                self.upsert_project_matching_record_tx(
                    tx,
                    user_id=user_id,
                    synced_email_id=email_id,
                    suggested_project_id=match_record.get("suggested_project_id"),
                    confidence=float(match_record.get("confidence", match_confidence)),
                    explanations=match_record.get("explanations", []),
                    signals=match_record.get("signals", {}),
                    candidates=match_record.get("candidates", []),
                    decision_status=match_record.get("decision_status", "unassigned"),
                )

            # Update checkpoint & running counters in sync_jobs inside the exact same transaction
            tx.execute(
                "UPDATE sync_jobs SET total_scanned = ?, relevant_count = ?, ignored_count = ?, "
                "new_projects_count = ?, updates_count = ?, failed_items_count = ?, checkpoint_json = ? "
                "WHERE id = ? AND user_id = ?",
                (
                    counters["total_scanned"],
                    counters["relevant_count"],
                    counters["ignored_count"],
                    counters["new_projects_count"],
                    counters["updates_count"],
                    counters["failed_items_count"],
                    json.dumps(checkpoint),
                    sync_job_id,
                    user_id,
                ),
            )
            # Recover any previous failed_email_jobs entry for this message
            tx.execute(
                "UPDATE failed_email_jobs SET status = 'recovered', last_attempt_at = ? "
                "WHERE account_id = ? AND provider_message_id = ? AND user_id = ?",
                (now, account_id, provider_message_id, user_id),
            )
            self._write_audit_tx(
                tx,
                user_id=user_id,
                actor="sync_engine",
                action="EMAIL_PROCESSED" if not is_ignored else "EMAIL_IGNORED",
                resource_type="synced_email",
                resource_id=email_id,
                details={
                    "classification": classification,
                    "confidence": classification_confidence,
                    "match_status": match_status,
                },
            )
        return email_id

    def finalize_sync_job(
        self,
        *,
        user_id: str,
        account_id: str,
        sync_job_id: str,
        status: str,
        counters: Dict[str, int],
        cursor: Optional[Dict[str, Any]] = None,
        error_message: Optional[str] = None,
    ) -> None:
        now = utcnow_iso()
        with self.db.transaction() as tx:
            tx.execute(
                "UPDATE sync_jobs SET status = ?, total_scanned = ?, relevant_count = ?, ignored_count = ?, "
                "new_projects_count = ?, updates_count = ?, failed_items_count = ?, error_message = ?, finished_at = ? "
                "WHERE id = ? AND user_id = ?",
                (
                    status,
                    counters["total_scanned"],
                    counters["relevant_count"],
                    counters["ignored_count"],
                    counters["new_projects_count"],
                    counters["updates_count"],
                    counters["failed_items_count"],
                    error_message,
                    now,
                    sync_job_id,
                    user_id,
                ),
            )
            if cursor is not None and status in ("completed", "partial"):
                tx.execute(
                    "UPDATE email_accounts SET sync_cursor_json = ?, last_synced_at = ?, status = 'connected', "
                    "last_error = NULL, updated_at = ? WHERE id = ? AND user_id = ?",
                    (json.dumps(cursor), now, now, account_id, user_id),
                )
            elif error_message:
                tx.execute(
                    "UPDATE email_accounts SET last_error = ?, updated_at = ? WHERE id = ? AND user_id = ?",
                    (error_message, now, account_id, user_id),
                )
            self._write_audit_tx(
                tx,
                user_id=user_id,
                actor="sync_engine",
                action=f"SYNC_JOB_{status.upper()}",
                resource_type="sync_job",
                resource_id=sync_job_id,
                details=counters,
            )

    def record_failed_email_job(
        self,
        *,
        user_id: str,
        account_id: str,
        sync_job_id: str,
        provider_message_id: str,
        payload: Dict[str, Any],
        error_message: str,
    ) -> None:
        now = utcnow_iso()
        with self.db.transaction() as tx:
            existing = tx.fetchone(
                "SELECT id, attempt_count FROM failed_email_jobs WHERE account_id = ? AND provider_message_id = ?",
                (account_id, provider_message_id),
            )
            if existing:
                tx.execute(
                    "UPDATE failed_email_jobs SET sync_job_id = ?, error_message = ?, attempt_count = ?, "
                    "status = 'failed', last_attempt_at = ? WHERE id = ?",
                    (sync_job_id, error_message, existing["attempt_count"] + 1, now, existing["id"]),
                )
            else:
                tx.execute(
                    "INSERT INTO failed_email_jobs (id, user_id, account_id, sync_job_id, provider_message_id, "
                    "payload_json, error_message, attempt_count, status, last_attempt_at, created_at) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, 1, 'failed', ?, ?)",
                    (
                        _new_id("fjb"),
                        user_id,
                        account_id,
                        sync_job_id,
                        provider_message_id,
                        encrypt_secret(json.dumps(payload)),
                        error_message,
                        now,
                        now,
                    ),
                )

    def list_failed_jobs(self, user_id: str, account_id: Optional[str] = None) -> List[Dict[str, Any]]:
        with self.db.read() as tx:
            if account_id:
                rows = tx.fetchall(
                    "SELECT id, account_id, sync_job_id, provider_message_id, payload_json, error_message, attempt_count, status, last_attempt_at "
                    "FROM failed_email_jobs WHERE user_id = ? AND account_id = ? AND status = 'failed' ORDER BY last_attempt_at DESC",
                    (user_id, account_id),
                )
            else:
                rows = tx.fetchall(
                    "SELECT id, account_id, sync_job_id, provider_message_id, payload_json, error_message, attempt_count, status, last_attempt_at "
                    "FROM failed_email_jobs WHERE user_id = ? AND status = 'failed' ORDER BY last_attempt_at DESC",
                    (user_id,),
                )
        return rows

    # ------------------------------------------------------------------
    # Projects, Approvals, Matching, Conflicts & Versioning
    # ------------------------------------------------------------------
    def list_projects_for_matching(self, user_id: str) -> List[Dict[str, Any]]:
        with self.db.read() as tx:
            projects = tx.fetchall(
                "SELECT id, name, client_name, client_email, project_type, status, readiness_score, readiness_band, "
                "questions_json, active_baseline_label, version, updated_at "
                "FROM projects WHERE user_id = ? ORDER BY updated_at DESC",
                (user_id,),
            )
            for p in projects:
                reqs = tx.fetchall(
                    "SELECT id, ontology_slot, title, description, evidence_quote, sender_email, sent_at, source_reference, state, status "
                    "FROM project_requirements WHERE project_id = ? AND user_id = ? AND status = 'active'",
                    (p["id"], user_id),
                )
                p["active_requirements"] = reqs
                p["questions"] = json.loads(p.pop("questions_json", "[]") or "[]")
                p["requirements_text"] = " ".join(f"{r['title']} {r['description']} {r['evidence_quote']}" for r in reqs)
        return projects

    def _serialize_email_row(self, row: Dict[str, Any], include_body: bool = False) -> Dict[str, Any]:
        item = {
            "id": row["id"],
            "account_id": row["account_id"],
            "provider_thread_id": row["provider_thread_id"],
            "provider_message_id": row["provider_message_id"],
            "internet_message_id": row.get("internet_message_id", ""),
            "in_reply_to": row.get("in_reply_to", ""),
            "references_header": row.get("references_header", ""),
            "sender_email": row["sender_email"],
            "sender_name": row["sender_name"],
            "recipients": json.loads(row.get("recipients_json") or "[]"),
            "subject": row["subject"],
            "sent_at": row["sent_at"],
            "classification": row["classification"],
            "classification_confidence": row["classification_confidence"],
            "classification_evidence": json.loads(row.get("classification_evidence_json") or "[]"),
            "classification_rationale": row["classification_rationale"],
            "needs_manual_review": bool(row["needs_manual_review"]),
            "injection_alerts": json.loads(row.get("injection_alerts_json") or "[]"),
            "matched_project_id": row["matched_project_id"],
            "candidate_project_ids": json.loads(row.get("candidate_project_ids_json") or "[]"),
            "match_confidence": row["match_confidence"],
            "match_reason": row["match_reason"],
            "match_status": row["match_status"],
            "processing_status": row["processing_status"],
            "approval_status": row["approval_status"],
            "conflicts": json.loads(row.get("conflicts_json") or "[]"),
            "scope_change_report": json.loads(row.get("scope_change_report_json") or "{}"),
            "processed_at": row["processed_at"],
        }
        if include_body:
            if row.get("sanitized_body_enc"):
                try:
                    item["sanitized_body_text"] = decrypt_secret(row["sanitized_body_enc"])
                except SecretDecryptionError:
                    item["sanitized_body_text"] = (
                        "[Encrypted email body could not be decrypted after INTENTLOCK_ENCRYPTION_KEY change. "
                        "Restore prior key in INTENTLOCK_PREVIOUS_ENCRYPTION_KEYS to read historical text.]"
                    )
            else:
                item["sanitized_body_text"] = ""
            item["analysis"] = json.loads(row.get("analysis_json") or "{}")
        return item

    def list_synced_emails(
        self,
        *,
        user_id: str,
        search: str = "",
        classification: str = "",
        approval_status: str = "",
        match_status: str = "",
        low_confidence_only: bool = False,
        include_ignored: bool = False,
        page: int = 1,
        page_size: int = 20,
    ) -> Dict[str, Any]:
        where = ["user_id = ?"]
        params: List[Any] = [user_id]
        if not include_ignored:
            where.append("processing_status != 'ignored'")
        if classification:
            where.append("classification = ?")
            params.append(classification)
        if approval_status:
            where.append("approval_status = ?")
            params.append(approval_status)
        if match_status:
            where.append("match_status = ?")
            params.append(match_status)
        if low_confidence_only:
            where.append("needs_manual_review = 1")
        if search.strip():
            like = f"%{search.strip().lower()}%"
            where.append("(LOWER(subject) LIKE ? OR LOWER(sender_email) LIKE ? OR LOWER(classification_rationale) LIKE ?)")
            params.extend([like, like, like])

        where_sql = " AND ".join(where)
        offset = max(0, (page - 1) * page_size)
        with self.db.read() as tx:
            cnt = tx.fetchone(f"SELECT COUNT(*) AS total FROM synced_emails WHERE {where_sql}", params)
            total = int(cnt["total"]) if cnt else 0
            rows = tx.fetchall(
                f"SELECT * FROM synced_emails WHERE {where_sql} ORDER BY sent_at DESC LIMIT ? OFFSET ?",
                params + [page_size, offset],
            )
        return {
            "items": [self._serialize_email_row(r, include_body=False) for r in rows],
            "total": total,
            "page": page,
            "page_size": page_size,
        }

    def get_synced_email_detail(self, user_id: str, email_id: str) -> Optional[Dict[str, Any]]:
        with self.db.read() as tx:
            row = tx.fetchone("SELECT * FROM synced_emails WHERE id = ? AND user_id = ?", (email_id, user_id))
            if not row:
                return None
            detail = self._serialize_email_row(row, include_body=True)
            thread_msgs = tx.fetchall(
                "SELECT id, subject, sender_email, sender_name, sent_at, classification, processing_status "
                "FROM synced_emails WHERE user_id = ? AND account_id = ? AND provider_thread_id = ? ORDER BY sent_at ASC",
                (user_id, row["account_id"], row["provider_thread_id"]),
            )
            conflicts = tx.fetchall(
                "SELECT * FROM requirement_conflicts WHERE source_email_id = ? AND user_id = ? ORDER BY created_at DESC",
                (email_id, user_id),
            )
            match_rec = tx.fetchone(
                "SELECT * FROM project_matching_records WHERE synced_email_id = ? AND user_id = ?",
                (email_id, user_id),
            )
            detail["thread_siblings"] = thread_msgs
            detail["stored_conflicts"] = conflicts
            if match_rec:
                detail["matching_record"] = {
                    "suggested_project_id": match_rec["suggested_project_id"],
                    "confidence": match_rec["confidence"],
                    "explanations": json.loads(match_rec.get("explanation_json") or "[]"),
                    "signals": json.loads(match_rec.get("signals_json") or "{}"),
                    "candidates": json.loads(match_rec.get("candidates_json") or "[]"),
                    "decision_status": match_rec["decision_status"],
                    "reviewed_at": match_rec.get("reviewed_at"),
                }
        return detail

    def resolve_project_match(
        self,
        *,
        user_id: str,
        email_id: str,
        action: str,
        project_id: Optional[str] = None,
        new_project_name: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Confirm user's project match choice; creates project only when requested, never merges blindly."""
        now = utcnow_iso()
        with self.db.transaction() as tx:
            email_row = tx.fetchone("SELECT * FROM synced_emails WHERE id = ? AND user_id = ?", (email_id, user_id))
            if not email_row:
                raise ValueError("Email record not found for current user.")
            if action == "confirm":
                chosen_id = project_id or email_row["matched_project_id"]
                if not chosen_id:
                    rec = tx.fetchone(
                        "SELECT suggested_project_id FROM project_matching_records WHERE synced_email_id = ? AND user_id = ?",
                        (email_id, user_id),
                    )
                    chosen_id = rec["suggested_project_id"] if rec else None
                if not chosen_id:
                    raise ValueError("No suggested project available to confirm.")
                proj = tx.fetchone("SELECT id FROM projects WHERE id = ? AND user_id = ?", (chosen_id, user_id))
                if not proj:
                    raise ValueError("Suggested project not found for current user.")
                next_match_status = "matched"
                next_reason = "Suggested semantic/header match confirmed by user"
                decision_state = "confirmed"
            elif action == "reject_match":
                chosen_id = None
                next_match_status = "unassigned"
                next_reason = "Suggested match rejected by user; queued for manual assignment"
                decision_state = "rejected"
            elif action == "assign_existing":
                if not project_id:
                    raise ValueError("project_id is required when assigning to an existing project.")
                proj = tx.fetchone("SELECT id FROM projects WHERE id = ? AND user_id = ?", (project_id, user_id))
                if not proj:
                    raise ValueError("Target project not found for current user.")
                chosen_id = project_id
                next_match_status = "matched"
                next_reason = "Assigned manually by user"
                decision_state = "manually_assigned"
            elif action == "create_new":
                chosen_id = self._create_project_from_email_tx(tx, user_id, email_row, new_project_name)
                next_match_status = "matched"
                next_reason = "Created new project from email"
                decision_state = "created_new"
            else:
                raise ValueError("Unsupported match resolution action.")

            tx.execute(
                "UPDATE synced_emails SET matched_project_id = ?, match_status = ?, "
                "match_reason = ? WHERE id = ? AND user_id = ?",
                (chosen_id, next_match_status, next_reason, email_id, user_id),
            )
            tx.execute(
                "UPDATE email_threads SET matched_project_id = ?, match_status = ? "
                "WHERE id = ? AND user_id = ?",
                (chosen_id, next_match_status, email_row["thread_row_id"], user_id),
            )
            tx.execute(
                "UPDATE project_matching_records SET decision_status = ?, reviewed_by = ?, reviewed_at = ? "
                "WHERE synced_email_id = ? AND user_id = ?",
                (decision_state, user_id, now, email_id, user_id),
            )
            self._write_audit_tx(
                tx,
                user_id=user_id,
                actor=user_id,
                action="PROJECT_MATCH_REJECTED" if action == "reject_match" else "PROJECT_MATCH_CONFIRMED",
                resource_type="synced_email",
                resource_id=email_id,
                details={"project_id": chosen_id, "action": action},
            )
        return self.get_synced_email_detail(user_id, email_id)  # type: ignore

    def _create_project_from_email_tx(
        self,
        tx: TransactionHandle,
        user_id: str,
        email_row: Dict[str, Any],
        custom_name: Optional[str] = None,
    ) -> str:
        now = utcnow_iso()
        analysis = json.loads(email_row.get("analysis_json") or "{}")
        brief = analysis.get("brief") or {}
        readiness = analysis.get("readiness") or {}
        deliverables = analysis.get("deliverables") or []
        questions = analysis.get("questions") or []
        proj_id = _new_id("prj")
        proj_name = (custom_name or brief.get("project_title") or email_row["subject"] or "Client Email Project").strip()[:140]
        tx.execute(
            "INSERT INTO projects (id, user_id, name, client_name, client_email, project_type, status, "
            "current_brief_json, deliverables_json, questions_json, scope_changes_json, readiness_score, readiness_band, "
            "version, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, 'active', ?, ?, ?, '[]', ?, ?, 1, ?, ?)",
            (
                proj_id,
                user_id,
                proj_name,
                email_row.get("sender_name") or "",
                email_row.get("sender_email") or "",
                brief.get("project_type") or "general_software",
                json.dumps(brief),
                json.dumps(deliverables),
                json.dumps(questions),
                int(readiness.get("score") or 0),
                readiness.get("band") or "Not Ready",
                now,
                now,
            ),
        )
        return proj_id

    def approve_or_reject_email(
        self,
        *,
        user_id: str,
        email_id: str,
        decision: str,
        override_classification: Optional[str] = None,
        edited_brief: Optional[Dict[str, Any]] = None,
        project_name: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Approve & atomically synchronize email requirements into project + version history, or Reject."""
        now = utcnow_iso()
        with self.db.transaction() as tx:
            email_row = tx.fetchone("SELECT * FROM synced_emails WHERE id = ? AND user_id = ?", (email_id, user_id))
            if not email_row:
                raise ValueError("Email record not found for current user.")

            if decision == "reject":
                tx.execute(
                    "UPDATE synced_emails SET approval_status = 'rejected', needs_manual_review = 0 WHERE id = ? AND user_id = ?",
                    (email_id, user_id),
                )
                self._write_audit_tx(
                    tx,
                    user_id=user_id,
                    actor=user_id,
                    action="EMAIL_SYNC_REJECTED",
                    resource_type="synced_email",
                    resource_id=email_id,
                    details={"subject": email_row["subject"]},
                )
                return {"status": "rejected", "email_id": email_id}

            if decision != "approve":
                raise ValueError("decision must be 'approve' or 'reject'")

            if email_row["match_status"] == "needs_confirmation" and not email_row["matched_project_id"]:
                raise ValueError("Project match confirmation required before approving this email update.")

            analysis = json.loads(email_row.get("analysis_json") or "{}")
            if edited_brief:
                analysis["brief"] = edited_brief

            proj_id = email_row["matched_project_id"]
            if not proj_id:
                proj_id = self._create_project_from_email_tx(tx, user_id, email_row, project_name)

            proj = tx.fetchone("SELECT * FROM projects WHERE id = ? AND user_id = ?", (proj_id, user_id))
            if not proj:
                raise ValueError("Target project no longer exists.")

            new_version = int(proj["version"]) + 1
            source_ref = f"email:{email_row['provider_message_id']}"
            existing_reqs = tx.fetchall(
                "SELECT * FROM project_requirements WHERE project_id = ? AND user_id = ? AND status = 'active'",
                (proj_id, user_id),
            )

            from app.email.sync_engine import detect_requirement_conflicts

            detected_conflicts = detect_requirement_conflicts(
                existing_reqs=existing_reqs,
                incoming_confirmed=analysis.get("confirmed_requirements") or [],
            )

            conflicted_slots = {c["ontology_slot"] for c in detected_conflicts}
            for c in detected_conflicts:
                cid = _new_id("cnf")
                tx.execute(
                    "INSERT INTO requirement_conflicts (id, project_id, user_id, existing_requirement_id, source_email_id, "
                    "ontology_slot, title, description, existing_quote, new_quote, resolution_status, created_at) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'open', ?)",
                    (
                        cid,
                        proj_id,
                        user_id,
                        c["existing_requirement_id"],
                        email_id,
                        c["ontology_slot"],
                        c["title"],
                        c["description"],
                        c["existing_quote"],
                        c["new_quote"],
                        now,
                    ),
                )

            # Insert new Confirmed, Unclear, and Missing requirements — keeping conflicted slots as 'conflicted'
            for req in analysis.get("confirmed_requirements") or []:
                slot = req["ontology_slot"]
                req_status = "conflicted" if slot in conflicted_slots else "active"
                tx.execute(
                    "INSERT INTO project_requirements (id, project_id, user_id, source_email_id, ontology_slot, state, "
                    "title, description, evidence_quote, sender_email, sent_at, source_reference, start_offset, end_offset, "
                    "status, version, created_at) VALUES (?, ?, ?, ?, ?, 'confirmed', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (
                        _new_id("req"),
                        proj_id,
                        user_id,
                        email_id,
                        slot,
                        req["title"],
                        req["description"],
                        req["evidence_quote"],
                        email_row["sender_email"],
                        email_row["sent_at"],
                        source_ref,
                        int(req.get("start") or 0),
                        int(req.get("end") or 0),
                        req_status,
                        new_version,
                        now,
                    ),
                )

            for unc in analysis.get("unclear_requirements") or []:
                tx.execute(
                    "INSERT INTO project_requirements (id, project_id, user_id, source_email_id, ontology_slot, state, "
                    "title, description, evidence_quote, sender_email, sent_at, source_reference, start_offset, end_offset, "
                    "status, version, created_at) VALUES (?, ?, ?, ?, ?, 'unclear', ?, ?, ?, ?, ?, ?, ?, ?, 'active', ?, ?)",
                    (
                        _new_id("req"),
                        proj_id,
                        user_id,
                        email_id,
                        unc["ontology_slot"],
                        f"Unclear: {unc['ambiguous_expression']}",
                        unc["reason_for_ambiguity"],
                        unc["original_evidence"],
                        email_row["sender_email"],
                        email_row["sent_at"],
                        source_ref,
                        int(unc.get("start") or 0),
                        int(unc.get("end") or 0),
                        new_version,
                        now,
                    ),
                )

            # Update project deliverables, questions, brief & scope change history
            existing_deliv = json.loads(proj.get("deliverables_json") or "[]")
            merged_deliv = existing_deliv + [
                d for d in (analysis.get("deliverables") or [])
                if not any(ed.get("name") == d.get("name") for ed in existing_deliv)
            ]
            existing_qs = json.loads(proj.get("questions_json") or "[]")
            merged_qs = existing_qs + [
                q for q in (analysis.get("questions") or [])
                if not any(eq.get("question") == q.get("question") for eq in existing_qs)
            ]
            scope_changes = json.loads(proj.get("scope_changes_json") or "[]")
            report = json.loads(email_row.get("scope_change_report_json") or "{}")
            if report:
                scope_changes.append({"email_id": email_id, "sent_at": email_row["sent_at"], **report})

            brief_to_store = edited_brief or analysis.get("brief") or json.loads(proj.get("current_brief_json") or "{}")
            readiness = analysis.get("readiness") or {}
            tx.execute(
                "UPDATE projects SET current_brief_json = ?, deliverables_json = ?, questions_json = ?, "
                "scope_changes_json = ?, readiness_score = ?, readiness_band = ?, version = ?, updated_at = ? "
                "WHERE id = ? AND user_id = ?",
                (
                    json.dumps(brief_to_store),
                    json.dumps(merged_deliv),
                    json.dumps(merged_qs),
                    json.dumps(scope_changes),
                    int(readiness.get("score") or proj["readiness_score"]),
                    readiness.get("band") or proj["readiness_band"],
                    new_version,
                    now,
                    proj_id,
                    user_id,
                ),
            )

            # Version control snapshot
            tx.execute(
                "INSERT INTO requirement_versions (id, project_id, user_id, version_number, source_email_id, "
                "change_summary, snapshot_json, created_by, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    _new_id("ver"),
                    proj_id,
                    user_id,
                    new_version,
                    email_id,
                    f"Approved email '{email_row['subject']}' ({override_classification or email_row['classification']}); "
                    f"{len(detected_conflicts)} conflict(s) flagged.",
                    json.dumps({"brief": brief_to_store, "conflicts": detected_conflicts, "source_email_id": email_id}),
                    user_id,
                    now,
                ),
            )

            final_cat = override_classification or email_row["classification"]
            tx.execute(
                "UPDATE synced_emails SET approval_status = 'approved', needs_manual_review = 0, "
                "matched_project_id = ?, match_status = 'matched', classification = ?, "
                "conflicts_json = ?, analysis_json = ? WHERE id = ? AND user_id = ?",
                (
                    proj_id,
                    final_cat,
                    json.dumps(detected_conflicts),
                    json.dumps(analysis),
                    email_id,
                    user_id,
                ),
            )
            tx.execute(
                "UPDATE email_threads SET matched_project_id = ?, match_status = 'matched' WHERE id = ? AND user_id = ?",
                (proj_id, email_row["thread_row_id"], user_id),
            )
            self._write_audit_tx(
                tx,
                user_id=user_id,
                actor=user_id,
                action="EMAIL_APPROVED_AND_PROJECT_UPDATED",
                resource_type="project",
                resource_id=proj_id,
                details={
                    "email_id": email_id,
                    "version": new_version,
                    "conflicts_created": len(detected_conflicts),
                },
            )
        return {"status": "approved", "project_id": proj_id, "version": new_version, "conflicts": detected_conflicts}

    def resolve_conflict(
        self,
        *,
        user_id: str,
        conflict_id: str,
        resolution: str,
        note: str = "",
    ) -> Dict[str, Any]:
        """Resolve an open requirement conflict cleanly without losing audit history."""
        now = utcnow_iso()
        if resolution not in ("resolved_keep_existing", "resolved_accept_new", "resolved_merged"):
            raise ValueError("Invalid conflict resolution decision.")
        with self.db.transaction() as tx:
            row = tx.fetchone(
                "SELECT * FROM requirement_conflicts WHERE id = ? AND user_id = ?",
                (conflict_id, user_id),
            )
            if not row:
                raise ValueError("Conflict not found for current user.")
            tx.execute(
                "UPDATE requirement_conflicts SET resolution_status = ?, resolution_note = ?, resolved_at = ? "
                "WHERE id = ? AND user_id = ?",
                (resolution, note, now, conflict_id, user_id),
            )
            if resolution == "resolved_accept_new":
                if row["existing_requirement_id"]:
                    tx.execute(
                        "UPDATE project_requirements SET status = 'superseded' WHERE id = ? AND user_id = ?",
                        (row["existing_requirement_id"], user_id),
                    )
                tx.execute(
                    "UPDATE project_requirements SET status = 'active' "
                    "WHERE project_id = ? AND source_email_id = ? AND ontology_slot = ? AND status = 'conflicted' AND user_id = ?",
                    (row["project_id"], row["source_email_id"], row["ontology_slot"], user_id),
                )
            elif resolution == "resolved_keep_existing":
                tx.execute(
                    "UPDATE project_requirements SET status = 'rejected' "
                    "WHERE project_id = ? AND source_email_id = ? AND ontology_slot = ? AND status = 'conflicted' AND user_id = ?",
                    (row["project_id"], row["source_email_id"], row["ontology_slot"], user_id),
                )
            else:
                tx.execute(
                    "UPDATE project_requirements SET status = 'active' "
                    "WHERE project_id = ? AND source_email_id = ? AND ontology_slot = ? AND status = 'conflicted' AND user_id = ?",
                    (row["project_id"], row["source_email_id"], row["ontology_slot"], user_id),
                )
            self._write_audit_tx(
                tx,
                user_id=user_id,
                actor=user_id,
                action="CONFLICT_RESOLVED",
                resource_type="requirement_conflict",
                resource_id=conflict_id,
                details={"resolution": resolution, "note": note},
            )
        return {"conflict_id": conflict_id, "resolution_status": resolution}

    def get_project_detail(self, user_id: str, project_id: str) -> Optional[Dict[str, Any]]:
        with self.db.read() as tx:
            proj = tx.fetchone("SELECT * FROM projects WHERE id = ? AND user_id = ?", (project_id, user_id))
            if not proj:
                return None
            reqs = tx.fetchall(
                "SELECT * FROM project_requirements WHERE project_id = ? AND user_id = ? ORDER BY created_at DESC",
                (project_id, user_id),
            )
            conflicts = tx.fetchall(
                "SELECT * FROM requirement_conflicts WHERE project_id = ? AND user_id = ? ORDER BY created_at DESC",
                (project_id, user_id),
            )
            versions = tx.fetchall(
                "SELECT id, version_number, source_email_id, change_summary, created_by, created_at "
                "FROM requirement_versions WHERE project_id = ? AND user_id = ? ORDER BY version_number DESC",
                (project_id, user_id),
            )
            brief_versions = tx.fetchall(
                "SELECT id, version_label, version_number, status, is_immutable, document_sha256, approver_email, approver_name, approved_at_utc, created_at "
                "FROM brief_versions WHERE project_id = ? AND user_id = ? ORDER BY version_number ASC",
                (project_id, user_id),
            )
            change_requests = tx.fetchall(
                "SELECT id, title, base_version_label, source_type, lifecycle_status, created_at, updated_at "
                "FROM scope_change_requests WHERE project_id = ? AND user_id = ? ORDER BY created_at DESC",
                (project_id, user_id),
            )
            readiness_hist = tx.fetchall(
                "SELECT * FROM readiness_history WHERE project_id = ? AND user_id = ? ORDER BY created_at DESC LIMIT 20",
                (project_id, user_id),
            )
        return {
            "id": proj["id"],
            "name": proj["name"],
            "client_name": proj["client_name"],
            "client_email": proj["client_email"],
            "project_type": proj["project_type"],
            "status": proj["status"],
            "active_baseline_version_id": proj.get("active_baseline_version_id"),
            "active_baseline_label": proj.get("active_baseline_label", ""),
            "brief": json.loads(proj.get("current_brief_json") or "{}"),
            "deliverables": json.loads(proj.get("deliverables_json") or "[]"),
            "questions": json.loads(proj.get("questions_json") or "[]"),
            "scope_changes": json.loads(proj.get("scope_changes_json") or "[]"),
            "readiness_score": proj["readiness_score"],
            "readiness_band": proj["readiness_band"],
            "version": proj["version"],
            "requirements": reqs,
            "conflicts": conflicts,
            "versions": versions,
            "brief_versions": brief_versions,
            "change_requests": change_requests,
            "readiness_history": readiness_hist,
            "created_at": proj["created_at"],
            "updated_at": proj["updated_at"],
        }

    # ------------------------------------------------------------------
    # Dashboard & Audit Logs
    # ------------------------------------------------------------------
    def get_dashboard_metrics(self, user_id: str) -> Dict[str, Any]:
        with self.db.read() as tx:
            accounts = tx.fetchall(
                "SELECT * FROM email_accounts WHERE user_id = ? ORDER BY updated_at DESC",
                (user_id,),
            )
            totals = tx.fetchone(
                "SELECT "
                "  COUNT(*) AS total_emails_recorded, "
                "  SUM(CASE WHEN processing_status = 'processed' THEN 1 ELSE 0 END) AS relevant_emails, "
                "  SUM(CASE WHEN processing_status = 'ignored' THEN 1 ELSE 0 END) AS ignored_emails, "
                "  SUM(CASE WHEN classification = 'New Project Request' AND processing_status = 'processed' THEN 1 ELSE 0 END) AS new_project_requests, "
                "  SUM(CASE WHEN classification IN ('Existing Project Update','Client Requirements','Requirement Clarification','Scope Change','Client Approval','Deadline Modification','Client Feedback') AND processing_status = 'processed' THEN 1 ELSE 0 END) AS existing_project_updates, "
                "  SUM(CASE WHEN approval_status = 'pending' AND processing_status = 'processed' THEN 1 ELSE 0 END) AS pending_approvals "
                "FROM synced_emails WHERE user_id = ?",
                (user_id,),
            )
            conflicts_row = tx.fetchone(
                "SELECT COUNT(*) AS open_conflicts FROM requirement_conflicts WHERE user_id = ? AND resolution_status = 'open'",
                (user_id,),
            )
            failed_row = tx.fetchone(
                "SELECT COUNT(*) AS failed_jobs FROM failed_email_jobs WHERE user_id = ? AND status = 'failed'",
                (user_id,),
            )
            active_job = tx.fetchone(
                "SELECT * FROM sync_jobs WHERE user_id = ? ORDER BY started_at DESC LIMIT 1",
                (user_id,),
            )
            last_success = tx.fetchone(
                "SELECT finished_at FROM sync_jobs WHERE user_id = ? AND status IN ('completed','partial') ORDER BY finished_at DESC LIMIT 1",
                (user_id,),
            )
            project_cnt = tx.fetchone("SELECT COUNT(*) AS cnt FROM projects WHERE user_id = ?", (user_id,))

        return {
            "connected_accounts": [self._public_account_row(a) for a in accounts],
            "total_emails_scanned": int((totals or {}).get("total_emails_recorded") or 0),
            "relevant_emails_identified": int((totals or {}).get("relevant_emails") or 0),
            "ignored_emails": int((totals or {}).get("ignored_emails") or 0),
            "new_project_requests": int((totals or {}).get("new_project_requests") or 0),
            "existing_project_updates": int((totals or {}).get("existing_project_updates") or 0),
            "pending_approvals": int((totals or {}).get("pending_approvals") or 0),
            "requirement_conflicts": int((conflicts_row or {}).get("open_conflicts") or 0),
            "failed_sync_jobs": int((failed_row or {}).get("failed_jobs") or 0),
            "projects_count": int((project_cnt or {}).get("cnt") or 0),
            "last_successful_sync": (last_success or {}).get("finished_at"),
            "latest_job": self._public_job(active_job) if active_job else None,
            "database_mode": "postgresql" if self.db.dialect == "postgres" else "sqlite",
            "database_ephemeral": self.db.is_ephemeral,
        }

    def list_audit_logs(self, user_id: str, limit: int = 50) -> List[Dict[str, Any]]:
        with self.db.read() as tx:
            rows = tx.fetchall(
                "SELECT * FROM audit_logs WHERE user_id = ? ORDER BY created_at DESC LIMIT ?",
                (user_id, limit),
            )
        return [
            {
                "id": r["id"],
                "actor": r["actor"],
                "action": r["action"],
                "resource_type": r["resource_type"],
                "resource_id": r["resource_id"],
                "details": json.loads(r.get("details_json") or "{}"),
                "created_at": r["created_at"],
            }
            for r in rows
        ]

    def record_audit_event(
        self,
        *,
        user_id: str,
        actor: str,
        action: str,
        resource_type: str,
        resource_id: str,
        details: Dict[str, Any],
    ) -> None:
        with self.db.transaction() as tx:
            self._write_audit_tx(
                tx,
                user_id=user_id,
                actor=actor,
                action=action,
                resource_type=resource_type,
                resource_id=resource_id,
                details=details,
            )

    def _write_audit_tx(
        self,
        tx: TransactionHandle,
        *,
        user_id: str,
        actor: str,
        action: str,
        resource_type: str,
        resource_id: str,
        details: Dict[str, Any],
    ) -> None:
        tx.execute(
            "INSERT INTO audit_logs (id, user_id, actor, action, resource_type, resource_id, details_json, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (_new_id("aud"), user_id, actor, action, resource_type, resource_id, json.dumps(details), utcnow_iso()),
        )


def compute_email_fingerprint(
    *,
    sender_email: str,
    subject: str,
    sent_at: str,
    body_text: str,
) -> str:
    """Deterministic SHA-256 deduplication signature for identical email content."""
    normalized = f"{sender_email.lower().strip()}|{subject.strip()}|{sent_at[:19]}|{body_text.strip()}"
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()
