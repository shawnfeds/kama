"""Regression tests for same-page deduplication, multi-ad splitting, contact validation, titles, and CSV worksheet."""

from __future__ import annotations

import csv
import json
from pathlib import Path

from classification.classifier import classify_advertisement
from deduplication.region_dedup import deduplicate_same_page_regions, split_multi_ad_text
from evaluation.historical_runner import CSV_WORKSHEET_COLUMNS, run_historical_evaluation
from extraction.parser import extract_jobs_from_ad, extract_phones, is_reliable_title, validate_contacts
from models import AdBlock
from ocr.engine import OcrResult
from publishing.publisher import publish_feed
from validation.validator import is_valid_phone


def test_same_page_duplicate_region_detection_and_adjacent_preservation():
    regions = [
        {
            "regionId": "2026-12-25-r128",
            "pageNumber": 1,
            "bbox": [3039, 1833, 451, 489],
            "ocrText": "Apex Packing Products Pvt Ltd Kundaim is hiring Trainee Machine Operator Graduate Freshers Whatsapp 9689080827",
            "ocrConfidence": 0.85,
        },
        {
            "regionId": "2026-12-25-r129",
            "pageNumber": 1,
            "bbox": [3041, 1915, 448, 156],
            "ocrText": "hiring Trainee Machine Operator Qualification ITI Diploma Graduate Freshers",
            "ocrConfidence": 0.80,
        },
        {
            "regionId": "2026-12-25-r079",
            "pageNumber": 1,
            "bbox": [1541, 5646, 448, 229],
            "ocrText": "Urgently Required Field officer security lady guard Phone 7507481397",
            "ocrConfidence": 0.84,
        },
        {
            "regionId": "2026-12-25-r080",
            "pageNumber": 1,
            "bbox": [1538, 5845, 452, 223],
            "ocrText": "Wanted Truck Tempo Driver Event Helpers in Taleigao Call 8806014400",
            "ocrConfidence": 0.86,
        },
    ]

    deduped, pairs = deduplicate_same_page_regions(regions)
    by_id = {r["regionId"]: r for r in deduped}

    assert by_id["2026-12-25-r128"]["isDuplicate"] is False
    assert by_id["2026-12-25-r129"]["isDuplicate"] is True
    assert by_id["2026-12-25-r129"]["duplicateOf"] == "2026-12-25-r128"
    assert len(pairs) == 1

    # ~13% overlap with distinct ads must remain independent
    assert by_id["2026-12-25-r079"]["isDuplicate"] is False
    assert by_id["2026-12-25-r079"]["ambiguousOverlap"] is False
    assert by_id["2026-12-25-r080"]["isDuplicate"] is False
    assert by_id["2026-12-25-r080"]["ambiguousOverlap"] is False


def test_ambiguous_overlap_flagged_for_review():
    regions = [
        {
            "regionId": "r1",
            "pageNumber": 1,
            "bbox": [100, 100, 400, 200],
            "ocrText": "Wanted Accountant with Tally experience in Panjim Call 9822123456",
            "ocrConfidence": 0.85,
        },
        {
            "regionId": "r2",
            "pageNumber": 1,
            "bbox": [100, 110, 400, 180],
            "ocrText": "2BHK Flat for rent in Mapusa near market contact broker",
            "ocrConfidence": 0.82,
        },
    ]
    deduped, _ = deduplicate_same_page_regions(regions)
    assert all(r["ambiguousOverlap"] is True for r in deduped)
    assert all(r["isDuplicate"] is False for r in deduped)


def test_multi_ad_splitting_vs_single_employer_multi_role():
    merged_two_ads = (
        "Urgently hiring a Receptionist for a Hotel near Madgaon Railway Station. Contact: 8147408517\n"
        "2026036977\n"
        "Wanted for Hotel at Margao 1. Assistant receptionist (Male) 2. Accounts clerk Contact: 9822156785"
    )
    segs, amb = split_multi_ad_text(merged_two_ads)
    assert len(segs) == 2
    assert amb is False

    single_employer_multi = (
        "Wanted for Hotel at Margao\n"
        "1. Assistant Receptionist\n"
        "2. Accounts Clerk\n"
        "3. Housekeeping Staff\n"
        "Contact/WhatsApp: 9822156785"
    )
    segs2, amb2 = split_multi_ad_text(single_employer_multi)
    assert len(segs2) == 1
    assert amb2 is False


