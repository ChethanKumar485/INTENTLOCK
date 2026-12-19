"""Real Gmail REST API (v1) & Microsoft Graph Mail API (v1.0) incremental inbox readers."""

from __future__ import annotations

import base64
import email.utils
from email.message import EmailMessage
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Awaitable, Callable, Dict, List, Optional, Tuple

import httpx

from app.email.http_client import EmailAPIError, EmailAuthExpiredError, request_with_backoff
from app.email.security import sanitize_email_content


@dataclass
class ThreadMessageContext:
    provider_message_id: str
    sender_email: str
    sender_name: str
    sent_at: str
    subject: str
    body_text: str


@dataclass
class FetchedEmail:
    provider_message_id: str
    provider_thread_id: str
    internet_message_id: str
    sender_email: str
    sender_name: str
    recipients: List[str]
    subject: str
    sent_at: str
    internal_timestamp: int
    body_text: str
    attachment_names: List[str] = field(default_factory=list)
    is_automated_or_promo: bool = False
    promo_reason: str = ""
    thread_messages: List[ThreadMessageContext] = field(default_factory=list)
    in_reply_to: str = ""
    references_header: str = ""


@dataclass
class FetchBatchResult:
    emails: List[FetchedEmail]
    next_cursor: Dict[str, Any]
    skipped_spam_headers_count: int = 0


TokenRefreshFn = Callable[[], Awaitable[str]]

_NOREPLY_RE = re.compile(r"(?i)^(no-?reply|noreply|mailer-daemon|newsletter|notifications?|marketing|promo|deals)@")
_PROMO_SUBJECT_RE = re.compile(
    r"(?i)\b(unsubscribe|sale\s+\d+%|newsletter|promo\s+code|verification\s+code|otp|one-time\s+password|weekly\s+digest)\b"
)


def _parse_address(raw_addr: str) -> Tuple[str, str]:
    name, addr = email.utils.parseaddr(raw_addr or "")
    return (addr or raw_addr or "").lower().strip(), name.strip()


def _parse_iso_or_rfc_date(raw_date: str, internal_ms: Optional[int] = None) -> Tuple[str, int]:
    if internal_ms is not None and internal_ms > 0:
        dt = datetime.fromtimestamp(internal_ms / 1000.0, tz=timezone.utc)
        return dt.isoformat(), int(dt.timestamp())
    if raw_date:
        try:
            dt = email.utils.parsedate_to_datetime(raw_date)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt.astimezone(timezone.utc).isoformat(), int(dt.timestamp())
        except Exception:
            try:
                dt = datetime.fromisoformat(raw_date.replace("Z", "+00:00"))
                if dt.tzinfo is None:
                    dt = dt.replace(tzinfo=timezone.utc)
                return dt.astimezone(timezone.utc).isoformat(), int(dt.timestamp())
            except Exception:
                pass
    now = datetime.now(timezone.utc)
    return now.isoformat(), int(now.timestamp())


def _b64url_decode(data: str) -> str:
    if not data:
        return ""
    padded = data + "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(padded.encode("ascii")).decode("utf-8", errors="replace")


def _extract_gmail_parts(payload: Dict[str, Any]) -> Tuple[str, str, List[str]]:
    """Walk MIME tree returning (plain_text, html_text, attachment_names)."""
    plain_parts: List[str] = []
    html_parts: List[str] = []
    attachments: List[str] = []

    def walk(node: Dict[str, Any]) -> None:
        filename = (node.get("filename") or "").strip()
        if filename:
            attachments.append(filename)
        mime = (node.get("mimeType") or "").lower()
        body_data = (node.get("body") or {}).get("data") or ""
        if body_data and not filename:
            decoded = _b64url_decode(body_data)
            if mime == "text/plain":
                plain_parts.append(decoded)
            elif mime == "text/html":
                html_parts.append(decoded)
        for child in node.get("parts") or []:
            walk(child)

    walk(payload or {})
    return "\n".join(plain_parts).strip(), "\n".join(html_parts).strip(), attachments


