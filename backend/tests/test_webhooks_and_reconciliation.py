"""Improvement 2 Tests: Gmail Pub/Sub + Microsoft Graph Webhooks, Durable Jobs & Evidence Reconciliation."""

from __future__ import annotations

import asyncio
import base64
import hashlib
import json
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from app.db.database import get_db
from app.db.repository import WorkspaceRepository
from app.email.providers import FetchedEmail
from app.email.reconciler import reconcile_reply_with_project
from app.email.sync_engine import process_fetched_emails
from app.email.webhooks import process_pending_webhook_events
from app.main import app


def _b64(obj: dict) -> str:
    return base64.urlsafe_b64encode(json.dumps(obj).encode("utf-8")).decode("ascii")


def test_gmail_pubsub_webhook_auth_dedup_history_sync_and_expired_recovery(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """Covers Gmail Pub/Sub verification, duplicate webhook idempotency, History API fetch & expired history recovery."""
    monkeypatch.setenv("INTENTLOCK_DB_PATH", str(tmp_path / "webhooks_g.db"))
    monkeypatch.setenv("INTENTLOCK_ENCRYPTION_KEY", "webhook-test-secret-key-32-chars!")
    monkeypatch.setenv("GMAIL_WEBHOOK_VERIFICATION_TOKEN", "push-verify-secret-abc")
    get_db(force_reinit=True)
    repo = WorkspaceRepository(get_db())
    tok, uid = repo.create_session()
    acc = repo.upsert_email_account(
        user_id=uid,
        provider="google",
        email_address="dev@studio.com",
        display_name="Dev",
        scopes=["https://www.googleapis.com/auth/gmail.readonly"],
        access_token="g-access-tok",
        refresh_token="g-refresh-tok",
        token_expires_at="2099-01-01T00:00:00+00:00",
    )
    repo.upsert_webhook_subscription(
        user_id=uid,
        account_id=acc["id"],
        provider="google",
        external_subscription_id="projects/demo/topics/gmail",
        resource_topic="projects/demo/topics/gmail",
        client_state_hash="",
        history_id="100",
        expires_at="2099-01-01T00:00:00+00:00",
    )

    client = TestClient(app)

    # 1. Spoofed request without valid token is rejected
    bad_resp = client.post(
        "/api/webhooks/gmail",
        json={"message": {"messageId": "pub-1", "data": _b64({"emailAddress": "dev@studio.com", "historyId": "105"})}},
    )
    assert bad_resp.status_code == 401

    # 2. Valid Pub/Sub notification is queued
    valid_payload = {
        "message": {
            "messageId": "pub-101",
            "data": _b64({"emailAddress": "dev@studio.com", "historyId": "105"}),
        },
        "subscription": "projects/demo/subscriptions/push",
    }
    ok_resp = client.post("/api/webhooks/gmail?token=push-verify-secret-abc", json=valid_payload)
    assert ok_resp.status_code == 202
    assert ok_resp.json()["status"] == "queued"

    # 3. Duplicate delivery of identical Pub/Sub messageId is deduplicated idempotently
    dup_resp = client.post("/api/webhooks/gmail?token=push-verify-secret-abc", json=valid_payload)
    assert dup_resp.status_code == 202
    assert dup_resp.json()["status"] == "duplicate_ignored"

    # 4. Worker fetches message via Gmail History API and persists synced email
    def gmail_hist_handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path.endswith("/users/me/history"):
            return httpx.Response(
                200,
                json={"historyId": "110", "history": [{"messagesAdded": [{"message": {"id": "msg-hist-1"}}]}]},
            )
        if path.endswith("/users/me/messages/msg-hist-1"):
            return httpx.Response(
                200,
                json={
                    "id": "msg-hist-1",
                    "threadId": "thr-bakery",
                    "internalDate": "1797000000000",
                    "payload": {
                        "headers": [
                            {"name": "From", "value": "Maya <maya@bakery.com>"},
                            {"name": "To", "value": "dev@studio.com"},
                            {"name": "Subject", "value": "Re: Bakery Website"},
                            {"name": "Message-ID", "value": "<hist-1@bakery.com>"},
                        ],
                        "mimeType": "text/plain",
                        "body": {"data": base64.urlsafe_b64encode(b"Build a 5-page website by June 30, 2026 with $4,000 budget.").decode()},
                    },
                },
            )
        if path.endswith("/users/me/threads/thr-bakery"):
            return httpx.Response(200, json={"id": "thr-bakery", "messages": []})
        return httpx.Response(404)

    res = asyncio.run(
        process_pending_webhook_events(
            repo=repo, user_id=uid, prefer_llm=False, transport=httpx.MockTransport(gmail_hist_handler)
        )
    )
    assert res["processed"] == 1
    assert res["emails_ingested"] == 1
    assert len(repo.list_synced_emails(user_id=uid)["items"]) == 1

    # 5. History expired (404) gracefully recovers via incremental batch list fetch
    ok_resp2 = client.post(
        "/api/webhooks/gmail?token=push-verify-secret-abc",
        json={"message": {"messageId": "pub-102", "data": _b64({"emailAddress": "dev@studio.com", "historyId": "120"})}},
    )
    assert ok_resp2.status_code == 202

    def expired_hist_handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path.endswith("/users/me/history"):
            return httpx.Response(404, json={"error": {"message": "Start historyId too old"}})
        if path.endswith("/users/me/messages"):
            return httpx.Response(200, json={"messages": []})
        return httpx.Response(404)

    res2 = asyncio.run(
        process_pending_webhook_events(
            repo=repo, user_id=uid, prefer_llm=False, transport=httpx.MockTransport(expired_hist_handler)
        )
    )
    assert res2["processed"] == 1, f"Events state: {repo.list_webhook_events(uid)}"
    status_r = client.get("/api/email/webhooks/status", headers={"X-IntentLock-Session": tok})
    assert status_r.status_code == 200
    assert len(status_r.json()["subscriptions"]) == 1


def test_microsoft_graph_validation_handshake_clientstate_and_dead_letter_retry(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """Covers MS Graph validationToken handshake, clientState rejection, and failed webhook event recovery."""
    monkeypatch.setenv("INTENTLOCK_DB_PATH", str(tmp_path / "webhooks_ms.db"))
    monkeypatch.setenv("INTENTLOCK_ENCRYPTION_KEY", "ms-webhook-test-secret-32-chars!")
    get_db(force_reinit=True)
    repo = WorkspaceRepository(get_db())
    tok, uid = repo.create_session()
    acc = repo.upsert_email_account(
        user_id=uid,
        provider="microsoft",
        email_address="owner@outlook.com",
        display_name="Outlook Owner",
        scopes=["Mail.Read"],
        access_token="ms-tok",
        refresh_token="ms-ref",
        token_expires_at="2099-01-01T00:00:00+00:00",
    )
    secret_state = "ms-secret-client-state-xyz"
    repo.upsert_webhook_subscription(
        user_id=uid,
        account_id=acc["id"],
        provider="microsoft",
        external_subscription_id="ms-sub-001",
        resource_topic="me/mailFolders('Inbox')/messages",
        client_state_hash=hashlib.sha256(secret_state.encode("utf-8")).hexdigest(),
        history_id="",
        expires_at="2099-01-01T00:00:00+00:00",
    )

    client = TestClient(app)

    # 1. Subscription validation handshake returns exact validationToken in plain text
    handshake = client.post("/api/webhooks/microsoft?validationToken=abc-validate-123")
    assert handshake.status_code == 200
    assert handshake.text == "abc-validate-123"

    # 2. Invalid clientState rejected with 401
    bad_ms = client.post(
        "/api/webhooks/microsoft",
        json={
            "value": [
                {
                    "id": "notif-bad",
                    "subscriptionId": "ms-sub-001",
                    "clientState": "tampered-wrong-state",
                    "resourceData": {"id": "AAMk-msg-1"},
                }
            ]
        },
    )
    assert bad_ms.status_code == 401

    # 3. Valid notification queued
    good_ms = client.post(
        "/api/webhooks/microsoft",
        json={
            "value": [
                {
                    "id": "notif-good-1",
                    "subscriptionId": "ms-sub-001",
                    "clientState": secret_state,
                    "resourceData": {"id": "AAMk-msg-1"},
                }
            ]
        },
    )
    assert good_ms.status_code == 200
    assert good_ms.json()["queued"] == 1
    evt_id = good_ms.json()["queued_ids"][0]

    # Simulate failure to dead_letter after 3 retries, then manual retry recovery via API
    repo.mark_webhook_event_status(evt_id, status="dead_letter", retry_count=3, error_message="Temporary timeout")
    events_before = client.get("/api/email/webhooks/status", headers={"X-IntentLock-Session": tok}).json()
    assert events_before["failed_events"] == 1
    assert repo.reset_webhook_event_for_retry(uid, evt_id) is True


def test_evidence_reconciliation_verification_gate_and_contradiction_preservation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """Covers client reply reconciliation: verified answers, partial hedges, contradictions & dynamic readiness."""
    monkeypatch.setenv("INTENTLOCK_DB_PATH", str(tmp_path / "reconcile.db"))
    monkeypatch.setenv("INTENTLOCK_ENCRYPTION_KEY", "reconcile-test-secret-32-chars!!")
    get_db(force_reinit=True)
    repo = WorkspaceRepository(get_db())
    _, uid = repo.create_session()
    acc = repo.upsert_email_account(
        user_id=uid,
        provider="google",
        email_address="dev@studio.com",
        display_name="Dev",
        scopes=["gmail.readonly"],
        access_token="tok",
        refresh_token="ref",
        token_expires_at="2099-01-01T00:00:00+00:00",
    )

    # Initial email creates Bakery project with explicit 30 days deadline and blocking questions
    e1 = FetchedEmail(
        provider_message_id="rec-m1",
        provider_thread_id="thr-rec-1",
        internet_message_id="<rec1@client.com>",
        sender_email="client@bakery.com",
        sender_name="Maya",
        recipients=["dev@studio.com"],
        subject="Bakery Website Request",
        sent_at="2026-06-01T09:00:00Z",
        internal_timestamp=1,
        body_text="Build a website for our bakery. Delivery must be completed within 30 days.",
    )
    job1, _ = repo.create_or_get_sync_job(user_id=uid, account_id=acc["id"], idempotency_key="rec-j1")
    asyncio.run(process_fetched_emails(repo=repo, user_id=uid, account_id=acc["id"], provider="google", job_id=job1["id"], emails=[e1], next_cursor={}, prefer_llm=False))
    em1_id = repo.list_synced_emails(user_id=uid)["items"][0]["id"]
    proj = repo.approve_or_reject_email(user_id=uid, email_id=em1_id, decision="approve", project_name="Bakery Web")
    proj_id = proj["project_id"]

    # Incoming partial hedged reply on budget -> must be marked 'Partially Answered', NOT resolved
    rec_partial = reconcile_reply_with_project(
        repo=repo,
        user_id=uid,
        project_id=proj_id,
        synced_email_id=None,
        reply_text="Our budget might be around $3,500 maybe depending on copy.",
        analysis_dict={"confirmed": [], "unclear": []},
    )
    budget_entries = [e for e in rec_partial["entries"] if e["linked_slot"] == "budget"]
    assert budget_entries and budget_entries[0]["new_status"] == "Partially Answered"
    assert budget_entries[0]["verified_by_gate"] is False

    # Contradictory reply on timeline (30 days vs 15 days) -> preserves both quotes & sets 'Contradicted'
    rec_conflict = reconcile_reply_with_project(
        repo=repo,
        user_id=uid,
        project_id=proj_id,
        synced_email_id=None,
        reply_text="Actually delivery must be completed within 15 days instead.",
        analysis_dict={"confirmed": [], "unclear": []},
    )
    assert rec_conflict["contradictions_count"] >= 1
    timeline_entries = [e for e in rec_conflict["entries"] if e["linked_slot"] == "timeline"]
    assert timeline_entries and timeline_entries[0]["new_status"] == "Contradicted"

    # Original confirmed timeline requirement must NOT be silently overwritten!
    detail = repo.get_project_detail(uid, proj_id)
    assert detail is not None
    timeline_reqs = [r for r in detail["requirements"] if r["ontology_slot"] == "timeline" and r["state"] == "confirmed"]
    assert any("30 days" in r["evidence_quote"] for r in timeline_reqs)
    assert len(detail["conflicts"]) >= 1
    assert len(detail["readiness_history"]) >= 1
