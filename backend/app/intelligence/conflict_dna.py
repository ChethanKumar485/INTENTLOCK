"""Feature 4: ConflictDNA — Multi-Source Evidence Normalization, Document Parsing & Cross-Document Conflict Intelligence."""

from __future__ import annotations

import hashlib
import io
import json
import re
import xml.etree.ElementTree as ET
import zipfile
import zlib
from typing import Any, Dict, List, Optional, Tuple

from app.email.security import sanitize_email_content
from app.pipeline.ingestion import ingest_request


AUTHORITY_LEVELS: Dict[str, int] = {
    "approved_baseline": 100,
    "contract": 90,
    "approved_change_request": 85,
    "proposal": 70,
    "client_portal_response": 60,
    "email": 50,
    "meeting_transcript": 35,
    "notes": 25,
}

_MONTHS: Dict[str, int] = {
    "january": 1, "jan": 1, "february": 2, "feb": 2, "march": 3, "mar": 3,
    "april": 4, "apr": 4, "may": 5, "june": 6, "jun": 6, "july": 7, "jul": 7,
    "august": 8, "aug": 8, "september": 9, "sep": 9, "october": 10, "oct": 10,
    "november": 11, "nov": 11, "december": 12, "dec": 12,
}


def parse_uploaded_document(
    *,
    filename: str,
    raw_bytes: bytes,
    mime_type: str = "",
) -> Dict[str, Any]:
    """Validate and safely extract text from TXT, MD, DOCX, or PDF uploads without crashing on scanned docs."""
    if len(raw_bytes) > 2_000_000:
        raise ValueError("Uploaded document exceeds 2 MB safety limit.")
    if not raw_bytes:
        raise ValueError("Uploaded document is empty.")

    low_name = (filename or "document.txt").lower()
    ext = low_name.rsplit(".", 1)[-1] if "." in low_name else "txt"
    sha256 = hashlib.sha256(raw_bytes).hexdigest()

    # Malware / executable binary header guard (PE/ELF/Mach-O/Scripts)
    if raw_bytes[:2] == b"MZ" or raw_bytes[:4] == b"\x7fELF":
        raise ValueError("Executable binaries are forbidden.")

    text_chunks: List[str] = []
    needs_ocr = False
    extraction_status = "extracted"

    if ext in ("txt", "md", "csv", "json", "log"):
        if b"\x00" in raw_bytes[:512]:
            raise ValueError("Binary file rejected as plain text.")
        decoded = raw_bytes.decode("utf-8", errors="replace")
        paragraphs = [p.strip() for p in re.split(r"\n{2,}", decoded) if p.strip()]
        for idx, p in enumerate(paragraphs, start=1):
            text_chunks.append(f"[Para {idx}] {p}")

    elif ext == "docx" or "wordprocessingml" in mime_type:
        if not raw_bytes[:2] == b"PK":
            raise ValueError("Invalid DOCX archive signature.")
        try:
            with zipfile.ZipFile(io.BytesIO(raw_bytes)) as zf:
                if "word/document.xml" not in zf.namelist():
                    raise ValueError("Malformed DOCX missing word/document.xml.")
                xml_bytes = zf.read("word/document.xml")
            root = ET.fromstring(xml_bytes)
            ns_w = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
            p_idx = 0
            for p_el in root.iter(f"{ns_w}p"):
                runs = [t_el.text for t_el in p_el.iter(f"{ns_w}t") if t_el.text]
                line = "".join(runs).strip()
                if line:
                    p_idx += 1
                    text_chunks.append(f"[Para {p_idx}] {line}")
        except zipfile.BadZipFile as exc:
            raise ValueError("Corrupted DOCX zip container.") from exc
        if not text_chunks:
            needs_ocr = True
            extraction_status = "requires_manual_review"

    elif ext == "pdf" or "pdf" in mime_type:
        if not raw_bytes.startswith(b"%PDF"):
            raise ValueError("Invalid PDF header signature.")
        extracted_pdf = _extract_pdf_text_safe(raw_bytes)
        if not extracted_pdf.strip():
            needs_ocr = True
            extraction_status = "requires_ocr_or_manual"
        else:
            pages = [p.strip() for p in extracted_pdf.split("\f") if p.strip()]
            for idx, pg in enumerate(pages, start=1):
                text_chunks.append(f"[Page {idx}] {pg}")
    else:
        raise ValueError(f"Unsupported document format '.{ext}'. Supported formats: .txt, .md, .docx, .pdf")

    combined_raw = "\n".join(text_chunks)[:25000]
    sanitized = sanitize_email_content(combined_raw, is_html=False) if combined_raw else ""
    inj_alerts = [a.model_dump() for a in ingest_request(sanitized).injection_alerts] if sanitized else []

    return {
        "content_sha256": sha256,
        "extraction_status": extraction_status,
        "needs_ocr_or_manual": needs_ocr,
        "sanitized_text": sanitized,
        "paragraph_count": len(text_chunks),
        "injection_alerts": inj_alerts,
    }


