"""Repository mixin extending WorkspaceRepository for AI logs, embeddings, webhooks, reconciliation, portal & baselines."""

from __future__ import annotations

import hashlib
import json
import secrets
import time
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

from app.db.database import DuplicateRecordError, TransactionHandle


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _ext_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:14]}"


class WorkspaceExtensionsMixin:
    """Extension methods for Improvements 1, 2, and 3 mixed into WorkspaceRepository."""

    # ------------------------------------------------------------------
    # Distributed DB Rate Limiting
    # ------------------------------------------------------------------
    def check_rate_limit(self, bucket_key: str, limit: int, window_seconds: int = 60) -> Tuple[bool, int]:
        """Increment and check rate limit bucket atomically in PostgreSQL/SQLite."""
        now = time.time()
        try:
            with self.db.transaction() as tx:  # type: ignore[attr-defined]
                row = tx.fetchone("SELECT hits, window_start FROM rate_limit_buckets WHERE bucket_key = ?", (bucket_key,))
                if not row or (now - float(row["window_start"])) > window_seconds:
                    tx.execute(
                        "DELETE FROM rate_limit_buckets WHERE bucket_key = ?",
                        (bucket_key,),
                    )
                    tx.execute(
                        "INSERT INTO rate_limit_buckets (bucket_key, hits, window_start) VALUES (?, 1, ?)",
                        (bucket_key, now),
                    )
                    return True, 1
                hits = int(row["hits"]) + 1
                if hits > limit:
                    return False, hits
                tx.execute(
                    "UPDATE rate_limit_buckets SET hits = ? WHERE bucket_key = ?",
                    (hits, bucket_key),
                )
                return True, hits
        except Exception:
            # Never crash legitimate requests if bucket table is locked under contention
            return True, 0

    # ------------------------------------------------------------------
    # Improvement 1: AI Inference Logs, Embeddings & Semantic Matching
    # ------------------------------------------------------------------
    def record_ai_inference_log(
        self,
        *,
        user_id: Optional[str],
        provider: str,
        model: str,
        prompt_tokens: int,
        completion_tokens: int,
        latency_ms: int,
        status: str,
        error_code: str = "",
    ) -> str:
        log_id = _ext_id("ail")
        try:
            with self.db.transaction() as tx:  # type: ignore[attr-defined]
                tx.execute(
                    "INSERT INTO ai_inference_logs (id, user_id, provider, model, prompt_tokens, "
                    "completion_tokens, latency_ms, status, error_code, created_at) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (
                        log_id,
                        user_id,
                        provider,
                        model,
                        int(prompt_tokens),
                        int(completion_tokens),
                        int(latency_ms),
                        status,
                        error_code[:80],
                        _now_iso(),
                    ),
                )
        except Exception:
            pass
        return log_id

    def get_cached_embedding(
        self,
        user_id: str,
        resource_type: str,
        resource_id: str,
        model: str,
        text_sha256: str,
    ) -> Optional[List[float]]:
        with self.db.read() as tx:  # type: ignore[attr-defined]
            row = tx.fetchone(
                "SELECT vector_json, text_sha256 FROM email_embeddings "
                "WHERE user_id = ? AND resource_type = ? AND resource_id = ? AND model = ?",
                (user_id, resource_type, resource_id, model),
            )
        if not row or row["text_sha256"] != text_sha256:
            return None
        try:
            vec = json.loads(row["vector_json"])
            return [float(x) for x in vec] if isinstance(vec, list) else None
        except Exception:
            return None

    def upsert_embedding(
        self,
        *,
        user_id: str,
        resource_type: str,
        resource_id: str,
        model: str,
        vector: List[float],
        text_sha256: str,
    ) -> None:
        now = _now_iso()
        with self.db.transaction() as tx:  # type: ignore[attr-defined]
            tx.execute(
                "DELETE FROM email_embeddings WHERE user_id = ? AND resource_type = ? AND resource_id = ? AND model = ?",
                (user_id, resource_type, resource_id, model),
            )
            tx.execute(
                "INSERT INTO email_embeddings (id, user_id, resource_type, resource_id, model, vector_json, text_sha256, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (_ext_id("emb"), user_id, resource_type, resource_id, model, json.dumps(vector), text_sha256, now),
            )

    def get_header_matched_project(
        self,
        user_id: str,
        account_id: str,
        in_reply_to: str = "",
        references_header: str = "",
    ) -> Optional[str]:
        """Match an email via RFC In-Reply-To / References message IDs scoped strictly to this user/account."""
        candidates: List[str] = []
        if in_reply_to.strip():
            candidates.append(in_reply_to.strip())
        if references_header.strip():
            for part in references_header.split():
                clean = part.strip()
                if clean and clean not in candidates:
                    candidates.append(clean)
        if not candidates:
            return None

        with self.db.read() as tx:  # type: ignore[attr-defined]
            for msg_id in candidates[-6:]:
                row = tx.fetchone(
                    "SELECT matched_project_id FROM synced_emails "
                    "WHERE user_id = ? AND account_id = ? AND internet_message_id = ? AND matched_project_id IS NOT NULL "
                    "ORDER BY processed_at DESC LIMIT 1",
                    (user_id, account_id, msg_id),
                )
                if row and row.get("matched_project_id"):
                    return str(row["matched_project_id"])
        return None

    def upsert_project_matching_record_tx(
        self,
        tx: TransactionHandle,
        *,
        user_id: str,
        synced_email_id: str,
        suggested_project_id: Optional[str],
        confidence: float,
        explanations: List[str],
        signals: Dict[str, Any],
        candidates: List[Dict[str, Any]],
        decision_status: str,
    ) -> None:
        now = _now_iso()
        tx.execute(
            "DELETE FROM project_matching_records WHERE user_id = ? AND synced_email_id = ?",
            (user_id, synced_email_id),
        )
        tx.execute(
            "INSERT INTO project_matching_records (id, user_id, synced_email_id, suggested_project_id, "
            "confidence, explanation_json, signals_json, candidates_json, decision_status, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                _ext_id("mtc"),
                user_id,
                synced_email_id,
                suggested_project_id,
                float(confidence),
                json.dumps(explanations),
                json.dumps(signals),
                json.dumps(candidates),
                decision_status,
                now,
            ),
        )

    def get_email_matching_record(self, user_id: str, synced_email_id: str) -> Optional[Dict[str, Any]]:
        with self.db.read() as tx:  # type: ignore[attr-defined]
            row = tx.fetchone(
                "SELECT * FROM project_matching_records WHERE user_id = ? AND synced_email_id = ?",
                (user_id, synced_email_id),
            )
        if not row:
            return None
        return {
            "id": row["id"],
            "synced_email_id": row["synced_email_id"],
            "suggested_project_id": row["suggested_project_id"],
            "confidence": row["confidence"],
            "explanations": json.loads(row.get("explanation_json") or "[]"),
            "signals": json.loads(row.get("signals_json") or "{}"),
            "candidates": json.loads(row.get("candidates_json") or "[]"),
            "decision_status": row["decision_status"],
            "reviewed_by": row["reviewed_by"],
            "reviewed_at": row["reviewed_at"],
            "created_at": row["created_at"],
        }

    # ------------------------------------------------------------------
    # Improvement 2: Webhook Subscriptions, Events, Jobs & Reconciliation
    # ------------------------------------------------------------------
    def get_email_account_by_address(self, provider: str, email_address: str) -> Optional[Dict[str, Any]]:
        with self.db.read() as tx:  # type: ignore[attr-defined]
            row = tx.fetchone(
                "SELECT * FROM email_accounts WHERE provider = ? AND LOWER(email_address) = LOWER(?) AND status != 'disconnected' LIMIT 1",
                (provider, email_address.strip()),
            )
        return row

    def get_webhook_subscription_by_external_id(
        self, provider: str, external_subscription_id: str
    ) -> Optional[Dict[str, Any]]:
        with self.db.read() as tx:  # type: ignore[attr-defined]
            row = tx.fetchone(
                "SELECT * FROM webhook_subscriptions WHERE provider = ? AND external_subscription_id = ? LIMIT 1",
                (provider, external_subscription_id),
            )
        return row

    def upsert_webhook_subscription(
        self,
        *,
        user_id: str,
        account_id: str,
        provider: str,
        external_subscription_id: str,
        resource_topic: str,
        client_state_hash: str,
        history_id: str,
        expires_at: str,
        status: str = "active",
        last_error: Optional[str] = None,
    ) -> Dict[str, Any]:
        now = _now_iso()
        with self.db.transaction() as tx:  # type: ignore[attr-defined]
            existing = tx.fetchone(
                "SELECT id FROM webhook_subscriptions WHERE account_id = ? AND provider = ?",
                (account_id, provider),
            )
            if existing:
                tx.execute(
                    "UPDATE webhook_subscriptions SET external_subscription_id = ?, resource_topic = ?, "
                    "client_state_hash = ?, history_id = ?, status = ?, expires_at = ?, last_error = ?, updated_at = ? "
                    "WHERE id = ? AND user_id = ?",
                    (
                        external_subscription_id,
                        resource_topic,
                        client_state_hash,
                        history_id,
                        status,
                        expires_at,
                        last_error,
                        now,
                        existing["id"],
                        user_id,
                    ),
                )
                sub_id = existing["id"]
            else:
                sub_id = _ext_id("sub")
                tx.execute(
                    "INSERT INTO webhook_subscriptions (id, user_id, account_id, provider, external_subscription_id, "
                    "resource_topic, client_state_hash, history_id, status, expires_at, last_error, created_at, updated_at) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (
                        sub_id,
                        user_id,
                        account_id,
                        provider,
                        external_subscription_id,
                        resource_topic,
                        client_state_hash,
                        history_id,
                        status,
                        expires_at,
                        last_error,
                        now,
                        now,
                    ),
                )
            if history_id:
                tx.execute(
                    "UPDATE email_accounts SET last_history_id = ?, watch_expiration = ?, updated_at = ? WHERE id = ? AND user_id = ?",
                    (history_id, expires_at, now, account_id, user_id),
                )
            else:
                tx.execute(
                    "UPDATE email_accounts SET watch_expiration = ?, updated_at = ? WHERE id = ? AND user_id = ?",
                    (expires_at, now, account_id, user_id),
                )
            row = tx.fetchone("SELECT * FROM webhook_subscriptions WHERE id = ?", (sub_id,))
        return row or {}

    def list_webhook_subscriptions(self, user_id: Optional[str] = None) -> List[Dict[str, Any]]:
        with self.db.read() as tx:  # type: ignore[attr-defined]
            if user_id:
                rows = tx.fetchall(
                    "SELECT s.*, a.email_address FROM webhook_subscriptions s "
                    "JOIN email_accounts a ON s.account_id = a.id "
                    "WHERE s.user_id = ? ORDER BY s.updated_at DESC",
                    (user_id,),
                )
            else:
                rows = tx.fetchall(
                    "SELECT s.*, a.email_address FROM webhook_subscriptions s "
                    "JOIN email_accounts a ON s.account_id = a.id ORDER BY s.expires_at ASC",
                )
        return rows

    def persist_webhook_event_and_job(
        self,
        *,
        user_id: str,
        account_id: str,
        provider: str,
        subscription_id: Optional[str],
        idempotency_key: str,
        external_event_id: str,
        history_id: str,
        payload: Dict[str, Any],
    ) -> Tuple[Optional[str], Optional[str], bool]:
        """Idempotently store webhook notification and enqueue durable processing job."""
        now = _now_iso()
        evt_id = _ext_id("whk")
        job_id = _ext_id("pjb")
        with self.db.transaction() as tx:  # type: ignore[attr-defined]
            existing = tx.fetchone(
                "SELECT id, status FROM webhook_events WHERE provider = ? AND idempotency_key = ?",
                (provider, idempotency_key),
            )
            if existing:
                return existing["id"], None, False
            try:
                tx.execute(
                    "INSERT INTO webhook_events (id, user_id, account_id, provider, subscription_id, "
                    "idempotency_key, external_event_id, history_id, payload_json, status, received_at) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'queued', ?)",
                    (
                        evt_id,
                        user_id,
                        account_id,
                        provider,
                        subscription_id,
                        idempotency_key,
                        external_event_id,
                        history_id,
                        json.dumps(payload),
                        now,
                    ),
                )
                tx.execute(
                    "INSERT INTO processing_jobs (id, user_id, job_type, resource_id, idempotency_key, "
                    "status, attempts, max_attempts, created_at, updated_at) "
                    "VALUES (?, ?, 'webhook_event', ?, ?, 'queued', 0, 3, ?, ?)",
                    (job_id, user_id, evt_id, f"wh:{provider}:{idempotency_key}", now, now),
                )
                if subscription_id:
                    tx.execute(
                        "UPDATE webhook_subscriptions SET last_notification_at = ?, updated_at = ? WHERE id = ?",
                        (now, now, subscription_id),
                    )
                self._write_audit_tx(  # type: ignore[attr-defined]
                    tx,
                    user_id=user_id,
                    actor="webhook_ingress",
                    action="WEBHOOK_EVENT_QUEUED",
                    resource_type="webhook_event",
                    resource_id=evt_id,
                    details={"provider": provider, "history_id": history_id},
                )
            except DuplicateRecordError:
                return None, None, False
        return evt_id, job_id, True

    def claim_pending_webhook_events(self, user_id: Optional[str] = None, limit: int = 10) -> List[Dict[str, Any]]:
        with self.db.read() as tx:  # type: ignore[attr-defined]
            if user_id:
                rows = tx.fetchall(
                    "SELECT * FROM webhook_events WHERE user_id = ? AND status IN ('queued', 'retry_scheduled') "
                    "ORDER BY received_at ASC LIMIT ?",
                    (user_id, limit),
                )
            else:
                rows = tx.fetchall(
                    "SELECT * FROM webhook_events WHERE status IN ('queued', 'retry_scheduled') "
                    "ORDER BY received_at ASC LIMIT ?",
                    (limit,),
                )
        return rows

    def mark_webhook_event_status(
        self,
        event_id: str,
        *,
        status: str,
        retry_count: int = 0,
        error_message: Optional[str] = None,
    ) -> None:
        now = _now_iso()
        with self.db.transaction() as tx:  # type: ignore[attr-defined]
            tx.execute(
                "UPDATE webhook_events SET status = ?, retry_count = ?, error_message = ?, processed_at = ? WHERE id = ?",
                (status, retry_count, error_message, now if status in ("processed", "dead_letter") else None, event_id),
            )
            job_status = "completed" if status == "processed" else ("dead_letter" if status == "dead_letter" else "queued")
            tx.execute(
                "UPDATE processing_jobs SET status = ?, attempts = ?, last_error = ?, updated_at = ? WHERE resource_id = ?",
                (job_status, retry_count, error_message, now, event_id),
            )

    def reset_webhook_event_for_retry(self, user_id: str, event_id: str) -> bool:
        now = _now_iso()
        with self.db.transaction() as tx:  # type: ignore[attr-defined]
            row = tx.fetchone("SELECT id FROM webhook_events WHERE id = ? AND user_id = ?", (event_id, user_id))
            if not row:
                return False
            tx.execute(
                "UPDATE webhook_events SET status = 'queued', error_message = NULL WHERE id = ? AND user_id = ?",
                (event_id, user_id),
            )
            tx.execute(
                "UPDATE processing_jobs SET status = 'queued', last_error = NULL, updated_at = ? "
                "WHERE resource_id = ? AND user_id = ?",
                (now, event_id, user_id),
            )
            return True

    def list_webhook_events(self, user_id: str, limit: int = 30) -> List[Dict[str, Any]]:
        with self.db.read() as tx:  # type: ignore[attr-defined]
            rows = tx.fetchall(
                "SELECT id, account_id, provider, history_id, external_event_id, status, retry_count, "
                "error_message, received_at, processed_at FROM webhook_events "
                "WHERE user_id = ? ORDER BY received_at DESC LIMIT ?",
                (user_id, limit),
            )
        return rows

    def record_reconciliation_and_readiness(
        self,
        *,
        user_id: str,
        project_id: str,
        synced_email_id: Optional[str],
        entries: List[Dict[str, Any]],
        updated_questions: List[Dict[str, Any]],
        new_conflicts: List[Dict[str, Any]],
        score_before: int,
        score_after: int,
        band_before: str,
        band_after: str,
        readiness_reason: str,
        source_type: str = "email_reconciliation",
        source_id: str = "",
    ) -> None:
        now = _now_iso()
        with self.db.transaction() as tx:  # type: ignore[attr-defined]
            for e in entries:
                tx.execute(
                    "INSERT INTO evidence_reconciliation_records (id, user_id, project_id, synced_email_id, "
                    "question_id, question_text, linked_slot, previous_status, new_status, extracted_answer, "
                    "evidence_quote, verified_by_gate, contradiction_id, readiness_before, readiness_after, reason, created_at) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (
                        _ext_id("rec"),
                        user_id,
                        project_id,
                        synced_email_id,
                        e["question_id"],
                        e["question_text"],
                        e["linked_slot"],
                        e["previous_status"],
                        e["new_status"],
                        e.get("extracted_answer", ""),
                        e.get("evidence_quote", ""),
                        1 if e.get("verified_by_gate") else 0,
                        e.get("contradiction_id"),
                        score_before,
                        score_after,
                        e.get("reason", ""),
                        now,
                    ),
                )
            for conf in new_conflicts:
                tx.execute(
                    "INSERT INTO requirement_conflicts (id, project_id, user_id, existing_requirement_id, "
                    "source_email_id, ontology_slot, title, description, existing_quote, new_quote, resolution_status, created_at) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'open', ?)",
                    (
                        conf.get("id") or _ext_id("cnf"),
                        project_id,
                        user_id,
                        conf.get("existing_requirement_id"),
                        synced_email_id,
                        conf["ontology_slot"],
                        conf["title"],
                        conf["description"],
                        conf.get("existing_quote", ""),
                        conf.get("new_quote", ""),
                        now,
                    ),
                )
            tx.execute(
                "UPDATE projects SET questions_json = ?, readiness_score = ?, readiness_band = ?, updated_at = ? "
                "WHERE id = ? AND user_id = ?",
                (json.dumps(updated_questions), int(score_after), band_after, now, project_id, user_id),
            )
            if score_before != score_after or entries:
                tx.execute(
                    "INSERT INTO readiness_history (id, user_id, project_id, score_before, score_after, "
                    "band_before, band_after, reason, source_type, source_id, created_at) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (
                        _ext_id("rdh"),
                        user_id,
                        project_id,
                        int(score_before),
                        int(score_after),
                        band_before,
                        band_after,
                        readiness_reason,
                        source_type,
                        source_id or (synced_email_id or ""),
                        now,
                    ),
                )

    def get_reconciliation_timeline(self, user_id: str, project_id: str) -> Dict[str, Any]:
        with self.db.read() as tx:  # type: ignore[attr-defined]
            records = tx.fetchall(
                "SELECT * FROM evidence_reconciliation_records WHERE user_id = ? AND project_id = ? ORDER BY created_at DESC LIMIT 60",
                (user_id, project_id),
            )
            history = tx.fetchall(
                "SELECT * FROM readiness_history WHERE user_id = ? AND project_id = ? ORDER BY created_at DESC LIMIT 40",
                (user_id, project_id),
            )
        return {"records": records, "readiness_history": history}

    # ------------------------------------------------------------------
    # Improvement 3: Client Portal Tokens, OTP, Clause Approvals,
    # Immutable Brief Versions & Scope Change Diff Ledger
    # ------------------------------------------------------------------
    def create_portal_token(
        self,
        *,
        user_id: str,
        project_id: str,
        client_email: str,
        client_name: str = "",
        target_version_label: str = "draft",
        expires_in_hours: int = 168,
        require_otp: bool = False,
    ) -> Dict[str, Any]:
        raw_token = f"ilp_{secrets.token_urlsafe(28)}"
        token_hash = hashlib.sha256(raw_token.encode("utf-8")).hexdigest()
        token_id = _ext_id("ptk")
        now_dt = datetime.now(timezone.utc)
        now = now_dt.isoformat()
        expires_at = (now_dt + timedelta(hours=max(1, min(720, expires_in_hours)))).isoformat()

        with self.db.transaction() as tx:  # type: ignore[attr-defined]
            proj = tx.fetchone("SELECT id FROM projects WHERE id = ? AND user_id = ?", (project_id, user_id))
            if not proj:
                raise ValueError("Project not found for current user.")
            tx.execute(
                "INSERT INTO client_access_tokens (id, user_id, project_id, target_version_label, token_hash, "
                "client_email, client_name, require_otp, expires_at, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    token_id,
                    user_id,
                    project_id,
                    target_version_label,
                    token_hash,
                    client_email.strip(),
                    client_name.strip(),
                    1 if require_otp else 0,
                    expires_at,
                    now,
                ),
            )
            self._write_audit_tx(  # type: ignore[attr-defined]
                tx,
                user_id=user_id,
                actor=user_id,
                action="CLIENT_PORTAL_LINK_CREATED",
                resource_type="client_access_token",
                resource_id=token_id,
                details={"project_id": project_id, "client_email": client_email.strip(), "require_otp": require_otp},
            )
        return {
            "id": token_id,
            "project_id": project_id,
            "client_email": client_email.strip(),
            "client_name": client_name.strip(),
            "target_version_label": target_version_label,
            "require_otp": require_otp,
            "expires_at": expires_at,
            "created_at": now,
            "raw_token": raw_token,
        }

    def list_portal_tokens(self, user_id: str, project_id: str) -> List[Dict[str, Any]]:
        with self.db.read() as tx:  # type: ignore[attr-defined]
            rows = tx.fetchall(
                "SELECT id, project_id, target_version_label, client_email, client_name, require_otp, "
                "otp_verified_at, expires_at, revoked_at, last_accessed_at, access_count, created_at "
                "FROM client_access_tokens WHERE user_id = ? AND project_id = ? ORDER BY created_at DESC",
                (user_id, project_id),
            )
        return [
            {**r, "require_otp": bool(r["require_otp"])}
            for r in rows
        ]

    def revoke_portal_token(self, user_id: str, project_id: str, token_id: str) -> bool:
        now = _now_iso()
        with self.db.transaction() as tx:  # type: ignore[attr-defined]
            row = tx.fetchone(
                "SELECT id FROM client_access_tokens WHERE id = ? AND project_id = ? AND user_id = ?",
                (token_id, project_id, user_id),
            )
            if not row:
                return False
            tx.execute(
                "UPDATE client_access_tokens SET revoked_at = ? WHERE id = ? AND user_id = ?",
                (now, token_id, user_id),
            )
            self._write_audit_tx(  # type: ignore[attr-defined]
                tx,
                user_id=user_id,
                actor=user_id,
                action="CLIENT_PORTAL_LINK_REVOKED",
                resource_type="client_access_token",
                resource_id=token_id,
                details={"project_id": project_id},
            )
        return True

    def validate_portal_token(self, raw_token: str) -> Dict[str, Any]:
        token_hash = hashlib.sha256(raw_token.strip().encode("utf-8")).hexdigest()
        now = _now_iso()
        with self.db.transaction() as tx:  # type: ignore[attr-defined]
            row = tx.fetchone("SELECT * FROM client_access_tokens WHERE token_hash = ?", (token_hash,))
            if not row:
                raise PermissionError("Invalid or unknown client access link.")
            if row.get("revoked_at"):
                raise PermissionError("This client access link has been revoked by the project owner.")
            if row["expires_at"] < now:
                raise PermissionError("This client access link has expired.")
            tx.execute(
                "UPDATE client_access_tokens SET last_accessed_at = ?, access_count = access_count + 1 WHERE id = ?",
                (now, row["id"]),
            )
        return dict(row)

    def set_portal_otp_challenge(self, token_id: str, otp_code: str, ttl_minutes: int = 15) -> str:
        otp_hash = hashlib.sha256(f"{token_id}:{otp_code}".encode("utf-8")).hexdigest()
        expires = (datetime.now(timezone.utc) + timedelta(minutes=ttl_minutes)).isoformat()
        with self.db.transaction() as tx:  # type: ignore[attr-defined]
            tx.execute(
                "UPDATE client_access_tokens SET otp_hash = ?, otp_expires_at = ?, otp_verified_at = NULL WHERE id = ?",
                (otp_hash, expires, token_id),
            )
        return expires

    def verify_portal_otp(self, token_id: str, otp_code: str) -> bool:
        now = _now_iso()
        candidate_hash = hashlib.sha256(f"{token_id}:{otp_code.strip()}".encode("utf-8")).hexdigest()
        with self.db.transaction() as tx:  # type: ignore[attr-defined]
            row = tx.fetchone("SELECT otp_hash, otp_expires_at FROM client_access_tokens WHERE id = ?", (token_id,))
            if not row or not row.get("otp_hash"):
                return False
            if row.get("otp_expires_at") and row["otp_expires_at"] < now:
                return False
            if not secrets.compare_digest(row["otp_hash"], candidate_hash):
                return False
            tx.execute(
                "UPDATE client_access_tokens SET otp_verified_at = ? WHERE id = ?",
                (now, token_id),
            )
        return True

    def record_clause_decision(
        self,
        *,
        user_id: str,
        project_id: str,
        brief_version_label: str,
        clause_id: str,
        clause_topic: str,
        clause_text: str,
        decision: str,
        alternative_wording: str,
        client_comment: str,
        actor_email: str,
        actor_type: str = "client_portal",
    ) -> Dict[str, Any]:
        if decision not in ("approved", "rejected", "modification_requested"):
            raise ValueError("Invalid clause decision.")
        now = _now_iso()
        dec_id = _ext_id("cls")
        audit_ref = _ext_id("audref")
        with self.db.transaction() as tx:  # type: ignore[attr-defined]
            tx.execute(
                "INSERT INTO clause_approvals (id, user_id, project_id, brief_version_label, clause_id, "
                "clause_topic, clause_text, decision, alternative_wording, client_comment, actor_email, actor_type, audit_ref, decided_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    dec_id,
                    user_id,
                    project_id,
                    brief_version_label,
                    clause_id,
                    clause_topic,
                    clause_text,
                    decision,
                    alternative_wording.strip(),
                    client_comment.strip(),
                    actor_email,
                    actor_type,
                    audit_ref,
                    now,
                ),
            )
            self._write_audit_tx(  # type: ignore[attr-defined]
                tx,
                user_id=user_id,
                actor=actor_email,
                action="SCOPE_CLAUSE_DECISION",
                resource_type="clause_approval",
                resource_id=dec_id,
                details={
                    "project_id": project_id,
                    "clause_id": clause_id,
                    "decision": decision,
                    "audit_ref": audit_ref,
                },
            )
        return {
            "id": dec_id,
            "clause_id": clause_id,
            "clause_topic": clause_topic,
            "decision": decision,
            "alternative_wording": alternative_wording.strip(),
            "client_comment": client_comment.strip(),
            "actor_email": actor_email,
            "actor_type": actor_type,
            "audit_ref": audit_ref,
            "decided_at": now,
        }

    def list_clause_approvals(self, user_id: str, project_id: str) -> List[Dict[str, Any]]:
        with self.db.read() as tx:  # type: ignore[attr-defined]
            rows = tx.fetchall(
                "SELECT * FROM clause_approvals WHERE user_id = ? AND project_id = ? ORDER BY decided_at DESC",
                (user_id, project_id),
            )
        return rows

    def record_portal_clarification_response(
        self,
        *,
        user_id: str,
        project_id: str,
        token_id: Optional[str],
        question_id: str,
        linked_slot: str,
        response_type: str,
        response_value: str,
        comment: str,
        verification_status: str,
        contradiction_flagged: bool,
        actor_email: str,
    ) -> Dict[str, Any]:
        now = _now_iso()
        resp_id = _ext_id("cpr")
        with self.db.transaction() as tx:  # type: ignore[attr-defined]
            tx.execute(
                "INSERT INTO client_portal_responses (id, user_id, project_id, token_id, question_id, "
                "linked_slot, response_type, response_value, comment, verification_status, contradiction_flagged, actor_email, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    resp_id,
                    user_id,
                    project_id,
                    token_id,
                    question_id,
                    linked_slot,
                    response_type,
                    response_value,
                    comment,
                    verification_status,
                    1 if contradiction_flagged else 0,
                    actor_email,
                    now,
                ),
            )
            self._write_audit_tx(  # type: ignore[attr-defined]
                tx,
                user_id=user_id,
                actor=actor_email,
                action="CLIENT_PORTAL_CLARIFICATION_SUBMITTED",
                resource_type="client_portal_response",
                resource_id=resp_id,
                details={"project_id": project_id, "question_id": question_id, "linked_slot": linked_slot},
            )
        return {"id": resp_id, "created_at": now}

    def list_portal_clarification_responses(self, user_id: str, project_id: str) -> List[Dict[str, Any]]:
        with self.db.read() as tx:  # type: ignore[attr-defined]
            rows = tx.fetchall(
                "SELECT * FROM client_portal_responses WHERE user_id = ? AND project_id = ? ORDER BY created_at DESC",
                (user_id, project_id),
            )
        return rows

    # ------------------------------------------------------------------
    # Immutable Brief Versions & Scope Change Requests
    # ------------------------------------------------------------------
    def list_brief_versions(self, user_id: str, project_id: str) -> List[Dict[str, Any]]:
        with self.db.read() as tx:  # type: ignore[attr-defined]
            rows = tx.fetchall(
                "SELECT * FROM brief_versions WHERE user_id = ? AND project_id = ? ORDER BY version_number ASC",
                (user_id, project_id),
            )
        return [self._serialize_brief_version(r) for r in rows]

    def get_brief_version(self, user_id: str, project_id: str, version_id_or_label: str) -> Optional[Dict[str, Any]]:
        with self.db.read() as tx:  # type: ignore[attr-defined]
            row = tx.fetchone(
                "SELECT * FROM brief_versions WHERE user_id = ? AND project_id = ? AND (id = ? OR version_label = ?)",
                (user_id, project_id, version_id_or_label, version_id_or_label),
            )
        return self._serialize_brief_version(row) if row else None

    def _serialize_brief_version(self, row: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "id": row["id"],
            "project_id": row["project_id"],
            "version_label": row["version_label"],
            "version_number": row["version_number"],
            "status": row["status"],
            "is_immutable": bool(row["is_immutable"]),
            "brief": json.loads(row.get("brief_snapshot_json") or "{}"),
            "requirements": json.loads(row.get("requirements_snapshot_json") or "[]"),
            "deliverables": json.loads(row.get("deliverables_snapshot_json") or "[]"),
            "clauses": json.loads(row.get("clauses_snapshot_json") or "[]"),
            "questions": json.loads(row.get("questions_snapshot_json") or "[]"),
            "exclusions": json.loads(row.get("exclusions_json") or "[]"),
            "document_sha256": row["document_sha256"],
            "approver_email": row["approver_email"],
            "approver_name": row["approver_name"],
            "approval_statement": row["approval_statement"],
            "approved_at_utc": row["approved_at_utc"],
            "parent_version_id": row["parent_version_id"],
            "created_at": row["created_at"],
        }

    def create_immutable_brief_version(
        self,
        *,
        user_id: str,
        project_id: str,
        version_label: str,
        brief_snapshot: Dict[str, Any],
        requirements_snapshot: List[Dict[str, Any]],
        deliverables_snapshot: List[Dict[str, Any]],
        clauses_snapshot: List[Dict[str, Any]],
        questions_snapshot: List[Dict[str, Any]],
        exclusions: List[str],
        document_sha256: str,
        approver_email: str,
        approver_name: str,
        approval_statement: str,
        parent_version_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Persist a write-once immutable baseline snapshot and update active baseline pointer."""
        now = _now_iso()
        bv_id = _ext_id("bv")
        with self.db.transaction() as tx:  # type: ignore[attr-defined]
            existing = tx.fetchone(
                "SELECT id FROM brief_versions WHERE project_id = ? AND version_label = ?",
                (project_id, version_label),
            )
            if existing:
                raise ValueError(f"Immutable baseline {version_label} already exists and cannot be overwritten.")
            max_row = tx.fetchone(
                "SELECT COALESCE(MAX(version_number), 0) AS max_v FROM brief_versions WHERE project_id = ?",
                (project_id,),
            )
            next_num = int((max_row or {}).get("max_v") or 0) + 1
            tx.execute(
                "INSERT INTO brief_versions (id, user_id, project_id, version_label, version_number, status, is_immutable, "
                "brief_snapshot_json, requirements_snapshot_json, deliverables_snapshot_json, clauses_snapshot_json, "
                "questions_snapshot_json, exclusions_json, document_sha256, approver_email, approver_name, "
                "approval_statement, approved_at_utc, parent_version_id, created_at) "
                "VALUES (?, ?, ?, ?, ?, 'approved', 1, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    bv_id,
                    user_id,
                    project_id,
                    version_label,
                    next_num,
                    json.dumps(brief_snapshot),
                    json.dumps(requirements_snapshot),
                    json.dumps(deliverables_snapshot),
                    json.dumps(clauses_snapshot),
                    json.dumps(questions_snapshot),
                    json.dumps(exclusions),
                    document_sha256,
                    approver_email,
                    approver_name,
                    approval_statement,
                    now,
                    parent_version_id,
                    now,
                ),
            )
            tx.execute(
                "UPDATE projects SET active_baseline_version_id = ?, active_baseline_label = ?, updated_at = ? "
                "WHERE id = ? AND user_id = ?",
                (bv_id, version_label, now, project_id, user_id),
            )
            self._write_audit_tx(  # type: ignore[attr-defined]
                tx,
                user_id=user_id,
                actor=approver_email,
                action="IMMUTABLE_BASELINE_APPROVED",
                resource_type="brief_version",
                resource_id=bv_id,
                details={
                    "project_id": project_id,
                    "version_label": version_label,
                    "document_sha256": document_sha256,
                },
            )
            row = tx.fetchone("SELECT * FROM brief_versions WHERE id = ?", (bv_id,))
        return self._serialize_brief_version(row)  # type: ignore

    def update_brief_version_immutable_guard(self, user_id: str, version_id: str) -> None:
        """Application + transaction guard ensuring approved baselines are strictly write-once."""
        with self.db.read() as tx:  # type: ignore[attr-defined]
            row = tx.fetchone(
                "SELECT is_immutable, version_label FROM brief_versions WHERE id = ? AND user_id = ?",
                (version_id, user_id),
            )
        if row and row["is_immutable"]:
            raise ValueError(
                f"Baseline {row['version_label']} is immutable and cannot be modified. Create a Scope Change Request instead."
            )

    def create_scope_change_request(
        self,
        *,
        user_id: str,
        project_id: str,
        base_version_id: Optional[str],
        base_version_label: str,
        source_type: str,
        source_email_id: Optional[str],
        title: str,
        description: str,
        diff_dict: Dict[str, Any],
        impact_dict: Dict[str, Any],
        proposed_brief: Dict[str, Any],
        proposed_requirements: List[Dict[str, Any]],
        proposed_deliverables: List[Dict[str, Any]],
        proposed_clauses: List[Dict[str, Any]],
        actor: str,
    ) -> Dict[str, Any]:
        now = _now_iso()
        scr_id = _ext_id("scr")
        history = [{"status": "Draft", "actor": actor, "note": "Scope change request created", "at": now}]
        with self.db.transaction() as tx:  # type: ignore[attr-defined]
            tx.execute(
                "INSERT INTO scope_change_requests (id, user_id, project_id, base_version_id, base_version_label, "
                "source_type, source_email_id, title, description, lifecycle_status, diff_json, impact_json, "
                "proposed_brief_json, proposed_requirements_json, proposed_deliverables_json, proposed_clauses_json, "
                "history_json, created_at, updated_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'Draft', ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    scr_id,
                    user_id,
                    project_id,
                    base_version_id,
                    base_version_label,
                    source_type,
                    source_email_id,
                    title.strip()[:160],
                    description.strip(),
                    json.dumps(diff_dict),
                    json.dumps(impact_dict),
                    json.dumps(proposed_brief),
                    json.dumps(proposed_requirements),
                    json.dumps(proposed_deliverables),
                    json.dumps(proposed_clauses),
                    json.dumps(history),
                    now,
                    now,
                ),
            )
            self._write_audit_tx(  # type: ignore[attr-defined]
                tx,
                user_id=user_id,
                actor=actor,
                action="SCOPE_CHANGE_REQUEST_CREATED",
                resource_type="scope_change_request",
                resource_id=scr_id,
                details={"project_id": project_id, "title": title},
            )
            row = tx.fetchone("SELECT * FROM scope_change_requests WHERE id = ?", (scr_id,))
        return self._serialize_change_request(row)  # type: ignore

    def list_scope_change_requests(self, user_id: str, project_id: str) -> List[Dict[str, Any]]:
        with self.db.read() as tx:  # type: ignore[attr-defined]
            rows = tx.fetchall(
                "SELECT * FROM scope_change_requests WHERE user_id = ? AND project_id = ? ORDER BY created_at DESC",
                (user_id, project_id),
            )
        return [self._serialize_change_request(r) for r in rows]

    def get_scope_change_request(self, user_id: str, project_id: str, scr_id: str) -> Optional[Dict[str, Any]]:
        with self.db.read() as tx:  # type: ignore[attr-defined]
            row = tx.fetchone(
                "SELECT * FROM scope_change_requests WHERE id = ? AND project_id = ? AND user_id = ?",
                (scr_id, project_id, user_id),
            )
        return self._serialize_change_request(row) if row else None

    def transition_scope_change_request(
        self,
        *,
        user_id: str,
        project_id: str,
        scr_id: str,
        next_status: str,
        actor: str,
        developer_comment: Optional[str] = None,
        client_comment: Optional[str] = None,
        resulting_version_id: Optional[str] = None,
        note: str = "",
    ) -> Dict[str, Any]:
        allowed_transitions = {
            "Draft": {"Under Review", "Awaiting Client Approval", "Rejected"},
            "Under Review": {"Awaiting Client Approval", "Rejected", "Draft"},
            "Awaiting Client Approval": {"Approved", "Rejected", "Under Review"},
            "Approved": {"Incorporated into New Baseline"},
            "Rejected": {"Draft"},
            "Incorporated into New Baseline": set(),
        }
        now = _now_iso()
        with self.db.transaction() as tx:  # type: ignore[attr-defined]
            row = tx.fetchone(
                "SELECT * FROM scope_change_requests WHERE id = ? AND project_id = ? AND user_id = ?",
                (scr_id, project_id, user_id),
            )
            if not row:
                raise ValueError("Scope change request not found.")
            cur = row["lifecycle_status"]
            if next_status not in allowed_transitions.get(cur, set()):
                raise ValueError(f"Invalid lifecycle transition from '{cur}' to '{next_status}'.")
            history = json.loads(row.get("history_json") or "[]")
            history.append(
                {
                    "status": next_status,
                    "actor": actor,
                    "note": note or f"Transitioned from {cur} to {next_status}",
                    "at": now,
                }
            )
            dev_c = developer_comment if developer_comment is not None else row.get("developer_comment", "")
            cli_c = client_comment if client_comment is not None else row.get("client_comment", "")
            res_v = resulting_version_id if resulting_version_id is not None else row.get("resulting_version_id")
            tx.execute(
                "UPDATE scope_change_requests SET lifecycle_status = ?, developer_comment = ?, client_comment = ?, "
                "resulting_version_id = ?, history_json = ?, updated_at = ? WHERE id = ? AND user_id = ?",
                (next_status, dev_c, cli_c, res_v, json.dumps(history), now, scr_id, user_id),
            )
            self._write_audit_tx(  # type: ignore[attr-defined]
                tx,
                user_id=user_id,
                actor=actor,
                action="SCOPE_CHANGE_TRANSITION",
                resource_type="scope_change_request",
                resource_id=scr_id,
                details={"from": cur, "to": next_status, "project_id": project_id},
            )
            updated = tx.fetchone("SELECT * FROM scope_change_requests WHERE id = ?", (scr_id,))
        return self._serialize_change_request(updated)  # type: ignore

    def _serialize_change_request(self, row: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "id": row["id"],
            "project_id": row["project_id"],
            "base_version_id": row["base_version_id"],
            "base_version_label": row["base_version_label"],
            "source_type": row["source_type"],
            "source_email_id": row["source_email_id"],
            "title": row["title"],
            "description": row["description"],
            "lifecycle_status": row["lifecycle_status"],
            "diff": json.loads(row.get("diff_json") or "{}"),
            "impact": json.loads(row.get("impact_json") or "{}"),
            "developer_comment": row.get("developer_comment", ""),
            "client_comment": row.get("client_comment", ""),
            "proposed_brief": json.loads(row.get("proposed_brief_json") or "{}"),
            "proposed_requirements": json.loads(row.get("proposed_requirements_json") or "[]"),
            "proposed_deliverables": json.loads(row.get("proposed_deliverables_json") or "[]"),
            "proposed_clauses": json.loads(row.get("proposed_clauses_json") or "[]"),
            "resulting_version_id": row.get("resulting_version_id"),
            "history": json.loads(row.get("history_json") or "[]"),
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
        }
