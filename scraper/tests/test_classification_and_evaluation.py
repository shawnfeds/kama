"""Tests for Stage A advertisement classification and precision/recall evaluation."""

from classification.classifier import classify_advertisement
from evaluation.metrics import LabeledAdSample, evaluate_classifier_and_extractor


def test_ambiguous_wanted_and_services_headings_do_not_cause_false_positives():
    flat_wanted = classify_advertisement(
        "2BHK Flat Wanted in Porvorim or Mapusa on rent. Family only. Call 9822000111",
        section_heading="WANTED",
    )
    assert flat_wanted.is_job is False
    assert flat_wanted.ad_category == "property_advertisement"
    assert flat_wanted.review_status == "excluded"

    rent_flat = classify_advertisement(
        "Wanted Flat for Rent near Panjim market, 2BHK furnished.",
        section_heading="WANTED",
    )
    assert rent_flat.is_job is False
    assert rent_flat.ad_category == "property_advertisement"

    matrimonial = classify_advertisement(
        "WANTED Goan Catholic Bride for well settled boy, 30 yrs, working in Margao. Send horoscope.",
        section_heading="WANTED",
    )
    assert matrimonial.is_job is False
    assert matrimonial.ad_category == "matrimonial_advertisement"

    service_ad = classify_advertisement(
        "Pest Control Services & Waterproofing in Goa. Best rates. Call 9822112233",
        section_heading="SERVICES",
    )
    assert service_ad.is_job is False
    assert service_ad.ad_category == "service_advertisement"


def test_genuine_jobs_including_hiring_in_service_sector_are_classified():
    acc = classify_advertisement(
        "Wanted Accountant with Tally & GST experience in Panjim. Email: hr@goabiz.in",
        section_heading="WANTED",
    )
    assert acc.is_job is True
    assert acc.ad_category == "job_vacancy"
    assert acc.review_status == "confirmed"

    driver = classify_advertisement(
        "Urgently Required Driver with heavy vehicle license in Verna. Ph: 9822334455",
        section_heading=None,
    )
    assert driver.is_job is True

    service_hiring = classify_advertisement(
        "Goa Pest Control Services: Staff Required — 3 Technicians, Walk-in Interview on Monday. Ph: 9822445566",
        section_heading="SERVICES",
    )
    assert service_hiring.is_job is True
    assert service_hiring.ad_category == "walk_in_interview"

    intern = classify_advertisement(
        "Internship / Apprenticeship opening for Civil Engineering graduates in Margao. Send CV to jobs@buildgoa.in",
        section_heading="CAREER OPPORTUNITIES",
    )
    assert intern.is_job is True
    assert intern.ad_category == "internship_apprenticeship"


def test_precision_recall_and_contact_accuracy_on_mixed_classified_corpus():
    corpus = [
        LabeledAdSample(
            sample_id="pos-1",
            text="WANTED Accountant for resort in Calangute. B.Com, 2 yrs exp. Salary Rs. 25,000 p.m. Email: hr@coastal.in Ph: 9822012345",
            section_heading="SITUATIONS VACANT",
            expected_is_job=True,
            expected_phones=("+919822012345",),
            expected_emails=("hr@coastal.in",),
        ),
        LabeledAdSample(
            sample_id="pos-2",
            text="Urgently Required Driver for company van in Verna Industrial Estate. Call 9822556677",
            section_heading="WANTED",
            expected_is_job=True,
            expected_phones=("+919822556677",),
        ),
        LabeledAdSample(
            sample_id="pos-3",
            text="Walk-in Interview for Receptionist & Steward at Hotel Mandovi, Panjim. Freshers welcome. jobs@mandovi.in",
            section_heading="APPOINTMENTS",
            expected_is_job=True,
            expected_emails=("jobs@mandovi.in",),
        ),
        LabeledAdSample(
            sample_id="pos-4",
            text="Staff Required: Nurse (GNM) for clinic in Margao. Contact 0832-2712345",
            section_heading=None,
            expected_is_job=True,
            expected_phones=("08322712345",),
        ),
        LabeledAdSample(
            sample_id="neg-1",
            text="2BHK Flat Wanted in Porvorim for bank officer family. Call 9822998877",
            section_heading="WANTED",
            expected_is_job=False,
        ),
        LabeledAdSample(
            sample_id="neg-2",
            text="Wanted Flat for Rent in Panjim or Dona Paula, 1200 sq.ft.",
            section_heading="WANTED",
            expected_is_job=False,
        ),
        LabeledAdSample(
            sample_id="neg-3",
            text="Matrimonial: Wanted Groom for Goan Catholic girl, 27 yrs, well settled. Send horoscope.",
            section_heading="WANTED",
            expected_is_job=False,
        ),
        LabeledAdSample(
            sample_id="neg-4",
            text="AC Repair & Plumbing Service in North Goa. 24x7 home visit. Call 9822776655",
            section_heading="SERVICES",
            expected_is_job=False,
        ),
        LabeledAdSample(
            sample_id="neg-5",
            text="E-Tender Notice: Sealed tenders invited for road resurfacing in Salcete.",
            section_heading=None,
            expected_is_job=False,
        ),
        LabeledAdSample(
            sample_id="neg-6",
            text="Panaji: The Chief Minister chaired the cabinet meeting at the Secretariat on Friday to review monsoon preparedness.",
            section_heading=None,
            expected_is_job=False,
        ),
    ]

    report = evaluate_classifier_and_extractor(corpus)
    assert report.precision == 1.0, f"False positives: {report.false_positive_ids}"
    assert report.recall == 1.0, f"Missed jobs: {report.missed_job_ids}"
    assert report.contact_accuracy == 1.0


def test_mixed_christmas_news_and_copper_theft_not_confirmed_as_job():
    mixed_block = (
        "outside Holy Spirit Church, add to the festive spirit as the town celebrates Christmas e mm\n"
        "Copper cables worth Rs 3.5 lakh stolen in Panjim\n"
        "Team Herald\n"
        "PANJIM: The Panjim police have registered a theft case after eight copper cables worth "
        "approximately Rs 3.5 lakh were allegedly stolen from the Inox parking area. "
        "According to a complaint lodged by Third Wave Service Pvt Ltd, the theft occurred on December 21.\n"
        "APPOINTMENTS\n"
        "ROTEK LAMINATES Verna Industrial Estate, Goa. Mob: 9175529979 Email: reshma@rotek.co.in\n"
        "VACANCY FOR SITE ENGINEER"
    )
    clf = classify_advertisement(mixed_block, section_heading="APPOINTMENTS")
    assert clf.is_job is False
    assert clf.review_status in {"review_required", "excluded"}

    mixed_with_intent = mixed_block + "\nApplications are invited for Site Engineer. Salary commensurate with qualification."
    clf2 = classify_advertisement(mixed_with_intent, section_heading="APPOINTMENTS")
    assert clf2.is_job is False
    assert clf2.review_status == "review_required"

    from extraction.parser import SALARY_RE
    assert SALARY_RE.search("worth Rs 3.5 lakh") is None

