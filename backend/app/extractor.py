"""OCR text extraction for invoices/receipts.

This module accepts OCR text (already extracted from an image/PDF) and tries to
extract key fields using:
- semantic keyword proximity (Invoice No, Bill To, Total, Invoice Date, ...)
- multiple fallback strategies per field
- scoring/confidence ranking
- normalization (ISO date, numeric amount)

The main entrypoint is `extract_document(text)` which returns:
{
  success: bool,
  data: {name,date,amount,invoice_id},
  errors: [...],
  confidence: {name,date,amount,invoice_id}
}
"""

from __future__ import annotations

from dataclasses import dataclass
import logging
import re
from datetime import date
from typing import Iterable, Optional


logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Candidate:
    value: str
    score: float
    reason: str
    line_index: int


_WS_RE = re.compile(r"[\t\f\v ]+")


def _normalize_whitespace(s: str) -> str:
    s = (s or "").replace("\r\n", "\n").replace("\r", "\n")
    s = _WS_RE.sub(" ", s)
    return s


def _split_lines(text: str) -> list[str]:
    text = _normalize_whitespace(text)
    raw_lines = [ln.strip() for ln in text.split("\n")]
    lines = [ln for ln in raw_lines if ln]
    return lines


def _looks_like_table_row(line: str) -> bool:
    lower = line.lower()
    # Do not treat header key/value rows as line-items table rows
    if any(
        k in lower
        for k in [
            "invoice date",
            "invoice #",
            "invoice no",
            "invoice number",
            "invoice id",
            "amount due",
            "balance due",
            "grand total",
            "bill to",
            "billed to",
        ]
    ):
        return False
    if any(k in lower for k in ["qty", "quantity", "rate", "unit price", "item", "description"]):
        return True
    numeric_tokens = re.findall(r"\b\d+(?:[.,]\d+)?\b", line)
    # Heuristic: line-item rows often have lots of numbers (qty/rate/amount columns).
    # Avoid flagging header rows like "Invoice Date 12/12/2001".
    if len(numeric_tokens) >= 4 and len(line) >= 24:
        return True
    if re.search(r"\b\d+\s+x\s+\d+\b", lower):
        return True
    return False


def _clean_value(value: str) -> str:
    value = (value or "").strip()
    value = re.sub(r"\s{2,}", " ", value)
    value = value.strip("-:;,. ")
    return value


def _clamp_0_100(v: float) -> int:
    return int(max(0, min(100, round(v))))


