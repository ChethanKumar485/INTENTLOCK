"""Idempotent, checkpointed, concurrent-safe Email Sync & Project Synchronization Engine."""

from __future__ import annotations

import asyncio
import json
import re
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Set

import httpx

from app.config import settings
from app.db.repository import WorkspaceRepository, compute_email_fingerprint
from app.email.classifier import classify_email
from app.email.embeddings import get_or_compute_embedding
from app.email.http_client import EmailAPIError, EmailAuthExpiredError
from app.email.matcher import match_email_to_project
from app.email.oauth import refresh_oauth_token
from app.email.providers import (
    FetchedEmail,
    fetch_gmail_messages,
    fetch_outlook_messages,
)
from app.email.reconciler import reconcile_reply_with_project
from app.email.security import decrypt_secret
from app.pipeline.brief_generator import run_full_pipeline
from app.pipeline.ingestion import ingest_request
from app.pipeline.llm_extractor import check_llm_provider_status

_ACCOUNT_LOCKS: Dict[str, asyncio.Lock] = {}
_BACKGROUND_TASKS: Dict[str, asyncio.Task[Any]] = {}


def _get_account_lock(account_id: str) -> asyncio.Lock:
    if account_id not in _ACCOUNT_LOCKS:
        _ACCOUNT_LOCKS[account_id] = asyncio.Lock()
    return _ACCOUNT_LOCKS[account_id]


def _extract_numbers_and_dates(text: str) -> Set[str]:
    nums = set(re.findall(r"(?:\$|usd|eur|inr|gbp)?\s*\d[\d,]*(?:\.\d+)?(?:\s*(?:pages?|weeks?|days?|months?))?", text.lower()))
    months = set(
        re.findall(
            r"\b(?:january|february|march|april|may|june|july|august|september|october|november|december|"
            r"jan|feb|mar|apr|jun|jul|aug|sep|oct|nov|dec|q[1-4]\s*20\d{2}|20\d{2}-\d{2}-\d{2})\b",
            text.lower(),
        )
    )
    return {x.strip() for x in (nums | months) if x.strip()}


_MUTUAL_EXCLUSION_PAIRS = [
    ({"static", "brochure only"}, {"login", "authentication", "stripe", "checkout", "dashboard", "dynamic", "database"}),
    ({"shopify"}, {"custom backend", "django", "wordpress", "wix", "webflow"}),
    ({"wordpress"}, {"shopify", "webflow", "next.js custom"}),
    ({"android only"}, {"ios", "cross-platform"}),
    ({"ios only"}, {"android", "cross-platform"}),
]


