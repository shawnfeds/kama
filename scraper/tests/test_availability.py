"""Tests for edition availability detection and 30-minute processing delay."""

from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import MagicMock

from availability.checker import AvailabilityTracker
from config import PipelineConfig
from newspaper.client import HeraldEpaperClient, parse_edition_date


SAMPLE_LANDING_HTML = """
<html><body>
  <a href="/epaper/oheraldo/25-12-2026">Yesterday</a>
  <a href="/epaper/oheraldo/26-12-2026">Today</a>
  <a href="/epaper/dainik-herald/26-12-2026">Dainik</a>
</body></html>
"""

SAMPLE_EDITION_HTML = """
<html><body>
  <a href="/epaper/oheraldo/2026-12-26/page/1">
    <img src="/uploads/epaper/2026-12/thumbnail-150-abc123.jpg" />
  </a>
  <a href="/epaper/oheraldo/2026-12-26/page/10">
    <img src="/uploads/epaper/2026-12/thumbnail-150-def456.jpg" />
  </a>
</body></html>
"""


def test_parse_edition_date():
    assert parse_edition_date("26-12-2026") == "2026-12-26"
    assert parse_edition_date("2026-12-26") == "2026-12-26"
    assert parse_edition_date("invalid") is None


def test_discover_latest_edition_from_html():
    client = HeraldEpaperClient()
    ed = client.parse_latest_edition_from_html(SAMPLE_LANDING_HTML, "2026-12-26T02:00:00Z")
    assert ed is not None
    assert ed.publication_date == "2026-12-26"
    assert ed.edition_label == "26-12-2026"
    assert ed.edition_url.endswith("/epaper/oheraldo/26-12-2026")


def test_parse_edition_pages_derives_full_image_url():
    client = HeraldEpaperClient()
    pages = client.parse_edition_pages_from_html(
        SAMPLE_EDITION_HTML, "https://epaper.heraldgoa.in/epaper/oheraldo/26-12-2026"
    )
    assert [p.page_number for p in pages] == [1, 10]
    assert pages[1].image_url == "https://epaper.heraldgoa.in/uploads/epaper/2026-12/def456.jpg"


def test_30_minute_delay_gate_and_idempotency(tmp_path: Path):
    state_path = tmp_path / "availability.json"
    cfg = PipelineConfig(processing_delay_seconds=1800)
    tracker = AvailabilityTracker(state_path=state_path, config=cfg)

    client = MagicMock(spec=HeraldEpaperClient)
    t0 = datetime(2026, 12, 26, 2, 0, 0, tzinfo=timezone.utc)

    from models import EditionInfo
    client.discover_latest_edition.return_value = EditionInfo(
        publication_date="2026-12-26",
        edition_label="26-12-2026",
        edition_url="https://epaper.heraldgoa.in/epaper/oheraldo/26-12-2026",
        detected_at="2026-12-26T02:00:00Z",
    )

    # First detection: must wait 30 minutes
    d1 = tracker.check_and_record(client, now=t0)
    assert d1.edition_available is True
    assert d1.should_process is False

    # After 15 minutes: still waiting
    d2 = tracker.check_and_record(client, now=t0 + timedelta(minutes=15))
    assert d2.should_process is False

    # After 31 minutes: ready to process
    d3 = tracker.check_and_record(client, now=t0 + timedelta(minutes=31))
    assert d3.should_process is True

    # Mark processed -> subsequent check skips
    tracker.mark_processed("2026-12-26", processed_at=t0 + timedelta(minutes=32))
    d4 = tracker.check_and_record(client, now=t0 + timedelta(minutes=45))
    assert d4.should_process is False

    # Force bypasses delay/processed flag
    d5 = tracker.check_and_record(client, now=t0 + timedelta(minutes=45), force=True)
    assert d5.should_process is True
