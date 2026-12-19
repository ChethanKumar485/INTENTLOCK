"""Event-driven Gmail Pub/Sub & Microsoft Graph Webhook Ingress + Durable DB Worker (Improvement 2)."""

from __future__ import annotations

import base64
import hashlib
import json
import os
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

import httpx

from app.config import settings
from app.db.repository import WorkspaceRepository
from app.email.oauth import refresh_oauth_token
from app.email.providers import (
    fetch_gmail_history_messages,
    fetch_gmail_messages,
    fetch_outlook_messages,
    fetch_single_outlook_message,
    register_gmail_watch,
    register_microsoft_subscription,
    renew_microsoft_subscription,
)
from app.email.sync_engine import _ensure_valid_access_token, process_fetched_emails


async def verify_gmail_pubsub_auth(
    *,
    authorization_header: str,
    query_token: str = "",
    transport: Optional[httpx.AsyncBaseTransport] = None,
) -> Dict[str, Any]:
    """Authenticate Gmail Pub/Sub push delivery via shared secret token and/or Google OIDC JWT."""
    expected_token = (os.getenv("GMAIL_WEBHOOK_VERIFICATION_TOKEN", "") or settings.gmail_webhook_token).strip()
    expected_aud = (os.getenv("GMAIL_WEBHOOK_AUDIENCE", "") or settings.gmail_webhook_audience).strip()
    expected_sa = (os.getenv("GMAIL_PUBSUB_SERVICE_ACCOUNT", "") or settings.gmail_pubsub_service_account).strip()

    if expected_token:
        if query_token and secrets.compare_digest(query_token, expected_token):
            return {"verified": True, "method": "verification_token"}

    if authorization_header.lower().startswith("bearer "):
        jwt_tok = authorization_header.split(" ", 1)[1].strip()
        if expected_token and secrets.compare_digest(jwt_tok, expected_token):
            return {"verified": True, "method": "bearer_token"}

        # Verify Google-signed OIDC push JWT via Google tokeninfo endpoint
        try:
            async with httpx.AsyncClient(timeout=6.0, transport=transport) as client:
                resp = await client.get(
                    "https://oauth2.googleapis.com/tokeninfo",
                    params={"id_token": jwt_tok},
                )
            if resp.status_code == 200:
                claims = resp.json()
                aud_ok = (not expected_aud) or (claims.get("aud") == expected_aud)
                sa_ok = (not expected_sa) or (claims.get("email", "").lower() == expected_sa.lower())
                email_verified = str(claims.get("email_verified", "")).lower() in ("true", "1")
                if aud_ok and sa_ok and email_verified:
                    return {"verified": True, "method": "google_oidc", "claims": claims}
                return {"verified": False, "reason": "Google OIDC claims failed audience or service-account validation."}
        except Exception as exc:
            return {"verified": False, "reason": f"OIDC token verification failed: {exc}"}

    if not expected_token and not expected_aud and not expected_sa:
        return {"verified": False, "reason": "Pub/Sub webhook authentication secret/audience is not configured."}
    return {"verified": False, "reason": "Missing or invalid Pub/Sub push credentials."}


def decode_gmail_pubsub_payload(body: Dict[str, Any]) -> Dict[str, Any]:
    msg = body.get("message") or {}
    raw_b64 = msg.get("data") or ""
    if not raw_b64:
        raise ValueError("Missing Pub/Sub message.data payload.")
    padded = raw_b64 + "=" * (-len(raw_b64) % 4)
    decoded = base64.urlsafe_b64decode(padded.encode("ascii")).decode("utf-8")
    data = json.loads(decoded)
    return {
        "email_address": str(data.get("emailAddress") or "").strip().lower(),
        "history_id": str(data.get("historyId") or "").strip(),
        "pubsub_message_id": str(msg.get("messageId") or msg.get("message_id") or ""),
        "subscription": str(body.get("subscription") or ""),
    }


