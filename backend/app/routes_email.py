"""FastAPI router for Secure Email OAuth, Incremental Inbox Sync, Classification & Projects."""

from __future__ import annotations

import os
import secrets
from typing import Any, Dict, Optional
from urllib.parse import quote

from fastapi import APIRouter, HTTPException, Query, Request, Response, status
from fastapi.responses import PlainTextResponse, RedirectResponse

from app.config import settings
from app.db.database import get_db
from app.db.repository import WorkspaceRepository
from app.email.http_client import EmailAPIError
from app.email.oauth import (
    account_has_send_scope,
    build_authorize_url,
    exchange_code_for_tokens,
    get_provider_configs,
    refresh_oauth_token,
    revoke_provider_token,
)
from app.email.providers import send_provider_email
from app.email.security import (
    SecretDecryptionError,
    encryption_status_report,
    generate_oauth_state,
    generate_pkce_pair,
    is_encryption_configured,
)
from app.email.sync_engine import retry_failed_email_jobs, run_account_sync, start_background_sync
from app.email.reconciler import reconcile_reply_with_project
from app.email.webhooks import (
    decode_gmail_pubsub_payload,
    handle_microsoft_notifications,
    process_pending_webhook_events,
    register_gmail_push_watch,
    register_microsoft_mail_subscription,
    renew_expiring_subscriptions,
    verify_gmail_pubsub_auth,
)
from app.models.email_schemas import (
    ConflictResolutionRequest,
    EmailReviewRequest,
    GmailWatchRequest,
    MatchResolutionRequest,
    MicrosoftSubscribeRequest,
    OAuthStartRequest,
    RetryFailedRequest,
    SendQuestionsEmailRequest,
    SyncTriggerRequest,
)

email_router = APIRouter(tags=["Email Integration"])

SESSION_COOKIE = "intentlock_session"


def _repo() -> WorkspaceRepository:
    return WorkspaceRepository(get_db())


def _resolve_or_create_session(request: Request, response: Response) -> tuple[str, Optional[str]]:
    """Return (user_id, new_raw_token_if_created) enforcing strict per-user isolation."""
    repo = _repo()
    raw_token = request.headers.get("X-IntentLock-Session") or request.cookies.get(SESSION_COOKIE)
    if raw_token:
        user_id = repo.resolve_user_by_session(raw_token)
        if user_id:
            return user_id, None

    new_token, user_id = repo.create_session()
    response.set_cookie(
        key=SESSION_COOKIE,
        value=new_token,
        httponly=True,
        samesite="lax",
        secure=settings.is_production,
        max_age=30 * 24 * 3600,
        path="/",
    )
    return user_id, new_token


def _require_existing_session(request: Request) -> str:
    """Resolve authenticated workspace session or initialize only via GET/start endpoints."""
    raw_token = request.headers.get("X-IntentLock-Session") or request.cookies.get(SESSION_COOKIE)
    if not raw_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Workspace session missing. Refresh page or call /api/email/providers first.",
        )
    user_id = _repo().resolve_user_by_session(raw_token)
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired workspace session.",
        )
    return user_id


def _callback_url(request: Request, provider: str) -> str:
    base = (os.getenv("OAUTH_REDIRECT_BASE_URL") or settings.oauth_redirect_base_url).strip().rstrip("/")
    if not base:
        fwd_host = (request.headers.get("x-forwarded-host") or "").split(",")[0].strip()
        fwd_proto = (request.headers.get("x-forwarded-proto") or "").split(",")[0].strip() or "https"
        if fwd_host:
            base = f"{fwd_proto}://{fwd_host}"
        else:
            prod_domain = os.getenv("VERCEL_PROJECT_PRODUCTION_URL", "").strip()
            if settings.is_production and prod_domain:
                base = prod_domain if prod_domain.startswith("http") else f"https://{prod_domain}"
            else:
                base = str(request.base_url).rstrip("/")
    return f"{base}/api/email/oauth/callback/{provider}"


