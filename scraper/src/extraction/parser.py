"""Structured job vacancy extraction from OCR'd newspaper advertisements."""

from __future__ import annotations

import re
from typing import List, Optional, Tuple

from config import (
    CATEGORY_KEYWORDS,
    GOA_LOCATIONS,
    LOW_CONFIDENCE_THRESHOLD,
    NEWSPAPER_SOURCE,
)
from models import AdBlock, JobVacancy

EMAIL_RE = re.compile(r"\b[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}\b")
PHONE_RE = re.compile(r"(?:\+91[\s-]?)?(?:0832[\s-]?\d{6,7}|\b[6-9]\d{4}[\s-]?\d{5}\b)")
SALARY_RE = re.compile(
    r"(?:\b(?:rs\.?|inr)|₹)\s*\d[\d,]*(?:\s*(?:-|to)\s*(?:\b(?:rs\.?|inr)|₹)?\s*\d[\d,]*)?(?:\s*(?:p\.?m\.?|per\s+month|per\s+annum|lpa|k))?"
    r"|\b\d{2,3}k\s*(?:-|to)\s*\d{2,3}k\b",
    re.IGNORECASE,
)
EXPERIENCE_RE = re.compile(
    r"(?:\b\d+\s*(?:-|to)\s*\d+\s*(?:years?|yrs?)\b|\b(?:min(?:imum)?\.?\s*)?\d+\+?\s*(?:years?|yrs?)\s*(?:of\s+)?(?:exp(?:erience)?)?)",
    re.IGNORECASE,
)
QUALIFICATION_RE = re.compile(
    r"\b(?:B\.?Com|M\.?Com|B\.?A\.?|M\.?A\.?|B\.?Sc|M\.?Sc|B\.?E\.?|B\.?Tech|M\.?Tech|MBA|BBA|BCA|MCA|ITI|Diploma|10th|12th|SSC|HSSC|Graduate|Post\s*Graduate|GNM|B\.?Pharm|D\.?Pharm|LLB|CA)\b[^.\n,;]{0,40}",
    re.IGNORECASE,
)
DEADLINE_RE = re.compile(
    r"(?:last\s+date|apply\s+(?:before|by|within)|deadline)\s*[:\-]?\s*([0-9]{1,2}[/-][0-9]{1,2}[/-][0-9]{2,4}|[0-9]{1,2}\s+[A-Za-z]{3,9}\s+[0-9]{4}|\d+\s+days)",
    re.IGNORECASE,
)
WALKIN_RE = re.compile(
    r"(walk[-\s]?in\s+interview[^\n]{0,140})",
    re.IGNORECASE,
)
MULTI_ROLE_LINE_RE = re.compile(
    r"^\s*(?:(?:\d+[.)]|[-•*])\s+)([A-Z][A-Za-z0-9 &/()\-]{2,60})$"
)
WANTED_PREFIX_RE = re.compile(
    r"^(?:wanted|required|hiring|urgent(?:ly)?\s+required|opening\s+for|vacancy\s+for)\s*[:\-]?\s*",
    re.IGNORECASE,
)


def clean_ocr_text(raw_text: str) -> str:
    """Clean safe OCR whitespace and punctuation artifacts without altering meaning."""
    text = raw_text.replace("\r\n", "\n").replace("\r", "\n")
    # Fix common OCR spacing around '@' in email addresses
    text = re.sub(r"([a-zA-Z0-9._%+-]+)\s*@\s*([a-zA-Z0-9.-]+\.[a-zA-Z]{2,})", r"\1@\2", text)
    lines = [re.sub(r"[ \t]+", " ", line).strip() for line in text.split("\n")]
    return "\n".join(line for line in lines if line)


def extract_emails(text: str) -> List[str]:
    found = [m.group(0).lower() for m in EMAIL_RE.finditer(text)]
    return list(dict.fromkeys(found))


