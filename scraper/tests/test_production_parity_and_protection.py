"""Regression tests for production/evaluation parity, multi-column bordered segmentation, and zero-job protection."""

from __future__ import annotations

import json
from pathlib import Path

import cv2
import numpy as np

from availability.checker import AvailabilityTracker
from evaluation.historical_runner import run_historical_evaluation
from main import run_pipeline
from ocr.engine import OcrResult
from ocr.segmenter import segment_newspaper_page


def _make_sample_page(path: Path) -> None:
    img = np.full((800, 600, 3), 255, dtype=np.uint8)
    cv2.rectangle(img, (40, 40), (540, 300), (0, 0, 0), 2)
    cv2.imwrite(str(path), img)


def test_wide_multi_column_bordered_box_subdivided():
    # Create a 1200x1000 page with one large outer-bordered 2-column grid (area <= 0.45)
    img = np.full((1000, 1200, 3), 255, dtype=np.uint8)
    cv2.rectangle(img, (100, 80), (700, 860), (0, 0, 0), 3)
    cv2.line(img, (400, 80), (400, 860), (0, 0, 0), 2)
    # Draw realistic text lines in left and right columns (tight line spacing -> ~45px tall blocks)
    for y in (150, 380, 610):
        for dy in (0, 16, 32):
            cv2.putText(img, "Wanted Accountant", (125, y + dy), cv2.FONT_HERSHEY_SIMPLEX, 0.65, (0, 0, 0), 2)
            cv2.putText(img, "Wanted Driver Goa", (425, y + dy), cv2.FONT_HERSHEY_SIMPLEX, 0.65, (0, 0, 0), 2)

    regions = segment_newspaper_page(img)
    # Should subdivide the wide bordered box into multiple single-column regions, not 1 giant box
    assert len(regions) >= 4
    assert all(r.bbox[2] < 400 for r in regions)


def test_production_and_historical_evaluation_parity(tmp_path: Path, monkeypatch):
    pages_dir = tmp_path / "pages"
    pages_dir.mkdir()
    _make_sample_page(pages_dir / "2026-12-28.jpg")

    ad_text = (
        "Wanted Accountant in Panjim. Call 9822123456.\n"
        "2026037001\n"
        "Wanted Driver in Margao. Contact 9822654321.\n"
        "2026037002\n"
        "Wanted Nurse in Mapusa. No phone or email.\n"
        "2026037003\n"
        "2BHK Flat for rent in Porvorim 9822000001.\n"
        "2026037004\n"
        "MARGAO: Police registered a theft case after copper cables were stolen."
    )

    class ParityOcrStub:
        def __init__(self, config=None):
            pass

        def ocr_image(self, image, psm=6, preprocess=True):
            if psm == 3:
                return OcrResult(text="SITUATIONS VACANT", confidence=0.92, word_count=2)
            return OcrResult(text=ad_text, confidence=0.90, word_count=len(ad_text.split()))

    eval_out = tmp_path / "eval"
    eval_report = run_historical_evaluation(
        fixtures_dir=pages_dir,
        output_dir=eval_out,
        ocr_engine=ParityOcrStub(),
    )

    prod_data = tmp_path / "prod_data"
    monkeypatch.setattr("main.TesseractOcrEngine", ParityOcrStub)
    rc = run_pipeline(
        data_dir=prod_data,
        target_date="2026-12-28",
        local_images_dir=pages_dir,
    )
    assert rc == 0

    prod_latest = json.loads((prod_data / "latest.json").read_text(encoding="utf-8"))
    eval_titles = sorted(j["title"] for c in eval_report["allCandidates"] if c["publicationEligible"] for j in c["extractedJobs"])
    prod_titles = sorted(j["title"] for j in prod_latest["jobs"])

    # Both must exclude the missing-contact Nurse, the 2BHK Flat, and the Police news, and keep Accountant + Driver
    assert eval_titles == prod_titles == ["Accountant", "Driver"]