@email_router.get("/api/email/providers")
async def list_email_providers(request: Request, response: Response) -> Dict[str, Any]:
    """Ensure workspace session exists and report real OAuth, AES-256-GCM & DB readiness."""
    configs = get_provider_configs()
    enc_status = encryption_status_report()
    user_id = ""
    new_token: Optional[str] = None
    db_status: Dict[str, Any]
    try:
        db = get_db()
        db_status = db.status_report()
        if db_status.get("connected"):
            user_id, new_token = _resolve_or_create_session(request, response)
    except Exception as exc:
        db_status = {
            "dialect": "postgresql" if settings.database_url.startswith(("postgres://", "postgresql://")) else "sqlite",
            "connected": False,
            "persistent": False,
            "ephemeral": settings.is_production,
            "source_env_var": None,
            "error": f"{type(exc).__name__}: {exc}",
        }

    out: Dict[str, Any] = {
        "session_initialized": bool(user_id),
        "workspace_user_id": user_id or "unavailable",
        "encryption_ready": bool(enc_status["configured"]),
        "database_mode": db_status.get("dialect", "sqlite"),
        "database_ephemeral": bool(db_status.get("ephemeral", True)),
        "system_status": {
            "encryption": enc_status,
            "database": db_status,
        },
        "confidence_threshold": settings.classification_confidence_threshold,
        "providers": [
            {
                "provider": cfg.provider,
                "display_name": cfg.display_name,
                "configured": cfg.configured,
                "scopes": cfg.scopes,
                "missing_env_vars": cfg.missing_env_vars,
                "redirect_uri": _callback_url(request, cfg.provider),
            }
            for cfg in configs.values()
        ],
    }
    if new_token and not settings.is_production:
        out["dev_session_header_hint"] = "Cookie set automatically"
    return out


@email_router.post("/api/email/oauth/start")
async def start_oauth_flow(payload: OAuthStartRequest, request: Request, response: Response) -> Dict[str, Any]:
    """Generate PKCE + CSRF state OAuth 2.0 authorization URL for Gmail or Outlook."""
    user_id, _ = _resolve_or_create_session(request, response)
    if not is_encryption_configured():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="INTENTLOCK_ENCRYPTION_KEY must be configured in production before connecting email accounts.",
        )
    state = generate_oauth_state()
    code_verifier, code_challenge = generate_pkce_pair()
    redirect_uri = _callback_url(request, payload.provider)
    try:
        auth_url = build_authorize_url(
            provider=payload.provider,
            redirect_uri=redirect_uri,
            state=state,
            code_challenge=code_challenge,
            email_hint=payload.email_hint,
            include_send=payload.include_send,
        )
    except EmailAPIError as exc:
        raise HTTPException(status_code=exc.status_code or 503, detail=str(exc)) from exc

    _repo().save_oauth_state(
        state=state,
        user_id=user_id,
        provider=payload.provider,
        email_hint=payload.email_hint.strip(),
        code_verifier=code_verifier,
        redirect_uri=redirect_uri,
    )
    return {
        "authorize_url": auth_url,
        "provider": payload.provider,
        "redirect_uri": redirect_uri,
    }