def _dedupe_preserve(values: Iterable[str]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for v in values:
        if v not in seen:
            out.append(v)
            seen.add(v)
    return out


def _parse_amount(value: str) -> Optional[float]:
    if not value:
        return None

    cleaned = value
    cleaned = cleaned.replace(",", "")
    cleaned = re.sub(r"[^0-9.+-]", "", cleaned)
    try:
        amount = float(cleaned)
    except Exception:
        return None
    if amount <= 0:
        return None
    return amount


_MONTHS = {
    "jan": 1,
    "january": 1,
    "feb": 2,
    "february": 2,
    "mar": 3,
    "march": 3,
    "apr": 4,
    "april": 4,
    "may": 5,
    "jun": 6,
    "june": 6,
    "jul": 7,
    "july": 7,
    "aug": 8,
    "august": 8,
    "sep": 9,
    "sept": 9,
    "september": 9,
    "oct": 10,
    "october": 10,
    "nov": 11,
    "november": 11,
    "dec": 12,
    "december": 12,
}


def _to_iso_date(d: date) -> str:
    return d.isoformat()


def _parse_date(value: str) -> Optional[str]:
    if not value:
        return None

    v = value.strip()
    v = re.sub(r"\s+", " ", v)
    v = v.replace(".", "-")

    # Numeric formats: YYYY-MM-DD, DD/MM/YYYY, MM/DD/YYYY, etc.
    m = re.search(r"\b(\d{4})[/-](\d{1,2})[/-](\d{1,2})\b", v)
    if m:
        y, mm, dd = int(m.group(1)), int(m.group(2)), int(m.group(3))
        try:
            return _to_iso_date(date(y, mm, dd))
        except Exception:
            return None

    m = re.search(r"\b(\d{1,2})[/-](\d{1,2})[/-](\d{2,4})\b", v)
    if m:
        a, b, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
        if y < 100:
            y = 2000 + y

        # Resolve ambiguity: if first part > 12 => it's day
        day_first = a > 12
        if day_first:
            dd, mm = a, b
        else:
            # Default to month-first for receipts, but still validate
            mm, dd = a, b
            if dd > 12 and mm <= 12:
                dd, mm = a, b

        try:
            return _to_iso_date(date(y, mm, dd))
        except Exception:
            return None

    # Month name formats: 12 Dec 2001, Dec 12, 2001
    m = re.search(
        r"\b(?:(\d{1,2})\s+([A-Za-z]{3,9})\s+(\d{4})|([A-Za-z]{3,9})\s+(\d{1,2})(?:,)?\s+(\d{4}))\b",
        v,
        re.IGNORECASE,
    )
    if m:
        if m.group(1):
            dd = int(m.group(1))
            mm = _MONTHS.get(m.group(2).lower())
            y = int(m.group(3))
        else:
            mm = _MONTHS.get(m.group(4).lower())
            dd = int(m.group(5))
            y = int(m.group(6))
        if not mm:
            return None
        try:
            return _to_iso_date(date(y, mm, dd))
        except Exception:
            return None

    return None


def _is_plausible_invoice_id(v: str) -> bool:
    if not v:
        return False
    v = v.strip()
    if len(v) < 2 or len(v) > 32:
        return False
    if re.fullmatch(r"\d{1,2}[/-]\d{1,2}[/-]\d{2,4}", v):
        return False
    # Many invoices use numeric-only IDs (often with leading zeros).
    # Allow digits-only if it's not too short/long and not a decimal amount.
    if re.fullmatch(r"\d+", v):
        return 3 <= len(v) <= 12
    if re.fullmatch(r"\d+\.\d+", v):
        return False
    # Must have at least one digit, and should be mostly token-like
    if not re.search(r"\d", v):
        return False
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._\-/#]{1,31}", v):
        return False
    return True


def _line_keyword_candidates(
    lines: list[str],
    keywords: list[str],
    value_pattern: re.Pattern,
    base_score: float,
    allow_next_line: bool = True,
    table_penalty: float = 20.0,
) -> list[Candidate]:
    candidates: list[Candidate] = []
    keyword_re = re.compile(r"(?:" + "|".join(re.escape(k) for k in keywords) + r")", re.IGNORECASE)
    for idx, line in enumerate(lines):
        lower = line.lower()
        if not keyword_re.search(lower):
            continue

        score = base_score
        if _looks_like_table_row(line):
            score -= table_penalty

        m = value_pattern.search(line)
        if m:
            v = _clean_value(m.group("value"))
            if v:
                candidates.append(Candidate(v, score + 15.0, "keyword_same_line", idx))
                continue

        if allow_next_line and idx + 1 < len(lines):
            next_line = lines[idx + 1]
            m2 = value_pattern.search(next_line)
            if m2:
                v = _clean_value(m2.group("value"))
                if v:
                    candidates.append(Candidate(v, score + 10.0, "keyword_next_line", idx + 1))
            else:
                # Sometimes the entire next line is the value
                v = _clean_value(next_line)
                if v and len(v) <= 60:
                    candidates.append(Candidate(v, score + 5.0, "keyword_next_line_raw", idx + 1))

    return candidates


def _pick_best(candidates: list[Candidate]) -> Optional[Candidate]:
    if not candidates:
        return None
    # Prefer higher score, then earlier line (header bias)
    return sorted(candidates, key=lambda c: (-c.score, c.line_index))[0]


def _extract_invoice_id(lines: list[str]) -> tuple[Optional[str], int]:
    keywords = ["invoice no", "invoice #", "invoice number", "invoice id", "inv no", "inv #", "receipt no", "reference", "ref"]
    pattern = re.compile(r"(?P<value>[A-Za-z0-9][A-Za-z0-9._\-/#]{1,31})")

    # strong: keyword + token
    candidates = _line_keyword_candidates(
        lines,
        keywords,
        re.compile(r"(?:no|number|#|id)?\s*[:#-]?\s*(?P<value>[A-Za-z0-9][A-Za-z0-9._\-/#]{1,31})", re.IGNORECASE),
        base_score=70.0,
        allow_next_line=True,
        table_penalty=30.0,
    )

    # fallback: any plausible token near "invoice"
    for idx, line in enumerate(lines[:40]):
        if re.search(r"\binvoice\b|\binv\b", line, re.IGNORECASE):
            for m in pattern.finditer(line):
                v = _clean_value(m.group("value"))
                if _is_plausible_invoice_id(v):
                    candidates.append(Candidate(v, 45.0, "invoice_token_fallback", idx))

    best = _pick_best([c for c in candidates if _is_plausible_invoice_id(c.value)])
    if not best:
        return None, 0
    return best.value, _clamp_0_100(best.score)


def _extract_date(lines: list[str]) -> tuple[Optional[str], int]:
    keywords = ["invoice date", "date", "transaction date", "bill date"]
    value_pat = re.compile(
        r"(?P<value>\d{1,4}[/-]\d{1,2}[/-]\d{1,4}|\d{1,2}\s+[A-Za-z]{3,9}\s+\d{4}|[A-Za-z]{3,9}\s+\d{1,2},?\s+\d{4})",
        re.IGNORECASE,
    )

    candidates = _line_keyword_candidates(
        lines,
        keywords,
        re.compile(r"(?:date)?\s*[:#-]?\s*(?P<value>.+)$", re.IGNORECASE),
        base_score=65.0,
        allow_next_line=True,
        table_penalty=20.0,
    )

    # Convert raw candidates to parsed dates
    parsed: list[Candidate] = []
    for c in candidates:
        m = value_pat.search(c.value)
        raw = m.group("value") if m else c.value
        iso = _parse_date(raw)
        if iso:
            parsed.append(Candidate(iso, c.score + 10.0, c.reason, c.line_index))

    # fallback: first plausible date in first 60 lines
    for idx, line in enumerate(lines[:60]):
        for m in value_pat.finditer(line):
            iso = _parse_date(m.group("value"))
            if iso:
                bonus = 0.0
                if idx < 15:
                    bonus = 8.0
                parsed.append(Candidate(iso, 40.0 + bonus, "date_fallback", idx))

    best = _pick_best(parsed)
    if not best:
        return None, 0
    return best.value, _clamp_0_100(best.score)


def _extract_amount(lines: list[str]) -> tuple[Optional[str], int]:
    # Prefer strong total signals
    keyword_groups = [
        (["grand total", "amount due", "balance due"], 85.0),
        (["total due", "total"], 75.0),
        (["amount"], 60.0),
    ]

    money_re = re.compile(
        r"(?P<value>(?:USD|EUR|GBP|INR|AED)?\s*[$€£₹]?\s*\d{1,3}(?:,\d{3})*(?:\.\d{2})?|[$€£₹]\s*\d+(?:\.\d{2})?)",
        re.IGNORECASE,
    )

    blocklist = ["subtotal", "tax", "vat", "tip", "change", "discount", "quantity", "qty", "rate", "unit price"]
    candidates: list[Candidate] = []
    for keywords, base in keyword_groups:
        for idx, line in enumerate(lines):
            low = line.lower()
            if not any(k in low for k in keywords):
                continue
            if any(b in low for b in blocklist) and "total" not in low:
                continue

            for m in money_re.finditer(line):
                v = _clean_value(m.group("value"))
                amt = _parse_amount(v)
                if amt is None:
                    continue

                score = base
                if _looks_like_table_row(line):
                    score -= 35.0
                if "grand" in low or "amount due" in low or "balance" in low:
                    score += 10.0
                if "subtotal" in low:
                    score -= 20.0

                candidates.append(Candidate(f"{amt:.2f}", score, "amount_keyword", idx))

            # If keyword on line and amount is on next line
            if idx + 1 < len(lines) and any(k in low for k in ["total", "amount due", "balance"]):
                next_line = lines[idx + 1]
                for m in money_re.finditer(next_line):
                    v = _clean_value(m.group("value"))
                    amt = _parse_amount(v)
                    if amt is None:
                        continue
                    score = base - 5.0
                    candidates.append(Candidate(f"{amt:.2f}", score, "amount_next_line", idx + 1))

    # fallback: choose the largest plausible amount in non-table lines
    fallback_amounts: list[tuple[float, int]] = []
    for idx, line in enumerate(lines[-80:]):
        if _looks_like_table_row(line):
            continue
        if any(b in line.lower() for b in blocklist):
            continue
        for m in money_re.finditer(line):
            amt = _parse_amount(m.group("value"))
            if amt is not None:
                fallback_amounts.append((amt, idx))

    if fallback_amounts:
        largest = max(fallback_amounts, key=lambda x: x[0])[0]
        candidates.append(Candidate(f"{largest:.2f}", 35.0, "amount_largest_fallback", len(lines) - 1))

    best = _pick_best(candidates)
    if not best:
        return None, 0
    return best.value, _clamp_0_100(best.score)


def _extract_name(lines: list[str]) -> tuple[Optional[str], int]:
    keywords = ["bill to", "billed to", "customer", "name", "sold to"]
    ignore = [
        "ship to",
        "invoice",
        "invoice #",
        "invoice no",
        "payment terms",
        "phone",
        "email",
        "address",
        "tax",
        "subtotal",
        "total",
    ]

    # Capture a reasonable "person/company"-like string (letters + spaces)
    value_pat = re.compile(r"(?P<value>[A-Za-z][A-Za-z .,'-]{1,60})")

    candidates = _line_keyword_candidates(
        lines,
        keywords,
        re.compile(r"(?:bill to|billed to|customer|name|sold to)\s*[:#-]?\s*(?P<value>.+)$", re.IGNORECASE),
        base_score=70.0,
        allow_next_line=True,
        table_penalty=25.0,
    )

    refined: list[Candidate] = []
    for c in candidates:
        v = _clean_value(c.value)
        low = v.lower()
        if any(x in low for x in ignore):
            continue
        m = value_pat.search(v)
        v2 = _clean_value(m.group("value")) if m else v
        # Avoid titles/labels
        v2 = re.sub(r"\b(name of rep|invoice hub|rep)\b.*$", "", v2, flags=re.IGNORECASE).strip()
        if not v2:
            continue
        if len(v2.split()) == 1 and len(v2) < 3:
            continue
        if re.search(r"\d", v2):
            continue
        refined.append(Candidate(v2, c.score, c.reason, c.line_index))

    # block/section fallback: if "Bill To" line appears, take next non-table, non-address-ish line
    for idx, line in enumerate(lines[:60]):
        if re.search(r"\bbill\s*to\b|\bcustomer\b", line, re.IGNORECASE):
            for j in range(idx + 1, min(idx + 5, len(lines))):
                v = _clean_value(lines[j])
                low = v.lower()
                if not v:
                    continue
                if _looks_like_table_row(v):
                    continue
                if any(x in low for x in ignore):
                    continue
                if re.search(r"@", v):
                    continue
                if re.search(r"\d", v) and len(v.split()) >= 3:
                    continue
                if re.fullmatch(r"[A-Za-z .,'-]{2,60}", v):
                    refined.append(Candidate(v, 55.0, "billto_block_fallback", j))
                    break

    best = _pick_best(refined)
    if not best:
        return None, 0
    return best.value, _clamp_0_100(best.score)


def extract_document(text: str) -> dict:
    lines = _split_lines(text or "")
    # Most key fields live near the top of the page; line-items tables are usually lower.
    top_lines = lines[:80]
    non_table_top_lines = [ln for ln in top_lines if not _looks_like_table_row(ln)]

    # Invoice ID + Date are commonly inside small key/value tables (which may look "tabular").
    # Use top_lines (not filtered) but rely on keyword proximity + penalties.
    invoice_id, invoice_conf = _extract_invoice_id(top_lines)
    dt, date_conf = _extract_date(top_lines)
    name, name_conf = _extract_name(non_table_top_lines)
    amount, amount_conf = _extract_amount(lines)

    data = {
        "name": name or "",
        "date": dt or "",
        "amount": amount or "",
        "invoice_id": invoice_id or "",
    }

    confidence = {
        "name": name_conf,
        "date": date_conf,
        "amount": amount_conf,
        "invoice_id": invoice_conf,
    }

    errors: list[str] = []
    if not data["name"]:
        errors.append("Name is required")
    if not data["date"]:
        errors.append("Date is required")
    if not data["amount"]:
        errors.append("Amount is required")
    if not data["invoice_id"]:
        errors.append("Invoice ID is required")

    # Semantic validation
    if data["date"] and not _parse_date(data["date"]):
        errors.append("Invalid date format")
    if data["amount"] and _parse_amount(data["amount"]) is None:
        errors.append("Invalid amount")
    if data["invoice_id"] and not _is_plausible_invoice_id(data["invoice_id"]):
        errors.append("Invalid invoice ID")

    success = len(errors) == 0
    return {
        "success": success,
        "data": data,
        "errors": _dedupe_preserve(errors),
        "confidence": confidence,
    }


def extract_data(text: str) -> dict:
    """Backward-compatible helper returning only the `data` dict."""
    return extract_document(text)["data"]