def _detect_promo_headers(headers_map: Dict[str, str], sender_email: str, subject: str) -> Tuple[bool, str]:
    if headers_map.get("list-unsubscribe"):
        return True, "List-Unsubscribe bulk mailing header"
    prec = headers_map.get("precedence", "").lower()
    if prec in ("bulk", "list", "junk"):
        return True, f"Precedence: {prec}"
    auto_sub = headers_map.get("auto-submitted", "").lower()
    if auto_sub and auto_sub != "no":
        return True, f"Auto-Submitted: {auto_sub}"
    if _NOREPLY_RE.search(sender_email):
        return True, "Automated no-reply / marketing sender"
    if _PROMO_SUBJECT_RE.search(subject):
        return True, "Promotional / automated alert subject"
    return False, ""


async def _authed_request(
    client: httpx.AsyncClient,
    method: str,
    url: str,
    access_token: str,
    refresh_fn: TokenRefreshFn,
    *,
    params: Optional[Dict[str, Any]] = None,
    json_body: Optional[Dict[str, Any]] = None,
) -> Tuple[httpx.Response, str]:
    """Execute request with Bearer token; on 401 refresh token once and retry."""
    try:
        resp = await request_with_backoff(
            client,
            method,
            url,
            headers={"Authorization": f"Bearer {access_token}"},
            params=params,
            json_body=json_body,
        )
        return resp, access_token
    except EmailAuthExpiredError:
        new_token = await refresh_fn()
        resp = await request_with_backoff(
            client,
            method,
            url,
            headers={"Authorization": f"Bearer {new_token}"},
            params=params,
            json_body=json_body,
        )
        return resp, new_token