@email_router.get("/api/email/oauth/callback/{provider}")
async def oauth_callback(
    provider: str,
    request: Request,
    code: Optional[str] = None,
    state: Optional[str] = None,
    error: Optional[str] = None,
    error_description: Optional[str] = None,
) -> RedirectResponse:
    """Handle Google/Microsoft OAuth 2.0 callback, verify CSRF state, exchange code & encrypt tokens."""
    front_base = "/"
    if error:
        msg = quote(error_description or error)
        return RedirectResponse(url=f"{front_base}?view=email&oauth_error={msg}", status_code=302)
    if not code or not state:
        return RedirectResponse(url=f"{front_base}?view=email&oauth_error=Missing+OAuth+code+or+state", status_code=302)

    raw_cookie = request.cookies.get(SESSION_COOKIE)
    session_user = _repo().resolve_user_by_session(raw_cookie) if raw_cookie else None
    stored_state = _repo().consume_oauth_state(state, user_id=session_user)
    if not stored_state or stored_state["provider"] != provider:
        return RedirectResponse(
            url=f"{front_base}?view=email&oauth_error=Invalid+or+expired+OAuth+state", status_code=302
        )

    try:
        tok_info = await exchange_code_for_tokens(
            provider=provider,
            code=code,
            redirect_uri=stored_state["redirect_uri"],
            code_verifier=stored_state["code_verifier"],
        )
        acc = _repo().upsert_email_account(
            user_id=stored_state["user_id"],
            provider=provider,
            email_address=tok_info["email_address"],
            display_name=tok_info["display_name"],
            scopes=tok_info["scopes"],
            access_token=tok_info["access_token"],
            refresh_token=tok_info["refresh_token"],
            token_expires_at=tok_info["expires_at"],
        )
        return RedirectResponse(
            url=f"{front_base}?view=email&connected={provider}&account_id={acc['id']}",
            status_code=302,
        )
    except Exception as exc:
        msg = quote(str(exc)[:180])
        return RedirectResponse(url=f"{front_base}?view=email&oauth_error={msg}", status_code=302)


@email_router.get("/api/email/accounts")
async def list_accounts(request: Request, response: Response) -> Dict[str, Any]:
    user_id, _ = _resolve_or_create_session(request, response)
    return {"accounts": _repo().list_email_accounts(user_id)}


@email_router.delete("/api/email/accounts/{account_id}")
async def disconnect_and_purge_account(account_id: str, request: Request) -> Dict[str, Any]:
    user_id = _require_existing_session(request)
    deleted = _repo().delete_account_and_data(user_id, account_id)
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Account not found.")
    revoked = await revoke_provider_token(deleted["provider"], deleted["access_token"])
    return {
        "status": "disconnected_and_purged",
        "email_address": deleted["email_address"],
        "remote_token_revoked": revoked,
    }


@email_router.post("/api/email/sync/{account_id}")
async def trigger_sync(account_id: str, payload: SyncTriggerRequest, request: Request) -> Dict[str, Any]:
    """Run idempotent incremental inbox sync (sync in serverless or background queue locally)."""
    user_id = _require_existing_session(request)
    repo = _repo()
    idem = payload.idempotency_key or f"sync-{secrets.token_hex(8)}"
    # In serverless production (Vercel), await completion before HTTP response finishes so platform doesn't freeze loop
    use_bg = payload.background if payload.background is not None else (not settings.is_production)
    try:
        if use_bg:
            return start_background_sync(
                repo=repo,
                user_id=user_id,
                account_id=account_id,
                idempotency_key=idem,
                date_from=payload.date_from,
                date_to=payload.date_to,
                sender_filters=payload.sender_filters,
                prefer_llm=payload.prefer_llm,
            )
        return await run_account_sync(
            repo=repo,
            user_id=user_id,
            account_id=account_id,
            idempotency_key=idem,
            date_from=payload.date_from,
            date_to=payload.date_to,
            sender_filters=payload.sender_filters,
            prefer_llm=payload.prefer_llm,
        )
    except SecretDecryptionError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@email_router.post("/api/email/retry-failed")
async def retry_failed(payload: RetryFailedRequest, request: Request) -> Dict[str, Any]:
    user_id = _require_existing_session(request)
    return await retry_failed_email_jobs(
        repo=_repo(),
        user_id=user_id,
        account_id=payload.account_id,
        prefer_llm=payload.prefer_llm,
    )


@email_router.get("/api/email/jobs/{job_id}")
async def get_sync_job_status(job_id: str, request: Request) -> Dict[str, Any]:
    user_id = _require_existing_session(request)
    job = _repo().get_sync_job(user_id, job_id)
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Sync job not found.")
    return job


@email_router.get("/api/email/dashboard")
async def get_email_dashboard(request: Request, response: Response) -> Dict[str, Any]:
    user_id, _ = _resolve_or_create_session(request, response)
    return _repo().get_dashboard_metrics(user_id)