def extract_phones(text: str) -> List[str]:
    phones: List[str] = []
    for m in PHONE_RE.finditer(text):
        cleaned = re.sub(r"[\s-]+", "", m.group(0))
        if cleaned.startswith("0832"):
            normalized = cleaned
        elif cleaned.startswith("+91"):
            normalized = cleaned
        elif len(cleaned) == 10:
            normalized = f"+91{cleaned}"
        else:
            normalized = cleaned
        if normalized not in phones:
            phones.append(normalized)
    return phones


def extract_location(text: str) -> Optional[str]:
    """Match known Goa locations in advertisement text; never invent a location."""
    lowered = text.lower()
    for loc in GOA_LOCATIONS:
        if re.search(r"\b" + re.escape(loc.lower()) + r"\b", lowered):
            return f"{loc}, Goa" if loc.lower() != "goa" else "Goa"
    return None


def classify_category(text: str) -> str:
    lowered = text.lower()
    best_cat = "General"
    best_hits = 0
    for cat, keywords in CATEGORY_KEYWORDS.items():
        hits = sum(1 for kw in keywords if kw in lowered)
        if hits > best_hits:
            best_hits = hits
            best_cat = cat
    return best_cat


def extract_company(lines: List[str]) -> Optional[str]:
    """Extract employer name if explicitly present via corporate suffixes or header lines."""
    corp_re = re.compile(
        r"([A-Z][A-Za-z0-9 &.,'-]{2,55}\b(?:Pvt\.?\s*Ltd\.?|Private\s+Limited|Ltd\.?|LLP|Resort|Resorts|Hotel|Hotels|Hospital|School|College|Enterprises|Industries|Associates|Group|Clinic|Systems|Solutions))",
    )
    for line in lines:
        match = corp_re.search(line)
        if match:
            val = match.group(1).strip(" ,-:")
            return val
    return None


def extract_employment_type(text: str) -> Optional[str]:
    lowered = text.lower()
    if "part-time" in lowered or "part time" in lowered:
        return "Part-time"
    if "contract" in lowered:
        return "Contract"
    if "intern" in lowered:
        return "Internship"
    if "full-time" in lowered or "full time" in lowered:
        return "Full-time"
    return None


def _split_multi_roles(cleaned_text: str) -> List[Tuple[str, str]]:
    """Detect if an ad lists multiple distinct roles; return list of (role_title, role_context)."""
    lines = [ln.strip() for ln in cleaned_text.split("\n") if ln.strip()]
    numbered_roles: List[Tuple[int, str]] = []
    for idx, line in enumerate(lines):
        m = MULTI_ROLE_LINE_RE.match(line)
        if m:
            candidate = m.group(1).strip(" :-.")
            # Skip lines that look like qualifications or contact info
            if not EMAIL_RE.search(candidate) and not PHONE_RE.search(candidate) and len(candidate.split()) <= 6:
                numbered_roles.append((idx, candidate))

    if len(numbered_roles) >= 2:
        roles: List[Tuple[str, str]] = []
        for i, (line_idx, title) in enumerate(numbered_roles):
            next_idx = numbered_roles[i + 1][0] if i + 1 < len(numbered_roles) else len(lines)
            snippet = "\n".join(lines[line_idx:next_idx])
            roles.append((title, snippet))
        return roles

    # Single role extraction from first meaningful line
    title = _infer_single_title(lines)
    return [(title, cleaned_text)]


def _infer_single_title(lines: List[str]) -> str:
    for line in lines[:4]:
        stripped = WANTED_PREFIX_RE.sub("", line).strip(" :-•*")
        if not stripped:
            continue
        upper = stripped.upper()
        if upper in {"WANTED", "VACANCIES", "APPOINTMENTS", "JOB VACANCIES", "RECRUITMENT", "HIRING"}:
            continue
        # Strip trailing contact clauses before checking if the line is purely contact info
        no_contact = re.split(r"\b(?:email|e-mail|ph|phone|call|contact|mob)\s*[:\-]?", stripped, flags=re.IGNORECASE)[0].strip(" .,-|")
        candidate = no_contact if no_contact else stripped
        if EMAIL_RE.search(candidate) or PHONE_RE.search(candidate):
            continue
        # Take first clause if separated by dash/pipe
        head = re.split(r"\s+[|\-–]\s+", candidate)[0].strip()
        if 2 <= len(head) <= 70:
            return head
    return "General Vacancy"