async def fetch_gmail_messages(
    *,
    access_token: str,
    refresh_fn: TokenRefreshFn,
    cursor: Dict[str, Any],
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    sender_filters: Optional[List[str]] = None,
    max_messages: int = 40,
    transport: Optional[httpx.AsyncBaseTransport] = None,
) -> FetchBatchResult:
    """Fetch incremental messages + full thread context from Gmail API using gmail.readonly."""
    query_terms = ["-in:spam", "-in:trash", "-category:promotions", "-category:social"]

    if date_from:
        query_terms.append(f"after:{date_from.replace('-', '/')}")
    elif cursor.get("last_internal_ts"):
        # Step back 60 seconds safely; idempotent DB checks filter duplicates
        safe_ts = max(0, int(cursor["last_internal_ts"]) - 60)
        query_terms.append(f"after:{safe_ts}")

    if date_to:
        query_terms.append(f"before:{date_to.replace('-', '/')}")

    cleaned_senders = [s.strip() for s in (sender_filters or []) if s.strip()]
    if cleaned_senders:
        sender_q = " OR ".join(f"from:{s}" for s in cleaned_senders)
        query_terms.append(f"({sender_q})")

    q_str = " ".join(query_terms)
    tok = access_token

    async with httpx.AsyncClient(timeout=20.0, transport=transport) as client:
        msg_refs: List[Dict[str, str]] = []
        page_token: Optional[str] = cursor.get("next_page_token")
        while len(msg_refs) < max_messages:
            params: Dict[str, Any] = {
                "q": q_str,
                "maxResults": min(25, max_messages - len(msg_refs)),
            }
            if page_token:
                params["pageToken"] = page_token
            resp, tok = await _authed_request(
                client,
                "GET",
                "https://gmail.googleapis.com/gmail/v1/users/me/messages",
                tok,
                refresh_fn,
                params=params,
            )
            payload = resp.json()
            msg_refs.extend(payload.get("messages") or [])
            page_token = payload.get("nextPageToken")
            if not page_token:
                break

        threads_cache: Dict[str, Dict[str, Any]] = {}
        emails: List[FetchedEmail] = []
        max_ts = int(cursor.get("last_internal_ts") or 0)
        latest_history_id = cursor.get("history_id")

        for ref in msg_refs:
            thread_id = ref.get("threadId") or ""
            msg_id = ref.get("id") or ""
            if not msg_id:
                continue

            if thread_id and thread_id in threads_cache:
                thread_obj = threads_cache[thread_id]
            elif thread_id:
                t_resp, tok = await _authed_request(
                    client,
                    "GET",
                    f"https://gmail.googleapis.com/gmail/v1/users/me/threads/{thread_id}",
                    tok,
                    refresh_fn,
                    params={"format": "full"},
                )
                thread_obj = t_resp.json()
                threads_cache[thread_id] = thread_obj
            else:
                m_resp, tok = await _authed_request(
                    client,
                    "GET",
                    f"https://gmail.googleapis.com/gmail/v1/users/me/messages/{msg_id}",
                    tok,
                    refresh_fn,
                    params={"format": "full"},
                )
                thread_obj = {"id": msg_id, "messages": [m_resp.json()]}

            if thread_obj.get("historyId"):
                latest_history_id = thread_obj["historyId"]

            thread_contexts: List[ThreadMessageContext] = []
            target_msg: Optional[Dict[str, Any]] = None
            for raw_m in thread_obj.get("messages") or []:
                hdrs = {
                    (h.get("name") or "").lower(): (h.get("value") or "")
                    for h in (raw_m.get("payload") or {}).get("headers") or []
                }
                s_email, s_name = _parse_address(hdrs.get("from", ""))
                int_ms = int(raw_m.get("internalDate") or 0)
                iso_dt, _ = _parse_iso_or_rfc_date(hdrs.get("date", ""), int_ms)
                plain_txt, html_txt, _ = _extract_gmail_parts(raw_m.get("payload") or {})
                clean_body = sanitize_email_content(plain_txt or html_txt, is_html=not bool(plain_txt))
                thread_contexts.append(
                    ThreadMessageContext(
                        provider_message_id=raw_m.get("id", ""),
                        sender_email=s_email,
                        sender_name=s_name,
                        sent_at=iso_dt,
                        subject=hdrs.get("subject", "(No subject)"),
                        body_text=clean_body,
                    )
                )
                if raw_m.get("id") == msg_id:
                    target_msg = raw_m

            if not target_msg:
                continue

            t_hdrs = {
                (h.get("name") or "").lower(): (h.get("value") or "")
                for h in (target_msg.get("payload") or {}).get("headers") or []
            }
            sender_email, sender_name = _parse_address(t_hdrs.get("from", ""))
            to_list = [addr for addr, _ in (_parse_address(x) for x in t_hdrs.get("to", "").split(",")) if addr]
            subject = (t_hdrs.get("subject") or "(No subject)").strip()
            int_ms = int(target_msg.get("internalDate") or 0)
            sent_iso, sent_ts = _parse_iso_or_rfc_date(t_hdrs.get("date", ""), int_ms)
            if sent_ts > max_ts:
                max_ts = sent_ts

            plain_txt, html_txt, attachments = _extract_gmail_parts(target_msg.get("payload") or {})
            clean_body = sanitize_email_content(plain_txt or html_txt, is_html=not bool(plain_txt))
            is_promo, promo_reason = _detect_promo_headers(t_hdrs, sender_email, subject)

            emails.append(
                FetchedEmail(
                    provider_message_id=msg_id,
                    provider_thread_id=thread_id or msg_id,
                    internet_message_id=(t_hdrs.get("message-id") or "").strip(),
                    sender_email=sender_email,
                    sender_name=sender_name,
                    recipients=to_list,
                    subject=subject,
                    sent_at=sent_iso,
                    internal_timestamp=sent_ts,
                    body_text=clean_body,
                    attachment_names=attachments,
                    is_automated_or_promo=is_promo,
                    promo_reason=promo_reason,
                    thread_messages=thread_contexts,
                    in_reply_to=(t_hdrs.get("in-reply-to") or "").strip(),
                    references_header=(t_hdrs.get("references") or "").strip(),
                )
            )

        next_cursor = {
            "last_internal_ts": max_ts,
            "history_id": latest_history_id,
            "next_page_token": page_token,
        }
        return FetchBatchResult(emails=emails, next_cursor=next_cursor)