async def register_gmail_push_watch(
    *,
    repo: WorkspaceRepository,
    user_id: str,
    account_id: str,
    topic_name: Optional[str] = None,
    transport: Optional[httpx.AsyncBaseTransport] = None,
) -> Dict[str, Any]:
    acc = repo.get_email_account(user_id, account_id, include_secrets=True)
    if not acc or acc["provider"] != "google":
        raise ValueError("Connected Google account not found.")

    effective_topic = (topic_name or settings.gmail_pubsub_topic).strip()
    if not effective_topic:
        raise ValueError("GMAIL_PUBSUB_TOPIC is not configured.")

    async def refresh_fn() -> str:
        refreshed = await refresh_oauth_token("google", acc.get("refresh_token", ""))
        repo.update_account_tokens(
            user_id=user_id,
            account_id=account_id,
            access_token=refreshed["access_token"],
            refresh_token=refreshed.get("refresh_token"),
            token_expires_at=refreshed["expires_at"],
        )
        return refreshed["access_token"]

    tok = await _ensure_valid_access_token(repo=repo, user_id=user_id, account=acc)
    res = await register_gmail_watch(
        access_token=tok,
        refresh_fn=refresh_fn,
        topic_name=effective_topic,
        transport=transport,
    )
    sub = repo.upsert_webhook_subscription(
        user_id=user_id,
        account_id=account_id,
        provider="google",
        external_subscription_id=res["topic_name"],
        resource_topic=res["topic_name"],
        client_state_hash="",
        history_id=res["history_id"],
        expires_at=res["expires_at"],
        status="active",
    )
    return sub


async def register_microsoft_mail_subscription(
    *,
    repo: WorkspaceRepository,
    user_id: str,
    account_id: str,
    notification_url: Optional[str] = None,
    transport: Optional[httpx.AsyncBaseTransport] = None,
) -> Dict[str, Any]:
    acc = repo.get_email_account(user_id, account_id, include_secrets=True)
    if not acc or acc["provider"] != "microsoft":
        raise ValueError("Connected Microsoft account not found.")

    base = settings.resolved_public_base_url.rstrip("/")
    target_url = (notification_url or f"{base}/api/webhooks/microsoft").strip()
    client_state_secret = (os.getenv("MS_WEBHOOK_CLIENT_STATE_SECRET", "") or settings.ms_webhook_secret).strip() or secrets.token_urlsafe(24)
    state_hash = hashlib.sha256(client_state_secret.encode("utf-8")).hexdigest()

    async def refresh_fn() -> str:
        refreshed = await refresh_oauth_token("microsoft", acc.get("refresh_token", ""))
        repo.update_account_tokens(
            user_id=user_id,
            account_id=account_id,
            access_token=refreshed["access_token"],
            refresh_token=refreshed.get("refresh_token"),
            token_expires_at=refreshed["expires_at"],
        )
        return refreshed["access_token"]

    tok = await _ensure_valid_access_token(repo=repo, user_id=user_id, account=acc)
    res = await register_microsoft_subscription(
        access_token=tok,
        refresh_fn=refresh_fn,
        notification_url=target_url,
        client_state_secret=client_state_secret,
        transport=transport,
    )
    sub = repo.upsert_webhook_subscription(
        user_id=user_id,
        account_id=account_id,
        provider="microsoft",
        external_subscription_id=res["subscription_id"],
        resource_topic=res["resource"],
        client_state_hash=state_hash,
        history_id="",
        expires_at=res["expires_at"],
        status="active",
    )
    return sub


