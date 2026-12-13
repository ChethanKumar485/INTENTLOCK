"""Google OAuth 2.0 (Gmail) and Microsoft OAuth 2.0 (Outlook) with PKCE and minimal read-only scopes."""

from __future__ import annotations

import os
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional
from urllib.parse import urlencode

import httpx

from app.config import settings
from app.email.http_client import EmailAPIError, EmailAuthExpiredError, request_with_backoff

GOOGLE_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
GOOGLE_REVOKE_URL = "https://oauth2.googleapis.com/revoke"
GOOGLE_USERINFO_URL = "https://www.googleapis.com/oauth2/v2/userinfo"
GOOGLE_SCOPES = ["openid", "email", "profile", "https://www.googleapis.com/auth/gmail.readonly"]
GOOGLE_SEND_SCOPE = "https://www.googleapis.com/auth/gmail.send"

MS_SCOPES = ["openid", "profile", "email", "offline_access", "Mail.Read"]
MS_SEND_SCOPE = "Mail.Send"


def account_has_send_scope(provider: str, scopes: List[str]) -> bool:
    """Return True when the granted OAuth scopes allow sending mail on the user's behalf."""
    lowered = {s.strip().lower() for s in (scopes or []) if s}
    if provider == "google":
        return any("gmail.send" in s for s in lowered)
    if provider == "microsoft":
        return any(s == "mail.send" or s.endswith("/mail.send") for s in lowered)
    return False


@dataclass
class OAuthProviderConfig:
    provider: str
    display_name: str
    configured: bool
    client_id: str
    client_secret: str
    scopes: List[str]
    missing_env_vars: List[str]


def _ms_tenant() -> str:
    return (os.getenv("MICROSOFT_TENANT_ID") or settings.microsoft_tenant or "common").strip()


def ms_auth_url() -> str:
    return f"https://login.microsoftonline.com/{_ms_tenant()}/oauth2/v2.0/authorize"


def ms_token_url() -> str:
    return f"https://login.microsoftonline.com/{_ms_tenant()}/oauth2/v2.0/token"


def get_provider_configs() -> Dict[str, OAuthProviderConfig]:
    g_id = (os.getenv("GOOGLE_CLIENT_ID") or settings.google_client_id).strip()
    g_sec = (os.getenv("GOOGLE_CLIENT_SECRET") or settings.google_client_secret).strip()
    g_missing = [k for k, v in [("GOOGLE_CLIENT_ID", g_id), ("GOOGLE_CLIENT_SECRET", g_sec)] if not v]

    m_id = (os.getenv("MICROSOFT_CLIENT_ID") or settings.microsoft_client_id).strip()
    m_sec = (os.getenv("MICROSOFT_CLIENT_SECRET") or settings.microsoft_client_secret).strip()
    m_missing = [k for k, v in [("MICROSOFT_CLIENT_ID", m_id), ("MICROSOFT_CLIENT_SECRET", m_sec)] if not v]

    return {
        "google": OAuthProviderConfig(
            provider="google",
            display_name="Gmail (Google OAuth 2.0)",
            configured=not g_missing,
            client_id=g_id,
            client_secret=g_sec,
            scopes=list(GOOGLE_SCOPES),
            missing_env_vars=g_missing,
        ),
        "microsoft": OAuthProviderConfig(
            provider="microsoft",
            display_name="Outlook / Microsoft 365 (Microsoft OAuth 2.0)",
            configured=not m_missing,
            client_id=m_id,
            client_secret=m_sec,
            scopes=list(MS_SCOPES),
            missing_env_vars=m_missing,
        ),
    }


def build_authorize_url(
    provider: str,
    redirect_uri: str,
    state: str,
    code_challenge: str,
    email_hint: str = "",
    include_send: bool = False,
) -> str:
    configs = get_provider_configs()
    cfg = configs.get(provider)
    if not cfg:
        raise ValueError(f"Unsupported email provider: {provider}")
    if not cfg.configured:
        raise EmailAPIError(
            f"{cfg.display_name} is not configured on the server. Missing environment variable(s): "
            + ", ".join(cfg.missing_env_vars),
            status_code=503,
            retryable=False,
        )

    requested_scopes = list(cfg.scopes)
    if include_send:
        extra = GOOGLE_SEND_SCOPE if provider == "google" else MS_SEND_SCOPE
        if extra not in requested_scopes:
            requested_scopes.append(extra)

    if provider == "google":
        params: Dict[str, str] = {
            "client_id": cfg.client_id,
            "redirect_uri": redirect_uri,
            "response_type": "code",
            "scope": " ".join(requested_scopes),
            "access_type": "offline",
            "prompt": "consent",
            "include_granted_scopes": "true",
            "state": state,
            "code_challenge": code_challenge,
            "code_challenge_method": "S256",
        }
        if email_hint.strip():
            params["login_hint"] = email_hint.strip()
        return f"{GOOGLE_AUTH_URL}?{urlencode(params)}"

    params = {
        "client_id": cfg.client_id,
        "redirect_uri": redirect_uri,
        "response_type": "code",
        "response_mode": "query",
        "scope": " ".join(requested_scopes),
        "prompt": "select_account",
        "state": state,
        "code_challenge": code_challenge,
        "code_challenge_method": "S256",
    }
    if email_hint.strip():
        params["login_hint"] = email_hint.strip()
    return f"{ms_auth_url()}?{urlencode(params)}"