async def fetch_outlook_messages(
    *,
    access_token: str,
    refresh_fn: TokenRefreshFn,
    cursor: Dict[str, Any],
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    sender_filters: Optional[List[str]] = None,
    max_messages: int = 40,
    transport: Optional[httpx.AsyncBaseTransport] = None,
) -> FetchBatchResult:
    """Fetch incremental messages + conversationId context from Microsoft Graph Mail API."""
    tok = access_token
    delta_link = cursor.get("delta_link")
    next_url: Optional[str] = None
    params: Optional[Dict[str, Any]] = None

    if delta_link and not date_from and not date_to and not sender_filters:
        next_url = str(delta_link)
    else:
        next_url = "https://graph.microsoft.com/v1.0/me/messages"
        filters: List[str] = ["isDraft eq false"]
        if date_from:
            filters.append(f"receivedDateTime ge {date_from}T00:00:00Z")
        elif cursor.get("last_received_iso"):
            filters.append(f"receivedDateTime ge {cursor['last_received_iso']}")
        if date_to:
            filters.append(f"receivedDateTime le {date_to}T23:59:59Z")
        cleaned_senders = [s.strip() for s in (sender_filters or []) if s.strip()]
        if cleaned_senders:
            s_expr = " or ".join(f"from/emailAddress/address eq '{s}'" for s in cleaned_senders)
            filters.append(f"({s_expr})")
        params = {
            "$select": "id,internetMessageId,conversationId,subject,from,toRecipients,receivedDateTime,body,hasAttachments",
            "$orderby": "receivedDateTime desc",
            "$top": min(25, max_messages),
            "$filter": " and ".join(filters),
        }

    raw_items: List[Dict[str, Any]] = []
    new_delta_link = delta_link

    async with httpx.AsyncClient(timeout=20.0, transport=transport) as client:
        while next_url and len(raw_items) < max_messages:
            resp, tok = await _authed_request(client, "GET", next_url, tok, refresh_fn, params=params)
            params = None  # @odata.nextLink carries its own query params
            data = resp.json()
            raw_items.extend(data.get("value") or [])
            next_url = data.get("@odata.nextLink")
            if data.get("@odata.deltaLink"):
                new_delta_link = data["@odata.deltaLink"]

        convo_cache: Dict[str, List[ThreadMessageContext]] = {}
        emails: List[FetchedEmail] = []
        last_iso = cursor.get("last_received_iso") or ""

        for item in raw_items[:max_messages]:
            msg_id = item.get("id") or ""
            if not msg_id:
                continue
            convo_id = item.get("conversationId") or msg_id
            from_obj = ((item.get("from") or {}).get("emailAddress") or {})
            sender_email = (from_obj.get("address") or "").lower().strip()
            sender_name = (from_obj.get("name") or "").strip()
            recipients = [
                ((r.get("emailAddress") or {}).get("address") or "").lower().strip()
                for r in (item.get("toRecipients") or [])
                if (r.get("emailAddress") or {}).get("address")
            ]
            subject = (item.get("subject") or "(No subject)").strip()
            sent_iso, sent_ts = _parse_iso_or_rfc_date(item.get("receivedDateTime") or "")
            if sent_iso > last_iso:
                last_iso = sent_iso

            body_obj = item.get("body") or {}
            is_html = (body_obj.get("contentType") or "").lower() == "html"
            clean_body = sanitize_email_content(body_obj.get("content") or "", is_html=is_html)
            is_promo, promo_reason = _detect_promo_headers({}, sender_email, subject)

            if convo_id not in convo_cache:
                try:
                    c_resp, tok = await _authed_request(
                        client,
                        "GET",
                        "https://graph.microsoft.com/v1.0/me/messages",
                        tok,
                        refresh_fn,
                        params={
                            "$filter": f"conversationId eq '{convo_id}'",
                            "$select": "id,subject,from,receivedDateTime,body",
                            "$top": 10,
                        },
                    )
                    ctx_items = c_resp.json().get("value") or []
                    ctx_list: List[ThreadMessageContext] = []
                    for cm in ctx_items:
                        cm_from = ((cm.get("from") or {}).get("emailAddress") or {})
                        cm_body = cm.get("body") or {}
                        cm_html = (cm_body.get("contentType") or "").lower() == "html"
                        cm_iso, _ = _parse_iso_or_rfc_date(cm.get("receivedDateTime") or "")
                        ctx_list.append(
                            ThreadMessageContext(
                                provider_message_id=cm.get("id", ""),
                                sender_email=(cm_from.get("address") or "").lower().strip(),
                                sender_name=(cm_from.get("name") or "").strip(),
                                sent_at=cm_iso,
                                subject=(cm.get("subject") or subject).strip(),
                                body_text=sanitize_email_content(cm_body.get("content") or "", is_html=cm_html),
                            )
                        )
                    ctx_list.sort(key=lambda x: x.sent_at)
                    convo_cache[convo_id] = ctx_list
                except Exception:
                    convo_cache[convo_id] = [
                        ThreadMessageContext(
                            provider_message_id=msg_id,
                            sender_email=sender_email,
                            sender_name=sender_name,
                            sent_at=sent_iso,
                            subject=subject,
                            body_text=clean_body,
                        )
                    ]

            emails.append(
                FetchedEmail(
                    provider_message_id=msg_id,
                    provider_thread_id=convo_id,
                    internet_message_id=(item.get("internetMessageId") or "").strip(),
                    sender_email=sender_email,
                    sender_name=sender_name,
                    recipients=recipients,
                    subject=subject,
                    sent_at=sent_iso,
                    internal_timestamp=sent_ts,
                    body_text=clean_body,
                    is_automated_or_promo=is_promo,
                    promo_reason=promo_reason,
                    thread_messages=convo_cache[convo_id],
                    in_reply_to=str(item.get("inReplyTo") or "").strip(),
                    references_header=str(item.get("references") or "").strip(),
                )
            )

        return FetchBatchResult(
            emails=emails,
            next_cursor={"delta_link": new_delta_link, "last_received_iso": last_iso},
        )


