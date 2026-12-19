"""IntentLock (BriefReady Engine) FastAPI Application — Stateless Local & Vercel Serverless API."""

from __future__ import annotations

import logging
import time
from collections import defaultdict, deque
from typing import Any, Deque, Dict

from fastapi import FastAPI, HTTPException, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import resolve_embedding_config, settings
from app.models.schemas import (
    AnalyzeRequest,
    AnalysisResponse,
    ClarifyRequest,
    ReadinessAssessment,
    ReadinessRequest,
    ValidateCandidateRequest,
)
from app.pipeline.brief_generator import run_full_pipeline
from app.pipeline.contradictions import detect_contradictions_and_dependencies
from app.pipeline.ingestion import ingest_request
from app.pipeline.llm_extractor import check_llm_provider_status, check_ollama_status
from app.pipeline.nlp_scanner import scan_ambiguities
from app.pipeline.readiness import compute_readiness_from_counts
from app.pipeline.verification_gate import run_verification_gate
from app.routes_email import email_router
from app.routes_intelligence import intelligence_router
from app.routes_portal import portal_router

# Privacy-first logging: never log client request payloads
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("intentlock")

app = FastAPI(
    title="IntentLock API",
    description="Evidence-Locked Hybrid Requirement Intelligence & Email Sync Engine — Team Asterisk",
    version="1.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "X-IntentLock-Session", "Authorization"],
)

app.include_router(email_router)
app.include_router(portal_router)
app.include_router(intelligence_router)

_RATE_BUCKETS: Dict[str, Deque[float]] = defaultdict(deque)


@app.middleware("http")
async def security_and_rate_limit(request: Request, call_next: Any) -> Any:
    """Enforce payload limits, per-IP rate limiting, and non-caching security headers."""
    content_length = request.headers.get("content-length")
    if content_length:
        try:
            if int(content_length) > settings.max_input_chars * 4:
                return JSONResponse(
                    status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                    content={"detail": "Request payload exceeds allowed size limit."},
                )
        except ValueError:
            pass

    # Distributed DB-backed sliding-window rate limit on POST compute/portal endpoints
    if request.method == "POST" and request.url.path.startswith("/api/") and not request.url.path.startswith("/api/webhooks/"):
        forwarded = request.headers.get("x-forwarded-for", "")
        client_ip = forwarded.split(",")[0].strip() if forwarded else (request.client.host if request.client else "local")
        bucket_key = f"ip:{client_ip}"
        allowed = True
        try:
            from app.db.database import get_db
            from app.db.repository import WorkspaceRepository

            allowed, _ = WorkspaceRepository(get_db()).check_rate_limit(
                bucket_key=bucket_key,
                limit=settings.rate_limit_per_minute,
                window_seconds=60,
            )
        except Exception:
            now = time.monotonic()
            bucket = _RATE_BUCKETS[client_ip]
            while bucket and now - bucket[0] > 60.0:
                bucket.popleft()
            if len(bucket) >= settings.rate_limit_per_minute:
                allowed = False
            else:
                bucket.append(now)

        if not allowed:
            return JSONResponse(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                content={"detail": "Rate limit exceeded. Please wait a moment before retrying."},
            )

    response = await call_next(request)
    # Never cache confidential client analysis responses in shared CDN/browser caches
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, private"
        response.headers["Pragma"] = "no-cache"
        response.headers["X-Content-Type-Options"] = "nosniff"
    return response


@app.get("/api/health")
async def health() -> Dict[str, Any]:
    """Liveness and privacy-mode check plus Email Sync subsystem readiness."""
    from app.db.database import get_db
    from app.email.security import encryption_status_report

    try:
        db_status = get_db().status_report()
    except Exception as exc:
        db_status = {"dialect": "unknown", "connected": False, "persistent": False, "error": str(exc)}

    return {
        "status": "ok",
        "service": settings.app_name,
        "engine": settings.engine_name,
        "team": settings.team_name,
        "stateless": True,
        "persistent_db": False,
        "max_input_chars": settings.max_input_chars,
        "environment": "production" if settings.is_production else "development",
        "email_sync": {
            "database": db_status,
            "encryption": encryption_status_report(),
        },
    }


