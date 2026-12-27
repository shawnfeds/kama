"""Tests for job extraction, multi-role splitting, and validation."""

from extraction.parser import clean_ocr_text, extract_jobs_from_ad
from models import AdBlock
from validation.validator import (
    is_valid_email,
    is_valid_iso_date,
    is_valid_phone,
    is_valid_salary,
    validate_feed,
)


def test_clean_ocr_text_fixes_email_spacing():
    raw = "Send CV to hr @ goaresorts.com   \n\n  Call: 9822012345"
    cleaned = clean_ocr_text(raw)
    assert "hr@goaresorts.com" in cleaned
    assert "\n\n" not in cleaned


def test_safe_ocr_corrections_preserve_numbers_emails_and_salaries():
    raw = "Flela oificer & Oitice statf\nSalary Rs. 15,000 p.m.\nEmail: flela@example.com\nPh: 9822012345"
    cleaned = clean_ocr_text(raw)
    assert "Field officer" in cleaned
    assert "Office staff" in cleaned
    assert "Rs. 15,000 p.m." in cleaned
    assert "flela@example.com" in cleaned
    assert "9822012345" in cleaned


def test_single_job_extraction_does_not_invent_missing_fields():
    ad = AdBlock(
        ad_id="ad-2026-12-26-p10-01",
        page_number=10,
        source_url="https://epaper.heraldgoa.in/epaper/oheraldo/2026-12-26/page/10",
        section_heading="WANTED",
        raw_text=(
            "WANTED\n"
            "Experienced Receptionist\n"
            "For a boutique hotel in Calangute, Goa.\n"
            "Qualification: Graduate. Freshers may also apply.\n"
            "Email: careers@coastalinn.in\n"
            "Call: 0832-2276543"
        ),
        ocr_confidence=0.88,
    )
    jobs = extract_jobs_from_ad(ad, "2026-12-26")
    assert len(jobs) == 1
    job = jobs[0]
    assert job.title == "Experienced Receptionist"
    assert job.location == "Calangute, Goa"
    assert job.category == "Hospitality"
    assert job.salary is None
    assert job.salary_available is False
    assert job.is_fresher_friendly is True
    assert "careers@coastalinn.in" in job.contact_email
    assert "08322276543" in job.contact_phone


def test_multi_role_ad_splits_into_linked_vacancies():
    ad = AdBlock(
        ad_id="ad-2026-12-26-p11-02",
        page_number=11,
        source_url="https://epaper.heraldgoa.in/epaper/oheraldo/2026-12-26/page/11",
        section_heading="JOB VACANCIES",
        raw_text=(
            "Goa Coastal Resorts Pvt. Ltd. - Panjim\n"
            "1. Accountant\n"
            "B.Com with 3 years experience, Salary Rs. 25,000 p.m.\n"
            "2. Sales Executive\n"
            "2 years exp in field sales\n"
            "3. Driver\n"
            "Heavy vehicle license required\n"
            "Walk-in interview on 28-12-2026 at 10 AM.\n"
            "Email: jobs@goacoastal.in | Ph: 9822111222"
        ),
        ocr_confidence=0.84,
    )
    jobs = extract_jobs_from_ad(ad, "2026-12-26")
    assert len(jobs) == 3
    assert [j.title for j in jobs] == ["Accountant", "Sales Executive", "Driver"]
    assert all(j.ad_id == ad.ad_id for j in jobs)
    assert all(j.company == "Goa Coastal Resorts Pvt. Ltd." for j in jobs)
    assert all(j.is_walk_in for j in jobs)
    assert jobs[0].salary_available is True
    assert jobs[1].salary_available is False


def test_salary_regex_does_not_match_years_comma():
    ad = AdBlock(
        ad_id="ad-2026-12-26-p10-09",
        page_number=10,
        source_url="https://epaper.heraldgoa.in/epaper/oheraldo/2026-12-26/page/10",
        section_heading="WANTED",
        raw_text="Wanted Supervisor, 2 yrs, good communication skills. Ph: 9822012345",
        ocr_confidence=0.85,
    )
    jobs = extract_jobs_from_ad(ad, "2026-12-26")
    assert len(jobs) == 1
    assert jobs[0].salary is None
    assert jobs[0].salary_available is False


def test_validators_and_feed_schema():
    assert is_valid_email("hr@kama.in")
    assert not is_valid_email("invalid-email")
    assert is_valid_phone("+919822012345")
    assert not is_valid_phone("123")
    assert is_valid_iso_date("2026-12-26")
    assert not is_valid_iso_date("26-12-2026")
    assert is_valid_salary("Rs. 20,000 p.m.")

    valid_feed = {
        "schemaVersion": "1.0.0",
        "source": {"baseUrl": "https://epaper.heraldgoa.in"},
        "edition": {"publicationDate": "2026-12-26", "pagesProcessed": 14},
        "jobs": [
            {
                "id": "job-1",
                "adId": "ad-1",
                "title": "Accountant",
                "publicationDate": "2026-12-26",
                "newspaperSource": "O Heraldo",
                "sourceUrl": "https://epaper.heraldgoa.in/epaper/oheraldo/2026-12-26/page/10",
                "ocrConfidence": 0.9,
                "contactEmail": ["hr@example.com"],
                "contactPhone": ["+919822012345"],
            }
        ],
    }
    ok, errors = validate_feed(valid_feed)
    assert ok, errors

    bad_feed = dict(valid_feed, schemaVersion="0.0.1")
    ok_bad, errs_bad = validate_feed(bad_feed)
    assert not ok_bad
    assert len(errs_bad) > 0
