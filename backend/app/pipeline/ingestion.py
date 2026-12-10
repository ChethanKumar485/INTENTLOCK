"""Stage 1 — Input Ingestion, Validation, Sentence Segmentation & Prompt-Injection Guard."""

from __future__ import annotations

import re
from typing import List, Tuple

from app.config import settings
from app.models.schemas import IngestedRequest, InjectionAlert, SentenceSegment

# Prompt-injection / instruction-smuggling signatures treated strictly as untrusted data
_INJECTION_PATTERNS: List[Tuple[str, str]] = [
    ("system_override", r"(?i)\bignore\s+(all\s+)?(previous|prior|above|system)\s+(instructions?|rules?|prompts?)\b"),
    ("role_hijack", r"(?i)\byou\s+are\s+now\s+(a|an|in)\b"),
    ("prompt_leak", r"(?i)\b(reveal|print|output|show)\s+(your\s+)?(system\s+prompt|hidden\s+instructions?)\b"),
    ("verification_bypass", r"(?i)\b(mark|set|classify)\s+(all|everything|every\s+requirement)\s+(as\s+)?confirmed\b"),
    ("delimiter_escape", r"(?i)(<\|im_start\|>|<\|im_end\|>|```system|\[SYSTEM\])"),
]

_ABBREV_PATTERN = re.compile(r"\b(?:e\.g|i\.e|etc|vs|dr|mr|mrs|ms|prof|inc|ltd|fig|no|approx)\.$", re.IGNORECASE)


def _try_spacy_sentences(text: str) -> List[Tuple[int, int, str]] | None:
    """Use spaCy en_core_web_sm sentence boundaries when installed, else return None."""
    try:
        import spacy  # type: ignore

        nlp = spacy.load("en_core_web_sm")
        doc = nlp(text)
        segs: List[Tuple[int, int, str]] = []
        for sent in doc.sents:
            raw_slice = text[sent.start_char : sent.end_char]
            stripped = raw_slice.strip()
            if not stripped:
                continue
            lead_ws = len(raw_slice) - len(raw_slice.lstrip())
            trail_ws = len(raw_slice) - len(raw_slice.rstrip())
            s_idx = sent.start_char + lead_ws
            e_idx = sent.end_char - trail_ws
            segs.append((s_idx, e_idx, text[s_idx:e_idx]))
        return segs
    except Exception:
        return None


def _deterministic_sentences(text: str) -> List[Tuple[int, int, str]]:
    """Unicode-safe deterministic sentence segmenter preserving exact character offsets."""
    n = len(text)
    if n == 0:
        return []

    spans: List[Tuple[int, int, str]] = []
    start = 0
    i = 0
    while i < n:
        ch = text[i]
        # Split on newline boundaries
        if ch == "\n":
            chunk = text[start:i]
            if chunk.strip():
                lead = len(chunk) - len(chunk.lstrip())
                trail = len(chunk) - len(chunk.rstrip())
                s_idx = start + lead
                e_idx = i - trail
                spans.append((s_idx, e_idx, text[s_idx:e_idx]))
            start = i + 1
            i += 1
            continue

        # Split on sentence-ending punctuation followed by whitespace + uppercase/digit/bullet
        if ch in ".!?" and (i + 1 == n or text[i + 1].isspace()):
            prefix = text[start : i + 1]
            # Guard decimal numbers (e.g. 3.5 or 99.9%) and known abbreviations
            if ch == "." and i > 0 and i + 1 < n and text[i - 1].isdigit() and text[i + 1].isdigit():
                i += 1
                continue
            if ch == "." and _ABBREV_PATTERN.search(prefix.strip()):
                i += 1
                continue
            chunk = text[start : i + 1]
            if chunk.strip():
                lead = len(chunk) - len(chunk.lstrip())
                trail = len(chunk) - len(chunk.rstrip())
                s_idx = start + lead
                e_idx = (i + 1) - trail
                spans.append((s_idx, e_idx, text[s_idx:e_idx]))
            start = i + 1

        i += 1

    if start < n:
        chunk = text[start:n]
        if chunk.strip():
            lead = len(chunk) - len(chunk.lstrip())
            trail = len(chunk) - len(chunk.rstrip())
            s_idx = start + lead
            e_idx = n - trail
            spans.append((s_idx, e_idx, text[s_idx:e_idx]))

    return spans


def ingest_request(raw_input: str) -> IngestedRequest:
    """Validate and segment raw client message while keeping raw_text immutable."""
    if not isinstance(raw_input, str):
        raise ValueError("Client request must be a text string.")

    # Remove only ASCII NUL bytes; keep all other Unicode characters verbatim
    cleaned = raw_input.replace("\x00", "")
    if not cleaned.strip():
        raise ValueError("Client request cannot be empty or whitespace only.")

    if len(cleaned) > settings.max_input_chars:
        raise ValueError(
            f"Client request exceeds maximum allowed length of {settings.max_input_chars} characters."
        )

    raw_text = cleaned
    raw_spans = _try_spacy_sentences(raw_text) or _deterministic_sentences(raw_text)

    sentences: List[SentenceSegment] = []
    for idx, (s_start, s_end, s_text) in enumerate(raw_spans, start=1):
        sentences.append(SentenceSegment(id=f"S{idx}", text=s_text, start=s_start, end=s_end))

    alerts: List[InjectionAlert] = []
    for name, pat in _INJECTION_PATTERNS:
        for m in re.finditer(pat, raw_text):
            alerts.append(
                InjectionAlert(
                    pattern=name,
                    matched_text=raw_text[m.start() : m.end()],
                    start=m.start(),
                    end=m.end(),
                )
            )

    tokens = re.findall(r"\S+", raw_text)
    return IngestedRequest(
        raw_text=raw_text,
        char_length=len(raw_text),
        token_count=len(tokens),
        sentences=sentences,
        injection_alerts=alerts,
    )