async def send_provider_email(
    *,
    provider: str,
    access_token: str,
    refresh_fn: TokenRefreshFn,
    from_email: str,
    from_name: str,
    to_email: str,
    subject: str,
    body_text: str,
    thread_id: Optional[str] = None,
    in_reply_to: Optional[str] = None,
    transport: Optional[httpx.AsyncBaseTransport] = None,
) -> Dict[str, str]:
    """Send a plain-text clarification email directly from the developer's authorized mailbox."""
    clean_to = to_email.strip()
    clean_subj = subject.replace("\r", " ").replace("\n", " ").strip()
    clean_from_name = (from_name or "").replace("\r", " ").replace("\n", " ").strip()

    async with httpx.AsyncClient(timeout=20.0, transport=transport) as client:
        if provider == "google":
            msg = EmailMessage()
            msg["To"] = clean_to
            msg["From"] = f"{clean_from_name} <{from_email}>" if clean_from_name else from_email
            msg["Subject"] = clean_subj
            if in_reply_to and in_reply_to.strip():
                clean_ref = in_reply_to.replace("\r", "").replace("\n", "").strip()
                msg["In-Reply-To"] = clean_ref
                msg["References"] = clean_ref
            msg.set_content(body_text, charset="utf-8")

            raw_b64 = base64.urlsafe_b64encode(msg.as_bytes()).decode("ascii")
            payload: Dict[str, Any] = {"raw": raw_b64}
            if thread_id and thread_id.strip():
                payload["threadId"] = thread_id.strip()

            resp, _ = await _authed_request(
                client,
                "POST",
                "https://gmail.googleapis.com/gmail/v1/users/me/messages/send",
                access_token,
                refresh_fn,
                json_body=payload,
            )
            data = resp.json() if resp.content else {}
            return {
                "provider_message_id": str(data.get("id") or ""),
                "thread_id": str(data.get("threadId") or thread_id or ""),
            }

        if provider == "microsoft":
            graph_payload: Dict[str, Any] = {
                "message": {
                    "subject": clean_subj,
                    "body": {"contentType": "Text", "content": body_text},
                    "toRecipients": [{"emailAddress": {"address": clean_to}}],
                },
                "saveToSentItems": True,
            }
            await _authed_request(
                client,
                "POST",
                "https://graph.microsoft.com/v1.0/me/sendMail",
                access_token,
                refresh_fn,
                json_body=graph_payload,
            )
            return {
                "provider_message_id": "",
                "thread_id": thread_id or "",
            }

        raise ValueError(f"Unsupported email provider for sending: {provider}")