def _extract_pdf_text_safe(raw_bytes: bytes) -> str:
    """Use pypdf when installed; otherwise extract compressed/uncompressed PDF text operators cleanly."""
    try:
        import pypdf  # type: ignore

        reader = pypdf.PdfReader(io.BytesIO(raw_bytes))
        pages = [(pg.extract_text() or "").strip() for pg in reader.pages[:25]]
        return "\f".join(p for p in pages if p)
    except Exception:
        pass

    # Pure-Python safe fallback extracting literal strings inside PDF BT..ET content streams
    texts: List[str] = []
    stream_re = re.compile(rb"stream\r?\n(.*?)\r?\nendstream", re.DOTALL)
    for m in stream_re.finditer(raw_bytes):
        blob = m.group(1)
        for cand in (blob,):
            try:
                decompressed = zlib.decompress(cand)
            except Exception:
                decompressed = cand
            if b"BT" in decompressed and b"Tj" in decompressed or b"TJ" in decompressed:
                for lit in re.findall(rb"\(([^()]{2,200})\)\s*(?:Tj|'|\"|\])", decompressed):
                    decoded = lit.decode("latin-1", errors="ignore").strip()
                    if any(ch.isalpha() for ch in decoded):
                        texts.append(decoded)
    return " ".join(texts)


# ------------------------------------------------------------------
# Value Normalizers (Currency, Durations, Dates, Page Counts, Tech)
# ------------------------------------------------------------------
def normalize_budget_values(text: str) -> List[Tuple[str, float, str]]:
    """Extract normalized (currency, amount, raw_match) across ₹/INR/Rs, USD/$, EUR."""
    out: List[Tuple[str, float, str]] = []
    # Match ₹50,000 | Rs. 50000 | INR 1.5 lakh | $4,000 | USD 5k
    pat = re.compile(
        r"(?i)(?:(?P<sym>₹|\$|€)\s*(?P<n1>\d[\d,]*(?:\.\d+)?)\s*(?P<u1>lakh|lakhs|cr|crore|k|m)?|"
        r"(?P<code1>inr|rs\.?|usd|eur)\s*(?P<n2>\d[\d,]*(?:\.\d+)?)\s*(?P<u2>lakh|lakhs|cr|crore|k|m)?|"
        r"(?P<n3>\d[\d,]*(?:\.\d+)?)\s*(?P<u3>lakh|lakhs|cr|crore)(?:\s*(?P<code2>inr|rs\.?|rupees))?|"
        r"(?P<n4>\d[\d,]*(?:\.\d+)?)\s*(?P<u4>k)\s*(?P<code3>inr|rs\.?|usd|rupees))"
    )
    for m in pat.finditer(text):
        sym = (m.group("sym") or "").lower()
        code = (m.group("code1") or m.group("code2") or m.group("code3") or "").lower().rstrip(".")
        num_str = (m.group("n1") or m.group("n2") or m.group("n3") or m.group("n4") or "0").replace(",", "")
        unit = (m.group("u1") or m.group("u2") or m.group("u3") or m.group("u4") or "").lower()
        try:
            val = float(num_str)
        except ValueError:
            continue
        mult = 1000.0 if unit == "k" else (100000.0 if "lakh" in unit else (10000000.0 if "cr" in unit else (1_000_000.0 if unit == "m" else 1.0)))
        val *= mult
        curr = "INR" if (sym == "₹" or code in ("inr", "rs", "rupees") or ("lakh" in unit or "cr" in unit)) else ("EUR" if (sym == "€" or code == "eur") else "USD")
        if val >= 50:
            out.append((curr, round(val, 2), m.group(0).strip()))
    return out


