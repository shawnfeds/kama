"""Permanent regression test suite for job classification, false-positive prevention, and publishing safety."""

from pathlib import Path

from classification.classifier import classify_advertisement
from extraction.parser import extract_jobs_from_ad
from models import AdBlock, EditionInfo, PipelineMetrics
from publishing.publisher import build_edition_feed, publish_feed


def test_news_article_mentioning_vacancies_rejected():
    text = (
        "PANAJI: The Chief Minister announced on Friday that the government will review "
        "pending vacancies in the Directorate of Health Services next month."
    )
    clf = classify_advertisement(text, section_heading="JOBS")
    assert clf.is_job is False
    assert clf.review_status == "excluded"


def test_editorial_discussing_employment_opportunities_rejected():
    text = (
        "Editorial: Youth unemployment and career opportunities in Goa's tourism sector "
        "require long-term skill training and public investment."
    )
    clf = classify_advertisement(text)
    assert clf.is_job is False
    assert clf.review_status == "excluded"


def test_company_mentioned_in_news_with_recruitment_keywords_rejected_or_reviewed():
    mixed = (
        "outside Holy Spirit Church, add to the festive spirit as the town celebrates Christmas e mm\n"
        "Copper cables worth Rs 3.5 lakh stolen in Panjim\n"
        "Team Herald\n"
        "PANJIM: The Panjim police have registered a theft case after eight copper cables "
        "were allegedly stolen from the Inox parking area. According to a complaint lodged by "
        "Third Wave Service Pvt Ltd, the theft occurred on December 21.\n"
        "APPOINTMENTS\n"
        "Applications are invited for Site Engineer."
    )
    clf = classify_advertisement(mixed, section_heading="APPOINTMENTS")
    assert clf.is_job is False
    assert clf.review_status in {"review_required", "excluded"}


def test_course_advertisement_promising_job_placement_rejected():
    course = (
        "Admissions Open! Join our 6-month Tally & GST certificate course with 100% job placement "
        "assistance and career opportunities. Batch starts Monday in Panjim. Call 9822012345."
    )
    clf = classify_advertisement(course)
    assert clf.is_job is False
    assert clf.review_status == "excluded"


def test_recruitment_agency_promotion_without_open_role_routed_to_review():
    agency = (
        "Goa Manpower Consultancy: We provide staffing solutions and manpower supply for hotels "
        "and corporate offices across Goa. Employers contact us on 9822012345."
    )
    clf = classify_advertisement(agency, section_heading="APPOINTMENTS")
    assert clf.is_job is False
    assert clf.review_status == "review_required"


def test_landmark_company_not_extracted_as_employer():
    ad = AdBlock(
        ad_id="ad-2026-12-27-p04-01",
        page_number=4,
        source_url="https://epaper.heraldgoa.in/epaper/oheraldo/2026-12-27/page/4",
        section_heading="WANTED",
        raw_text=(
            "Wanted Office Assistant\n"
            "Near Apollo Hospital, Margao.\n"
            "Graduate with computer knowledge. Ph: 9822012345"
        ),
        ocr_confidence=0.88,
    )
    jobs = extract_jobs_from_ad(ad, "2026-12-27")
    assert len(jobs) == 1
    assert jobs[0].title == "Office Assistant"
    assert jobs[0].company is None
    assert jobs[0].location == "Margao, Goa"


def test_genuine_short_job_ad_and_missing_contacts_preserved():
    short_ad = "Wanted Driver with valid license in Mapusa. Ph: 9822112233"
    clf_short = classify_advertisement(short_ad, section_heading="WANTED")
    assert clf_short.is_job is True
    assert clf_short.review_status == "confirmed"

    no_contact_ad = (
        "SITUATIONS VACANT\n"
        "Wanted Experienced Accountant (B.Com, Tally) for Mandovi Resorts, Panjim. "
        "Apply in person between 10am and 1pm."
    )
    clf_no_contact = classify_advertisement(no_contact_ad, section_heading="SITUATIONS VACANT")
    assert clf_no_contact.is_job is True
    assert clf_no_contact.review_status == "confirmed"

    ad = AdBlock(
        ad_id="ad-2026-12-27-p04-02",
        page_number=4,
        source_url="https://epaper.heraldgoa.in/epaper/oheraldo/2026-12-27/page/4",
        section_heading="SITUATIONS VACANT",
        raw_text=no_contact_ad,
        ocr_confidence=0.85,
        ad_category=clf_no_contact.ad_category,
        detection_confidence=0.90,
        classification_confidence=clf_no_contact.confidence,
        review_status=clf_no_contact.review_status,
    )
    jobs = extract_jobs_from_ad(ad, "2026-12-27")
    assert len(jobs) == 1
    assert jobs[0].company == "Mandovi Resorts"
    assert jobs[0].location == "Panjim, Goa"
    assert jobs[0].contact_phone == []
    assert jobs[0].contact_email == []


