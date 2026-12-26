"""Field-level and feed-level validation for extracted job advertisements."""

from __future__ import annotations

import re
from datetime import datetime
from typing import Any, Dict, List, Tuple

EMAIL_VALID_RE = re.compile(r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$")
ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def is_valid_email(email: str) -> bool:
    return bool(EMAIL_VALID_RE.match(email.strip()))


def is_valid_phone(phone: str) -> bool:
    digits = re.sub(r"\D", "", phone)
    return 7 <= len(digits) <= 15


def is_valid_iso_date(date_str: str) -> bool:
    if not ISO_DATE_RE.match(date_str):
        return False
    try:
        datetime.strptime(date_str, "%Y-%m-%d")
        return True
    except ValueError:
        return False


def is_valid_salary(salary: str) -> bool:
    return bool(re.search(r"\d", salary)) and len(salary.strip()) <= 80


def is_valid_title(title: str) -> bool:
    cleaned = title.strip()
    return 2 <= len(cleaned) <= 100 and any(ch.isalpha() for ch in cleaned)


def validate_feed(feed: Dict[str, Any]) -> Tuple[bool, List[str]]:
    """Validate an entire edition feed dictionary against the kāma v1.0.0 schema."""
    errors: List[str] = []

    if feed.get("schemaVersion") != "1.0.0":
        errors.append("Invalid or missing schemaVersion (expected '1.0.0').")

    edition = feed.get("edition")
    if not isinstance(edition, dict):
        errors.append("Missing 'edition' object.")
    else:
        pub_date = edition.get("publicationDate", "")
        if not is_valid_iso_date(pub_date):
            errors.append(f"Invalid edition.publicationDate: {pub_date!r}")
        if not isinstance(edition.get("pagesProcessed"), int) or edition["pagesProcessed"] < 0:
            errors.append("edition.pagesProcessed must be a non-negative integer.")

    source = feed.get("source")
    if not isinstance(source, dict) or not source.get("baseUrl", "").startswith("https://"):
        errors.append("source.baseUrl must be an HTTPS URL.")

    jobs = feed.get("jobs")
    if not isinstance(jobs, list):
        errors.append("'jobs' must be a list.")
    else:
        for idx, job in enumerate(jobs):
            prefix = f"jobs[{idx}]"
            if not isinstance(job, dict):
                errors.append(f"{prefix} must be an object.")
                continue
            for req_key in ("id", "adId", "title", "publicationDate", "newspaperSource", "sourceUrl"):
                if not job.get(req_key):
                    errors.append(f"{prefix}.{req_key} is required and non-empty.")
            if job.get("title") and not is_valid_title(job["title"]):
                errors.append(f"{prefix}.title is invalid: {job.get('title')!r}")
            if job.get("publicationDate") and not is_valid_iso_date(job["publicationDate"]):
                errors.append(f"{prefix}.publicationDate is invalid: {job.get('publicationDate')!r}")
            conf = job.get("ocrConfidence")
            if not isinstance(conf, (int, float)) or not (0.0 <= conf <= 1.0):
                errors.append(f"{prefix}.ocrConfidence must be between 0.0 and 1.0.")
            for email in job.get("contactEmail", []):
                if not is_valid_email(email):
                    errors.append(f"{prefix}.contactEmail contains invalid email: {email!r}")
            for phone in job.get("contactPhone", []):
                if not is_valid_phone(phone):
                    errors.append(f"{prefix}.contactPhone contains invalid phone: {phone!r}")
            if job.get("salary") and not is_valid_salary(job["salary"]):
                errors.append(f"{prefix}.salary is invalid: {job.get('salary')!r}")

    return len(errors) == 0, errors