def detect_requirement_conflicts(
    *,
    existing_reqs: List[Dict[str, Any]],
    incoming_confirmed: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    """Compare incoming confirmed email requirements against active project requirements without overwriting."""
    conflicts: List[Dict[str, Any]] = []
    single_value_slots = {"budget", "timeline", "hosting", "revision_limits", "project_type"}

    for inc in incoming_confirmed:
        slot = inc.get("ontology_slot", "")
        inc_quote = (inc.get("evidence_quote") or "").strip()
        inc_desc = (inc.get("description") or "").strip()
        inc_combined = f"{inc_quote} {inc_desc}".lower()
        inc_vals = _extract_numbers_and_dates(inc_combined)

        for ex in existing_reqs:
            if ex.get("state") != "confirmed":
                continue
            ex_slot = ex.get("ontology_slot", "")
            ex_quote = (ex.get("evidence_quote") or "").strip()
            ex_combined = f"{ex_quote} {ex.get('description', '')}".lower()

            # Check mutually exclusive tech/architecture pairs even across adjacent slots
            for group_a, group_b in _MUTUAL_EXCLUSION_PAIRS:
                ex_in_a = any(k in ex_combined for k in group_a)
                ex_in_b = any(k in ex_combined for k in group_b)
                inc_in_a = any(k in inc_combined for k in group_a)
                inc_in_b = any(k in inc_combined for k in group_b)
                if (ex_in_a and inc_in_b) or (ex_in_b and inc_in_a):
                    conflicts.append(
                        {
                            "existing_requirement_id": ex["id"],
                            "ontology_slot": slot,
                            "title": f"Architecture / Scope Conflict on {slot.replace('_', ' ').title()}",
                            "description": (
                                f"Incoming email states '{inc_quote}' which conflicts with previously recorded "
                                f"requirement '{ex_quote}'."
                            ),
                            "existing_quote": ex_quote,
                            "new_quote": inc_quote,
                        }
                    )
                    break

            if ex_slot != slot:
                continue

            if slot in single_value_slots:
                ex_vals = _extract_numbers_and_dates(ex_combined)
                if ex_vals and inc_vals and ex_vals != inc_vals:
                    conflicts.append(
                        {
                            "existing_requirement_id": ex["id"],
                            "ontology_slot": slot,
                            "title": f"Modified {slot.replace('_', ' ').title()} Value",
                            "description": (
                                f"New email specifies '{inc_quote}', differing from committed value '{ex_quote}'. "
                                "Human approval required before replacing."
                            ),
                            "existing_quote": ex_quote,
                            "new_quote": inc_quote,
                        }
                    )
                elif ex_quote.lower() != inc_quote.lower() and not (ex_vals and inc_vals and ex_vals == inc_vals):
                    # Different wording for a singleton constraint (e.g. AWS vs Vercel hosting)
                    if slot in ("hosting", "budget", "timeline", "revision_limits"):
                        conflicts.append(
                            {
                                "existing_requirement_id": ex["id"],
                                "ontology_slot": slot,
                                "title": f"Divergent {slot.replace('_', ' ').title()} Statement",
                                "description": (
                                    f"Incoming quote '{inc_quote}' may revise prior '{ex_quote}'. Verify intent."
                                ),
                                "existing_quote": ex_quote,
                                "new_quote": inc_quote,
                            }
                        )

    # Deduplicate by (existing_requirement_id, new_quote)
    dedup: List[Dict[str, Any]] = []
    seen = set()
    for c in conflicts:
        key = (c["existing_requirement_id"], c["new_quote"])
        if key not in seen:
            seen.add(key)
            dedup.append(c)
    return dedup


def _build_scope_change_report(
    *,
    classification: str,
    analysis_dict: Dict[str, Any],
    conflicts: List[Dict[str, Any]],
) -> Dict[str, Any]:
    confirmed = analysis_dict.get("confirmed_requirements") or []
    unclear = analysis_dict.get("unclear_requirements") or []
    deliverables = analysis_dict.get("deliverables") or []
    return {
        "classification": classification,
        "impacted_slots": sorted({c.get("ontology_slot", "") for c in confirmed if c.get("ontology_slot")}),
        "new_confirmed_count": len(confirmed),
        "unclear_count": len(unclear),
        "proposed_deliverables_count": len(deliverables),
        "conflicts_detected": len(conflicts),
        "requires_client_reapproval": classification in ("Scope Change", "Deadline Modification") or bool(conflicts),
        "summary": (
            f"{classification}: {len(confirmed)} confirmed requirement(s), {len(unclear)} unclear expression(s), "
            f"{len(conflicts)} conflict(s) flagged."
        ),
    }


def _enrich_analysis_provenance(
    *,
    analysis_dict: Dict[str, Any],
    email_obj: FetchedEmail,
    provider: str,
) -> Dict[str, Any]:
    """Attach sender, timestamp, and immutable source reference to every extracted item."""
    source_ref = f"{provider}:{email_obj.provider_message_id}"
    for item in analysis_dict.get("confirmed_requirements") or []:
        item["sender_email"] = email_obj.sender_email
        item["sent_at"] = email_obj.sent_at
        item["source_reference"] = source_ref
        item["email_subject"] = email_obj.subject
    for item in analysis_dict.get("unclear_requirements") or []:
        item["sender_email"] = email_obj.sender_email
        item["sent_at"] = email_obj.sent_at
        item["source_reference"] = source_ref
    return analysis_dict


def _raw_email_to_dict(email_obj: FetchedEmail) -> Dict[str, Any]:
    return {
        "provider_message_id": email_obj.provider_message_id,
        "provider_thread_id": email_obj.provider_thread_id,
        "internet_message_id": email_obj.internet_message_id,
        "sender_email": email_obj.sender_email,
        "sender_name": email_obj.sender_name,
        "recipients": email_obj.recipients,
        "subject": email_obj.subject,
        "sent_at": email_obj.sent_at,
        "internal_timestamp": email_obj.internal_timestamp,
        "body_text": email_obj.body_text,
        "attachment_names": email_obj.attachment_names,
        "is_automated_or_promo": email_obj.is_automated_or_promo,
        "promo_reason": email_obj.promo_reason,
    }


def _dict_to_raw_email(data: Dict[str, Any]) -> FetchedEmail:
    return FetchedEmail(
        provider_message_id=data["provider_message_id"],
        provider_thread_id=data.get("provider_thread_id") or data["provider_message_id"],
        internet_message_id=data.get("internet_message_id") or "",
        sender_email=data["sender_email"],
        sender_name=data.get("sender_name") or "",
        recipients=data.get("recipients") or [],
        subject=data.get("subject") or "(No subject)",
        sent_at=data["sent_at"],
        internal_timestamp=int(data.get("internal_timestamp") or 0),
        body_text=data.get("body_text") or "",
        attachment_names=data.get("attachment_names") or [],
        is_automated_or_promo=bool(data.get("is_automated_or_promo")),
        promo_reason=data.get("promo_reason") or "",
    )


async def process_fetched_emails(
    *,
    repo: WorkspaceRepository,
    user_id: str,
    account_id: str,
    provider: str,
    job_id: str,
    emails: List[FetchedEmail],
    next_cursor: Dict[str, Any],
    prefer_llm: bool = True,
) -> Dict[str, int]:
    """Process each email idempotently with per-message ACID commit and checkpointing."""
    counters = {
        "total_scanned": 0,
        "relevant_count": 0,
        "ignored_count": 0,
        "new_projects_count": 0,
        "updates_count": 0,
        "failed_items_count": 0,
    }
    processed_ids: List[str] = []

    # Probe configured AI engine once per batch so dead/unconfigured inference never adds seconds per email
    effective_prefer_llm = prefer_llm
    if effective_prefer_llm:
        llm_probe = await check_llm_provider_status()
        if not llm_probe.get("available"):
            effective_prefer_llm = False

    for msg in emails:
        counters["total_scanned"] += 1
        fingerprint = compute_email_fingerprint(
            sender_email=msg.sender_email,
            subject=msg.subject,
            sent_at=msg.sent_at,
            body_text=msg.body_text,
        )

        # Idempotent duplicate check (handles sync retries, page refreshes, reconnects)
        if repo.is_email_already_processed(
            user_id=user_id,
            account_id=account_id,
            provider_message_id=msg.provider_message_id,
            internet_message_id=msg.internet_message_id,
            content_sha256=fingerprint,
        ):
            continue

        try:
            # Classify email (Ollama when configured/available, else calibrated deterministic classifier)
            cls = await classify_email(msg, prefer_llm=effective_prefer_llm)

            if cls.category == "Irrelevant Email":
                counters["ignored_count"] += 1
                processed_ids.append(msg.provider_message_id)
                checkpoint = {
                    **next_cursor,
                    "last_committed_msg_id": msg.provider_message_id,
                    "committed_count": len(processed_ids),
                }
                repo.commit_processed_email_tx(
                    user_id=user_id,
                    account_id=account_id,
                    sync_job_id=job_id,
                    provider_thread_id=msg.provider_thread_id,
                    provider_message_id=msg.provider_message_id,
                    internet_message_id=msg.internet_message_id,
                    content_sha256=fingerprint,
                    sender_email=msg.sender_email,
                    sender_name=msg.sender_name,
                    recipients=msg.recipients,
                    subject=msg.subject,
                    sent_at=msg.sent_at,
                    sanitized_body_text="",
                    classification=cls.category,
                    classification_confidence=cls.confidence,
                    classification_evidence=cls.evidence_quotes,
                    classification_rationale=cls.rationale,
                    needs_manual_review=False,
                    injection_alerts=[],
                    matched_project_id=None,
                    candidate_project_ids=[],
                    match_confidence=0.0,
                    match_reason="Filtered as irrelevant / non-project email",
                    match_status="ignored",
                    processing_status="ignored",
                    approval_status="auto_ignored",
                    analysis_dict={},
                    conflicts_list=[],
                    scope_change_report={},
                    checkpoint=checkpoint,
                    counters=counters,
                )
                continue

            counters["relevant_count"] += 1

            # Inspect body & attachment filenames for prompt injection before Stage 1
            body_source = (msg.body_text or "").strip() or msg.subject
            if len(body_source) > settings.max_input_chars:
                body_source = body_source[: settings.max_input_chars]

            att_text = " ".join(msg.attachment_names)
            att_alerts = [a.model_dump() for a in ingest_request(att_text).injection_alerts] if att_text.strip() else []

            # Run existing 5-stage Evidence-Locked Verification pipeline on immutable body_source
            analysis_resp = await run_full_pipeline(raw_text=body_source, prefer_llm=effective_prefer_llm)
            analysis_dict = json.loads(analysis_resp.model_dump_json())
            analysis_dict = _enrich_analysis_provenance(
                analysis_dict=analysis_dict,
                email_obj=msg,
                provider=provider,
            )
            inf_st = analysis_resp.inference
            repo.record_ai_inference_log(
                user_id=user_id,
                provider=inf_st.provider,
                model=inf_st.model_name,
                prompt_tokens=inf_st.prompt_tokens,
                completion_tokens=inf_st.completion_tokens,
                latency_ms=inf_st.processing_ms,
                status=inf_st.provider_state,
                error_code="" if inf_st.mode != "deterministic_fallback" else (inf_st.fallback_reason or "")[:60],
            )
            all_alerts = (analysis_dict.get("ingested") or {}).get("injection_alerts", []) + att_alerts

            # Collect keywords across full thread conversation history + embeddings + RFC headers
            thread_ctx_text = " ".join(
                f"{tm.subject} {tm.body_text}" for tm in (msg.thread_messages or [])
            )
            extracted_kw = set(
                re.findall(
                    r"[a-z0-9]{3,}",
                    (
                        thread_ctx_text
                        + " "
                        + " ".join(c.get("evidence_quote", "") for c in analysis_dict.get("confirmed_requirements", []))
                    ).lower(),
                )
            )
            thread_proj_id = repo.get_thread_project_link(user_id, account_id, msg.provider_thread_id)
            header_proj_id = repo.get_header_matched_project(
                user_id,
                account_id,
                in_reply_to=msg.in_reply_to,
                references_header=msg.references_header,
            )
            existing_projects = repo.list_projects_for_matching(user_id)

            email_emb = await get_or_compute_embedding(
                repo=repo,
                user_id=user_id,
                resource_type="email_candidate",
                resource_id=msg.provider_message_id,
                text=f"{msg.subject}\n{body_source[:2500]}",
            )
            project_embeddings: Dict[str, List[float]] = {}
            for proj in existing_projects:
                proj_text = f"{proj.get('name', '')} {proj.get('project_type', '')} {proj.get('requirements_text', '')[:2500]}"
                p_emb = await get_or_compute_embedding(
                    repo=repo,
                    user_id=user_id,
                    resource_type="project",
                    resource_id=proj["id"],
                    text=proj_text,
                )
                project_embeddings[proj["id"]] = p_emb.vector

            match_decision = match_email_to_project(
                classification=cls.category,
                sender_email=msg.sender_email,
                subject=msg.subject,
                body_text=body_source,
                provider_thread_id=msg.provider_thread_id,
                thread_matched_project_id=thread_proj_id,
                header_matched_project_id=header_proj_id,
                extracted_keywords=extracted_kw,
                existing_projects=existing_projects,
                email_embedding=email_emb.vector,
                project_embeddings=project_embeddings,
            )

            conflicts_list: List[Dict[str, Any]] = []
            matched_proj = None
            if match_decision.matched_project_id:
                counters["updates_count"] += 1
                matched_proj = next(
                    (p for p in existing_projects if p["id"] == match_decision.matched_project_id), None
                )
                if matched_proj:
                    conflicts_list = detect_requirement_conflicts(
                        existing_reqs=matched_proj.get("active_requirements") or [],
                        incoming_confirmed=analysis_dict.get("confirmed_requirements") or [],
                    )
            else:
                if cls.category == "New Project Request" or match_decision.match_status in ("unmatched", "unassigned"):
                    counters["new_projects_count"] += 1
                else:
                    counters["updates_count"] += 1

            scope_report = _build_scope_change_report(
                classification=cls.category,
                analysis_dict=analysis_dict,
                conflicts=conflicts_list,
            )

            processed_ids.append(msg.provider_message_id)
            checkpoint = {
                **next_cursor,
                "last_committed_msg_id": msg.provider_message_id,
                "last_committed_sent_at": msg.sent_at,
                "committed_count": len(processed_ids),
            }

            decision_status_map = {
                "matched": "auto_confirmed",
                "needs_confirmation": "pending_confirmation",
                "unassigned": "unassigned",
            }
            match_rec_payload = {
                "suggested_project_id": match_decision.candidates[0].project_id if match_decision.candidates else match_decision.matched_project_id,
                "confidence": match_decision.confidence,
                "explanations": (
                    match_decision.candidates[0].reasons
                    if match_decision.candidates
                    else ([match_decision.reason] if match_decision.reason else [])
                ),
                "signals": match_decision.signals,
                "candidates": [
                    {
                        "project_id": c.project_id,
                        "project_name": c.project_name,
                        "score": c.score,
                        "semantic_score": c.signals.get("semantic_similarity", 0.0),
                        "reasons": c.reasons,
                        "signals": c.signals,
                    }
                    for c in match_decision.candidates
                ],
                "decision_status": decision_status_map.get(match_decision.match_status, "unassigned"),
            }

            committed_email_id = repo.commit_processed_email_tx(
                user_id=user_id,
                account_id=account_id,
                sync_job_id=job_id,
                provider_thread_id=msg.provider_thread_id,
                provider_message_id=msg.provider_message_id,
                internet_message_id=msg.internet_message_id,
                content_sha256=fingerprint,
                sender_email=msg.sender_email,
                sender_name=msg.sender_name,
                recipients=msg.recipients,
                subject=msg.subject,
                sent_at=msg.sent_at,
                sanitized_body_text=body_source,
                classification=cls.category,
                classification_confidence=cls.confidence,
                classification_evidence=cls.evidence_quotes,
                classification_rationale=cls.rationale,
                needs_manual_review=cls.needs_manual_review,
                injection_alerts=all_alerts,
                matched_project_id=match_decision.matched_project_id,
                candidate_project_ids=[c.project_id for c in match_decision.candidates],
                match_confidence=match_decision.confidence,
                match_reason=match_decision.reason,
                match_status=match_decision.match_status,
                processing_status="processed",
                approval_status="pending",
                analysis_dict=analysis_dict,
                conflicts_list=conflicts_list,
                scope_change_report=scope_report,
                checkpoint=checkpoint,
                counters=counters,
                in_reply_to=msg.in_reply_to,
                references_header=msg.references_header,
                match_record=match_rec_payload,
            )

            # Automatic Evidence Reconciliation when matched to an existing project
            if committed_email_id and match_decision.matched_project_id and cls.category in (
                "Requirement Clarification",
                "Client Requirements",
                "Existing Project Update",
                "Scope Change",
                "Client Approval",
                "Deadline Modification",
                "Client Feedback",
            ):
                reconcile_reply_with_project(
                    repo=repo,
                    user_id=user_id,
                    project_id=match_decision.matched_project_id,
                    synced_email_id=committed_email_id,
                    reply_text=body_source,
                    analysis_dict={
                        "confirmed": analysis_dict.get("confirmed_requirements") or [],
                        "unclear": analysis_dict.get("unclear_requirements") or [],
                    },
                    source_type="email_reconciliation",
                )
        except Exception as exc:
            counters["failed_items_count"] += 1
            repo.record_failed_email_job(
                user_id=user_id,
                account_id=account_id,
                sync_job_id=job_id,
                provider_message_id=msg.provider_message_id,
                payload=_raw_email_to_dict(msg),
                error_message=f"{type(exc).__name__}: {exc}",
            )

    return counters


async def _ensure_valid_access_token(
    *,
    repo: WorkspaceRepository,
    user_id: str,
    account: Dict[str, Any],
    transport: Optional[httpx.AsyncBaseTransport] = None,
) -> str:
    """Return valid access token, proactively refreshing when near/past expiration."""
    access_token = account.get("access_token") or ""
    refresh_token = account.get("refresh_token") or ""
    exp_raw = account.get("token_expires_at")
    needs_refresh = False
    if exp_raw:
        try:
            exp_dt = datetime.fromisoformat(exp_raw.replace("Z", "+00:00"))
            if exp_dt.tzinfo is None:
                exp_dt = exp_dt.replace(tzinfo=timezone.utc)
            if datetime.now(timezone.utc) >= exp_dt:
                needs_refresh = True
        except Exception:
            pass

    if not access_token or needs_refresh:
        refreshed = await refresh_oauth_token(account["provider"], refresh_token, transport=transport)
        repo.update_account_tokens(
            user_id=user_id,
            account_id=account["id"],
            access_token=refreshed["access_token"],
            refresh_token=refreshed.get("refresh_token"),
            token_expires_at=refreshed["expires_at"],
        )
        return refreshed["access_token"]
    return access_token


async def run_account_sync(
    *,
    repo: WorkspaceRepository,
    user_id: str,
    account_id: str,
    idempotency_key: str,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    sender_filters: Optional[List[str]] = None,
    max_messages: Optional[int] = None,
    prefer_llm: bool = True,
    transport: Optional[httpx.AsyncBaseTransport] = None,
) -> Dict[str, Any]:
    """Execute one idempotent, concurrent-safe incremental sync cycle."""
    lock = _get_account_lock(account_id)
    async with lock:
        account = repo.get_email_account(user_id, account_id, include_secrets=True)
        if not account:
            raise ValueError("Connected email account not found for current user.")

        job, is_new = repo.create_or_get_sync_job(
            user_id=user_id,
            account_id=account_id,
            idempotency_key=idempotency_key,
        )
        if not is_new:
            return {"job": job, "deduplicated_or_concurrent": True}

        if date_from is not None or date_to is not None or sender_filters is not None:
            repo.update_account_filters(
                user_id=user_id,
                account_id=account_id,
                date_from=date_from if date_from is not None else account.get("filter_date_from"),
                date_to=date_to if date_to is not None else account.get("filter_date_to"),
                senders=sender_filters if sender_filters is not None else account.get("filter_senders", []),
            )

        eff_date_from = date_from if date_from is not None else account.get("filter_date_from")
        eff_date_to = date_to if date_to is not None else account.get("filter_date_to")
        eff_senders = sender_filters if sender_filters is not None else account.get("filter_senders", [])
        eff_max = min(max_messages or settings.email_sync_max_messages, 100)

        counters = {
            "total_scanned": 0,
            "relevant_count": 0,
            "ignored_count": 0,
            "new_projects_count": 0,
            "updates_count": 0,
            "failed_items_count": 0,
        }

        async def _refresh_callback() -> str:
            ref = await refresh_oauth_token(
                account["provider"], account.get("refresh_token") or "", transport=transport
            )
            repo.update_account_tokens(
                user_id=user_id,
                account_id=account_id,
                access_token=ref["access_token"],
                refresh_token=ref.get("refresh_token"),
                token_expires_at=ref["expires_at"],
            )
            return ref["access_token"]

        try:
            token = await _ensure_valid_access_token(
                repo=repo, user_id=user_id, account=account, transport=transport
            )
            cursor = account.get("sync_cursor") or {}
            if account["provider"] == "google":
                batch = await fetch_gmail_messages(
                    access_token=token,
                    refresh_fn=_refresh_callback,
                    cursor=cursor,
                    date_from=eff_date_from,
                    date_to=eff_date_to,
                    sender_filters=eff_senders,
                    max_messages=eff_max,
                    transport=transport,
                )
            elif account["provider"] == "microsoft":
                batch = await fetch_outlook_messages(
                    access_token=token,
                    refresh_fn=_refresh_callback,
                    cursor=cursor,
                    date_from=eff_date_from,
                    date_to=eff_date_to,
                    sender_filters=eff_senders,
                    max_messages=eff_max,
                    transport=transport,
                )
            else:
                raise ValueError(f"Unsupported provider: {account['provider']}")

            counters = await process_fetched_emails(
                repo=repo,
                user_id=user_id,
                account_id=account_id,
                provider=account["provider"],
                job_id=job["id"],
                emails=batch.emails,
                next_cursor=batch.next_cursor,
                prefer_llm=prefer_llm,
            )
            final_status = "partial" if counters["failed_items_count"] > 0 else "completed"
            repo.finalize_sync_job(
                user_id=user_id,
                account_id=account_id,
                sync_job_id=job["id"],
                status=final_status,
                counters=counters,
                cursor=batch.next_cursor,
            )
        except EmailAuthExpiredError as exc:
            repo.update_account_status(user_id, account_id, "expired", str(exc))
            repo.finalize_sync_job(
                user_id=user_id,
                account_id=account_id,
                sync_job_id=job["id"],
                status="failed",
                counters=counters,
                error_message=str(exc),
            )
        except (EmailAPIError, Exception) as exc:
            repo.finalize_sync_job(
                user_id=user_id,
                account_id=account_id,
                sync_job_id=job["id"],
                status="failed",
                counters=counters,
                error_message=str(exc),
            )

        updated_job = repo.get_sync_job(user_id, job["id"])
        return {"job": updated_job, "deduplicated_or_concurrent": False}


def start_background_sync(
    *,
    repo: WorkspaceRepository,
    user_id: str,
    account_id: str,
    idempotency_key: str,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    sender_filters: Optional[List[str]] = None,
    prefer_llm: bool = True,
) -> Dict[str, Any]:
    """Queue sync job cleanly in the event loop without duplicating running jobs."""
    account = repo.get_email_account(user_id, account_id, include_secrets=False)
    if not account:
        raise ValueError("Connected email account not found for current user.")

    # Check if an active task is already running before spawning
    existing_task = _BACKGROUND_TASKS.get(account_id)
    if existing_task and not existing_task.done():
        dash = repo.get_dashboard_metrics(user_id)
        if dash.get("latest_job") and dash["latest_job"]["status"] == "running":
            return {"job": dash["latest_job"], "queued": False, "already_running": True}

    task = asyncio.create_task(
        run_account_sync(
            repo=repo,
            user_id=user_id,
            account_id=account_id,
            idempotency_key=idempotency_key,
            date_from=date_from,
            date_to=date_to,
            sender_filters=sender_filters,
            prefer_llm=prefer_llm,
        )
    )
    _BACKGROUND_TASKS[account_id] = task
    return {"queued": True, "already_running": False, "idempotency_key": idempotency_key}


async def retry_failed_email_jobs(
    *,
    repo: WorkspaceRepository,
    user_id: str,
    account_id: Optional[str] = None,
    prefer_llm: bool = True,
) -> Dict[str, Any]:
    """Replay persisted failed_email_jobs cleanly after transient DB/API recovery."""
    failed = repo.list_failed_jobs(user_id, account_id=account_id)
    recovered = 0
    still_failed = 0
    for fjob in failed:
        acc = repo.get_email_account(user_id, fjob["account_id"], include_secrets=False)
        if not acc:
            continue
        try:
            raw_payload = json.loads(decrypt_secret(fjob["payload_json"]))
            email_obj = _dict_to_raw_email(raw_payload)
            res = await process_fetched_emails(
                repo=repo,
                user_id=user_id,
                account_id=fjob["account_id"],
                provider=acc["provider"],
                job_id=fjob["sync_job_id"] or f"retry-{fjob['id']}",
                emails=[email_obj],
                next_cursor=acc.get("sync_cursor") or {},
                prefer_llm=prefer_llm,
            )
            if res["failed_items_count"] == 0:
                recovered += 1
            else:
                still_failed += 1
        except Exception:
            still_failed += 1
    return {"retried_total": len(failed), "recovered": recovered, "still_failed": still_failed}