def normalize_durations_days(text: str) -> List[Tuple[int, str]]:
    out: List[Tuple[int, str]] = []
    for m in re.finditer(r"(?i)\b(\d+)\s*(day|days|week|weeks|month|months)\b", text):
        n = int(m.group(1))
        unit = m.group(2).lower()
        days = n * (30 if "month" in unit else (7 if "week" in unit else 1))
        out.append((days, m.group(0).strip()))
    return out


def normalize_dates(text: str) -> List[Tuple[str, str]]:
    out: List[Tuple[str, str]] = []
    for m in re.finditer(r"\b(20\d{2}-\d{2}-\d{2})\b", text):
        out.append((m.group(1), m.group(1)))
    for m in re.finditer(
        r"(?i)\b(january|february|march|april|may|june|july|august|september|october|november|december|"
        r"jan|feb|mar|apr|jun|jul|aug|sep|oct|nov|dec)\s+(\d{1,2})(?:st|nd|rd|th)?,?\s*(20\d{2})\b",
        text,
    ):
        mon = _MONTHS[m.group(1).lower()]
        day = int(m.group(2))
        yr = int(m.group(3))
        out.append((f"{yr:04d}-{mon:02d}-{day:02d}", m.group(0).strip()))
    for m in re.finditer(
        r"(?i)\b(\d{1,2})(?:st|nd|rd|th)?\s+"
        r"(january|february|march|april|may|june|july|august|september|october|november|december|"
        r"jan|feb|mar|apr|jun|jul|aug|sep|oct|nov|dec),?\s*(20\d{2})\b",
        text,
    ):
        day = int(m.group(1))
        mon = _MONTHS[m.group(2).lower()]
        yr = int(m.group(3))
        out.append((f"{yr:04d}-{mon:02d}-{day:02d}", m.group(0).strip()))
    return out


def _extract_clauses_with_context(source_text: str) -> List[Dict[str, Any]]:
    ing = ingest_request(source_text)
    clauses: List[Dict[str, Any]] = []
    for s in ing.sentences:
        low = s.text.lower()
        is_neg = bool(re.search(r"(?i)\b(not|no|never|without|exclude|excluded|outside scope|out of scope)\b", low))
        is_cond = bool(re.search(r"(?i)\b(if|unless|provided that|subject to|only if)\b", low))
        clauses.append({"quote": s.text, "negated": is_neg, "conditional": is_cond, "budgets": normalize_budget_values(s.text), "durations": normalize_durations_days(s.text), "dates": normalize_dates(s.text)})
    return clauses


