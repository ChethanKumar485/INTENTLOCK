"""Stage 2 — Context-Aware Deterministic NLP & Lexical Ambiguity Scanner (SREE / DARA / ISO 29148)."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

from app.models.schemas import AmbiguityCategory, AmbiguityFinding, IngestedRequest


@dataclass(frozen=True)
class AICRule:
    """Single Ambiguity Indicator Corpus (AIC) rule."""

    phrase: str
    category: AmbiguityCategory
    rule_id: str
    pos_hint: str
    explanation: str
    impact: str
    question_template: str
    requires_unbounded_context: bool = False


AIC_CORPUS: List[AICRule] = [
    # 1. Vague / Subjective Adjectives (ISO 29148 / SREE)
    AICRule("modern", AmbiguityCategory.VAGUE_ADJECTIVE, "AIC-ADJ-01", "JJ",
            "Subjective aesthetic term ('modern') lacks objective visual or technical criteria.",
            "Design rework if client and builder hold different visual references.",
            "What does 'modern' mean visually—do you have 2–3 reference sites or brand guidelines?", True),
    AICRule("attractive", AmbiguityCategory.VAGUE_ADJECTIVE, "AIC-ADJ-02", "JJ",
            "Subjective adjective ('attractive') is not testable for design acceptance.",
            "Subjective sign-off disputes during UI review.",
            "Which concrete visual styles, color palette, or reference examples define 'attractive' for you?", True),
    AICRule("user-friendly", AmbiguityCategory.VAGUE_ADJECTIVE, "AIC-ADJ-03", "JJ",
            "Unmeasurable usability claim ('user-friendly') without accessibility or task-completion metrics.",
            "Undefined UX scope and missing accessibility standard (e.g., WCAG AA).",
            "What concrete usability or accessibility criteria (e.g., mobile navigation, WCAG AA) define 'user-friendly'?", True),
    AICRule("user friendly", AmbiguityCategory.VAGUE_ADJECTIVE, "AIC-ADJ-03B", "JJ",
            "Unmeasurable usability claim ('user friendly') without concrete UX criteria.",
            "Undefined UX scope and acceptance bar.",
            "What concrete usability or accessibility criteria define 'user friendly' for your users?", True),
    AICRule("clean", AmbiguityCategory.VAGUE_ADJECTIVE, "AIC-ADJ-04", "JJ",
            "Subjective visual modifier ('clean') has no objective layout or typography specification.",
            "Ambiguous design expectations and extra revision cycles.",
            "What layout density or reference sites represent a 'clean' design to you?", True),
    AICRule("sleek", AmbiguityCategory.VAGUE_ADJECTIVE, "AIC-ADJ-05", "JJ",
            "Subjective visual modifier ('sleek') without concrete design tokens or references.",
            "Repeated UI restyling during review.",
            "Could you share 1–2 examples of the 'sleek' aesthetic you want?", True),
    AICRule("simple", AmbiguityCategory.VAGUE_ADJECTIVE, "AIC-ADJ-06", "JJ",
            "Relative complexity term ('simple') hides actual workflow and edge-case depth.",
            "Feature under-estimation when 'simple' masks multi-step business logic.",
            "Which exact steps or fields should be included to keep this 'simple'?", True),
    AICRule("intuitive", AmbiguityCategory.VAGUE_ADJECTIVE, "AIC-ADJ-07", "JJ",
            "Subjective UX descriptor ('intuitive') cannot be verified objectively.",
            "Unclear user-flow expectations.",
            "What specific user journeys or onboarding flows must work without training?", True),
    AICRule("affordable", AmbiguityCategory.VAGUE_ADJECTIVE, "AIC-ADJ-08", "JJ",
            "Subjective commercial term ('affordable') provides no numeric budget range.",
            "Architecture mismatch with client budget constraints.",
            "What exact budget range or ceiling does 'affordable' represent?", True),
    AICRule("scalable", AmbiguityCategory.VAGUE_ADJECTIVE, "AIC-ADJ-09", "JJ",
            "Unbounded architecture term ('scalable') lacks concurrency, data volume, or throughput targets.",
            "Over-engineering or under-provisioning infrastructure.",
            "What expected user/traffic volume (e.g., concurrent users or records/day) defines 'scalable'?", True),
    AICRule("fast", AmbiguityCategory.VAGUE_ADJECTIVE, "AIC-ADJ-10", "JJ",
            "Relative performance adjective ('fast') omits numeric latency or Core Web Vitals targets.",
            "No objective performance acceptance test.",
            "What measurable speed target (e.g., page load < 2s or API < 200ms) defines 'fast'?", True),
    AICRule("trustworthy", AmbiguityCategory.VAGUE_ADJECTIVE, "AIC-ADJ-11", "JJ",
            "Subjective brand perception ('trustworthy') lacks concrete trust signals (reviews, SSL, certs).",
            "Missing content/trust elements during launch.",
            "Which trust elements (testimonials, certifications, badges) should make the site look 'trustworthy'?", True),
    AICRule("professional", AmbiguityCategory.VAGUE_ADJECTIVE, "AIC-ADJ-12", "JJ",
            "Subjective quality adjective ('professional') without brand assets or style criteria.",
            "Misaligned visual expectations.",
            "Do you have brand colors, fonts, and imagery, or reference sites that look 'professional' to you?", True),
    AICRule("nice", AmbiguityCategory.VAGUE_ADJECTIVE, "AIC-ADJ-13", "JJ",
            "Vague subjective adjective ('nice') provides zero actionable specification.",
            "Subjective design feedback loops.",
            "Can you clarify what specific visual or functional traits you mean by 'nice'?", True),
    AICRule("robust", AmbiguityCategory.VAGUE_ADJECTIVE, "AIC-ADJ-14", "JJ",
            "Unbounded reliability adjective ('robust') lacks uptime, retry, or error-recovery metrics.",
            "Undefined SLA and error-handling expectations.",
            "What uptime, backup, or error-handling guarantees do you expect for 'robust' behavior?", True),
    AICRule("seamless", AmbiguityCategory.VAGUE_ADJECTIVE, "AIC-ADJ-15", "JJ",
            "Vague integration/UX term ('seamless') hides sync latency, auth, and edge-case rules.",
            "Hidden integration complexity and unbudgeted engineering hours.",
            "What exact data flow and failure handling are required for this to feel 'seamless'?", True),

    # 2. Ambiguous Timing & Urgency (SREE-VAGUE)
    AICRule("as soon as possible", AmbiguityCategory.AMBIGUOUS_TIMING, "AIC-TIME-01", "RB",
            "Unbounded urgency phrase ('as soon as possible') omits a calendar deadline.",
            "Schedule conflict and unrealistic delivery pressure.",
            "What exact calendar launch date does 'as soon as possible' mean?", False),
    AICRule("asap", AmbiguityCategory.AMBIGUOUS_TIMING, "AIC-TIME-02", "RB",
            "Unbounded urgency acronym ('ASAP') omits a concrete target date or milestone.",
            "Misaligned sprint pacing and rush-fee ambiguity.",
            "What specific target date do you need for launch instead of 'ASAP'?", False),
    AICRule("quickly", AmbiguityCategory.AMBIGUOUS_TIMING, "AIC-TIME-03", "RB",
            "Subjective duration adverb ('quickly') could mean 3 days, 2 weeks, or 2 months.",
            "Severe timeline misalignment before kickoff.",
            "What exact calendar deadline or timeframe (in weeks) does 'quickly' mean for you?", True),
    AICRule("soon", AmbiguityCategory.AMBIGUOUS_TIMING, "AIC-TIME-04", "RB",
            "Imprecise timing adverb ('soon') without a target date.",
            "Unclear delivery schedule.",
            "Which exact date or week are you targeting for 'soon'?", True),
    AICRule("rapidly", AmbiguityCategory.AMBIGUOUS_TIMING, "AIC-TIME-05", "RB",
            "Imprecise speed adverb ('rapidly') lacks a numeric deadline or throughput target.",
            "Unbounded schedule or performance expectation.",
            "What specific timeline or throughput number defines 'rapidly'?", True),
    AICRule("immediately", AmbiguityCategory.AMBIGUOUS_TIMING, "AIC-TIME-06", "RB",
            "Ambiguous timing term ('immediately')—unclear if it refers to runtime behavior or project start.",
            "Confusion between system latency SLA and kickoff urgency.",
            "Does 'immediately' refer to real-time system response (<1s) or an immediate project kickoff date?", True),

    # 3. Weak Modals & Optionality (SREE-WEAK)
    AICRule("maybe", AmbiguityCategory.WEAK_MODAL, "AIC-MOD-01", "RB",
            "Tentative qualifier ('maybe') leaves feature inclusion undecided.",
            "Quote inaccuracy—unclear whether to price and build the feature in Phase 1.",
            "Is this item required for Phase 1 launch or deferred to a later phase?", False),
    AICRule("should", AmbiguityCategory.WEAK_MODAL, "AIC-MOD-02", "MD",
            "Weak modal verb ('should') blurs mandatory requirements vs. nice-to-have preferences.",
            "Ambiguity over whether failure to meet this blocks acceptance.",
            "Is this 'should' requirement mandatory for launch or optional?", False),
    AICRule("might", AmbiguityCategory.WEAK_MODAL, "AIC-MOD-03", "MD",
            "Speculative modal ('might') signals conditional or unconfirmed scope.",
            "Hidden future scope additions without budget coverage.",
            "Should this capability be included in the initial scope or excluded for now?", False),
    AICRule("could", AmbiguityCategory.WEAK_MODAL, "AIC-MOD-04", "MD",
            "Tentative modal ('could') does not commit whether the feature is in scope.",
            "Ambiguous deliverable boundary.",
            "Please confirm whether this is a firm Phase 1 requirement or an optional idea.", False),
    AICRule("ideally", AmbiguityCategory.WEAK_MODAL, "AIC-MOD-05", "RB",
            "Desirability adverb ('ideally') leaves requirement priority and fallback unclear.",
            "Unclear trade-off if time or budget is constrained.",
            "If time/budget is tight, is this 'ideally' item strictly required or droppable?", False),
    AICRule("probably", AmbiguityCategory.WEAK_MODAL, "AIC-MOD-06", "RB",
            "Uncertain qualifier ('probably') indicates an unresolved client decision.",
            "Estimation uncertainty.",
            "Can you confirm definitively whether this is needed in Phase 1?", False),

    # 4. Incomplete References & Open-Ended Lists (SREE-INCOMP / DARA)
    AICRule("a few", AmbiguityCategory.INCOMPLETE_REFERENCE, "AIC-INC-01", "DT",
            "Undefined quantity ('a few') omits exact count (e.g., 3 vs. 12 pages).",
            "Direct scope-creep vulnerability—extra items absorbed unpaid.",
            "How many exact items/pages does 'a few' mean, and can you list them?", False),
    AICRule("and so on", AmbiguityCategory.INCOMPLETE_REFERENCE, "AIC-INC-02", "CC",
            "Open-ended list marker ('and so on') implies unstated additional requirements.",
            "Unbounded feature list and unlimited expectations.",
            "Please replace 'and so on' with the complete, exhaustive list of required items.", False),
    AICRule("etc.", AmbiguityCategory.INCOMPLETE_REFERENCE, "AIC-INC-03", "FW",
            "Open-ended abbreviation ('etc.') leaves remaining scope items unspecified.",
            "Client may assume unstated items are included.",
            "What exact remaining items are implied by 'etc.'?", False),
    AICRule("etc", AmbiguityCategory.INCOMPLETE_REFERENCE, "AIC-INC-03B", "FW",
            "Open-ended abbreviation ('etc') leaves remaining scope items unspecified.",
            "Client may assume unstated items are included.",
            "What exact remaining items are implied by 'etc'?", False),
    AICRule("similar to", AmbiguityCategory.INCOMPLETE_REFERENCE, "AIC-INC-04", "JJ",
            "Comparison reference ('similar to') does not specify which features or behaviors to copy vs. skip.",
            "Risk of building the wrong feature set from a broad reference product.",
            "Which exact features or visual elements from that reference should be replicated, and which excluded?", False),
    AICRule("several", AmbiguityCategory.INCOMPLETE_REFERENCE, "AIC-INC-05", "JJ",
            "Undefined count ('several') creates estimation ambiguity.",
            "Unclear deliverable quantity.",
            "What is the exact number represented by 'several'?", False),
    AICRule("various", AmbiguityCategory.INCOMPLETE_REFERENCE, "AIC-INC-06", "JJ",
            "Unspecified collection ('various') hides concrete types or formats.",
            "Missing edge-case definitions.",
            "Can you list the exact types/categories meant by 'various'?", False),
    AICRule("something like", AmbiguityCategory.INCOMPLETE_REFERENCE, "AIC-INC-07", "NN",
            "Imprecise analogy ('something like') lacks concrete specification.",
            "Misaligned architecture or UI expectations.",
            "Which exact features are required rather than 'something like'?", False),
    AICRule("tbd", AmbiguityCategory.INCOMPLETE_REFERENCE, "AIC-INC-08", "NN",
            "Explicit placeholder ('TBD') marks an unresolved decision.",
            "Blocking dependency prior to build.",
            "Who will finalize this 'TBD' item and by what date?", False),

    # 5. Unbounded Quantifiers (SREE-QUANT)
    AICRule("all", AmbiguityCategory.UNBOUNDED_QUANTIFIER, "AIC-QNT-01", "DT",
            "Universal quantifier ('all') can create unbounded scope if inputs/formats are not enumerated.",
            "Scope explosion if legacy, malformed, or edge-case inputs are assumed covered.",
            "Which exact categories or formats are in scope for 'all', and what is explicitly excluded?", True),
    AICRule("unlimited", AmbiguityCategory.UNBOUNDED_QUANTIFIER, "AIC-QNT-02", "JJ",
            "Unbounded quantifier ('unlimited') introduces open-ended cost, storage, or revision liability.",
            "Unsustainable revision loops or infrastructure costs.",
            "What practical cap or tier (e.g., revision rounds or usage limit) should replace 'unlimited'?", False),
    AICRule("every", AmbiguityCategory.UNBOUNDED_QUANTIFIER, "AIC-QNT-03", "DT",
            "Universal quantifier ('every') may imply full automation across unverified edge cases.",
            "Unexpected QA and exception-handling scope.",
            "Are there exceptions or manual review steps for 'every' case?", True),

    # 6. Coordination Ambiguity (DARA-COORD / BNC)
    AICRule("and/or", AmbiguityCategory.COORDINATION_AMBIGUITY, "AIC-CRD-01", "CC",
            "Ambiguous coordinator ('and/or') leaves inclusive vs. exclusive requirement behavior undefined.",
            "Logic bugs from choosing the wrong boolean interpretation.",
            "Should both options be supported simultaneously, or is one primary and the other optional?", False),
    AICRule("but not limited to", AmbiguityCategory.COORDINATION_AMBIGUITY, "AIC-CRD-02", "CC",
            "Open-ended scope clause ('but not limited to') prevents fixed-price scoping.",
            "Unbounded contractual liability.",
            "Can we lock an explicit list of included items for Phase 1?", False),
    AICRule("or", AmbiguityCategory.COORDINATION_AMBIGUITY, "AIC-CRD-03", "CC",
            "Disjunctive coordinator ('or') signals an unresolved choice between alternatives.",
            "Builder cannot proceed without knowing which option to implement.",
            "Which of these alternatives ('or') should be implemented for Phase 1?", True),

    # 7. Subjective / Aspirational Expectations
    AICRule("easy to use", AmbiguityCategory.SUBJECTIVE_EXPECTATION, "AIC-EXP-01", "JJ",
            "Aspirational usability phrase ('easy to use') lacks measurable UX acceptance criteria.",
            "Subjective sign-off disputes.",
            "What concrete UX criteria or target user workflows define 'easy to use'?", False),
    AICRule("high performance", AmbiguityCategory.SUBJECTIVE_EXPECTATION, "AIC-EXP-02", "NN",
            "Unbounded non-functional expectation ('high performance') lacks latency or throughput numbers.",
            "No testable NFR acceptance bar.",
            "What numeric latency, concurrency, or Lighthouse score defines 'high performance'?", True),
    AICRule("improve accuracy", AmbiguityCategory.SUBJECTIVE_EXPECTATION, "AIC-EXP-03", "VB",
            "Aspirational AI metric ('improve accuracy') omits baseline, target threshold, and evaluation dataset.",
            "Impossible to verify AI acceptance at handover.",
            "What minimum numeric accuracy (e.g., >=97%) on which labeled evaluation dataset defines Done?", True),
    AICRule("nothing crazy", AmbiguityCategory.SUBJECTIVE_EXPECTATION, "AIC-EXP-04", "NN",
            "Colloquial scope downplay ('nothing crazy') masks undefined functional expectations.",
            "Mismatch between client's idea of 'basic' and actual engineering effort.",
            "Could you list the exact must-have features rather than 'nothing crazy'?", False),
]

# Patterns indicating a term is contextually bounded by numbers, standards, or non-ambiguous usage
_NUMERIC_BOUND_RE = re.compile(
    r"(?:<\s*\d+|\bunder\s+\d+|\bwithin\s+\d+|\bat\s+least\s+\d+|\d+\s*(?:ms|s|sec|seconds|minutes|hrs|hours|days|weeks|months|%|users|req/s|rps|mb|gb|pages|px|wcag))",
    re.IGNORECASE,
)
_NON_AMBIGUOUS_CONTEXT: Dict[str, re.Pattern[str]] = {
    "clean": re.compile(r"\bclean\s+(?:room|data|cache|install|slate|up)\b", re.IGNORECASE),
    "fast": re.compile(r"\bfast(?:ing|food|ener|back)\b", re.IGNORECASE),
    "modern": re.compile(r"\bmodern\s+(?:art|history|era|browsers?)\b", re.IGNORECASE),
    "all": re.compile(r"\b(?:all\s+(?:rights|told|in\s+all|above|listed|three|four|five|\d+)|not\s+at\s+all|above\s+all)\b", re.IGNORECASE),
    "every": re.compile(r"\bevery\s+(?:day|week|month|hour|minute|\d+)\b", re.IGNORECASE),
}


def _try_spacy_pos(raw_text: str) -> Tuple[str, Dict[Tuple[int, int], str]]:
    """Return (engine_name, {(start, end): pos_tag}) using spaCy if available."""
    try:
        import spacy  # type: ignore

        nlp = spacy.load("en_core_web_sm")
        doc = nlp(raw_text)
        pos_map = {(tok.idx, tok.idx + len(tok.text)): tok.tag_ or tok.pos_ for tok in doc}
        return "spacy_en_core_web_sm", pos_map
    except Exception:
        return "deterministic_pos_lexical_engine", {}


def _find_sentence_id(start: int, ingested: IngestedRequest) -> str:
    for s in ingested.sentences:
        if s.start <= start <= s.end:
            return s.id
    return ingested.sentences[0].id if ingested.sentences else "S1"


def _get_sentence_text(sentence_id: str, ingested: IngestedRequest) -> Tuple[str, int]:
    for s in ingested.sentences:
        if s.id == sentence_id:
            return s.text, s.start
    return ingested.raw_text, 0


def _is_contextually_bounded(rule: AICRule, raw_text: str, start: int, end: int, sent_text: str) -> bool:
    """Context-aware check so we do not blindly classify bounded or idiomatic words as ambiguous."""
    phrase_lower = rule.phrase.lower()

    # Check non-ambiguous idiomatic context around the match
    window = raw_text[max(0, start - 20) : min(len(raw_text), end + 30)]
    if phrase_lower in _NON_AMBIGUOUS_CONTEXT and _NON_AMBIGUOUS_CONTEXT[phrase_lower].search(window):
        return True

    # For 'or': only flag if it joins two meaningful alternatives inside the same sentence (not 'more or less')
    if phrase_lower == "or":
        if re.search(r"\b(?:more\s+or\s+less|yes\s+or\s+no|sooner\s+or\s+later|and\s*/\s*or)\b", window, re.IGNORECASE):
            return True
        # Require substantive words on both sides within the sentence
        rel_pos = window.lower().find(" or ")
        if rel_pos == -1:
            return True
        left_side = window[:rel_pos].strip()
        right_side = window[rel_pos + 4 :].strip()
        if len(left_side.split()) < 1 or len(right_side.split()) < 1:
            return True

    if not rule.requires_unbounded_context:
        return False

    # Specifically for 'improve accuracy': bounded only by a percentage or explicit evaluation dataset
    if phrase_lower == "improve accuracy":
        return bool(re.search(r"(?:\d+(?:\.\d+)?\s*%|eval(?:uation)?\s+set|labelled\s+set|labeled\s+set)", sent_text, re.IGNORECASE))

    # If the surrounding clause contains an explicit numeric threshold or standard, treat as bounded
    local_after = raw_text[end : min(len(raw_text), end + 45)]
    local_before = raw_text[max(0, start - 25) : start]
    if _NUMERIC_BOUND_RE.search(local_after) or _NUMERIC_BOUND_RE.search(local_before):
        return True

    # Specifically for 'all' / 'every': bounded if followed by an explicit list or numeric bound in the sentence
    if phrase_lower in ("all", "every") and (":" in sent_text or _NUMERIC_BOUND_RE.search(sent_text)):
        return True

    return False


def scan_ambiguities(ingested: IngestedRequest) -> Tuple[str, List[AmbiguityFinding]]:
    """Run Stage 2 deterministic lexical & POS ambiguity scan over immutable raw_text."""
    raw_text = ingested.raw_text
    engine_name, pos_map = _try_spacy_pos(raw_text)

    findings: List[AmbiguityFinding] = []
    occupied_spans: List[Tuple[int, int]] = []

    # Sort rules longest-first so multi-word indicators ('as soon as possible', 'easy to use', 'and/or') win
    sorted_rules = sorted(AIC_CORPUS, key=lambda r: len(r.phrase), reverse=True)

    for rule in sorted_rules:
        escaped = re.escape(rule.phrase)
        # Allow word boundaries around alphanumeric edges; handle trailing dot in 'etc.'
        left_b = r"\b" if rule.phrase[0].isalnum() else ""
        right_b = r"\b" if rule.phrase[-1].isalnum() else r"(?=\s|$|[,;!?])"
        pattern = re.compile(f"{left_b}{escaped}{right_b}", re.IGNORECASE)

        for match in pattern.finditer(raw_text):
            m_start, m_end = match.start(), match.end()
            # Avoid overlapping duplicate captures from shorter sub-rules (e.g. 'and/or' vs 'or')
            if any(not (m_end <= o_start or m_start >= o_end) for o_start, o_end in occupied_spans):
                continue

            sent_id = _find_sentence_id(m_start, ingested)
            sent_text, _ = _get_sentence_text(sent_id, ingested)

            if _is_contextually_bounded(rule, raw_text, m_start, m_end, sent_text):
                continue

            pos_tag = pos_map.get((m_start, m_end), rule.pos_hint)
            matched_text = raw_text[m_start:m_end]
            occupied_spans.append((m_start, m_end))
            findings.append(
                AmbiguityFinding(
                    id=f"AMB-{len(findings) + 1:03d}",
                    text=matched_text,
                    start=m_start,
                    end=m_end,
                    sentence_id=sent_id,
                    category=rule.category,
                    rule_id=rule.rule_id,
                    pos_tag=pos_tag,
                    explanation=rule.explanation,
                    impact=rule.impact,
                    suggested_question=rule.question_template,
                    is_bounded=False,
                )
            )

    findings.sort(key=lambda f: f.start)
    # Re-index sequentially by source position
    for idx, f in enumerate(findings, start=1):
        f.id = f"AMB-{idx:03d}"

    return engine_name, findings
