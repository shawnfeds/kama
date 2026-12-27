"""Field-level, feed-level, and archive-level validation for kāma JSON data."""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

EMAIL_VALID_RE = re.compile(r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$")
ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
BOOKING_ID_RE = re.compile(r"^20\d{8}$")
PIN_CODE_RE = re.compile(r"^403\d{3}$")
INDIAN_MOBILE_RE = re.compile(r"^(?:\+?91)?[6-9]\d{9}$")
GOA_LANDLINE_RE = re.compile(r"^(?:0832|\+?91832)\d{6,7}$")
GENERIC_LANDLINE_RE = re.compile(r"^0\d{9,10}$")


def is_valid_email(email: str) -> bool:
    cleaned = email.strip()
    if not cleaned or ".." in cleaned:
        return False
    return bool(EMAIL_VALID_RE.match(cleaned))


def is_valid_phone(phone: str) -> bool:
    raw = phone.strip()
    if not raw:
        return False
    digits = re.sub(r"\D", "", raw)
    if not digits or len(set(digits)) == 1:
        return False
    # Reject O Heraldo 10-digit booking IDs (e.g. 2026036977) and Goa PIN codes (403xxx)
    if BOOKING_ID_RE.match(digits) or PIN_CODE_RE.match(digits):
        return False
    normalized = f"+{digits}" if raw.startswith("+") else digits
    return bool(
        INDIAN_MOBILE_RE.match(normalized)
        or GOA_LANDLINE_RE.match(normalized)
        or GENERIC_LANDLINE_RE.match(digits)
    )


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


def validate_feed(
    feed: Dict[str, Any],
    data_dir: Optional[Path] = None,
    require_contact: bool = False,
) -> Tuple[bool, List[str]]:
    """Validate an entire edition feed dictionary against the kāma v1.0.0 schema."""
    errors: List[str] = []

    if feed.get("schemaVersion") != "1.0.0":
        errors.append("Invalid or missing schemaVersion (expected '1.0.0').")

    edition = feed.get("edition")
    edition_pub_date = ""
    if not isinstance(edition, dict):
        errors.append("Missing 'edition' object.")
    else:
        edition_pub_date = edition.get("publicationDate", "")
        if not is_valid_iso_date(edition_pub_date):
            errors.append(f"Invalid edition.publicationDate: {edition_pub_date!r}")
        if not isinstance(edition.get("pagesProcessed"), int) or edition["pagesProcessed"] < 0:
            errors.append("edition.pagesProcessed must be a non-negative integer.")

    source = feed.get("source")
    if not isinstance(source, dict) or not source.get("baseUrl", "").startswith("https://"):
        errors.append("source.baseUrl must be an HTTPS URL.")

    jobs = feed.get("jobs")
    if not isinstance(jobs, list):
        errors.append("'jobs' must be a list.")
    else:
        seen_ids: set[str] = set()
        seen_ad_titles: set[Tuple[str, str]] = set()
        for idx, job in enumerate(jobs):
            prefix = f"jobs[{idx}]"
            if not isinstance(job, dict):
                errors.append(f"{prefix} must be an object.")
                continue
            for req_key in ("id", "adId", "title", "publicationDate", "newspaperSource", "sourceUrl"):
                if not job.get(req_key):
                    errors.append(f"{prefix}.{req_key} is required and non-empty.")
            job_id = job.get("id")
            if job_id:
                if job_id in seen_ids:
                    errors.append(f"{prefix}.id is duplicated: {job_id!r}")
                seen_ids.add(job_id)

            ad_id = job.get("adId", "")
            title = job.get("title", "")
            if ad_id and title:
                pair = (ad_id, title.strip().lower())
                if pair in seen_ad_titles:
                    errors.append(f"{prefix} duplicates (adId, title): {pair!r}")
                seen_ad_titles.add(pair)

            if title and not is_valid_title(title):
                errors.append(f"{prefix}.title is invalid: {title!r}")
            job_pub_date = job.get("publicationDate", "")
            if job_pub_date and not is_valid_iso_date(job_pub_date):
                errors.append(f"{prefix}.publicationDate is invalid: {job_pub_date!r}")
            elif edition_pub_date and job_pub_date and job_pub_date != edition_pub_date:
                errors.append(
                    f"{prefix}.publicationDate ({job_pub_date}) does not match edition.publicationDate ({edition_pub_date})."
                )
            conf = job.get("ocrConfidence")
            if not isinstance(conf, (int, float)) or not (0.0 <= conf <= 1.0):
                errors.append(f"{prefix}.ocrConfidence must be between 0.0 and 1.0.")
            for email in job.get("contactEmail", []):
                if not is_valid_email(email):
                    errors.append(f"{prefix}.contactEmail contains invalid email: {email!r}")
            for phone in job.get("contactPhone", []):
                if not is_valid_phone(phone):
                    errors.append(f"{prefix}.contactPhone contains invalid phone: {phone!r}")
            if require_contact:
                valid_phones = [p for p in job.get("contactPhone", []) if isinstance(p, str) and is_valid_phone(p)]
                valid_emails = [e for e in job.get("contactEmail", []) if isinstance(e, str) and is_valid_email(e)]
                if not valid_phones and not valid_emails:
                    errors.append(f"{prefix} must contain at least one valid contactPhone or contactEmail.")
            if job.get("salary") and not is_valid_salary(job["salary"]):
                errors.append(f"{prefix}.salary is invalid: {job.get('salary')!r}")

            if data_dir is not None:
                for ref_key in ("adCropRef", "thumbnailRef"):
                    ref_val = job.get(ref_key)
                    if ref_val and not ref_val.startswith("https://"):
                        if not (data_dir / ref_val).exists():
                            errors.append(f"{prefix}.{ref_key} file does not exist: {ref_val!r}")

    return len(errors) == 0, errors


def validate_data_archive(data_dir: Path) -> Tuple[bool, List[str]]:
    """Validate latest.json, index.json, and all historical edition files in data_dir."""
    errors: List[str] = []
    index_path = data_dir / "index.json"
    latest_path = data_dir / "latest.json"
    editions_dir = data_dir / "editions"

    if not index_path.exists():
        errors.append("Missing data/index.json")
        return False, errors

    try:
        index_data = json.loads(index_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return False, [f"Invalid data/index.json: {exc}"]

    if index_data.get("schemaVersion") != "1.0.0":
        errors.append("index.json schemaVersion must be '1.0.0'")

    editions = index_data.get("editions")
    if not isinstance(editions, list):
        errors.append("index.json 'editions' must be a list")
        return False, errors

    seen_dates: set[str] = set()
    for idx, item in enumerate(editions):
        pub_date = item.get("publicationDate", "")
        rel_file = item.get("file", "")
        if not is_valid_iso_date(pub_date):
            errors.append(f"index.json editions[{idx}].publicationDate invalid: {pub_date!r}")
            continue
        if pub_date in seen_dates:
            errors.append(f"index.json has duplicate edition entry for {pub_date}")
        seen_dates.add(pub_date)

        expected_file = f"editions/{pub_date}.json"
        if rel_file != expected_file:
            errors.append(f"index.json editions[{idx}].file={rel_file!r} expected {expected_file!r}")

        ed_path = data_dir / rel_file
        if not ed_path.exists():
            errors.append(f"index.json references missing file: {rel_file}")
            continue

        try:
            ed_feed = json.loads(ed_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            errors.append(f"Invalid JSON in {rel_file}: {exc}")
            continue

        ok, feed_errs = validate_feed(ed_feed, data_dir=data_dir)
        if not ok:
            errors.extend(f"{rel_file}: {e}" for e in feed_errs)
        elif len(ed_feed.get("jobs", [])) != item.get("jobCount"):
            errors.append(
                f"index.json jobCount mismatch for {pub_date}: index={item.get('jobCount')} actual={len(ed_feed.get('jobs', []))}"
            )

    if latest_path.exists():
        try:
            latest_feed = json.loads(latest_path.read_text(encoding="utf-8"))
            ok, feed_errs = validate_feed(latest_feed, data_dir=data_dir)
            if not ok:
                errors.extend(f"latest.json: {e}" for e in feed_errs)
            latest_date = latest_feed.get("edition", {}).get("publicationDate")
            if editions and index_data.get("latestPublicationDate") != latest_date:
                errors.append(
                    f"latest.json date ({latest_date}) != index.json latestPublicationDate ({index_data.get('latestPublicationDate')})"
                )
        except (OSError, json.JSONDecodeError) as exc:
            errors.append(f"Invalid data/latest.json: {exc}")
    elif editions:
        errors.append("index.json lists editions but data/latest.json is missing")

    if editions_dir.exists():
        for fp in sorted(editions_dir.glob("*.json")):
            if not is_valid_iso_date(fp.stem):
                errors.append(f"Invalid edition filename: {fp.name}")

    return len(errors) == 0, errors


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Validate kāma data archive")
    parser.add_argument("--data-dir", type=Path, default=Path("data"), help="Path to data directory")
    args = parser.parse_args(argv)
    ok, errs = validate_data_archive(args.data_dir)
    if not ok:
        for err in errs:
            print(f"VALIDATION ERROR: {err}", file=sys.stderr)
        return 1
    print(f"Data archive validated successfully: {args.data_dir}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