@email_router.get("/api/email/messages")
async def list_emails(
    request: Request,
    response: Response,
    search: str = "",
    classification: str = "",
    approval_status: str = "",
    match_status: str = "",
    low_confidence_only: bool = False,
    include_ignored: bool = False,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=50),
) -> Dict[str, Any]:
    user_id, _ = _resolve_or_create_session(request, response)
    return _repo().list_synced_emails(
        user_id=user_id,
        search=search,
        classification=classification,
        approval_status=approval_status,
        match_status=match_status,
        low_confidence_only=low_confidence_only,
        include_ignored=include_ignored,
        page=page,
        page_size=page_size,
    )


@email_router.get("/api/email/messages/{email_id}")
async def get_email_detail(email_id: str, request: Request) -> Dict[str, Any]:
    user_id = _require_existing_session(request)
    detail = _repo().get_synced_email_detail(user_id, email_id)
    if not detail:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Email record not found.")
    return detail


@email_router.post("/api/email/messages/{email_id}/match")
async def confirm_email_project_match(
    email_id: str, payload: MatchResolutionRequest, request: Request
) -> Dict[str, Any]:
    user_id = _require_existing_session(request)
    try:
        return _repo().resolve_project_match(
            user_id=user_id,
            email_id=email_id,
            action=payload.action,
            project_id=payload.project_id,
            new_project_name=payload.new_project_name,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@email_router.post("/api/email/messages/{email_id}/review")
async def review_synced_email(email_id: str, payload: EmailReviewRequest, request: Request) -> Dict[str, Any]:
    user_id = _require_existing_session(request)
    try:
        return _repo().approve_or_reject_email(
            user_id=user_id,
            email_id=email_id,
            decision=payload.decision,
            override_classification=payload.override_classification,
            edited_brief=payload.edited_brief,
            project_name=payload.project_name,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@email_router.post("/api/email/conflicts/{conflict_id}/resolve")
async def resolve_conflict(conflict_id: str, payload: ConflictResolutionRequest, request: Request) -> Dict[str, Any]:
    user_id = _require_existing_session(request)
    try:
        return _repo().resolve_conflict(
            user_id=user_id,
            conflict_id=conflict_id,
            resolution=payload.resolution,
            note=payload.note,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@email_router.get("/api/projects")
async def list_projects(request: Request, response: Response) -> Dict[str, Any]:
    user_id, _ = _resolve_or_create_session(request, response)
    return {"projects": _repo().list_projects_for_matching(user_id)}


@email_router.get("/api/projects/{project_id}")
async def get_project_detail(project_id: str, request: Request) -> Dict[str, Any]:
    user_id = _require_existing_session(request)
    proj = _repo().get_project_detail(user_id, project_id)
    if not proj:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found.")
    return proj


@email_router.get("/api/email/audit-logs")
async def list_audit_logs(request: Request, response: Response) -> Dict[str, Any]:
    user_id, _ = _resolve_or_create_session(request, response)
    return {"logs": _repo().list_audit_logs(user_id)}


@email_router.post("/api/email/send-questions")
async def send_clarification_questions_email(
    payload: SendQuestionsEmailRequest,
    request: Request,
) -> Dict[str, Any]:
    """Directly email clarification questions from the developer's connected account to the client."""
    user_id = _require_existing_session(request)
    repo = _repo()

    synced_detail = None
    if payload.synced_email_id:
        synced_detail = repo.get_synced_email_detail(user_id, payload.synced_email_id)
        if not synced_detail:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Referenced synced client email not found.")

    to_email = (payload.to_email or (synced_detail["sender_email"] if synced_detail else "")).strip()
    if not to_email or "@" not in to_email or "." not in to_email.split("@")[-1]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A valid client recipient email address is required.",
        )

    accounts = repo.list_email_accounts(user_id)
    if not accounts:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No connected developer email account found. Connect Gmail or Outlook in Email Sync first.",
        )

    target_account_id = payload.account_id
    if not target_account_id and synced_detail:
        target_account_id = synced_detail.get("account_id")
    if not target_account_id:
        send_ready = [a for a in accounts if a.get("can_send") and a.get("status") == "connected"]
        target_account_id = (send_ready[0] if send_ready else accounts[0])["id"]

    try:
        acc = repo.get_email_account(user_id, target_account_id, include_secrets=True)
    except SecretDecryptionError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc

    if not acc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Selected developer email account not found.")

    if not account_has_send_scope(acc["provider"], acc.get("scopes") or []):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "code": "SEND_SCOPE_REQUIRED",
                "provider": acc["provider"],
                "account_id": acc["id"],
                "email_address": acc["email_address"],
                "message": (
                    f"Connected mailbox {acc['email_address']} currently has read-only access. "
                    "Authorize Send permission once to email clarification questions directly."
                ),
            },
        )

    thread_id = payload.thread_id or (synced_detail.get("provider_thread_id") if synced_detail else None)
    in_reply_to = payload.in_reply_to or (synced_detail.get("internet_message_id") if synced_detail else None)

    async def refresh_fn() -> str:
        refreshed = await refresh_oauth_token(acc["provider"], acc.get("refresh_token", ""))
        repo.update_account_tokens(
            user_id=user_id,
            account_id=acc["id"],
            access_token=refreshed["access_token"],
            refresh_token=refreshed.get("refresh_token"),
            token_expires_at=refreshed["expires_at"],
        )
        return refreshed["access_token"]

    try:
        sent_meta = await send_provider_email(
            provider=acc["provider"],
            access_token=acc["access_token"],
            refresh_fn=refresh_fn,
            from_email=acc["email_address"],
            from_name=acc.get("display_name") or "",
            to_email=to_email,
            subject=payload.subject,
            body_text=payload.body_text,
            thread_id=thread_id,
            in_reply_to=in_reply_to,
        )
    except EmailAPIError as exc:
        if exc.status_code == 403 or "insufficient" in str(exc).lower():
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail={
                    "code": "SEND_SCOPE_REQUIRED",
                    "provider": acc["provider"],
                    "account_id": acc["id"],
                    "email_address": acc["email_address"],
                    "message": (
                        f"{acc['provider'].title()} rejected sending due to missing send permission on {acc['email_address']}. "
                        "Authorize Send permission and try again."
                    ),
                },
            ) from exc
        raise HTTPException(status_code=exc.status_code or 502, detail=str(exc)) from exc

    from datetime import datetime, timezone

    sent_at = datetime.now(timezone.utc).isoformat()
    repo.record_audit_event(
        user_id=user_id,
        actor=user_id,
        action="QUESTIONS_SENT_TO_CLIENT",
        resource_type="email_account",
        resource_id=acc["id"],
        details={
            "from_email": acc["email_address"],
            "to_email": to_email,
            "subject": payload.subject,
            "synced_email_id": payload.synced_email_id,
            "question_count": len(payload.question_ids),
            "provider_message_id": sent_meta.get("provider_message_id", ""),
        },
    )

    return {
        "status": "sent",
        "provider": acc["provider"],
        "from_email": acc["email_address"],
        "to_email": to_email,
        "subject": payload.subject,
        "provider_message_id": sent_meta.get("provider_message_id", ""),
        "thread_id": sent_meta.get("thread_id", ""),
        "sent_at": sent_at,
    }


