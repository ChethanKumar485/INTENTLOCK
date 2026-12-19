"""Remote lightweight embedding client (BGE-small / MiniLM) with deterministic vector fallback & DB caching."""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import math
import re
from typing import Any, Dict, List, Optional

import httpx

from app.config import resolve_embedding_config

_DETERMINISTIC_DIM = 256


@dataclass
class EmbeddingResult:
    vector: List[float]
    model: str
    provider_mode: str  # "hosted_embedding" | "lexical_ngram_projection"
    text_sha256: str


def cosine_similarity(vec_a: List[float], vec_b: List[float]) -> float:
    """Compute cosine similarity safely between two equal-dimension float vectors."""
    if not vec_a or not vec_b or len(vec_a) != len(vec_b):
        return 0.0
    dot = sum(a * b for a, b in zip(vec_a, vec_b))
    na = math.sqrt(sum(a * a for a in vec_a))
    nb = math.sqrt(sum(b * b for b in vec_b))
    if na <= 0.0 or nb <= 0.0:
        return 0.0
    return max(0.0, min(1.0, dot / (na * nb)))


def _deterministic_ngram_vector(text: str) -> List[float]:
    """Build an L2-normalized 256-dim word + character-trigram projection for zero-dependency similarity."""
    vec = [0.0] * _DETERMINISTIC_DIM
    norm = re.sub(r"\s+", " ", (text or "").lower()).strip()
    if not norm:
        return vec
    words = re.findall(r"[a-z0-9]{2,}", norm)
    features: List[tuple[str, float]] = [(f"w:{w}", 1.5) for w in words]
    for w in words:
        if len(w) >= 3:
            for i in range(len(w) - 2):
                features.append((f"c:{w[i:i+3]}", 0.5))
    for i in range(len(words) - 1):
        features.append((f"b:{words[i]}_{words[i+1]}", 1.8))

    for feat, weight in features:
        digest = hashlib.blake2b(feat.encode("utf-8"), digest_size=8).digest()
        idx = int.from_bytes(digest[:4], "big") % _DETERMINISTIC_DIM
        sign = 1.0 if (digest[4] & 1) == 0 else -1.0
        vec[idx] += sign * weight

    mag = math.sqrt(sum(v * v for v in vec))
    if mag > 0.0:
        vec = [round(v / mag, 6) for v in vec]
    return vec


async def embed_text(
    text: str,
    *,
    transport: Optional[httpx.AsyncBaseTransport] = None,
) -> EmbeddingResult:
    """Compute embedding vector using hosted BGE/MiniLM endpoint when configured, else deterministic projection."""
    clean = (text or "").strip()[:6000]
    text_hash = hashlib.sha256(clean.encode("utf-8")).hexdigest()
    provider, base_url, api_key, model = resolve_embedding_config()

    if provider and base_url and api_key and clean:
        headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
        try:
            async with httpx.AsyncClient(timeout=4.0, transport=transport) as client:
                if provider == "huggingface":
                    url = f"{base_url.rstrip('/')}/{model}"
                    resp = await client.post(url, headers=headers, json={"inputs": clean})
                    resp.raise_for_status()
                    raw = resp.json()
                    vec = raw[0] if isinstance(raw, list) and raw and isinstance(raw[0], list) else raw
                else:
                    url = f"{base_url.rstrip('/')}/embeddings"
                    resp = await client.post(url, headers=headers, json={"model": model, "input": clean})
                    resp.raise_for_status()
                    data = resp.json()
                    items = data.get("data") or []
                    vec = items[0].get("embedding") if items else None

                if isinstance(vec, list) and len(vec) >= 16:
                    flt = [float(x) for x in vec]
                    mag = math.sqrt(sum(v * v for v in flt))
                    if mag > 0:
                        flt = [round(v / mag, 6) for v in flt]
                    return EmbeddingResult(
                        vector=flt,
                        model=model,
                        provider_mode="hosted_embedding",
                        text_sha256=text_hash,
                    )
        except Exception:
            # Safe degradation when remote embedding endpoint is unreachable or throttled
            pass

    return EmbeddingResult(
        vector=_deterministic_ngram_vector(clean),
        model="lexical-ngram-256",
        provider_mode="lexical_ngram_projection",
        text_sha256=text_hash,
    )


async def get_or_compute_embedding(
    repo: Any,
    *,
    user_id: str,
    resource_type: str,
    resource_id: str,
    text: str,
    transport: Optional[httpx.AsyncBaseTransport] = None,
) -> EmbeddingResult:
    """Return cached embedding vector when text_sha256 & model match; otherwise compute & persist."""
    clean = (text or "").strip()[:6000]
    text_hash = hashlib.sha256(clean.encode("utf-8")).hexdigest()
    provider, _, api_key, configured_model = resolve_embedding_config()
    expected_model = configured_model if (provider and api_key) else "lexical-ngram-256"

    cached = repo.get_cached_embedding(
        user_id=user_id,
        resource_type=resource_type,
        resource_id=resource_id,
        model=expected_model,
        text_sha256=text_hash,
    )
    if cached:
        return EmbeddingResult(
            vector=cached,
            model=expected_model,
            provider_mode="hosted_embedding" if expected_model != "lexical-ngram-256" else "lexical_ngram_projection",
            text_sha256=text_hash,
        )

    res = await embed_text(clean, transport=transport)
    repo.upsert_embedding(
        user_id=user_id,
        resource_type=resource_type,
        resource_id=resource_id,
        model=res.model,
        vector=res.vector,
        text_sha256=res.text_sha256,
    )
    return res