def test_contact_validation_rejects_booking_ids_pins_and_bad_numbers():
    assert is_valid_phone("+919822123456") is True
    assert is_valid_phone("08322412345") is True
    assert is_valid_phone("2026036977") is False  # O Heraldo booking ID
    assert is_valid_phone("403001") is False      # PIN code
    assert is_valid_phone("98222907338") is False # 11 digits

    text = "Wanted Driver in Margao. Contact: 2026037299 or 98222907338"
    phones = extract_phones(text)
    assert phones == []
    vc = validate_contacts(text, phones, [])
    assert vc["hasValidContact"] is False
    assert vc["contactExclusionReason"] == "invalid_contact_information"


def test_improved_job_title_extraction_cases():
    cases = [
        (
            "Urgently required Pharmacy\nSales Staff for D'Mello Chemist and Druggist, Cavelossim. Salary Rs. 15,000/-. 8855928664.\n2026034852",
            "Pharmacy Sales Staff",
        ),
        (
            "Urgently Required Young Female\nFront Office Assistant. Day Job, Attractive Salary offered. Contact Hotel Miramar on 9822907338",
            "Front Office Assistant",
        ),
        (
            "Wanted D.Pharm or B.Pharm candidate to work in Royal Hospital,\nMargao. Contact 8308800237.",
            "D.Pharm or B.Pharm candidate",
        ),
        (
            "Urgent requirement for - dishwasher/ kitchen helper - waiter for a\nrestaurant in Panjim contact number 9767319454",
            "dishwasher/ kitchen helper / waiter",
        ),
    ]
    for raw, expected_title in cases:
        ad = AdBlock(
            ad_id="ad-test-1",
            page_number=1,
            source_url="https://example.com",
            section_heading="SITUATIONS VACANT",
            raw_text=raw,
            ocr_confidence=0.90,
            review_status="confirmed",
        )
        jobs = extract_jobs_from_ad(ad, "2026-12-26")
        assert len(jobs) == 1
        assert jobs[0].title == expected_title
        assert is_reliable_title(jobs[0].title) is True


def test_property_wanted_and_used_vehicle_excluded():
    prop = classify_advertisement("Wanted 2BHK flat on rent in Panjim near church. Contact 9822123456", section_heading="WANTED")
    assert prop.review_status == "excluded"

    car = classify_advertisement("Swift VXI 2019 model single owner 42000 km driven mint condition for sale 9822123456", section_heading="VEHICLES AVAILABLE")
    assert car.review_status == "excluded"


def test_publish_feed_fail_closed_requires_valid_contact_and_title(tmp_path: Path):
    base_feed = {
        "schemaVersion": "1.0.0",
        "generatedAt": "2026-12-26T06:00:00Z",
        "edition": {"publicationDate": "2026-12-26", "editionLabel": "26-12-2026", "pagesProcessed": 1, "jobPages": [1]},
        "source": {"newspaper": "O Heraldo", "region": "Goa", "baseUrl": "https://epaper.heraldgoa.in", "redistributionPolicy": "metadata_with_source_link"},
        "metrics": {"adsDetected": 2, "adsClassifiedJob": 2, "vacanciesExtracted": 2},
        "advertisements": [
            {"adId": "ad-1", "pageNumber": 1, "sourceUrl": "https://epaper.heraldgoa.in", "reviewStatus": "confirmed", "isDuplicate": False},
            {"adId": "ad-2", "pageNumber": 1, "sourceUrl": "https://epaper.heraldgoa.in", "reviewStatus": "confirmed", "isDuplicate": False},
        ],
        "jobs": [
            {
                "id": "job-1",
                "adId": "ad-1",
                "title": "Accountant",
                "publicationDate": "2026-12-26",
                "newspaperSource": "O Heraldo",
                "pageNumber": 1,
                "sourceUrl": "https://epaper.heraldgoa.in",
                "ocrConfidence": 0.9,
                "reviewStatus": "confirmed",
                "contactPhone": ["+919822123456"],
                "contactEmail": [],
            },
            {
                "id": "job-2",
                "adId": "ad-2",
                "title": "Driver",
                "publicationDate": "2026-12-26",
                "newspaperSource": "O Heraldo",
                "pageNumber": 1,
                "sourceUrl": "https://epaper.heraldgoa.in",
                "ocrConfidence": 0.9,
                "reviewStatus": "confirmed",
                "contactPhone": ["2026036977"],  # Booking ID only -> invalid
                "contactEmail": [],
            },
        ],
    }

    publish_feed(base_feed, tmp_path)
    latest = json.loads((tmp_path / "latest.json").read_text(encoding="utf-8"))
    assert [j["id"] for j in latest["jobs"]] == ["job-1"]


