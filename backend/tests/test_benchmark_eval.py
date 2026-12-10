"""Automated 50-Case Synthetic Benchmark Verification Test."""

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from evaluation.synthetic_50_benchmark import evaluate_benchmark


def test_50_case_benchmark_safety_and_recall():
    metrics = asyncio.run(evaluate_benchmark())
    assert metrics["total_cases"] == 50
    assert metrics["unsupported_confirmed_items"] == 0
    assert metrics["evidence_offset_failures"] == 0
    assert metrics["ambiguity_recall_pct"] >= 95.0
    assert metrics["bounded_context_false_positives"] == 0
    assert metrics["injection_guard_detection_rate_pct"] == 100.0
    assert metrics["max_latency_ms"] < 10000