# ------------------------------------------------------------------
# Improvement 2: Gmail & Microsoft Inbound Webhooks + Reconciliation
# ------------------------------------------------------------------
def _verify_cron_or_session(request: Request) -> Optional[str]:
    cron_secret = (os.getenv("CRON_SECRET", "") or settings.cron_secret).strip()
    auth = request.headers.get("Authorization", "")
    if cron_secret and auth.lower().startswith("bearer "):
        tok = auth.split(" ", 1)[1].strip()
        if secrets.compare_digest(tok, cron_secret):
            return None  # System cron authorized across tenants
    return _require_existing_session(request)


@email_router.post("/api/webhooks/gmail", status_code=status.HTTP_202_ACCEPTED)
async def gmail_pubsub_webhook(request: Request, token: str = "") -> Dict[str, Any]:
    """Authenticated Google Cloud Pub/Sub push webhook ingress for Gmail notifications."""
    auth_res = await verify_gmail_pubsub_auth(
        authorization_header=request.headers.get("Authorization", ""),
        query_token=token or request.headers.get("X-Goog-Channel-Token", ""),
    )
    if not auth_res.get("verified"):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=auth_res.get("reason", "Unauthorized webhook"))

    try:
        body = await request.json()
        decoded = decode_gmail_pubsub_payload(body)
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Invalid Pub/Sub payload: {exc}") from exc

    repo = _repo()
    email_addr = decoded["email_address"]
    acc = repo.get_email_account_by_address("google", email_addr)
    if not acc:
        return {"status": "ignored", "reason": "Mailbox is not connected to IntentLock."}

    idemp = f"gmail:{email_addr}:{decoded['pubsub_message_id'] or decoded['history_id']}"
    subs = [s for s in repo.list_webhook_subscriptions(acc["user_id"]) if s["account_id"] == acc["id"] and s["provider"] == "google"]
    sub_id = subs[0]["id"] if subs else None

    evt_id, job_id, created = repo.persist_webhook_event_and_job(
        user_id=acc["user_id"],
        account_id=acc["id"],
        provider="google",
        subscription_id=sub_id,
        idempotency_key=idemp,
        external_event_id=decoded["pubsub_message_id"],
        history_id=decoded["history_id"],
        payload=decoded,
    )
    return {
        "status": "queued" if created else "duplicate_ignored",
        "event_id": evt_id,
        "job_id": job_id,
        "history_id": decoded["history_id"],
    }