def test_csv_worksheet_generated_and_preserves_human_annotations(tmp_path: Path, monkeypatch):
    import numpy as np
    import cv2

    fixtures_dir = tmp_path / "pages"
    fixtures_dir.mkdir()
    img = np.full((600, 500, 3), 255, dtype=np.uint8)
    cv2.rectangle(img, (40, 40), (440, 240), (0, 0, 0), 2)
    cv2.imwrite(str(fixtures_dir / "2026-12-24.jpg"), img)

    class StubEngine:
        def ocr_image(self, image, psm=6, preprocess=True):
            if psm == 3:
                return OcrResult(text="SITUATIONS VACANT", confidence=0.9, word_count=2)
            return OcrResult(
                text="Wanted Accountant in Panjim. Call 9822123456.",
                confidence=0.88,
                word_count=7,
            )

    out_dir = tmp_path / "eval"
    run_historical_evaluation(fixtures_dir=fixtures_dir, output_dir=out_dir, ocr_engine=StubEngine())
    csv_path = out_dir / "human-review-worksheet.csv"
    assert csv_path.exists()

    with csv_path.open("r", encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh))
        assert list(rows[0].keys()) == CSV_WORKSHEET_COLUMNS
        assert rows[0]["human_is_job"] == ""

    # Simulate human filling in annotation
    rows[0]["human_is_job"] = "yes"
    rows[0]["human_correct_title"] = "Senior Accountant"
    rows[0]["human_notes"] = "Verified"
    with csv_path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=CSV_WORKSHEET_COLUMNS)
        writer.writeheader()
        writer.writerows(rows)

    # Rerun evaluation and verify human annotations are preserved
    run_historical_evaluation(fixtures_dir=fixtures_dir, output_dir=out_dir, ocr_engine=StubEngine())
    with csv_path.open("r", encoding="utf-8", newline="") as fh:
        rows_after = list(csv.DictReader(fh))
        assert rows_after[0]["human_is_job"] == "yes"
        assert rows_after[0]["human_correct_title"] == "Senior Accountant"
        assert rows_after[0]["human_notes"] == "Verified"


def test_four_historical_malformed_title_cases_and_address_rejection():
    cases = [
        (
            "Wanted: data entry operator/ office assistant Walk-in Interview Location: Gi Meera Residency, Next\nto BOI ATM, St. Inez, Panaji- Goa\nContact: 9518779301",
            "data entry operator/ office assistant",
        ),
        (
            "Wanted Urgently Waiter/ Waitress to Furtado Restaurant Sernabatim, South Goa. Five Kilometers\nfrom Margao Railway Station. Food\nand Accommodation — provided.\nContact: 9604251535",
            "Waiter/ Waitress",
        ),
        (
            "Wanted Drivers for Star Hotels\nPanjim Salary in hand 20000 +\nPF and ES! 4500 Life Guard Salary 20000 + ESI PF-4500. Contact: 9326114585",
            "Drivers",
        ),
        (
            "202605 4209,\nUrgent Hiring staff below position\nfrom: Goa, Calangute- Hotel., Front\noffice Associate, Room Boy/\nTandoor .cook;. F&B Steward Contact: 7798986046",
            "office Associate, Room Boy",
        ),
    ]
    for raw, expected in cases:
        ad = AdBlock(
            ad_id="ad-title-fix",
            page_number=1,
            source_url="https://example.com",
            section_heading="SITUATIONS VACANT",
            raw_text=raw,
            ocr_confidence=0.90,
            review_status="confirmed",
        )
        jobs = extract_jobs_from_ad(ad, "2026-12-26")
        assert len(jobs) == 1
        assert jobs[0].title == expected
        assert is_reliable_title(jobs[0].title) is True

    # Reject address-only, salary/benefit fragments, and generic recruitment phrases
    assert is_reliable_title("to BOI ATM, St. Inez, Panaji- Goa") is False
    assert is_reliable_title("from Margao Railway Station. Food") is False
    assert is_reliable_title("PF and ES! 4500 Life Guard") is False
    assert is_reliable_title("staff below position from: Goa, Calangute- Hotel") is False
    assert is_reliable_title("Urgent requirement for") is False
    # Preserve legitimate role with small number
    assert is_reliable_title("10th Pass Office Boy") is True