def handle_microsoft_notifications(
    *,
    repo: WorkspaceRepository,
    notifications: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """Verify Microsoft Graph clientState and persist valid events idempotently."""
    queued_ids: List[str] = []
    duplicates = 0
    rejected = 0

    for item in notifications:
        sub_id = str(item.get("subscriptionId") or "").strip()
        provided_state = str(item.get("clientState") or "")
        sub = repo.get_webhook_subscription_by_external_id("microsoft", sub_id) if sub_id else None
        if not sub:
            rejected += 1
            continue

        expected_hash = sub.get("client_state_hash") or ""
        provided_hash = hashlib.sha256(provided_state.encode("utf-8")).hexdigest()
        # Allow configured global clientState fallback only if subscription didn't store hash
        global_secret = (os.getenv("MS_WEBHOOK_CLIENT_STATE_SECRET", "") or settings.ms_webhook_secret).strip()
        global_hash = (
            hashlib.sha256(global_secret.encode("utf-8")).hexdigest()
            if global_secret
            else ""
        )
        valid_state = (expected_hash and secrets.compare_digest(provided_hash, expected_hash)) or (
            not expected_hash and global_hash and secrets.compare_digest(provided_hash, global_hash)
        )
        if not valid_state:
            rejected += 1
            repo.record_audit_event(
                user_id=sub["user_id"],
                actor="webhook_ingress",
                action="MICROSOFT_WEBHOOK_CLIENTSTATE_REJECTED",
                resource_type="webhook_subscription",
                resource_id=sub["id"],
                details={"subscription_id": sub_id},
            )
            continue

        resource_id = str((item.get("resourceData") or {}).get("id") or item.get("resource") or "")
        lifecycle = str(item.get("lifecycleEvent") or "")
        idemp = str(item.get("id") or f"ms:{sub_id}:{resource_id}:{item.get('subscriptionExpirationDateTime', '')}")
        evt_id, _, created = repo.persist_webhook_event_and_job(
            user_id=sub["user_id"],
            account_id=sub["account_id"],
            provider="microsoft",
            subscription_id=sub["id"],
            idempotency_key=idemp,
            external_event_id=resource_id,
            history_id=lifecycle,
            payload=item,
        )
        if created and evt_id:
            queued_ids.append(evt_id)
        else:
            duplicates += 1

    return {
        "queued": len(queued_ids),
        "queued_ids": queued_ids,
        "duplicates": duplicates,
        "rejected": rejected,
    }


async def process_pending_webhook_events(
    *,
    repo: WorkspaceRepository,
    user_id: Optional[str] = None,
    limit: int = 10,
    prefer_llm: bool = True,
    transport: Optional[httpx.AsyncBaseTransport] = None,
) -> Dict[str, Any]:
    """Process queued durable webhook jobs safely across serverless cold starts with retries."""
    events = repo.claim_pending_webhook_events(user_id=user_id, limit=limit)
    processed = 0
    retried = 0
    dead_lettered = 0
    emails_ingested = 0

    for evt in events:
        uid = evt["user_id"]
        acc_id = evt["account_id"]
        provider = evt["provider"]
        retry_count = int(evt.get("retry_count") or 0)
        try:
            acc = repo.get_email_account(uid, acc_id, include_secrets=True)
            if not acc:
                raise RuntimeError("Mailbox disconnected or unavailable.")

            async def refresh_fn() -> str:
                refreshed = await refresh_oauth_token(provider, acc.get("refresh_token", ""))
                repo.update_account_tokens(
                    user_id=uid,
                    account_id=acc_id,
                    access_token=refreshed["access_token"],
                    refresh_token=refreshed.get("refresh_token"),
                    token_expires_at=refreshed["expires_at"],
                )
                return refreshed["access_token"]

            access_token = await _ensure_valid_access_token(repo=repo, user_id=uid, account=acc)
            job, _ = repo.create_or_get_sync_job(
                user_id=uid,
                account_id=acc_id,
                idempotency_key=f"whevt:{evt['id']}:r{retry_count}",
            )

            cursor = acc.get("sync_cursor") or {}
            if provider == "google":
                start_hid = str(acc.get("last_history_id") or cursor.get("history_id") or evt.get("history_id") or "")
                fetched_emails: List[Any] = []
                next_hid = start_hid
                expired = False
                if start_hid:
                    fetched_emails, next_hid, expired = await fetch_gmail_history_messages(
                        access_token=access_token,
                        refresh_fn=refresh_fn,
                        start_history_id=start_hid,
                        transport=transport,
                    )
                if expired or not start_hid:
                    # History expired -> fall back safely to incremental batch recovery sync
                    batch = await fetch_gmail_messages(
                        access_token=access_token,
                        refresh_fn=refresh_fn,
                        cursor=cursor,
                        max_messages=20,
                        transport=transport,
                    )
                    fetched_emails = batch.emails
                    next_cursor = batch.next_cursor
                    next_hid = str(next_cursor.get("history_id") or evt.get("history_id") or next_hid)
                else:
                    next_cursor = {**cursor, "history_id": next_hid or evt.get("history_id") or start_hid}

                counters = await process_fetched_emails(
                    repo=repo,
                    user_id=uid,
                    account_id=acc_id,
                    provider="google",
                    job_id=job["id"],
                    emails=fetched_emails,
                    next_cursor=next_cursor,
                    prefer_llm=prefer_llm,
                )
                repo.finalize_sync_job(
                    user_id=uid,
                    account_id=acc_id,
                    sync_job_id=job["id"],
                    status="completed",
                    counters=counters,
                    cursor=next_cursor,
                )
                if next_hid:
                    repo.upsert_webhook_subscription(
                        user_id=uid,
                        account_id=acc_id,
                        provider="google",
                        external_subscription_id=settings.gmail_pubsub_topic or "gmail_watch",
                        resource_topic=settings.gmail_pubsub_topic or "INBOX",
                        client_state_hash="",
                        history_id=next_hid,
                        expires_at=(datetime.now(timezone.utc) + timedelta(days=6)).isoformat(),
                        status="active",
                    )
                emails_ingested += counters["relevant_count"]

            elif provider == "microsoft":
                payload = json.loads(evt.get("payload_json") or "{}")
                lifecycle = str(payload.get("lifecycleEvent") or evt.get("history_id") or "")
                if lifecycle == "reauthorizationRequired" and evt.get("subscription_id"):
                    sub = repo.get_webhook_subscription_by_external_id("microsoft", str(payload.get("subscriptionId") or ""))
                    if sub:
                        ren = await renew_microsoft_subscription(
                            access_token=access_token,
                            refresh_fn=refresh_fn,
                            subscription_id=sub["external_subscription_id"],
                            transport=transport,
                        )
                        repo.upsert_webhook_subscription(
                            user_id=uid,
                            account_id=acc_id,
                            provider="microsoft",
                            external_subscription_id=ren["subscription_id"],
                            resource_topic=sub["resource_topic"],
                            client_state_hash=sub["client_state_hash"],
                            history_id="",
                            expires_at=ren["expires_at"],
                            status="active",
                        )

                msg_id = str((payload.get("resourceData") or {}).get("id") or evt.get("external_event_id") or "")
                fetched_emails = []
                next_cursor = dict(cursor)
                if msg_id and not msg_id.startswith("me/"):
                    single = await fetch_single_outlook_message(
                        access_token=access_token,
                        refresh_fn=refresh_fn,
                        message_id=msg_id,
                        transport=transport,
                    )
                    if single:
                        fetched_emails = [single]
                if not fetched_emails:
                    batch = await fetch_outlook_messages(
                        access_token=access_token,
                        refresh_fn=refresh_fn,
                        cursor=cursor,
                        max_messages=20,
                        transport=transport,
                    )
                    fetched_emails = batch.emails
                    next_cursor = batch.next_cursor

                counters = await process_fetched_emails(
                    repo=repo,
                    user_id=uid,
                    account_id=acc_id,
                    provider="microsoft",
                    job_id=job["id"],
                    emails=fetched_emails,
                    next_cursor=next_cursor,
                    prefer_llm=prefer_llm,
                )
                repo.finalize_sync_job(
                    user_id=uid,
                    account_id=acc_id,
                    sync_job_id=job["id"],
                    status="completed",
                    counters=counters,
                    cursor=next_cursor,
                )
                emails_ingested += counters["relevant_count"]

            repo.mark_webhook_event_status(evt["id"], status="processed", retry_count=retry_count)
            processed += 1
        except Exception as exc:
            next_attempt = retry_count + 1
            if next_attempt >= 3:
                repo.mark_webhook_event_status(
                    evt["id"],
                    status="dead_letter",
                    retry_count=next_attempt,
                    error_message=f"{type(exc).__name__}: {exc}",
                )
                dead_lettered += 1
            else:
                repo.mark_webhook_event_status(
                    evt["id"],
                    status="retry_scheduled",
                    retry_count=next_attempt,
                    error_message=f"{type(exc).__name__}: {exc}",
                )
                retried += 1

    return {
        "claimed": len(events),
        "processed": processed,
        "retried": retried,
        "dead_lettered": dead_lettered,
        "emails_ingested": emails_ingested,
    }


async def renew_expiring_subscriptions(
    *,
    repo: WorkspaceRepository,
    user_id: Optional[str] = None,
    transport: Optional[httpx.AsyncBaseTransport] = None,
) -> Dict[str, Any]:
    """Renew Gmail watch and Microsoft Graph subscriptions expiring within 24 hours."""
    subs = repo.list_webhook_subscriptions(user_id=user_id)
    cutoff = (datetime.now(timezone.utc) + timedelta(hours=24)).isoformat()
    renewed = 0
    failed = 0
    details: List[Dict[str, Any]] = []

    for sub in subs:
        if sub.get("status") not in ("active", "expiring") or sub.get("expires_at", "") > cutoff:
            continue
        uid = sub["user_id"]
        acc_id = sub["account_id"]
        provider = sub["provider"]
        try:
            acc = repo.get_email_account(uid, acc_id, include_secrets=True)
            if not acc:
                continue
            if provider == "google":
                updated = await register_gmail_push_watch(
                    repo=repo,
                    user_id=uid,
                    account_id=acc_id,
                    topic_name=sub.get("resource_topic") or settings.gmail_pubsub_topic,
                    transport=transport,
                )
                renewed += 1
                details.append({"id": sub["id"], "provider": provider, "expires_at": updated.get("expires_at")})
            elif provider == "microsoft":
                async def refresh_fn() -> str:
                    refreshed = await refresh_oauth_token("microsoft", acc.get("refresh_token", ""))
                    repo.update_account_tokens(
                        user_id=uid,
                        account_id=acc_id,
                        access_token=refreshed["access_token"],
                        refresh_token=refreshed.get("refresh_token"),
                        token_expires_at=refreshed["expires_at"],
                    )
                    return refreshed["access_token"]

                tok = await _ensure_valid_access_token(repo=repo, user_id=uid, account=acc)
                ren = await renew_microsoft_subscription(
                    access_token=tok,
                    refresh_fn=refresh_fn,
                    subscription_id=sub["external_subscription_id"],
                    transport=transport,
                )
                repo.upsert_webhook_subscription(
                    user_id=uid,
                    account_id=acc_id,
                    provider="microsoft",
                    external_subscription_id=ren["subscription_id"],
                    resource_topic=sub["resource_topic"],
                    client_state_hash=sub["client_state_hash"],
                    history_id="",
                    expires_at=ren["expires_at"],
                    status="active",
                )
                renewed += 1
                details.append({"id": sub["id"], "provider": provider, "expires_at": ren["expires_at"]})
        except Exception as exc:
            failed += 1
            repo.upsert_webhook_subscription(
                user_id=uid,
                account_id=acc_id,
                provider=provider,
                external_subscription_id=sub.get("external_subscription_id", ""),
                resource_topic=sub.get("resource_topic", ""),
                client_state_hash=sub.get("client_state_hash", ""),
                history_id=sub.get("history_id", ""),
                expires_at=sub.get("expires_at", cutoff),
                status="error",
                last_error=f"{type(exc).__name__}: {exc}",
            )
    return {"checked": len(subs), "renewed": renewed, "failed": failed, "details": details}