def extract_jobs_from_ad(
    ad: AdBlock,
    publication_date: str,
    low_conf_threshold: float = LOW_CONFIDENCE_THRESHOLD,
) -> List[JobVacancy]:
    """Extract one or more JobVacancy objects from a single AdBlock."""
    cleaned = clean_ocr_text(ad.raw_text)
    if not cleaned:
        return []

    lines = [ln.strip() for ln in cleaned.split("\n") if ln.strip()]
    company = extract_company(lines)
    location = extract_location(cleaned)
    shared_phones = extract_phones(cleaned)
    shared_emails = extract_emails(cleaned)
    walkin_match = WALKIN_RE.search(cleaned)
    is_walk_in = walkin_match is not None
    walk_in_details = walkin_match.group(1).strip() if walkin_match else None
    deadline_match = DEADLINE_RE.search(cleaned)
    deadline = deadline_match.group(1).strip() if deadline_match else None

    roles = _split_multi_roles(cleaned)
    vacancies: List[JobVacancy] = []

    for idx, (role_title, role_context) in enumerate(roles, start=1):
        combined_context = f"{role_context}\n{cleaned}" if len(roles) > 1 else cleaned
        salary_match = SALARY_RE.search(role_context) or (
            SALARY_RE.search(cleaned) if len(roles) == 1 else None
        )
        salary_candidate = salary_match.group(0).strip(" ,.") if salary_match else None
        salary = salary_candidate if (salary_candidate and re.search(r"\d", salary_candidate)) else None

        exp_match = EXPERIENCE_RE.search(role_context) or (
            EXPERIENCE_RE.search(cleaned) if len(roles) == 1 else None
        )
        experience = exp_match.group(0).strip() if exp_match else None

        qual_matches = QUALIFICATION_RE.findall(role_context)
        if not qual_matches and len(roles) == 1:
            qual_matches = QUALIFICATION_RE.findall(cleaned)
        qualification = ", ".join(dict.fromkeys(q.strip(" ,.;:") for q in qual_matches)) or None

        is_fresher = bool(re.search(r"\bfreshers?\b|\bno\s+experience\b", combined_context, re.IGNORECASE))
        emp_type = extract_employment_type(combined_context)
        category = classify_category(f"{role_title} {role_context}")

        job_id = f"job-{publication_date}-p{ad.page_number:02d}-{ad.ad_id.split('-')[-1]}-{idx:02d}"
        vacancies.append(
            JobVacancy(
                id=job_id,
                ad_id=ad.ad_id,
                title=role_title,
                company=company,
                location=location,
                category=category,
                experience=experience,
                qualification=qualification,
                salary=salary,
                salary_available=salary is not None,
                employment_type=emp_type,
                is_fresher_friendly=is_fresher,
                is_walk_in=is_walk_in,
                walk_in_details=walk_in_details,
                description=role_context if len(roles) > 1 else cleaned,
                responsibilities=[],
                requirements=[r for r in (qualification, experience) if r],
                contact_phone=shared_phones,
                contact_email=shared_emails,
                application_deadline=deadline,
                publication_date=publication_date,
                newspaper_source=NEWSPAPER_SOURCE,
                page_number=ad.page_number,
                source_url=ad.source_url,
                ad_crop_ref=ad.crop_path,
                thumbnail_ref=ad.thumbnail_path,
                ocr_confidence=ad.ocr_confidence,
                is_low_confidence=ad.ocr_confidence < low_conf_threshold,
                first_seen_date=ad.first_seen_date or publication_date,
                last_seen_date=ad.last_seen_date or publication_date,
                publication_dates=ad.publication_dates or [publication_date],
                occurrence_count=ad.occurrence_count,
            )
        )

    return vacancies
