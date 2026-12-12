"""FastAPI router for Secure Email OAuth, Incremental Inbox Sync, Classification & Projects."""

from __future__ import annotations

import os
import secrets
from typing import Any, Dict, Optional
from urllib.parse import quote

from fastapi import APIRouter, HTTPException, Query, Request, Response, status
from fastapi.responses import RedirectResponse

from app.config import settings
from app.db.database import get_db
from app.db.repository import WorkspaceRepository
from app.email.http_client import EmailAPIError
from app.email.oauth import (
    build_authorize_url,
    exchange_code_for_tokens,
    get_provider_configs,
    revoke_provider_token,
)
from app.email.security import (
    SecretDecryptionError,
    encryption_status_report,
    generate_oauth_state,
    generate_pkce_pair,
    is_encryption_configured,
)
from app.email.sync_engine import retry_failed_email_jobs, run_account_sync, start_background_sync
from app.models.email_schemas import (
    ConflictResolutionRequest,
    EmailReviewRequest,
    MatchResolutionRequest,
    OAuthStartRequest,
    RetryFailedRequest,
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