@email_router.post("/api/webhooks/microsoft")
async def microsoft_graph_webhook(
    request: Request,
    validationToken: Optional[str] = Query(default=None),
) -> Any:
    """Microsoft Graph subscription validation handshake & clientState-verified notification ingress."""
    if validationToken is not None:
        return PlainTextResponse(content=validationToken, status_code=status.HTTP_200_OK)

    try:
        body = await request.json()
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Invalid Graph notification JSON: {exc}") from exc

    notifications = body.get("value")
    if not isinstance(notifications, list):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Expected 'value' array in Graph payload.")

    repo = _repo()
    result = handle_microsoft_notifications(repo=repo, notifications=notifications)
    if notifications and result["queued"] == 0 and result["duplicates"] == 0 and result["rejected"] > 0:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid subscription or clientState verification failed.")
    return result


@email_router.post("/api/email/webhooks/gmail/register/{account_id}")
async def register_gmail_webhook_endpoint(
    account_id: str,
    payload: GmailWatchRequest,
    request: Request,
) -> Dict[str, Any]:
    user_id = _require_existing_session(request)
    try:
        sub = await register_gmail_push_watch(
            repo=_repo(),
            user_id=user_id,
            account_id=account_id,
            topic_name=payload.topic_name,
        )
        return {"status": "active", "subscription": sub}
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@email_router.post("/api/email/webhooks/microsoft/subscribe/{account_id}")
async def register_microsoft_webhook_endpoint(
    account_id: str,
    payload: MicrosoftSubscribeRequest,
    request: Request,
) -> Dict[str, Any]:
    user_id = _require_existing_session(request)
    try:
        sub = await register_microsoft_mail_subscription(
            repo=_repo(),
            user_id=user_id,
            account_id=account_id,
            notification_url=payload.notification_url,
        )
        return {"status": "active", "subscription": sub}
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@email_router.get("/api/email/webhooks/status")
async def get_webhook_status(request: Request, response: Response) -> Dict[str, Any]:
    user_id, _ = _resolve_or_create_session(request, response)
    repo = _repo()
    subs = repo.list_webhook_subscriptions(user_id=user_id)
    events = repo.list_webhook_events(user_id=user_id, limit=25)
    pending_count = sum(1 for e in events if e["status"] in ("queued", "retry_scheduled"))
    failed_count = sum(1 for e in events if e["status"] in ("dead_letter", "retry_scheduled"))
    return {
        "subscriptions": subs,
        "events": events,
        "pending_events": pending_count,
        "failed_events": failed_count,
        "gmail_pubsub_configured": bool((os.getenv("GMAIL_PUBSUB_TOPIC", "") or settings.gmail_pubsub_topic).strip()),
        "gmail_webhook_auth_configured": bool(
            (os.getenv("GMAIL_WEBHOOK_VERIFICATION_TOKEN", "") or settings.gmail_webhook_token).strip()
            or (os.getenv("GMAIL_WEBHOOK_AUDIENCE", "") or settings.gmail_webhook_audience).strip()
        ),
        "microsoft_webhook_configured": bool((os.getenv("MS_WEBHOOK_CLIENT_STATE_SECRET", "") or settings.ms_webhook_secret).strip()),
        "public_webhook_urls": {
            "gmail": f"{settings.resolved_public_base_url.rstrip('/')}/api/webhooks/gmail",
            "microsoft": f"{settings.resolved_public_base_url.rstrip('/')}/api/webhooks/microsoft",
        },
    }