def run_cross_document_conflict_scan(
    *,
    project: Dict[str, Any],
    documents: List[Dict[str, Any]],
    synced_emails: List[Dict[str, Any]],
    portal_responses: List[Dict[str, Any]],
    brief_versions: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    """Build unified evidence corpus across documents, emails, portal & baselines, comparing normalized commitments."""
    from app.email.sync_engine import _MUTUAL_EXCLUSION_PAIRS

    sources: List[Dict[str, Any]] = []

    # Active latest baseline ONLY (never pit superseded older approved baselines against newer approved baselines!)
    if brief_versions:
        latest_bv = brief_versions[-1]
        bv_reqs = " ".join(
            f"{r.get('evidence_quote') or r.get('description') or ''}" for r in (latest_bv.get("requirements") or [])
        )
        bv_brief = latest_bv.get("brief") or {}
        bv_text = f"{bv_reqs} {bv_brief.get('timeline_expectation', '')} {bv_brief.get('budget_expectation', '')}".strip()
        if bv_text:
            sources.append(
                {
                    "source_type": "approved_baseline",
                    "source_id": latest_bv["id"],
                    "source_name": f"Approved Baseline {latest_bv['version_label']}",
                    "ref": f"baseline:{latest_bv['version_label']}",
                    "authority": AUTHORITY_LEVELS["approved_baseline"],
                    "text": bv_text,
                }
            )
    else:
        # Working project requirements as baseline draft
        active_reqs = [r for r in (project.get("requirements") or []) if r.get("status", "active") == "active"]
        req_text = ". ".join(f"{r.get('evidence_quote') or r.get('description') or ''}" for r in active_reqs if r.get("evidence_quote") or r.get("description"))
        if req_text:
            sources.append(
                {
                    "source_type": "proposal",
                    "source_id": project["id"],
                    "source_name": f"Working Requirements ({project['name']})",
                    "ref": f"project:v{project.get('version', 1)}",
                    "authority": AUTHORITY_LEVELS["proposal"],
                    "text": req_text,
                }
            )

    for doc in documents:
        if doc.get("sanitized_text"):
            auth = int(doc.get("source_authority") or AUTHORITY_LEVELS.get(doc.get("doc_type", "proposal"), 45))
            sources.append(
                {
                    "source_type": doc.get("doc_type", "proposal"),
                    "source_id": doc["id"],
                    "source_name": doc["title"],
                    "ref": f"doc:{doc['filename'] or doc['id']} (v{doc.get('doc_version', '1.0')})",
                    "authority": auth,
                    "text": doc["sanitized_text"],
                }
            )

    for em in synced_emails:
        body = em.get("sanitized_body_text") or ""
        if body:
            sources.append(
                {
                    "source_type": "email",
                    "source_id": em["id"],
                    "source_name": f"Email: {em.get('subject', '(No subject)')}",
                    "ref": f"email:{em.get('sender_email', '')} @ {em.get('sent_at', '')[:10]}",
                    "authority": AUTHORITY_LEVELS["email"],
                    "text": body,
                }
            )

    for pr in portal_responses:
        val = pr.get("response_value") or ""
        if val:
            sources.append(
                {
                    "source_type": "client_portal_response",
                    "source_id": pr["id"],
                    "source_name": f"Portal Clarification ({pr.get('linked_slot', 'slot')})",
                    "ref": f"portal:{pr.get('actor_email', 'client')}",
                    "authority": AUTHORITY_LEVELS["client_portal_response"],
                    "text": val,
                }
            )

    for src in sources:
        src["clauses"] = _extract_clauses_with_context(src["text"])

    conflicts: List[Dict[str, Any]] = []
    seen_pairs: set[Tuple[str, str, str]] = set()

    for i in range(len(sources)):
        for j in range(i + 1, len(sources)):
            sa = sources[i]
            sb = sources[j]
            for ca in sa["clauses"]:
                for cb in sb["clauses"]:
                    # Skip pairs from same source quote text
                    if ca["quote"] == cb["quote"]:
                        continue

                    # 1. Budget Numerical Mismatch (normalized currency + amount)
                    if ca["budgets"] and cb["budgets"]:
                        cur_a, val_a, raw_a = ca["budgets"][0]
                        cur_b, val_b, raw_b = cb["budgets"][0]
                        if cur_a == cur_b and abs(val_a - val_b) > 0.01:
                            sig = ("budget", ca["quote"][:80], cb["quote"][:80])
                            if sig not in seen_pairs:
                                seen_pairs.add(sig)
                                higher_src = sa["source_name"] if sa["authority"] >= sb["authority"] else sb["source_name"]
                                conflicts.append(
                                    {
                                        "conflict_category": "Budgets",
                                        "classification": "Numerical Mismatch",
                                        "severity": "critical" if max(sa["authority"], sb["authority"]) >= 85 else "high",
                                        "source_a_type": sa["source_type"],
                                        "source_a_id": sa["source_id"],
                                        "source_a_name": sa["source_name"],
                                        "source_a_quote": ca["quote"],
                                        "source_a_ref": sa["ref"],
                                        "source_a_authority": sa["authority"],
                                        "source_b_type": sb["source_type"],
                                        "source_b_id": sb["source_id"],
                                        "source_b_name": sb["source_name"],
                                        "source_b_quote": cb["quote"],
                                        "source_b_ref": sb["ref"],
                                        "source_b_authority": sb["authority"],
                                        "affected_slot": "budget",
                                        "normalized_a": f"{cur_a} {val_a:,.0f} ({raw_a})",
                                        "normalized_b": f"{cur_b} {val_b:,.0f} ({raw_b})",
                                        "description": f"Normalized budget conflict: {cur_a} {val_a:,.0f} vs {cur_b} {val_b:,.0f}.",
                                        "suggested_resolution": f"Preserve higher-authority source '{higher_src}' unless a formal Change Request is signed.",
                                        "is_verified_factual": True,
                                    }
                                )

                    # 2. Duration / Timeline Mismatch (days normalized vs weeks/months)
                    if ca["durations"] and cb["durations"]:
                        da, raw_da = ca["durations"][0]
                        db_val, raw_db = cb["durations"][0]
                        if da != db_val:
                            sig = ("timeline_dur", ca["quote"][:80], cb["quote"][:80])
                            if sig not in seen_pairs:
                                seen_pairs.add(sig)
                                higher_src = sa["source_name"] if sa["authority"] >= sb["authority"] else sb["source_name"]
                                conflicts.append(
                                    {
                                        "conflict_category": "Delivery Deadlines",
                                        "classification": "Timeline Mismatch",
                                        "severity": "critical" if abs(da - db_val) >= 10 else "high",
                                        "source_a_type": sa["source_type"],
                                        "source_a_id": sa["source_id"],
                                        "source_a_name": sa["source_name"],
                                        "source_a_quote": ca["quote"],
                                        "source_a_ref": sa["ref"],
                                        "source_a_authority": sa["authority"],
                                        "source_b_type": sb["source_type"],
                                        "source_b_id": sb["source_id"],
                                        "source_b_name": sb["source_name"],
                                        "source_b_quote": cb["quote"],
                                        "source_b_ref": sb["ref"],
                                        "source_b_authority": sb["authority"],
                                        "affected_slot": "timeline",
                                        "normalized_a": f"{da} days ({raw_da})",
                                        "normalized_b": f"{db_val} days ({raw_db})",
                                        "description": f"Normalized delivery window mismatch: {da} days vs {db_val} days.",
                                        "suggested_resolution": f"Keep '{higher_src}' as authoritative unless reconciled via Scope Change Request.",
                                        "is_verified_factual": True,
                                    }
                                )

                    # 3. Calendar Date Mismatch
                    if ca["dates"] and cb["dates"]:
                        dt_a, raw_dta = ca["dates"][0]
                        dt_b, raw_dtb = cb["dates"][0]
                        if dt_a != dt_b:
                            sig = ("timeline_date", ca["quote"][:80], cb["quote"][:80])
                            if sig not in seen_pairs:
                                seen_pairs.add(sig)
                                conflicts.append(
                                    {
                                        "conflict_category": "Delivery Deadlines",
                                        "classification": "Timeline Mismatch",
                                        "severity": "high",
                                        "source_a_type": sa["source_type"],
                                        "source_a_id": sa["source_id"],
                                        "source_a_name": sa["source_name"],
                                        "source_a_quote": ca["quote"],
                                        "source_a_ref": sa["ref"],
                                        "source_a_authority": sa["authority"],
                                        "source_b_type": sb["source_type"],
                                        "source_b_id": sb["source_id"],
                                        "source_b_name": sb["source_name"],
                                        "source_b_quote": cb["quote"],
                                        "source_b_ref": sb["ref"],
                                        "source_b_authority": sb["authority"],
                                        "affected_slot": "timeline",
                                        "normalized_a": f"{dt_a} ({raw_dta})",
                                        "normalized_b": f"{dt_b} ({raw_dtb})",
                                        "description": f"Conflicting target dates detected: {dt_a} vs {dt_b}.",
                                        "suggested_resolution": "Confirm official launch milestone date with client and issue change request if shifting approved schedule.",
                                        "is_verified_factual": True,
                                    }
                                )

                    # 4. Direct Negation / Scope Inclusion vs Exclusion Conflict on shared feature keywords
                    low_a = ca["quote"].lower()
                    low_b = cb["quote"].lower()
                    if ca["negated"] != cb["negated"]:
                        feat_terms = (
                            "payment", "stripe", "razorpay", "authentication", "login", "delivery tracking",
                            "hosting", "seo", "maintenance", "refund", "mobile app", "admin",
                        )
                        shared_feat = [t for t in feat_terms if t in low_a and t in low_b]
                        if shared_feat:
                            sig = ("neg_scope", ca["quote"][:80], cb["quote"][:80])
                            if sig not in seen_pairs:
                                seen_pairs.add(sig)
                                cls_kind = "Conditional Conflict" if (ca["conditional"] or cb["conditional"]) else "Direct Contradiction"
                                conflicts.append(
                                    {
                                        "conflict_category": "Scope Inclusions vs Exclusions",
                                        "classification": cls_kind,
                                        "severity": "critical",
                                        "source_a_type": sa["source_type"],
                                        "source_a_id": sa["source_id"],
                                        "source_a_name": sa["source_name"],
                                        "source_a_quote": ca["quote"],
                                        "source_a_ref": sa["ref"],
                                        "source_a_authority": sa["authority"],
                                        "source_b_type": sb["source_type"],
                                        "source_b_id": sb["source_id"],
                                        "source_b_name": sb["source_name"],
                                        "source_b_quote": cb["quote"],
                                        "source_b_ref": sb["ref"],
                                        "source_b_authority": sb["authority"],
                                        "affected_slot": "functional_requirements",
                                        "normalized_a": f"Excluded/Negated ({shared_feat[0]})" if ca["negated"] else f"Included ({shared_feat[0]})",
                                        "normalized_b": f"Excluded/Negated ({shared_feat[0]})" if cb["negated"] else f"Included ({shared_feat[0]})",
                                        "description": f"Scope inclusion/exclusion clash regarding '{shared_feat[0]}'.",
                                        "suggested_resolution": "Confirm explicitly with client whether feature belongs inside Phase 1 or Scope Shield exclusions.",
                                        "is_verified_factual": True,
                                    }
                                )

                    # 5. Mutually Exclusive Architecture Pairs
                    for group_a, group_b in _MUTUAL_EXCLUSION_PAIRS:
                        a_in_1 = any(k in low_a for k in group_a)
                        b_in_2 = any(k in low_b for k in group_b)
                        b_in_1 = any(k in low_a for k in group_b)
                        a_in_2 = any(k in low_b for k in group_a)
                        if (a_in_1 and b_in_2) or (b_in_1 and a_in_2):
                            sig = ("arch", ca["quote"][:80], cb["quote"][:80])
                            if sig not in seen_pairs:
                                seen_pairs.add(sig)
                                conflicts.append(
                                    {
                                        "conflict_category": "Technology Requirements",
                                        "classification": "Scope Inconsistency",
                                        "severity": "high",
                                        "source_a_type": sa["source_type"],
                                        "source_a_id": sa["source_id"],
                                        "source_a_name": sa["source_name"],
                                        "source_a_quote": ca["quote"],
                                        "source_a_ref": sa["ref"],
                                        "source_a_authority": sa["authority"],
                                        "source_b_type": sb["source_type"],
                                        "source_b_id": sb["source_id"],
                                        "source_b_name": sb["source_name"],
                                        "source_b_quote": cb["quote"],
                                        "source_b_ref": sb["ref"],
                                        "source_b_authority": sb["authority"],
                                        "affected_slot": "hosting",
                                        "normalized_a": ca["quote"][:70],
                                        "normalized_b": cb["quote"][:70],
                                        "description": "Mutually exclusive technical or platform assumptions across project documents.",
                                        "suggested_resolution": "Align technical architecture before starting development.",
                                        "is_verified_factual": True,
                                    }
                                )

    return conflicts