# ----------------------------------------------------------------------
# Improvement 2: Gmail Watch + History API & Microsoft Graph Subscriptions
# ----------------------------------------------------------------------
async def register_gmail_watch(
    *,
    access_token: str,
    refresh_fn: TokenRefreshFn,
    topic_name: str,
    label_ids: Optional[List[str]] = None,
    transport: Optional[httpx.AsyncBaseTransport] = None,
) -> Dict[str, Any]:
    """Call Gmail users.watch to register push notifications to a Google Cloud Pub/Sub topic."""
    if not topic_name.strip():
        raise ValueError("GMAIL_PUBSUB_TOPIC must be configured before registering a Gmail watch.")
    payload: Dict[str, Any] = {
        "topicName": topic_name.strip(),
        "labelIds": label_ids or ["INBOX"],
    }
    async with httpx.AsyncClient(timeout=20.0, transport=transport) as client:
        resp, _ = await _authed_request(
            client,
            "POST",
            "https://gmail.googleapis.com/gmail/v1/users/me/watch",
            access_token,
            refresh_fn,
            json_body=payload,
        )
        data = resp.json()
    exp_ms = int(data.get("expiration") or 0)
    if exp_ms > 0:
        expires_at = datetime.fromtimestamp(exp_ms / 1000.0, tz=timezone.utc).isoformat()
    else:
        from datetime import timedelta
        expires_at = (datetime.now(timezone.utc) + timedelta(days=6)).isoformat()
    return {
        "history_id": str(data.get("historyId") or ""),
        "expires_at": expires_at,
        "topic_name": topic_name.strip(),
    }


