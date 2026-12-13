"""API Integration, Mocked Ollama, Error Recovery & Security Tests."""

import json
import sys
from pathlib import Path
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.main import app

client = TestClient(app)


def test_health_and_model_status():
    r_health = client.get("/api/health")
    assert r_health.status_code == 200
    body = r_health.json()
    assert body["status"] == "ok"
    assert body["stateless"] is True
    assert body["persistent_db"] is False

    r_status = client.get("/api/model-status")
    assert r_status.status_code == 200
    assert r_status.json()["fallback_available"] is True


def test_analyze_and_clarify_workflow():
    raw = "Build a modern website quickly for my bakery."
    r = client.post("/api/analyze", json={"raw_text": raw, "prefer_llm": False})
    assert r.status_code == 200
    data = r.json()
    initial_score = data["readiness"]["score"]
    assert data["inference"]["mode"] == "deterministic_fallback"
    assert data["ingested"]["raw_text"] == raw

    # Submit client clarifications for missing slots -> readiness should improve while raw_text stays immutable
    r_clar = client.post(
        "/api/clarify",
        json={
            "raw_text": raw,
            "prefer_llm": False,
            "clarifications": [
                {"question_id": "Q-001", "linked_slot": "budget", "question": "Budget?", "answer": "$3,500 fixed"},
                {"question_id": "Q-002", "linked_slot": "timeline", "question": "Launch date?", "answer": "June 30, 2026"},
                {"question_id": "Q-003", "linked_slot": "deliverables", "question": "Pages?", "answer": "5 pages: Home, Menu, About, Catering, Contact"},
                {"question_id": "Q-004", "linked_slot": "content_ownership", "question": "Content?", "answer": "Client supplies text & photos by June 10"},
                {"question_id": "Q-005", "linked_slot": "definition_of_done", "question": "DoD?", "answer": "Approved by owner Maya"},
            ],
        },
    )
    assert r_clar.status_code == 200
    clar_data = r_clar.json()
    assert clar_data["ingested"]["raw_text"] == raw
    assert clar_data["readiness"]["score"] > initial_score


def test_validate_endpoint_rejects_hallucinations():
    raw = "Need a simple contact form for our dental clinic."
    r = client.post(
        "/api/validate",
        json={
            "raw_text": raw,
            "candidates": [
                {
                    "id": "LLM-1",
                    "ontology_slot": "functional_requirements",
                    "title": "Stripe Billing",
                    "description": "Accept credit cards with Stripe",
                    "evidence_quote": "Stripe billing",
                    "claimed_state": "confirmed",
                    "extraction_source": "ollama_llm",
                },
                {
                    "id": "LLM-2",
                    "ontology_slot": "deliverables",
                    "title": "Contact form",
                    "description": "Dental clinic contact form",
                    "evidence_quote": "contact form",
                    "claimed_state": "confirmed",
                    "extraction_source": "ollama_llm",
                },
            ],
        },
    )
    assert r.status_code == 200
    body = r.json()
    assert body["rejected_count"] == 1
    assert len(body["confirmed"]) == 1
    assert body["confirmed"][0]["evidence_quote"] == "contact form"


def test_readiness_endpoint_custom_thresholds():
    r = client.post(
        "/api/readiness",
        json={
            "confirmed_count": 10,
            "unclear_count": 1,
            "missing_mandatory_count": 0,
            "missing_recommended_count": 1,
            "contradiction_count": 0,
            "has_acceptance_criteria": True,
            "has_client_dependencies_resolved": True,
            "blocking_questions_count": 0,
            "thresholds": {"not_ready_max": 39, "clarification_required_max": 69, "nearly_ready_max": 89},
        },
    )
    assert r.status_code == 200
    assert r.json()["score"] >= 80


def test_mocked_ollama_integration_with_verification_gate():
    """Verify real Stage 3 Ollama path passes through Stage 4 verification gate."""
    raw = "Build a 5-page clinic website with a contact form."

    fake_ollama_resp = {
        "project_type": "marketing_website",
        "candidates": [
            {
                "ontology_slot": "deliverables",
                "title": "5-page clinic website",
                "description": "Build a 5-page clinic website",
                "evidence_quote": "5-page clinic website",
                "claimed_state": "confirmed",
            },
            {
                "ontology_slot": "integrations",
                "title": "Hallucinated EHR Sync",
                "description": "Integrate Epic EHR API",
                "evidence_quote": "Epic EHR integration",
                "claimed_state": "confirmed",
            },
        ],
    }

    with patch("app.pipeline.llm_extractor.check_ollama_status", new=AsyncMock(return_value={"available": True, "active_model": "qwen2.5:7b"})):
        with patch("httpx.AsyncClient.post", new=AsyncMock(return_value=type("R", (), {
            "status_code": 200,
            "raise_for_status": lambda self: None,
            "json": lambda self: {"message": {"content": json.dumps(fake_ollama_resp)}},
        })())):
            r = client.post("/api/analyze", json={"raw_text": raw, "prefer_llm": True})
            assert r.status_code == 200
            data = r.json()
            assert data["inference"]["mode"] == "ollama"
            assert data["inference"]["model_name"] == "qwen2.5:7b"
            # Hallucinated Epic EHR claim must be blocked!
            assert not any("EHR" in c["title"] for c in data["confirmed_requirements"])
            assert any(a["decision"] == "REJECTED_UNGROUNDED_QUOTE" for a in data["verification_audit"])


def test_error_recovery_invalid_inputs():
    r_empty = client.post("/api/analyze", json={"raw_text": "   "})
    assert r_empty.status_code == 400
    r_huge = client.post("/api/analyze", json={"raw_text": "x" * 26000})
    assert r_huge.status_code == 422


def test_vercel_entrypoint_and_no_cache_headers():
    root = Path(__file__).resolve().parents[2]
    sys.path.insert(0, str(root))
    from api.index import app as vercel_app

    vc = TestClient(vercel_app)
    r = vc.get("/api/health")
    assert r.status_code == 200
    assert r.json()["service"] == "IntentLock"
    assert "no-store" in r.headers.get("cache-control", "")


def test_live_benchmark_endpoint_reports_measured_metrics():
    r = client.get("/api/benchmark")
    assert r.status_code == 200
    data = r.json()
    measured = data["measured"]
    assert measured["total_cases"] == 50
    assert measured["unsupported_confirmed_items"] == 0
    assert measured["evidence_offset_failures"] == 0
    assert measured["ambiguity_recall_pct"] >= 95.0
    assert measured["injection_guard_detection_rate_pct"] == 100.0
    assert data["targets"]["unsupported_confirmed_rate_pct"] == 0.0