def test_suspicious_zero_job_protection_preserves_last_valid_feed_and_allows_retry(tmp_path: Path, monkeypatch):
    prod_data = tmp_path / "data"
    pages_dir = tmp_path / "pages"
    pages_dir.mkdir()
    _make_sample_page(pages_dir / "page_001.jpg")

    # Seed a valid 2026-12-27 latest.json first
    valid_feed = {
        "schemaVersion": "1.0.0",
        "generatedAt": "2026-12-27T08:00:00Z",
        "edition": {"publicationDate": "2026-12-27", "editionLabel": "27-12-2026", "pagesProcessed": 1, "jobPages": [1]},
        "source": {"newspaper": "O Heraldo", "region": "Goa", "baseUrl": "https://epaper.heraldgoa.in"},
        "metrics": {"adsDetected": 1, "adsClassifiedJob": 1, "vacanciesExtracted": 1},
        "advertisements": [{"adId": "ad-1", "pageNumber": 1, "sourceUrl": "https://epaper.heraldgoa.in", "reviewStatus": "confirmed"}],
        "jobs": [{
            "id": "job-1",
            "adId": "ad-1",
            "title": "Accountant",
            "publicationDate": "2026-12-27",
            "newspaperSource": "O Heraldo",
            "pageNumber": 1,
            "sourceUrl": "https://epaper.heraldgoa.in",
            "ocrConfidence": 0.9,
            "reviewStatus": "confirmed",
            "contactPhone": ["+919822123456"],
            "contactEmail": [],
        }],
    }
    prod_data.mkdir(parents=True)
    (prod_data / "latest.json").write_text(json.dumps(valid_feed), encoding="utf-8")

    # Stub OCR that yields a confirmed job ad WITHOUT contact details -> 0 publishable jobs
    class MissingContactStub:
        def __init__(self, config=None):
            pass

        def ocr_image(self, image, psm=6, preprocess=True):
            if psm == 3:
                return OcrResult(text="SITUATIONS VACANT", confidence=0.9, word_count=2)
            return OcrResult(text="Wanted Accountant in Panjim with 2 years experience.", confidence=0.9, word_count=8)

    monkeypatch.setattr("main.TesseractOcrEngine", MissingContactStub)
    rc = run_pipeline(
        data_dir=prod_data,
        target_date="2026-12-28",
        local_images_dir=pages_dir,
    )
    assert rc == 2  # Suspicious zero-job protection triggered

    # Last valid feed must still be 2026-12-27 with its job intact
    latest_after = json.loads((prod_data / "latest.json").read_text(encoding="utf-8"))
    assert latest_after["edition"]["publicationDate"] == "2026-12-27"
    assert len(latest_after["jobs"]) == 1
    assert (prod_data / "state" / "diagnostics" / "2026-12-28.json").exists()

    # Now retry with valid contact info -> publishes cleanly with no duplicates
    class ValidJobStub:
        def __init__(self, config=None):
            pass

        def ocr_image(self, image, psm=6, preprocess=True):
            if psm == 3:
                return OcrResult(text="SITUATIONS VACANT", confidence=0.9, word_count=2)
            return OcrResult(text="Wanted Accountant in Panjim. Call 9822123456.", confidence=0.9, word_count=7)

    monkeypatch.setattr("main.TesseractOcrEngine", ValidJobStub)
    rc_retry = run_pipeline(
        data_dir=prod_data,
        target_date="2026-12-28",
        local_images_dir=pages_dir,
    )
    assert rc_retry == 0
    latest_retried = json.loads((prod_data / "latest.json").read_text(encoding="utf-8"))
    assert latest_retried["edition"]["publicationDate"] == "2026-12-28"
    assert len(latest_retried["jobs"]) == 1


def test_legitimate_zero_job_edition_completes_cleanly(tmp_path: Path, monkeypatch):
    prod_data = tmp_path / "data"
    pages_dir = tmp_path / "pages"
    pages_dir.mkdir()
    _make_sample_page(pages_dir / "page_001.jpg")

    class NewsOnlyStub:
        def __init__(self, config=None):
            pass

        def ocr_image(self, image, psm=6, preprocess=True):
            if psm == 3:
                return OcrResult(text="HERALD NEWS", confidence=0.9, word_count=2)
            return OcrResult(text="PANAJI: Cultural festival concluded in Goa yesterday.", confidence=0.9, word_count=7)

    monkeypatch.setattr("main.TesseractOcrEngine", NewsOnlyStub)
    rc = run_pipeline(
        data_dir=prod_data,
        target_date="2026-12-28",
        local_images_dir=pages_dir,
    )
    assert rc == 0
    latest = json.loads((prod_data / "latest.json").read_text(encoding="utf-8"))
    assert latest["edition"]["publicationDate"] == "2026-12-28"
    assert latest["jobs"] == []


def test_split_child_ads_on_same_page_generate_unique_job_ids():
    from extraction.parser import extract_jobs_from_ad
    from models import AdBlock

    ad1 = AdBlock(
        ad_id="ad-2026-12-28-p08-r106-s2",
        page_number=8,
        source_url="https://example.com",
        section_heading="SITUATIONS VACANT",
        raw_text="Wanted Nanny in Panjim. Call 9822123456.",
        ocr_confidence=0.90,
        review_status="confirmed",
    )
    ad2 = AdBlock(
        ad_id="ad-2026-12-28-p08-r114-s2",
        page_number=8,
        source_url="https://example.com",
        section_heading="SITUATIONS VACANT",
        raw_text="Wanted Driver in Margao. Call 9822654321.",
        ocr_confidence=0.90,
        review_status="confirmed",
    )
    j1 = extract_jobs_from_ad(ad1, "2026-12-28")[0]
    j2 = extract_jobs_from_ad(ad2, "2026-12-28")[0]
    assert j1.id == "job-2026-12-28-p08-r106-s2-01"
    assert j2.id == "job-2026-12-28-p08-r114-s2-01"
    assert j1.id != j2.id