async def fetch_gmail_history_messages(
    *,
    access_token: str,
    refresh_fn: TokenRefreshFn,
    start_history_id: str,
    max_messages: int = 25,
    transport: Optional[httpx.AsyncBaseTransport] = None,
) -> Tuple[List[FetchedEmail], str, bool]:
    """Retrieve new Gmail messages added since start_history_id via History API.

    Returns (emails, latest_history_id, history_expired).
    """
    tok = access_token
    msg_ids: List[str] = []
    latest_history_id = start_history_id
    page_token: Optional[str] = None

    async with httpx.AsyncClient(timeout=20.0, transport=transport) as client:
        while len(msg_ids) < max_messages:
            params: Dict[str, Any] = {
                "startHistoryId": start_history_id,
                "historyTypes": "messageAdded",
                "maxResults": 50,
            }
            if page_token:
                params["pageToken"] = page_token
            try:
                resp, tok = await _authed_request(
                    client,
                    "GET",
                    "https://gmail.googleapis.com/gmail/v1/users/me/history",
                    tok,
                    refresh_fn,
                    params=params,
                )
            except EmailAPIError as exc:
                if exc.status_code == 404:
                    # Gmail historyId is older than retention window -> caller should run recovery sync
                    return [], latest_history_id, True
                raise
            data = resp.json()
            if data.get("historyId"):
                latest_history_id = str(data["historyId"])
            for h_rec in data.get("history") or []:
                for added in h_rec.get("messagesAdded") or []:
                    mid = (added.get("message") or {}).get("id")
                    if mid and mid not in msg_ids:
                        msg_ids.append(mid)
            page_token = data.get("nextPageToken")
            if not page_token:
                break

        if not msg_ids:
            return [], latest_history_id, False

        emails: List[FetchedEmail] = []
        threads_cache: Dict[str, Dict[str, Any]] = {}
        for mid in msg_ids[:max_messages]:
            m_resp, tok = await _authed_request(
                client,
                "GET",
                f"https://gmail.googleapis.com/gmail/v1/users/me/messages/{mid}",
                tok,
                refresh_fn,
                params={"format": "full"},
            )
            raw_msg = m_resp.json()
            thread_id = raw_msg.get("threadId") or mid
            if thread_id not in threads_cache:
                t_resp, tok = await _authed_request(
                    client,
                    "GET",
                    f"https://gmail.googleapis.com/gmail/v1/users/me/threads/{thread_id}",
                    tok,
                    refresh_fn,
                    params={"format": "full"},
                )
                threads_cache[thread_id] = t_resp.json()
            thread_obj = threads_cache[thread_id]

            thread_contexts: List[ThreadMessageContext] = []
            for rm in thread_obj.get("messages") or []:
                hdrs = {
                    (h.get("name") or "").lower(): (h.get("value") or "")
                    for h in (rm.get("payload") or {}).get("headers") or []
                }
                s_email, s_name = _parse_address(hdrs.get("from", ""))
                int_ms = int(rm.get("internalDate") or 0)
                iso_dt, _ = _parse_iso_or_rfc_date(hdrs.get("date", ""), int_ms)
                pt, ht, _ = _extract_gmail_parts(rm.get("payload") or {})
                thread_contexts.append(
                    ThreadMessageContext(
                        provider_message_id=rm.get("id", ""),
                        sender_email=s_email,
                        sender_name=s_name,
                        sent_at=iso_dt,
                        subject=hdrs.get("subject", "(No subject)"),
                        body_text=sanitize_email_content(pt or ht, is_html=not bool(pt)),
                    )
                )

            t_hdrs = {
                (h.get("name") or "").lower(): (h.get("value") or "")
                for h in (raw_msg.get("payload") or {}).get("headers") or []
            }
            sender_email, sender_name = _parse_address(t_hdrs.get("from", ""))
            to_list = [addr for addr, _ in (_parse_address(x) for x in t_hdrs.get("to", "").split(",")) if addr]
            subject = (t_hdrs.get("subject") or "(No subject)").strip()
            int_ms = int(raw_msg.get("internalDate") or 0)
            sent_iso, sent_ts = _parse_iso_or_rfc_date(t_hdrs.get("date", ""), int_ms)
            plain_txt, html_txt, attachments = _extract_gmail_parts(raw_msg.get("payload") or {})
            clean_body = sanitize_email_content(plain_txt or html_txt, is_html=not bool(plain_txt))
            is_promo, promo_reason = _detect_promo_headers(t_hdrs, sender_email, subject)

            emails.append(
                FetchedEmail(
                    provider_message_id=mid,
                    provider_thread_id=thread_id,
                    internet_message_id=(t_hdrs.get("message-id") or "").strip(),
                    sender_email=sender_email,
                    sender_name=sender_name,
                    recipients=to_list,
                    subject=subject,
                    sent_at=sent_iso,
                    internal_timestamp=sent_ts,
                    body_text=clean_body,
                    attachment_names=attachments,
                    is_automated_or_promo=is_promo,
                    promo_reason=promo_reason,
                    thread_messages=thread_contexts,
                    in_reply_to=(t_hdrs.get("in-reply-to") or "").strip(),
                    references_header=(t_hdrs.get("references") or "").strip(),
                )
            )
    return emails, latest_history_id, False


async def register_microsoft_subscription(
    *,
    access_token: str,
    refresh_fn: TokenRefreshFn,
    notification_url: str,
    client_state_secret: str,
    transport: Optional[httpx.AsyncBaseTransport] = None,
) -> Dict[str, Any]:
    """Create a Microsoft Graph change notification subscription on /me/mailFolders('Inbox')/messages."""
    from datetime import timedelta

    if not notification_url.startswith("https://"):
        raise ValueError("Microsoft Graph notification_url must be a public HTTPS URL.")
    exp_iso = (datetime.now(timezone.utc) + timedelta(minutes=4200)).strftime("%Y-%m-%dT%H:%M:%SZ")
    payload = {
        "changeType": "created",
        "notificationUrl": notification_url,
        "lifecycleNotificationUrl": notification_url,
        "resource": "me/mailFolders('Inbox')/messages",
        "expirationDateTime": exp_iso,
        "clientState": client_state_secret,
    }
    async with httpx.AsyncClient(timeout=20.0, transport=transport) as client:
        resp, _ = await _authed_request(
            client,
            "POST",
            "https://graph.microsoft.com/v1.0/subscriptions",
            access_token,
            refresh_fn,
            json_body=payload,
        )
        data = resp.json()
    return {
        "subscription_id": str(data.get("id") or ""),
        "expires_at": str(data.get("expirationDateTime") or exp_iso),
        "resource": str(data.get("resource") or payload["resource"]),
    }