def test_split_sibling_regions_with_inherited_bbox_not_flagged_as_duplicates_or_ambiguous():
    regions = [
        {
            "regionId": "2026-12-24-r119-s1",
            "parentRegionId": "2026-12-24-r119",
            "childRegionId": "2026-12-24-r119-s1",
            "isSplitChild": True,
            "bboxSource": "inherited_from_parent",
            "pageNumber": 1,
            "bbox": [3500, 100, 450, 1800],
            "ocrText": "Wanted Driver for home use in Margao Contact 9823611006",
            "ocrConfidence": 0.85,
        },
        {
            "regionId": "2026-12-24-r119-s2",
            "parentRegionId": "2026-12-24-r119",
            "childRegionId": "2026-12-24-r119-s2",
            "isSplitChild": True,
            "bboxSource": "inherited_from_parent",
            "pageNumber": 1,
            "bbox": [3500, 100, 450, 1800],
            "ocrText": "Wanted Teacher for English & Social Science in Pernem Contact 9822123456",
            "ocrConfidence": 0.86,
        },
    ]
    deduped, pairs = deduplicate_same_page_regions(regions)
    assert len(pairs) == 0
    assert all(r["isDuplicate"] is False for r in deduped)
    assert all(r["ambiguousOverlap"] is False for r in deduped)


def test_evaluation_full_ocr_text_and_reconciled_counts(tmp_path: Path):
    import numpy as np
    import cv2

    fixtures_dir = tmp_path / "pages"
    fixtures_dir.mkdir()
    img = np.full((600, 500, 3), 255, dtype=np.uint8)
    cv2.rectangle(img, (40, 40), (440, 240), (0, 0, 0), 2)
    cv2.imwrite(str(fixtures_dir / "2026-12-24.jpg"), img)

    long_ocr = (
        "Wanted Accountant in Panjim with Tally knowledge and 2 years experience. "
        + ("Extra details about responsibilities and working hours in Panjim office. " * 10)
        + "Contact 9822123456."
    )

    class LongOcrStub:
        def ocr_image(self, image, psm=6, preprocess=True):
            if psm == 3:
                return OcrResult(text="SITUATIONS VACANT", confidence=0.9, word_count=2)
            return OcrResult(text=long_ocr, confidence=0.90, word_count=len(long_ocr.split()))

    out_dir = tmp_path / "eval"
    report = run_historical_evaluation(fixtures_dir=fixtures_dir, output_dir=out_dir, ocr_engine=LongOcrStub())
    s = report["summary"]
    assert s["confirmedJobs"] + s["reviewRequired"] + s["rejectedNonJobs"] + s["samePageDuplicatesSuppressed"] == s["regionsDetected"]
    assert s["originalDetectedRegions"] + s["additionalSplitRegions"] == s["regionsDetected"]

    with (out_dir / "human-review-worksheet.csv").open("r", encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh))
        assert len(rows[0]["fullOcrText"]) > 500
        assert rows[0]["bboxSource"] == "physical"


def test_dec28_title_extraction_and_conservative_validation_cases():
    cases = [
        (
            "Urgently required Pharmacy\noales Staff for D'Mello Chemist and\nDruggist, Cavelossim. 8855928664.\n2026034852",
            "Pharmacy sales Staff",
        ),
        (
            "202603 / 1/2\nRequired AC Mechanics— ITI with\n2-3 years experience and Drivers\nwith HMV/ LMV passenger badge\nfor a resort in South Goa. Contact\n7030056825.",
            "AC Mechanics",
        ),
        (
            "Wanted sales giris to work In\nPrinting Press at Margao contact\n9823982567/9096784415\n2026037381",
            "sales girls",
        ),
        (
            "202603 / 498\nGold Into Cash- We Are Hiring!\nfemale staff required Job Locations:1. Panaji- Garanzalem Road,\nGoa. Call/ WhatsApp: 7710506075",
            "female staff",
        ),
        (
            "Z2UZ603/4/8\nRequired Female Office Assistant\nwith fluent English, graduate, good\ncomputer typing speed. Margao contact 9822168585\n2026037479",
            "Office Assistant",
        ),
    ]
    for raw, expected in cases:
        ad = AdBlock(
            ad_id="ad-2026-12-28-p08-r999",
            page_number=8,
            source_url="https://example.com",
            section_heading="SITUATIONS VACANT",
            raw_text=raw,
            ocr_confidence=0.90,
            review_status="confirmed",
        )
        jobs = extract_jobs_from_ad(ad, "2026-12-28")
        assert len(jobs) == 1
        assert jobs[0].title == expected
        assert is_reliable_title(jobs[0].title) is True

    # Conservative validation must reject truncated, reference-code, and address titles
    assert is_reliable_title("1/2 Required AC Mechanics— ITI with") is False
    assert is_reliable_title("Z2UZ603/4/8 Required Female Office Assistant") is False
    assert is_reliable_title("Job Locations:1. Panaji- Garanzalem Road") is False
    # Verify OCR correction + title validation together without any bypass
    from extraction.parser import clean_ocr_text
    corrected_pharmacy = clean_ocr_text("Pharmacy oales Staff")
    assert corrected_pharmacy == "Pharmacy sales Staff"
    assert is_reliable_title(corrected_pharmacy) is True