async def exchange_code_for_tokens(
    provider: str,
    code: str,
    redirect_uri: str,
    code_verifier: str,
    transport: Optional[httpx.AsyncBaseTransport] = None,
) -> Dict[str, Any]:
    """Exchange OAuth authorization code for encrypted tokens + verified mailbox identity."""
    cfg = get_provider_configs().get(provider)
    if not cfg or not cfg.configured:
        raise EmailAPIError("OAuth provider is not configured on server.", status_code=503)

    token_url = GOOGLE_TOKEN_URL if provider == "google" else ms_token_url()
    payload = {
        "client_id": cfg.client_id,
        "client_secret": cfg.client_secret,
        "code": code,
        "redirect_uri": redirect_uri,
        "grant_type": "authorization_code",
        "code_verifier": code_verifier,
    }
    async with httpx.AsyncClient(timeout=15.0, transport=transport) as client:
        resp = await request_with_backoff(client, "POST", token_url, data=payload)
        tok = resp.json()
        access_token = tok.get("access_token", "")
        if not access_token:
            raise EmailAuthExpiredError("OAuth token endpoint returned no access_token.", status_code=401)
        expires_in = int(tok.get("expires_in", 3600))
        expires_at = (datetime.now(timezone.utc) + timedelta(seconds=max(60, expires_in - 60))).isoformat()

        # Fetch verified profile email from provider using granted read-only token
        if provider == "google":
            prof_resp = await request_with_backoff(
                client,
                "GET",
                GOOGLE_USERINFO_URL,
                headers={"Authorization": f"Bearer {access_token}"},
            )
            prof = prof_resp.json()
            email_addr = prof.get("email", "")
            disp_name = prof.get("name", "") or email_addr
        else:
            prof_resp = await request_with_backoff(
                client,
                "GET",
                "https://graph.microsoft.com/v1.0/me",
                headers={"Authorization": f"Bearer {access_token}"},
            )
            prof = prof_resp.json()
            email_addr = prof.get("mail") or prof.get("userPrincipalName") or ""
            disp_name = prof.get("displayName", "") or email_addr

        if not email_addr:
            raise EmailAPIError("Authenticated mailbox profile did not include an email address.", status_code=400)

        scope_str = tok.get("scope") or " ".join(cfg.scopes)
        return {
            "access_token": access_token,
            "refresh_token": tok.get("refresh_token", ""),
            "expires_at": expires_at,
            "scopes": [s for s in scope_str.split() if s],
            "email_address": email_addr.lower().strip(),
            "display_name": disp_name.strip(),
        }


async def refresh_oauth_token(
    provider: str,
    refresh_token: str,
    transport: Optional[httpx.AsyncBaseTransport] = None,
) -> Dict[str, Any]:
    """Use stored refresh token to obtain a fresh access token silently."""
    if not refresh_token:
        raise EmailAuthExpiredError(
            "No refresh token is stored for this mailbox; please reconnect your email account.",
            status_code=401,
        )
    cfg = get_provider_configs().get(provider)
    if not cfg or not cfg.configured:
        raise EmailAPIError("OAuth provider credentials missing on server.", status_code=503)

    token_url = GOOGLE_TOKEN_URL if provider == "google" else ms_token_url()
    payload = {
        "client_id": cfg.client_id,
        "client_secret": cfg.client_secret,
        "refresh_token": refresh_token,
        "grant_type": "refresh_token",
    }
    if provider == "microsoft":
        payload["scope"] = " ".join(cfg.scopes)

    async with httpx.AsyncClient(timeout=15.0, transport=transport) as client:
        try:
            resp = await request_with_backoff(client, "POST", token_url, data=payload)
        except EmailAPIError as exc:
            if exc.status_code in (400, 401):
                raise EmailAuthExpiredError(
                    "Refresh token is invalid or revoked; reconnect account.", status_code=401
                ) from exc
            raise
        tok = resp.json()
        access_token = tok.get("access_token", "")
        if not access_token:
            raise EmailAuthExpiredError("Token refresh succeeded without access_token.", status_code=401)
        expires_in = int(tok.get("expires_in", 3600))
        expires_at = (datetime.now(timezone.utc) + timedelta(seconds=max(60, expires_in - 60))).isoformat()
        return {
            "access_token": access_token,
            "refresh_token": tok.get("refresh_token", refresh_token),
            "expires_at": expires_at,
        }


async def revoke_provider_token(
    provider: str,
    token: str,
    transport: Optional[httpx.AsyncBaseTransport] = None,
) -> bool:
    """Best-effort remote token revocation when disconnecting account."""
    if not token or provider != "google":
        return False
    try:
        async with httpx.AsyncClient(timeout=8.0, transport=transport) as client:
            resp = await client.post(GOOGLE_REVOKE_URL, params={"token": token})
            return resp.status_code in (200, 400)
    except Exception:
        return False
