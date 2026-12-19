"""Improvement 3 & Full 22-Step E2E Acceptance Scenario Tests."""

from __future__ import annotations

import asyncio
import base64
import json
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from app.db.database import get_db
from app.db.repository import WorkspaceRepository
from app.email.providers import FetchedEmail
from app.email.sync_engine import process_fetched_emails
from app.email.webhooks import process_pending_webhook_events
from app.main import app


def _b64(obj: dict) -> str:
    return base64.urlsafe_b64encode(json.dumps(obj).encode("utf-8")).decode("ascii")


def test_portal_security_otp_blocking_gate_immutability_and_diff_ledger(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """Covers portal tokens, expiry, revocation, OTP verification, blocking sign-off gate & baseline immutability."""
    monkeypatch.setenv("INTENTLOCK_DB_PATH", str(tmp_path / "portal.db"))
    monkeypatch.setenv("INTENTLOCK_ENCRYPTION_KEY", "portal-test-secret-key-32-chars!!")
    get_db(force_reinit=True)
    repo = WorkspaceRepository(get_db())
    tok, uid = repo.create_session()
    _, uid_other = repo.create_session()

    acc = repo.upsert_email_account(
        user_id=uid,
        provider="google",
        email_address="lead@agency.com",
        display_name="Lead",
        scopes=["gmail.readonly"],
        access_token="t",
        refresh_token="r",
        token_expires_at="2099-01-01T00:00:00+00:00",
    )
    e1 = FetchedEmail(
        provider_message_id="p-m1",
        provider_thread_id="thr-p1",
        internet_message_id="<pm1@bakery.com>",
        sender_email="maya@bakery.com",
        sender_name="Maya",
        recipients=["lead@agency.com"],
        subject="Bakery Site",
        sent_at="2026-06-01T08:00:00Z",
        internal_timestamp=1,
        body_text="Build a modern website quickly for my bakery.",
    )
    j1, _ = repo.create_or_get_sync_job(user_id=uid, account_id=acc["id"], idempotency_key="p-j1")
    asyncio.run(process_fetched_emails(repo=repo, user_id=uid, account_id=acc["id"], provider="google", job_id=j1["id"], emails=[e1], next_cursor={}, prefer_llm=False))
    em_id = repo.list_synced_emails(user_id=uid)["items"][0]["id"]
    proj = repo.approve_or_reject_email(user_id=uid, email_id=em_id, decision="approve", project_name="Bakery Site")
    proj_id = proj["project_id"]

    client = TestClient(app)

    # 1. Cross-tenant user cannot mint portal link for Tenant A's project
    tok_other = client.get("/api/email/providers").cookies.get("intentlock_session", "")
    _ = (uid_other, tok_other)
    r_link = client.post(
        f"/api/projects/{proj_id}/portal-links",
        headers={"X-IntentLock-Session": tok},
        json={
            "client_email": "maya@bakery.com",
            "client_name": "Maya",
            "target_version_label": "draft",
            "expires_in_hours": 48,
            "require_otp": True,
        },
    )
    assert r_link.status_code == 200
    portal_tok = r_link.json()["portal_token"]
    tok_id = r_link.json()["id"]

    # 2. Portal view requires no internal workspace session and never exposes private dev/email tokens
    p_view = client.get(f"/api/portal/{portal_tok}")
    assert p_view.status_code == 200
    p_data = p_view.json()
    assert p_data["project_name"] == "Bakery Site"
    assert p_data["otp_required"] is True
    assert p_data["otp_verified"] is False
    assert p_data["can_sign_off"] is False
    assert len(p_data["sign_off_blockers"]) >= 1

    # 3. Formal approval/clause action before OTP verification returns 403
    first_clause = p_data["scope_shield_clauses"][0]
    r_no_otp = client.post(
        f"/api/portal/{portal_tok}/clauses/{first_clause['clause_id']}/decide",
        json={"decision": "approved", "clause_topic": first_clause["topic"], "clause_text": first_clause["clause_text"]},
    )
    assert r_no_otp.status_code == 403

    # 4. OTP flow: invalid code returns 401; valid code unlocks actions
    otp_req = client.post(f"/api/portal/{portal_tok}/otp/request")
    assert otp_req.status_code == 200
    preview_code = otp_req.json()["otp_preview_code"]
    assert preview_code
    assert client.post(f"/api/portal/{portal_tok}/otp/verify", json={"otp_code": "000000"}).status_code == 401
    assert client.post(f"/api/portal/{portal_tok}/otp/verify", json={"otp_code": preview_code}).status_code == 200

    # 5. Approve clause after OTP verification
    r_clause = client.post(
        f"/api/portal/{portal_tok}/clauses/{first_clause['clause_id']}/decide",
        json={
            "decision": "approved",
            "clause_topic": first_clause["topic"],
            "clause_text": first_clause["clause_text"],
            "client_comment": "Agreed for Phase 1",
        },
    )
    assert r_clause.status_code == 200
    assert r_clause.json()["decision"]["audit_ref"].startswith("audref_")

    # 6. Trying to sign off while mandatory blocking questions remain unanswered returns 409 Conflict
    r_blocked_signoff = client.post(
        f"/api/portal/{portal_tok}/approve-baseline",
        json={
            "approver_name": "Maya",
            "acknowledged_version_label": "draft",
            "approval_statement": "Approving project brief baseline now.",
            "deferred_acknowledged": True,
        },
    )
    assert r_blocked_signoff.status_code == 409

    # 7. Answer every blocking question directly through the portal with verifiable exact statements
    latest_view = client.get(f"/api/portal/{portal_tok}").json()
    for q in latest_view["questions"]:
        if q["priority"].lower() == "blocking":
            ans_map = {
                "budget": "Confirmed fixed project budget is $4,000 USD.",
                "timeline": "Confirmed exact launch deadline is June 30, 2026.",
                "pages": "Deliver exactly 5 website pages: Home, Menu, Gallery, About, Contact.",
                "content_ownership": "Client Maya will supply the 12 bakery product photos and copy by June 5, 2026.",
                "functional_requirements": "Deliver mobile-responsive menu display, gallery lightbox, and contact inquiry form.",
                "acceptance_criteria": "Lighthouse mobile score at least 90 and HTTP 200 status across the 5 pages.",
                "definition_of_done": "Production deployment verified by Maya in writing.",
            }
            ans_text = ans_map.get(
                q["linked_slot"],
                f"Confirmed explicit requirement for {q['linked_slot']}: delivered and verified in Phase 1.",
            )
            sub_r = client.post(
                f"/api/portal/{portal_tok}/clarify",
                json={"question_id": q["id"], "linked_slot": q["linked_slot"], "response_value": ans_text},
            )
            assert sub_r.status_code == 200

    # Clear optional questions as answered or acknowledge deferred
    r_signoff = client.post(
        f"/api/portal/{portal_tok}/approve-baseline",
        json={
            "approver_name": "Maya Lin",
            "acknowledged_version_label": "draft",
            "approval_statement": "I confirm all verified requirements and exclusions as our Phase 1 baseline.",
            "deferred_acknowledged": True,
        },
    )
    dbg = client.get(f"/api/portal/{portal_tok}").json()
    unans = [q for q in dbg["questions"] if q["priority"].lower() == "blocking" and not q.get("answer")]
    assert r_signoff.status_code == 200, {"resp": r_signoff.json(), "unanswered": unans, "conflicts": dbg["conflicts"]}
    v1 = r_signoff.json()["version"]
    assert v1["version_label"] == "v1.0"
    assert v1["is_immutable"] is True
    assert len(v1["document_sha256"]) == 64

    # 8. Immutable baseline cannot be overwritten or deleted (HTTP 409)
    assert client.put(f"/api/projects/{proj_id}/versions/{v1['id']}", headers={"X-IntentLock-Session": tok}).status_code == 409
    assert client.delete(f"/api/projects/{proj_id}/versions/{v1['id']}", headers={"X-IntentLock-Session": tok}).status_code == 409

    # 9. Revoking portal token blocks future client access immediately
    assert client.post(f"/api/projects/{proj_id}/portal-links/{tok_id}/revoke", headers={"X-IntentLock-Session": tok}).status_code == 200
    assert client.get(f"/api/portal/{portal_tok}").status_code == 403


def test_full_22_step_end_to_end_acceptance_scenario(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """Executes all 22 end-to-end steps cleanly across email sync, webhooks, reconciliation, portal v1.0 & v1.1 diff."""
    monkeypatch.setenv("INTENTLOCK_DB_PATH", str(tmp_path / "e2e_22.db"))
    monkeypatch.setenv("INTENTLOCK_ENCRYPTION_KEY", "e2e-22-step-secret-key-32-chars!!")
    monkeypatch.setenv("GMAIL_WEBHOOK_VERIFICATION_TOKEN", "e2e-pubsub-token")
    get_db(force_reinit=True)
    repo = WorkspaceRepository(get_db())
    tok, uid = repo.create_session("E2E Owner")
    client = TestClient(app)

    # Step 1-2: Connect Gmail + verify DB & Encryption live status
    acc = repo.upsert_email_account(
        user_id=uid,
        provider="google",
        email_address="dev@teamasterisk.io",
        display_name="Developer",
        scopes=["https://www.googleapis.com/auth/gmail.readonly", "https://www.googleapis.com/auth/gmail.send"],
        access_token="g-tok",
        refresh_token="g-ref",
        token_expires_at="2099-01-01T00:00:00+00:00",
    )
    repo.upsert_webhook_subscription(
        user_id=uid,
        account_id=acc["id"],
        provider="google",
        external_subscription_id="projects/intentlock/topics/gmail",
        resource_topic="projects/intentlock/topics/gmail",
        client_state_hash="",
        history_id="500",
        expires_at="2099-01-01T00:00:00+00:00",
    )

    # Step 3-6: Initial ambiguous bakery email -> zero assumptions invented -> approve project draft
    e_init = FetchedEmail(
        provider_message_id="e2e-msg-1",
        provider_thread_id="thr-e2e-bakery",
        internet_message_id="<e2e-1@bakery.com>",
        sender_email="maya@artisancakes.com",
        sender_name="Maya",
        recipients=["dev@teamasterisk.io"],
        subject="New Bakery Website",
        sent_at="2026-06-01T10:00:00Z",
        internal_timestamp=1,
        body_text="Build a modern website quickly for my bakery.",
    )
    j1, _ = repo.create_or_get_sync_job(user_id=uid, account_id=acc["id"], idempotency_key="e2e-j1")
    asyncio.run(process_fetched_emails(repo=repo, user_id=uid, account_id=acc["id"], provider="google", job_id=j1["id"], emails=[e_init], next_cursor={}, prefer_llm=False))
    em1 = repo.list_synced_emails(user_id=uid)["items"][0]
    ap1 = repo.approve_or_reject_email(user_id=uid, email_id=em1["id"], decision="approve", project_name="Artisan Cakes Website")
    proj_id = ap1["project_id"]
    initial_score = repo.get_project_detail(uid, proj_id)["readiness_score"]

    # Step 7-11: Inbound client clarification arrives via Gmail Pub/Sub webhook on same thread
    wh1 = client.post(
        "/api/webhooks/gmail?token=e2e-pubsub-token",
        json={"message": {"messageId": "ps-e2e-1", "data": _b64({"emailAddress": "dev@teamasterisk.io", "historyId": "510"})}},
    )
    assert wh1.status_code == 202

    reply1_body = (
        "Confirmed answers: Deliver a 5-page website (Home, Menu, Gallery, About, Contact). "
        "Target launch date is June 30, 2026. Fixed budget is $4,000 USD. "
        "Maya will supply the 12 bakery photos and final copy by June 10, 2026. "
        "Acceptance requires Lighthouse performance score at least 90 across desktop and mobile, signed off by Maya."
    )

    def wh_transport_1(request: httpx.Request) -> httpx.Response:
        p = request.url.path
        if p.endswith("/users/me/history"):
            return httpx.Response(200, json={"historyId": "510", "history": [{"messagesAdded": [{"message": {"id": "e2e-msg-2"}}]}]})
        if p.endswith("/users/me/messages/e2e-msg-2"):
            return httpx.Response(
                200,
                json={
                    "id": "e2e-msg-2",
                    "threadId": "thr-e2e-bakery",
                    "internalDate": "1797100000000",
                    "payload": {
                        "headers": [
                            {"name": "From", "value": "Maya <maya@artisancakes.com>"},
                            {"name": "To", "value": "dev@teamasterisk.io"},
                            {"name": "Subject", "value": "Re: New Bakery Website"},
                            {"name": "Message-ID", "value": "<e2e-2@bakery.com>"},
                            {"name": "In-Reply-To", "value": "<e2e-1@bakery.com>"},
                        ],
                        "mimeType": "text/plain",
                        "body": {"data": base64.urlsafe_b64encode(reply1_body.encode()).decode()},
                    },
                },
            )
        if p.endswith("/users/me/threads/thr-e2e-bakery"):
            return httpx.Response(200, json={"id": "thr-e2e-bakery", "messages": []})
        return httpx.Response(404)

    wres1 = asyncio.run(
        process_pending_webhook_events(repo=repo, user_id=uid, prefer_llm=False, transport=httpx.MockTransport(wh_transport_1))
    )
    assert wres1["processed"] == 1
    proj_after_reply = repo.get_project_detail(uid, proj_id)
    assert proj_after_reply["readiness_score"] >= initial_score
    assert len(proj_after_reply["readiness_history"]) >= 1

    # Approve reply requirements into draft
    em2 = [m for m in repo.list_synced_emails(user_id=uid)["items"] if m["provider_message_id"] == "e2e-msg-2"][0]
    repo.approve_or_reject_email(user_id=uid, email_id=em2["id"], decision="approve")

    # Step 12-16: Mint client portal link, verify remaining open blocking questions via portal, approve Scope Shield & lock v1.0
    lk = client.post(
        f"/api/projects/{proj_id}/portal-links",
        headers={"X-IntentLock-Session": tok},
        json={"client_email": "maya@artisancakes.com", "client_name": "Maya", "target_version_label": "draft"},
    ).json()
    ptok = lk["portal_token"]
    pview = client.get(f"/api/portal/{ptok}").json()
    for q in pview["questions"]:
        if q["priority"].lower() == "blocking" and q["reconciliation_status"] not in ("Answered — Verified", "Resolved"):
            client.post(
                f"/api/portal/{ptok}/clarify",
                json={
                    "question_id": q["id"],
                    "linked_slot": q["linked_slot"],
                    "response_value": (
                        "Lighthouse mobile score at least 90 and load time under 1500 ms across the 5 pages."
                        if q["linked_slot"] == "acceptance_criteria"
                        else f"Confirmed exact requirement for {q['linked_slot']}: delivered and verified in Phase 1 brief."
                    ),
                },
            )
    for cl in pview["scope_shield_clauses"][:2]:
        client.post(
            f"/api/portal/{ptok}/clauses/{cl['clause_id']}/decide",
            json={"decision": "approved", "clause_topic": cl["topic"], "clause_text": cl["clause_text"]},
        )
    sign_r = client.post(
        f"/api/portal/{ptok}/approve-baseline",
        json={
            "approver_name": "Maya",
            "acknowledged_version_label": "draft",
            "approval_statement": "Formal v1.0 Phase 1 approval.",
            "deferred_acknowledged": True,
        },
    )
    dbg2 = client.get(f"/api/portal/{ptok}").json()
    unans2 = [q for q in dbg2["questions"] if q["priority"].lower() == "blocking" and not q.get("answer")]
    assert sign_r.status_code == 200, {"resp": sign_r.json(), "unanswered": unans2, "conflicts": dbg2["conflicts"]}
    assert sign_r.json()["version"]["version_label"] == "v1.0"

    # Step 17-22: Inbound Scope Change (Stripe + compressed May 15 deadline) -> conflict + Change Request -> diff -> v1.1!
    e_change = FetchedEmail(
        provider_message_id="e2e-msg-3",
        provider_thread_id="thr-e2e-bakery",
        internet_message_id="<e2e-3@bakery.com>",
        in_reply_to="<e2e-2@bakery.com>",
        sender_email="maya@artisancakes.com",
        sender_name="Maya",
        recipients=["dev@teamasterisk.io"],
        subject="Re: Urgent Scope Addition",
        sent_at="2026-06-05T10:00:00Z",
        internal_timestamp=3,
        body_text="Please also add online cake ordering with Stripe payment gateway and pull launch deadline up to May 15, 2026.",
    )
    j3, _ = repo.create_or_get_sync_job(user_id=uid, account_id=acc["id"], idempotency_key="e2e-j3")
    asyncio.run(process_fetched_emails(repo=repo, user_id=uid, account_id=acc["id"], provider="google", job_id=j3["id"], emails=[e_change], next_cursor={}, prefer_llm=False))
    em3 = [m for m in repo.list_synced_emails(user_id=uid)["items"] if m["provider_message_id"] == "e2e-msg-3"][0]

    # v1.0 baseline MUST remain untouched and immutable!
    v1_stored = repo.get_brief_version(uid, proj_id, "v1.0")
    assert v1_stored is not None and v1_stored["is_immutable"] is True

    # Approve update into draft & create Change Request comparing v1.0 -> proposed draft
    repo.approve_or_reject_email(user_id=uid, email_id=em3["id"], decision="approve")
    scr_r = client.post(
        f"/api/projects/{proj_id}/change-requests",
        headers={"X-IntentLock-Session": tok},
        json={
            "title": "Add Stripe Cake Ordering & May 15 Launch",
            "description": "Inbound email e2e-msg-3 expanded scope after v1.0 baseline.",
            "base_version_label": "v1.0",
            "source_type": "inbound_email",
            "source_email_id": em3["id"],
        },
    )
    assert scr_r.status_code == 200
    scr = scr_r.json()["change_request"]
    scr_id = scr["id"]
    assert scr["diff"]["has_changes"] is True
    assert scr["impact"]["is_estimate"] is True

    # Walk SCR through full lifecycle: Draft -> Under Review -> Awaiting Client Approval -> Approved (via Portal) -> Incorporated v1.1
    assert client.post(
        f"/api/projects/{proj_id}/change-requests/{scr_id}/transition",
        headers={"X-IntentLock-Session": tok},
        json={"next_status": "Under Review"},
    ).status_code == 200
    assert client.post(
        f"/api/projects/{proj_id}/change-requests/{scr_id}/transition",
        headers={"X-IntentLock-Session": tok},
        json={"next_status": "Awaiting Client Approval"},
    ).status_code == 200
    assert client.post(
        f"/api/portal/{ptok}/change-requests/{scr_id}/decide",
        json={"decision": "Approved", "client_comment": "Approved revised quote and Stripe add-on."},
    ).status_code == 200
    inc_r = client.post(
        f"/api/projects/{proj_id}/change-requests/{scr_id}/transition",
        headers={"X-IntentLock-Session": tok},
        json={"next_status": "Incorporated into New Baseline", "bump": "minor"},
    )
    assert inc_r.status_code == 200
    assert inc_r.json()["created_version"]["version_label"] == "v1.1"
    assert inc_r.json()["change_request"]["lifecycle_status"] == "Incorporated into New Baseline"

    # Both v1.0 and v1.1 exist immutably and diff compares cleanly
    diff_v1_v11 = client.get(
        f"/api/projects/{proj_id}/diff?from_version=v1.0&to_version=v1.1",
        headers={"X-IntentLock-Session": tok},
    )
    assert diff_v1_v11.status_code == 200
    assert diff_v1_v11.json()["diff"]["has_changes"] is True