def test_genuine_imperfect_ocr_and_multi_position_preserved():
    imperfect = (
        "Urgenily Required Receptionist for Dental Clinic in Margao. "
        "Graduate with 1 yr exp. Call 9822012345"
    )
    clf = classify_advertisement(imperfect, section_heading="WANTED")
    assert clf.is_job is True
    assert clf.review_status == "confirmed"

    multi = (
        "Goa Coastal Resorts Pvt. Ltd. - Calangute\n"
        "1. Sous Chef\n"
        "2. Front Office Executive\n"
        "3. Housekeeping Supervisor\n"
        "Email CV to hr@goacoastal.in"
    )
    clf_multi = classify_advertisement(multi, section_heading="APPOINTMENTS")
    assert clf_multi.is_job is True
    ad = AdBlock(
        ad_id="ad-2026-12-27-p04-03",
        page_number=4,
        source_url="https://epaper.heraldgoa.in/epaper/oheraldo/2026-12-27/page/4",
        section_heading="APPOINTMENTS",
        raw_text=multi,
        ocr_confidence=0.89,
        ad_category=clf_multi.ad_category,
        detection_confidence=0.90,
        classification_confidence=clf_multi.confidence,
        review_status=clf_multi.review_status,
    )
    jobs = extract_jobs_from_ad(ad, "2026-12-27")
    assert [j.title for j in jobs] == ["Sous Chef", "Front Office Executive", "Housekeeping Supervisor"]


def test_publishing_safety_gate_excludes_review_required_and_rejected_jobs(tmp_path: Path):
    data_dir = tmp_path / "data"
    confirmed_ad = AdBlock(
        ad_id="ad-2026-12-27-p04-01",
        page_number=4,
        source_url="https://epaper.heraldgoa.in/epaper/oheraldo/2026-12-27/page/4",
        section_heading="WANTED",
        raw_text="Wanted Accountant in Panjim. Call 9822012345",
        ocr_confidence=0.90,
        ad_category="job_vacancy",
        detection_confidence=0.90,
        classification_confidence=0.85,
        review_status="confirmed",
    )
    review_ad = AdBlock(
        ad_id="ad-2026-12-27-p05-01",
        page_number=5,
        source_url="https://epaper.heraldgoa.in/epaper/oheraldo/2026-12-27/page/5",
        section_heading="APPOINTMENTS",
        raw_text="Mixed Christmas news and Third Wave Service Pvt Ltd",
        ocr_confidence=0.75,
        ad_category="uncertain_review",
        detection_confidence=0.90,
        classification_confidence=0.45,
        review_status="review_required",
    )
    confirmed_jobs = extract_jobs_from_ad(confirmed_ad, "2026-12-27")
    sneaked_jobs = extract_jobs_from_ad(review_ad, "2026-12-27")

    ed = EditionInfo(
        publication_date="2026-12-27",
        edition_label="27-12-2026",
        edition_url="https://epaper.heraldgoa.in/epaper/oheraldo/27-12-2026",
        detected_at="2026-12-27T07:30:00Z",
    )
    feed = build_edition_feed(
        ed,
        15,
        [4],
        [confirmed_ad, review_ad],
        confirmed_jobs + sneaked_jobs,
        PipelineMetrics(pages_processed=15, ads_detected=2, vacancies_extracted=2),
    )
    publish_feed(feed, data_dir)

    import json
    published = json.loads((data_dir / "latest.json").read_text(encoding="utf-8"))
    assert len(published["jobs"]) == 1
    assert published["jobs"][0]["adId"] == "ad-2026-12-27-p04-01"
    assert published["metrics"]["vacanciesExtracted"] == 1