async def renew_microsoft_subscription(
    *,
    access_token: str,
    refresh_fn: TokenRefreshFn,
    subscription_id: str,
    transport: Optional[httpx.AsyncBaseTransport] = None,
) -> Dict[str, Any]:
    """Extend a Microsoft Graph mail subscription before expiration."""
    from datetime import timedelta

    exp_iso = (datetime.now(timezone.utc) + timedelta(minutes=4200)).strftime("%Y-%m-%dT%H:%M:%SZ")
    async with httpx.AsyncClient(timeout=20.0, transport=transport) as client:
        resp, _ = await _authed_request(
            client,
            "PATCH",
            f"https://graph.microsoft.com/v1.0/subscriptions/{subscription_id}",
            access_token,
            refresh_fn,
            json_body={"expirationDateTime": exp_iso},
        )
        data = resp.json()
    return {
        "subscription_id": str(data.get("id") or subscription_id),
        "expires_at": str(data.get("expirationDateTime") or exp_iso),
    }


async def fetch_single_outlook_message(
    *,
    access_token: str,
    refresh_fn: TokenRefreshFn,
    message_id: str,
    transport: Optional[httpx.AsyncBaseTransport] = None,
) -> Optional[FetchedEmail]:
    """Fetch one Microsoft Graph message by ID for webhook event reconciliation."""
    async with httpx.AsyncClient(timeout=20.0, transport=transport) as client:
        resp, tok = await _authed_request(
            client,
            "GET",
            f"https://graph.microsoft.com/v1.0/me/messages/{message_id}",
            access_token,
            refresh_fn,
            params={
                "$select": "id,internetMessageId,conversationId,subject,from,toRecipients,receivedDateTime,body,hasAttachments",
            },
        )
        item = resp.json()
        if not item.get("id"):
            return None
        convo_id = item.get("conversationId") or item["id"]
        from_obj = ((item.get("from") or {}).get("emailAddress") or {})
        sender_email = (from_obj.get("address") or "").lower().strip()
        sender_name = (from_obj.get("name") or "").strip()
        recipients = [
            ((r.get("emailAddress") or {}).get("address") or "").lower().strip()
            for r in (item.get("toRecipients") or [])
            if (r.get("emailAddress") or {}).get("address")
        ]
        subject = (item.get("subject") or "(No subject)").strip()
        sent_iso, sent_ts = _parse_iso_or_rfc_date(item.get("receivedDateTime") or "")
        body_obj = item.get("body") or {}
        is_html = (body_obj.get("contentType") or "").lower() == "html"
        clean_body = sanitize_email_content(body_obj.get("content") or "", is_html=is_html)
        is_promo, promo_reason = _detect_promo_headers({}, sender_email, subject)
        return FetchedEmail(
            provider_message_id=item["id"],
            provider_thread_id=convo_id,
            internet_message_id=(item.get("internetMessageId") or "").strip(),
            sender_email=sender_email,
            sender_name=sender_name,
            recipients=recipients,
            subject=subject,
            sent_at=sent_iso,
            internal_timestamp=sent_ts,
            body_text=clean_body,
            is_automated_or_promo=is_promo,
            promo_reason=promo_reason,
            thread_messages=[
                ThreadMessageContext(
                    provider_message_id=item["id"],
                    sender_email=sender_email,
                    sender_name=sender_name,
                    sent_at=sent_iso,
                    subject=subject,
                    body_text=clean_body,
                )
            ],
        )