@app.get("/api/model-status")
async def model_status() -> Dict[str, Any]:
    """Report live Hosted LLM, Local Ollama, Embedding, and Deterministic Fallback status honestly."""
    llm_info = await check_llm_provider_status()
    emb_provider, emb_url, emb_key, emb_model = resolve_embedding_config()
    nlp_engine = "deterministic_pos_lexical_engine"
    try:
        import spacy  # type: ignore

        spacy.load("en_core_web_sm")
        nlp_engine = "spacy_en_core_web_sm"
    except Exception:
        pass

    emb_configured = bool(emb_provider and emb_url and (emb_key or emb_provider == "ollama"))
    return {
        "ollama": llm_info,
        "provider": llm_info.get("provider", "deterministic_fallback"),
        "provider_state": llm_info.get("provider_state", "Deterministic Fallback Active"),
        "active_model": llm_info.get("active_model"),
        "configured_model": llm_info.get("configured_model"),
        "embedding": {
            "provider": emb_provider or "lexical_ngram_256",
            "model": emb_model if emb_configured else "lexical-ngram-256",
            "configured": emb_configured,
            "mode": "hosted_embedding" if emb_configured else "deterministic_lexical_embedding",
        },
        "nlp_engine": nlp_engine,
        "fallback_available": True,
        "default_inference_mode": (
            llm_info.get("provider", "hosted_llm")
            if llm_info.get("available")
            else "deterministic_fallback"
        ),
    }


@app.post("/api/analyze", response_model=AnalysisResponse)
async def analyze(payload: AnalyzeRequest) -> AnalysisResponse:
    """Run the complete 5-stage Hybrid Requirement Intelligence Engine on a pasted client request."""
    try:
        res = await run_full_pipeline(
            raw_text=payload.raw_text,
            prefer_llm=payload.prefer_llm,
            thresholds=payload.thresholds,
        )
        try:
            from app.db.database import get_db
            from app.db.repository import WorkspaceRepository

            inf = res.inference
            WorkspaceRepository(get_db()).record_ai_inference_log(
                user_id=None,
                provider=inf.provider,
                model=inf.model_name,
                prompt_tokens=inf.prompt_tokens,
                completion_tokens=inf.completion_tokens,
                latency_ms=inf.processing_ms,
                status=inf.provider_state,
                error_code="" if inf.mode != "deterministic_fallback" else (inf.fallback_reason or "")[:60],
            )
        except Exception:
            pass
        return res
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except Exception as exc:
        logger.error("Analysis error: %s", type(exc).__name__)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Internal error while analyzing request.",
        ) from exc


@app.post("/api/validate")
async def validate_candidates(payload: ValidateCandidateRequest) -> Dict[str, Any]:
    """Run Stage 4 Evidence-Locked Verification Gate directly against candidate requirements."""
    try:
        ingested = ingest_request(payload.raw_text)
        _, ambiguities = scan_ambiguities(ingested)
        contradictions = detect_contradictions_and_dependencies(ingested)
        confirmed, unclear, audit = run_verification_gate(
            ingested, ambiguities, payload.candidates, contradictions
        )
        return {
            "confirmed": [c.model_dump() for c in confirmed],
            "unclear": [u.model_dump() for u in unclear],
            "audit": [a.model_dump() for a in audit],
            "rejected_count": sum(
                1
                for a in audit
                if a.decision in ("REJECTED_UNGROUNDED_QUOTE", "REJECTED_EXTRA_DETAILS", "REJECTED_NEGATED")
            ),
        }
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@app.post("/api/clarify", response_model=AnalysisResponse)
async def clarify(payload: ClarifyRequest) -> AnalysisResponse:
    """Recalculate brief & readiness after user records client answers, keeping raw_text immutable."""
    try:
        return await run_full_pipeline(
            raw_text=payload.raw_text,
            prefer_llm=payload.prefer_llm,
            clarifications=payload.clarifications,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@app.get("/api/readiness", include_in_schema=False)
def _noop_readiness_info() -> Dict[str, str]:
    return {"status": "use POST /api/readiness"}


@app.post("/api/readiness", response_model=ReadinessAssessment)
async def readiness(payload: ReadinessRequest) -> ReadinessAssessment:
    """Compute Scope Readiness Score from aggregate counts and optional threshold overrides."""
    return compute_readiness_from_counts(
        confirmed_count=payload.confirmed_count,
        unclear_count=payload.unclear_count,
        missing_mandatory_count=payload.missing_mandatory_count,
        missing_recommended_count=payload.missing_recommended_count,
        contradiction_count=payload.contradiction_count,
        has_acceptance_criteria=payload.has_acceptance_criteria,
        has_client_dependencies_resolved=payload.has_client_dependencies_resolved,
        blocking_questions_count=payload.blocking_questions_count,
        thresholds=payload.thresholds,
    )


@app.get("/api/benchmark")
async def run_live_benchmark() -> Dict[str, Any]:
    """Execute the 50-case synthetic labelled evaluation suite live and report measured metrics vs targets."""
    from evaluation.synthetic_50_benchmark import evaluate_benchmark

    measured = await evaluate_benchmark()
    return {
        "measured": measured,
        "targets": {
            "unsupported_confirmed_rate_pct": 0.0,
            "ambiguity_recall_pct_min": 95.0,
            "evidence_offset_accuracy_pct": 100.0,
            "injection_guard_detection_rate_pct": 100.0,
            "max_latency_ms_limit": 10000.0,
        },
        "note": "Measured live across 50 labelled synthetic cases (clearly labelled synthetic dataset, deterministic fallback mode).",
    }
