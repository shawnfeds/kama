"""Permanent regression test suite for job classification, false-positive prevention, and fail-closed publishing."""

import json
from pathlib import Path

from classification.classifier import classify_advertisement
from extraction.parser import SALARY_RE, extract_jobs_from_ad
from models import AdBlock, EditionInfo, PipelineMetrics
from publishing.publisher import build_edition_feed, publish_feed


def test_short_news_paragraph_with_company_recruitment_and_role_rejected():
    text = (
        "PANAJI: TechWave Solutions Pvt Ltd announced on Monday that it will launch a "
        "recruitment drive for 15 Software Developers in Verna next quarter."
    )
    clf = classify_advertisement(text, section_heading="APPOINTMENTS")
    assert clf.is_job is False
    assert clf.review_status == "excluded"
    assert clf.ad_category == "general_news"
    assert clf.confidence >= 0.70
    assert clf.negative_evidence


def test_short_editorial_mentioning_vacancies_and_employment_rejected():
    text = (
        "Editorial: Youth unemployment and pending job vacancies in Goa's tourism sector "
        "require long-term skill training and public investment."
    )
    clf = classify_advertisement(text)
    assert clf.is_job is False
    assert clf.review_status == "excluded"
    assert clf.ad_category == "general_news"
    assert clf.negative_evidence


def test_christmas_news_and_copper_theft_mixed_block_not_confirmed():
    mixed = (
        "outside Holy Spirit Church, add to the festive spirit as the town celebrates Christmas e mm\n"
        "Copper cables worth Rs 3.5 lakh stolen in Panjim\n"
        "Team Herald\n"
        "PANJIM: The Panjim police have registered a theft case after eight copper cables "
        "were allegedly stolen from the Inox parking area. According to a complaint lodged by "
        "Third Wave Service Pvt Ltd, the theft occurred on December 21.\n"
        "APPOINTMENTS\n"
        "Applications are invited for Site Engineer. Contact 9175529979"
    )
    clf = classify_advertisement(mixed, section_heading="APPOINTMENTS")
    assert clf.is_job is False
    assert clf.review_status == "review_required"
    assert clf.ad_category == "uncertain_review"
    assert clf.confidence < 0.60
    assert clf.negative_evidence
    assert SALARY_RE.search("worth Rs 3.5 lakh") is None


def test_short_news_and_genuine_job_merged_routed_to_review():
    short_merged = (
        "Team Herald\n"
        "PANAJI: Police registered a case after copper cables were stolen at Inox.\n"
        "Wanted Accountant with Tally in Panjim. Call 9822012345"
    )
    clf = classify_advertisement(short_merged, section_heading="WANTED")
    assert clf.is_job is False
    assert clf.review_status == "review_required"
    assert clf.ad_category == "uncertain_review"
    assert clf.confidence < 0.60


def test_genuine_short_ad_and_imperfect_ocr_and_news_like_words_accepted():
    short_ad = "Wanted Driver with valid license in Mapusa. Ph: 9822112233"
    clf_short = classify_advertisement(short_ad, section_heading="WANTED")
    assert clf_short.is_job is True
    assert clf_short.review_status == "confirmed"
    assert clf_short.confidence >= 0.60
    assert clf_short.positive_evidence

    imperfect = (
        "Urgenily Required Receptionist for Dental Clinic in Margao. "
        "Graduate with 1 yr exp. Call 9822012345"
    )
    clf_imp = classify_advertisement(imperfect, section_heading="WANTED")
    assert clf_imp.is_job is True
    assert clf_imp.review_status == "confirmed"
    assert clf_imp.confidence >= 0.60

    news_words_in_genuine_ad = (
        "Panjim: Wanted Office Assistant for Goa Logistics Pvt Ltd. "
        "Must handle government e-portal filings and police verification records. "
        "Send CV to hr@goalogistics.in"
    )
    clf_gen = classify_advertisement(news_words_in_genuine_ad, section_heading="APPOINTMENTS")
    assert clf_gen.is_job is True
    assert clf_gen.review_status == "confirmed"
    assert clf_gen.confidence >= 0.60


