"""Tests for cross-edition deduplication and atomic JSON feed publishing."""

import json
from pathlib import Path

from deduplication.history import AdHistoryStore
from extraction.parser import extract_jobs_from_ad
from models import AdBlock, EditionInfo, PipelineMetrics
from publishing.publisher import build_edition_feed, publish_feed


def test_duplicate_detection_across_editions_preserves_distinct_roles(tmp_path: Path):
    store = AdHistoryStore(tmp_path / "ad_history.json")

    ad_day1 = AdBlock(
        ad_id="ad-2026-12-25-p10-01",
        page_number=10,
        source_url="https://epaper.heraldgoa.in/epaper/oheraldo/2026-12-25/page/10",
        section_heading="WANTED",
        raw_text="Wanted Accountant for Hotel Mandovi, Panjim. Email hr@mandovi.in",
        ocr_confidence=0.91,
    )
    jobs_day1 = extract_jobs_from_ad(ad_day1, "2026-12-25")
    is_dup_1 = store.register_and_enrich(ad_day1, jobs_day1, "2026-12-25")
    assert is_dup_1 is False
    assert jobs_day1[0].occurrence_count == 1

    # Same ad appears again on 2026-12-26
    ad_day2 = AdBlock(
        ad_id="ad-2026-12-26-p10-01",
        page_number=10,
        source_url="https://epaper.heraldgoa.in/epaper/oheraldo/2026-12-26/page/10",
        section_heading="WANTED",
        raw_text="Wanted Accountant for Hotel Mandovi, Panjim. Email hr@mandovi.in",
        ocr_confidence=0.89,
    )
    jobs_day2 = extract_jobs_from_ad(ad_day2, "2026-12-26")
    is_dup_2 = store.register_and_enrich(ad_day2, jobs_day2, "2026-12-26")
    assert is_dup_2 is True
    assert jobs_day2[0].occurrence_count == 2
    assert jobs_day2[0].first_seen_date == "2026-12-25"
    assert jobs_day2[0].last_seen_date == "2026-12-26"
    assert jobs_day2[0].publication_dates == ["2026-12-25", "2026-12-26"]

    # Different role at same employer must NOT be merged
    ad_other_role = AdBlock(
        ad_id="ad-2026-12-26-p10-02",
        page_number=10,
        source_url="https://epaper.heraldgoa.in/epaper/oheraldo/2026-12-26/page/10",
        section_heading="WANTED",
        raw_text="Wanted Sous Chef for Hotel Mandovi, Panjim. Email hr@mandovi.in",
        ocr_confidence=0.90,
    )
    jobs_other = extract_jobs_from_ad(ad_other_role, "2026-12-26")
    is_dup_3 = store.register_and_enrich(ad_other_role, jobs_other, "2026-12-26")
    assert is_dup_3 is False
    assert jobs_other[0].occurrence_count == 1


def test_publish_feed_and_preserve_on_invalid(tmp_path: Path):
    data_dir = tmp_path / "data"
    ad = AdBlock(
        ad_id="ad-2026-12-26-p10-01",
        page_number=10,
        source_url="https://epaper.heraldgoa.in/epaper/oheraldo/2026-12-26/page/10",
        section_heading="WANTED",
        raw_text="Wanted Pharmacist in Margao. Ph: 9822012345",
        ocr_confidence=0.87,
    )
    jobs = extract_jobs_from_ad(ad, "2026-12-26")
    ed = EditionInfo(
        publication_date="2026-12-26",
        edition_label="26-12-2026",
        edition_url="https://epaper.heraldgoa.in/epaper/oheraldo/26-12-2026",
        detected_at="2026-12-26T02:00:00Z",
    )
    feed = build_edition_feed(ed, 14, [10], [ad], jobs, PipelineMetrics(pages_processed=14, ads_detected=1, vacancies_extracted=1))
    assert publish_feed(feed, data_dir) is True
    assert (data_dir / "latest.json").exists()
    assert (data_dir / "editions" / "2026-12-26.json").exists()
    assert (data_dir / "index.json").exists()

    # Re-publishing identical content should be a no-op
    assert publish_feed(feed, data_dir) is False

    # Invalid feed must raise and preserve existing latest.json
    bad_feed = dict(feed, schemaVersion="broken")
    try:
        publish_feed(bad_feed, data_dir)
        assert False, "Expected ValueError"
    except ValueError:
        pass
    latest = json.loads((data_dir / "latest.json").read_text(encoding="utf-8"))
    assert latest["schemaVersion"] == "1.0.0"

    from validation.validator import validate_data_archive
    ok, errs = validate_data_archive(data_dir)
    assert ok, errs