@email_router.post("/api/email/webhooks/process")
async def process_user_webhooks(request: Request) -> Dict[str, Any]:
    user_id = _require_existing_session(request)
    return await process_pending_webhook_events(repo=_repo(), user_id=user_id, limit=15)


@email_router.post("/api/email/webhooks/events/{event_id}/retry")
async def retry_single_webhook_event(event_id: str, request: Request) -> Dict[str, Any]:
    user_id = _require_existing_session(request)
    repo = _repo()
    if not repo.reset_webhook_event_for_retry(user_id, event_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Webhook event not found.")
    return await process_pending_webhook_events(repo=repo, user_id=user_id, limit=10)


@email_router.post("/api/webhooks/process-pending")
async def cron_process_pending_webhooks(request: Request) -> Dict[str, Any]:
    user_id = _verify_cron_or_session(request)
    return await process_pending_webhook_events(repo=_repo(), user_id=user_id, limit=25)


@email_router.post("/api/webhooks/renew-subscriptions")
async def cron_renew_subscriptions(request: Request) -> Dict[str, Any]:
    user_id = _verify_cron_or_session(request)
    return await renew_expiring_subscriptions(repo=_repo(), user_id=user_id)


@email_router.get("/api/projects/{project_id}/reconciliation")
async def get_project_reconciliation(project_id: str, request: Request) -> Dict[str, Any]:
    user_id = _require_existing_session(request)
    repo = _repo()
    proj = repo.get_project_detail(user_id, project_id)
    if not proj:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found.")
    timeline = repo.get_reconciliation_timeline(user_id, project_id)
    return {
        "project_id": project_id,
        "readiness_score": proj["readiness_score"],
        "readiness_band": proj["readiness_band"],
        "questions": proj["questions"],
        **timeline,
    }


@email_router.post("/api/projects/{project_id}/reconcile/{email_id}")
async def manual_reconcile_email(project_id: str, email_id: str, request: Request) -> Dict[str, Any]:
    user_id = _require_existing_session(request)
    repo = _repo()
    detail = repo.get_synced_email_detail(user_id, email_id)
    if not detail:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Synced email not found.")
    analysis = detail.get("analysis") or {}
    return reconcile_reply_with_project(
        repo=repo,
        user_id=user_id,
        project_id=project_id,
        synced_email_id=email_id,
        reply_text=detail.get("sanitized_body_text") or detail.get("subject") or "",
        analysis_dict={
            "confirmed": analysis.get("confirmed_requirements") or [],
            "unclear": analysis.get("unclear_requirements") or [],
        },
        source_type="manual_reconciliation",
    )