def test_course_and_agency_promos_and_landmark_extraction():
    course = (
        "Admissions Open! Join our 6-month Tally & GST certificate course with 100% job placement "
        "assistance and career opportunities. Batch starts Monday in Panjim. Call 9822012345."
    )
    clf_course = classify_advertisement(course)
    assert clf_course.is_job is False
    assert clf_course.review_status == "excluded"

    agency = (
        "Goa Manpower Consultancy: We provide staffing solutions and manpower supply for hotels "
        "and corporate offices across Goa. Employers contact us on 9822012345."
    )
    clf_agency = classify_advertisement(agency, section_heading="APPOINTMENTS")
    assert clf_agency.is_job is False
    assert clf_agency.review_status == "review_required"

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


def test_genuine_missing_contacts_and_multi_position_preserved():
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

    multi = (
        "Goa Coastal Resorts Pvt. Ltd. - Calangute\n"
        "1. Sous Chef\n"
        "2. Front Office Executive\n"
        "3. Housekeeping Supervisor\n"
        "Email CV to hr@goacoastal.in"
    )
    clf_multi = classify_advertisement(multi, section_heading="APPOINTMENTS")
    assert clf_multi.is_job is True
    ad_multi = AdBlock(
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
    multi_jobs = extract_jobs_from_ad(ad_multi, "2026-12-27")
    assert [j.title for j in multi_jobs] == ["Sous Chef", "Front Office Executive", "Housekeeping Supervisor"]


def _make_base_feed(ads, jobs):
    ed = EditionInfo(
        publication_date="2026-12-27",
        edition_label="27-12-2026",
        edition_url="https://epaper.heraldgoa.in/epaper/oheraldo/27-12-2026",
        detected_at="2026-12-27T07:30:00Z",
    )
    return build_edition_feed(
        ed,
        15,
        [4],
        ads,
        jobs,
        PipelineMetrics(pages_processed=15, ads_detected=len(ads), vacancies_extracted=len(jobs)),
    )


def test_fail_closed_publishing_gate_scenarios(tmp_path: Path):
    ad_confirmed = AdBlock(
        ad_id="ad-confirmed",
        page_number=4,
        source_url="https://epaper.heraldgoa.in/epaper/oheraldo/2026-12-27/page/4",
        section_heading="WANTED",
        raw_text="Goa Resorts\n1. Accountant\n2. Cashier\nPh: 9822012345",
        ocr_confidence=0.90,
        ad_category="job_vacancy",
        detection_confidence=0.90,
        classification_confidence=0.88,
        review_status="confirmed",
    )
    ad_review = AdBlock(
        ad_id="ad-review",
        page_number=5,
        source_url="https://epaper.heraldgoa.in/epaper/oheraldo/2026-12-27/page/5",
        section_heading="APPOINTMENTS",
        raw_text="Wanted Clerk in Panjim",
        ocr_confidence=0.70,
        ad_category="uncertain_review",
        detection_confidence=0.80,
        classification_confidence=0.45,
        review_status="review_required",
    )

    confirmed_jobs = extract_jobs_from_ad(ad_confirmed, "2026-12-27")
    assert len(confirmed_jobs) == 2

    feed = _make_base_feed([ad_confirmed, ad_review], confirmed_jobs)

    # Inject edge-case jobs into raw feed dict
    job_review_status_on_confirmed_ad = dict(feed["jobs"][0], id="j-bad-1", reviewStatus="review_required")
    job_confirmed_on_review_ad = dict(feed["jobs"][0], id="j-bad-2", adId="ad-review", reviewStatus="confirmed")
    job_missing_ad_id = dict(feed["jobs"][0], id="j-bad-3", adId="", reviewStatus="confirmed")
    job_unknown_ad_id = dict(feed["jobs"][0], id="j-bad-4", adId="ad-does-not-exist", reviewStatus="confirmed")

    # Add an ad with missing reviewStatus and a job referencing it
    ad_missing_status = dict(feed["advertisements"][0], adId="ad-missing-status")
    ad_missing_status.pop("reviewStatus", None)
    feed["advertisements"].append(ad_missing_status)
    job_on_missing_status_ad = dict(feed["jobs"][0], id="j-bad-5", adId="ad-missing-status", reviewStatus="confirmed")

    feed["jobs"] = confirmed_jobs_dicts = feed["jobs"] + [
        job_review_status_on_confirmed_ad,
        job_confirmed_on_review_ad,
        job_missing_ad_id,
        job_unknown_ad_id,
        job_on_missing_status_ad,
    ]
    assert len(confirmed_jobs_dicts) == 7

    data_dir = tmp_path / "data"
    publish_feed(feed, data_dir)

    published = json.loads((data_dir / "latest.json").read_text(encoding="utf-8"))
    # Only the 2 valid confirmed jobs referencing ad-confirmed survive
    assert [j["id"] for j in published["jobs"]] == [j.id for j in confirmed_jobs]
    assert published["metrics"]["vacanciesExtracted"] == 2
    assert published["metrics"]["adsClassifiedJob"] == 1

    # Feed containing no advertisements but containing jobs -> 0 jobs published
    no_ads_dir = tmp_path / "no_ads"
    feed_no_ads = _make_base_feed([], confirmed_jobs)
    feed_no_ads["advertisements"] = []
    publish_feed(feed_no_ads, no_ads_dir)
    pub_no_ads = json.loads((no_ads_dir / "latest.json").read_text(encoding="utf-8"))
    assert pub_no_ads["jobs"] == []
    assert pub_no_ads["metrics"]["vacanciesExtracted"] == 0

    # Feed containing advertisements but no jobs -> valid empty-jobs feed
    no_jobs_dir = tmp_path / "no_jobs"
    feed_no_jobs = _make_base_feed([ad_review], [])
    publish_feed(feed_no_jobs, no_jobs_dir)
    pub_no_jobs = json.loads((no_jobs_dir / "latest.json").read_text(encoding="utf-8"))
    assert pub_no_jobs["jobs"] == []
    assert len(pub_no_jobs["advertisements"]) == 1


def test_jan1_rental_property_vehicle_wanted_excluded_despite_role_word(tmp_path: Path):
    jan1_fp = (
        "Urgently Wanted Rental Fiat, Bungalow, Room, for transferable family’s, "
        "Banker, manager in Fatorda, Arlem, KTC, Gogol, Borda, Navelim, Aquem 8888083558"
    )
    res = classify_advertisement(jan1_fp, section_heading="WANTED")
    assert res.is_job is False
    assert res.ad_category == "property_advertisement"
    assert res.review_status == "excluded"

    # Similar rental / accommodation / vehicle wanted notices with tenant occupation words
    similar_cases = [
        "Wanted 2BHK Flat or Room on rent for Bank Manager in Panjim. Call 9822123456",
        "Urgently wanted bungalow or house for transferable officer family in Margao 9822123456",
        "Car wanted on rent for company executive in Vasco. Contact 9822123456",
        "Wanted rental vehicle or accommodation for staff in Porvorim 9822123456",
    ]
    for text in similar_cases:
        clf = classify_advertisement(text, section_heading="WANTED")
        assert clf.is_job is False
        assert clf.review_status == "excluded"

    # Verify fail-closed publishing gate rejects an ad with excluded status even if a job object was built
    ad_excluded = AdBlock(
        ad_id="ad-2027-01-01-p04-r006",
        page_number=4,
        source_url="https://epaper.heraldgoa.in/epaper/oheraldo/2027-01-01/page/4",
        section_heading="WANTED",
        raw_text=jan1_fp,
        ocr_confidence=0.90,
        ad_category=res.ad_category,
        detection_confidence=0.90,
        classification_confidence=res.confidence,
        review_status=res.review_status,
    )
    feed = _make_base_feed([ad_excluded], [])
    publish_feed(feed, tmp_path)
    published = json.loads((tmp_path / "latest.json").read_text(encoding="utf-8"))
    assert published["jobs"] == []


def test_genuine_recruitment_at_rental_and_property_companies_preserved():
    genuine_cases = [
        "Manager required at a car rental company in Panjim. Min 2 yrs exp. Call 9822123456.",
        "Staff required for a property management company in Margao. Send CV to hr@goaproperties.in",
        "Driver required for a vehicle rental business in Calangute. Valid badge. Ph: 9822123456",
    ]
    for text in genuine_cases:
        clf = classify_advertisement(text, section_heading="SITUATIONS VACANT")
        assert clf.is_job is True
        assert clf.review_status == "confirmed"


def test_conflicting_property_and_hiring_signals_routed_to_review():
    ambiguous = (
        "Urgently required Manager and staff, also wanted room on rent in Panjim. "
        "Contact 9822123456."
    )
    clf = classify_advertisement(ambiguous, section_heading="WANTED")
    assert clf.is_job is False
    assert clf.review_status == "review_required"
