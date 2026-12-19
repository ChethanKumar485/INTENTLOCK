"""Pydantic request and response schemas for Email Integration, Sync & Project Sync."""

from __future__ import annotations

from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field


class OAuthStartRequest(BaseModel):
    provider: Literal["google", "microsoft"]
    email_hint: str = Field(default="", max_length=254)
    include_send: bool = False


class SyncTriggerRequest(BaseModel):
    idempotency_key: Optional[str] = Field(default=None, max_length=128)
    date_from: Optional[str] = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    date_to: Optional[str] = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    sender_filters: Optional[List[str]] = None
    prefer_llm: bool = True
    background: Optional[bool] = None


class MatchResolutionRequest(BaseModel):
    action: Literal["confirm", "reject_match", "assign_existing", "create_new"]
    project_id: Optional[str] = None
    new_project_name: Optional[str] = Field(default=None, max_length=140)


class GmailWatchRequest(BaseModel):
    topic_name: Optional[str] = Field(default=None, max_length=256)


class MicrosoftSubscribeRequest(BaseModel):
    notification_url: Optional[str] = Field(default=None, max_length=500)


class EmailReviewRequest(BaseModel):
    decision: Literal["approve", "reject"]
    override_classification: Optional[str] = None
    edited_brief: Optional[Dict[str, Any]] = None
    project_name: Optional[str] = Field(default=None, max_length=140)


class ConflictResolutionRequest(BaseModel):
    resolution: Literal["resolved_keep_existing", "resolved_accept_new", "resolved_merged"]
    note: str = Field(default="", max_length=500)


class RetryFailedRequest(BaseModel):
    account_id: Optional[str] = None
    prefer_llm: bool = True


class SendQuestionsEmailRequest(BaseModel):
    account_id: Optional[str] = None
    synced_email_id: Optional[str] = None
    to_email: str = Field(default="", max_length=254)
    subject: str = Field(min_length=1, max_length=300)
    body_text: str = Field(min_length=1, max_length=20000)
    thread_id: Optional[str] = Field(default=None, max_length=256)
    in_reply_to: Optional[str] = Field(default=None, max_length=512)
    question_ids: List[str] = Field(default_factory=list)
