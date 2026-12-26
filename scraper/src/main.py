"""CLI entrypoint for the kāma newspaper scraping, OCR, and publishing pipeline."""

from __future__ import annotations

import argparse
import json
import logging
import os
import sys
import tempfile
from pathlib import Path
from typing import List, Optional

from availability.checker import AvailabilityTracker, utc_now
from config import PipelineConfig
from deduplication.history import AdHistoryStore
from extraction.parser import extract_jobs_from_ad
from models import AdBlock, EditionInfo, JobVacancy, PageInfo, PipelineMetrics
from newspaper.client import HeraldEpaperClient, format_edition_label
from ocr.engine import TesseractOcrEngine, is_job_related_text
from ocr.preprocessor import compute_dhash, crop_and_save_ad, detect_ad_bounding_boxes, load_image
from publishing.publisher import build_edition_feed, publish_feed

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("kama.pipeline")


def process_page_image(
    image_path: Path,
    page_number: int,
    source_url: str,
    publication_date: str,
    ocr_engine: TesseractOcrEngine,
    crops_dir: Optional[Path] = None,
    config: Optional[PipelineConfig] = None,
) -> tuple[List[AdBlock], List[JobVacancy], bool]:
    """Process a single newspaper page image into AdBlocks and JobVacancies."""
    cfg = config or PipelineConfig()
    img = load_image(image_path)

    # First OCR pass on full page to detect job sections or secondary job signals
    page_ocr = ocr_engine.ocr_image(img, psm=3, preprocess=True)
    is_job_page, section_heading = is_job_related_text(page_ocr.text)
    if not is_job_page:
        return [], [], False

    boxes = detect_ad_bounding_boxes(img)
    if not boxes:
        # Fallback: treat the full page text as one block if no distinct boxes were segmented
        ad_id = f"ad-{publication_date}-p{page_number:02d}-01"
        ad = AdBlock(
            ad_id=ad_id,
            page_number=page_number,
            source_url=source_url,
            section_heading=section_heading,
            raw_text=page_ocr.text,
            ocr_confidence=page_ocr.confidence,
            image_hash=compute_dhash(img),
        )
        jobs = extract_jobs_from_ad(ad, publication_date, cfg.low_confidence_threshold)
        return [ad], jobs, True

    ads: List[AdBlock] = []
    all_jobs: List[JobVacancy] = []
    ad_counter = 0

    for bbox in boxes:
        x, y, bw, bh = bbox
        crop = img[y : y + bh, x : x + bw]
        box_ocr = ocr_engine.ocr_image(crop, psm=6, preprocess=True)
        if box_ocr.word_count < 4:
            continue

        ad_is_job, ad_heading = is_job_related_text(box_ocr.text)
        # On a confirmed job section page, keep substantial ad blocks even if they omit the header
        if not ad_is_job and section_heading == "CLASSIFIED / GENERAL":
            continue

        ad_counter += 1
        ad_id = f"ad-{publication_date}-p{page_number:02d}-{ad_counter:02d}"
        crop_rel = None
        thumb_rel = None
        img_hash = compute_dhash(crop)

        if crops_dir and cfg.redistribution_mode == "crops_if_permitted":
            crop_file = crops_dir / f"{ad_id}.jpg"
            thumb_file = crops_dir / f"{ad_id}_thumb.jpg"
            img_hash = crop_and_save_ad(img, bbox, crop_file, thumb_file)
            crop_rel = f"crops/{publication_date}/{crop_file.name}"
            thumb_rel = f"crops/{publication_date}/{thumb_file.name}"

        ad = AdBlock(
            ad_id=ad_id,
            page_number=page_number,
            source_url=source_url,
            section_heading=ad_heading or section_heading,
            raw_text=box_ocr.text,
            ocr_confidence=box_ocr.confidence,
            bbox=bbox,
            crop_path=crop_rel,
            thumbnail_path=thumb_rel,
            image_hash=img_hash,
        )
        jobs = extract_jobs_from_ad(ad, publication_date, cfg.low_confidence_threshold)
        if jobs:
            ads.append(ad)
            all_jobs.extend(jobs)

    return ads, all_jobs, True


def run_pipeline(
    data_dir: Path,
    check_only: bool = False,
    target_date: Optional[str] = None,
    force: bool = False,
    local_images_dir: Optional[Path] = None,
    config: Optional[PipelineConfig] = None,
) -> int:
    """Execute availability check and (if ready) full newspaper OCR & publishing."""
    cfg = config or PipelineConfig()
    state_path = data_dir / "state" / "availability.json"
    history_path = data_dir / "history" / "ad_history.json"

    tracker = AvailabilityTracker(state_path=state_path, config=cfg)
    client = HeraldEpaperClient(config=cfg)

    if local_images_dir is not None:
        pub_date = target_date or utc_now().strftime("%Y-%m-%d")
        edition = EditionInfo(
            publication_date=pub_date,
            edition_label=format_edition_label(pub_date),
            edition_url=f"{cfg.base_url}/epaper/{cfg.edition_slug}/{format_edition_label(pub_date)}",
            detected_at=utc_now().strftime("%Y-%m-%dT%H:%M:%SZ"),
        )
        pages = [
            PageInfo(
                page_number=idx,
                page_url=f"{edition.edition_url}/page/{idx}",
                local_image_path=str(p),
            )
            for idx, p in enumerate(sorted(local_images_dir.glob("*.*")), start=1)
            if p.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp"}
        ]
    else:
        decision = tracker.check_and_record(client, target_date=target_date, force=force)
        logger.info("Availability check: %s", decision.reason)
        if check_only or not decision.should_process:
            _write_github_summary(
                edition_detected=decision.edition_available,
                pub_date=decision.edition_date or "N/A",
                status_note=decision.reason,
                metrics=PipelineMetrics(),
            )
            return 0

        edition = EditionInfo(
            publication_date=decision.edition_date or "",
            edition_label=format_edition_label(decision.edition_date or ""),
            edition_url=decision.edition_url or "",
            detected_at=decision.first_detected_at or utc_now().strftime("%Y-%m-%dT%H:%M:%SZ"),
        )
        try:
            pages = client.fetch_edition_pages(edition.edition_url)
        except Exception as exc:
            tracker.mark_failed(edition.publication_date, str(exc))
            logger.exception("Failed to fetch edition pages")
            return 1

    if not pages:
        msg = f"No pages found for edition {edition.publication_date}"
        logger.warning(msg)
        if local_images_dir is None:
            tracker.mark_failed(edition.publication_date, msg)
        return 1

    ocr_engine = TesseractOcrEngine(config=cfg)
    history_store = AdHistoryStore(history_path=history_path)
    metrics = PipelineMetrics()
    all_ads: List[AdBlock] = []
    all_jobs: List[JobVacancy] = []
    job_pages: List[int] = []
    crops_dir = data_dir / "crops" / edition.publication_date

    with tempfile.TemporaryDirectory(prefix="kama_pages_") as tmpdir:
        tmp_path = Path(tmpdir)
        for page in pages:
            try:
                img_path = (
                    Path(page.local_image_path)
                    if page.local_image_path
                    else client.download_page_image(page, tmp_path)
                )
                metrics.pages_processed += 1
                ads, jobs, is_job_page = process_page_image(
                    image_path=img_path,
                    page_number=page.page_number,
                    source_url=page.page_url,
                    publication_date=edition.publication_date,
                    ocr_engine=ocr_engine,
                    crops_dir=crops_dir,
                    config=cfg,
                )
                if is_job_page:
                    job_pages.append(page.page_number)
                for ad in ads:
                    ad_jobs = [j for j in jobs if j.ad_id == ad.ad_id]
                    if history_store.register_and_enrich(ad, ad_jobs, edition.publication_date):
                        metrics.duplicates_identified += 1
                    all_ads.append(ad)
                    all_jobs.extend(ad_jobs)
            except Exception as exc:
                err = f"Page {page.page_number}: {exc}"
                logger.warning("Error processing %s", err)
                metrics.errors.append(err)

    metrics.ads_detected = len(all_ads)
    metrics.vacancies_extracted = len(all_jobs)
    metrics.low_confidence_count = sum(1 for j in all_jobs if j.is_low_confidence)

    feed = build_edition_feed(
        edition=edition,
        total_pages=len(pages),
        job_pages=job_pages,
        ads=all_ads,
        jobs=all_jobs,
        metrics=metrics,
        config=cfg,
    )
    publish_feed(feed, data_dir)
    history_store.save()
    if local_images_dir is None:
        tracker.mark_processed(edition.publication_date)

    _write_github_summary(
        edition_detected=True,
        pub_date=edition.publication_date,
        status_note="Edition processed and published successfully.",
        metrics=metrics,
    )
    logger.info("Pipeline complete: %s", json.dumps(metrics.to_dict()))
    return 0


def _write_github_summary(
    edition_detected: bool,
    pub_date: str,
    status_note: str,
    metrics: PipelineMetrics,
) -> None:
    summary_path = os.environ.get("GITHUB_STEP_SUMMARY")
    if not summary_path:
        return
    lines = [
        "## kāma Daily Pipeline Summary",
        f"- **Edition Detected:** {edition_detected}",
        f"- **Publication Date:** {pub_date}",
        f"- **Status:** {status_note}",
        f"- **Pages Processed:** {metrics.pages_processed}",
        f"- **Job Ads Detected:** {metrics.ads_detected}",
        f"- **Vacancies Extracted:** {metrics.vacancies_extracted}",
        f"- **Duplicates Identified:** {metrics.duplicates_identified}",
        f"- **Low-Confidence Extractions:** {metrics.low_confidence_count}",
        f"- **Processing Errors:** {len(metrics.errors)}",
    ]
    with open(summary_path, "a", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="kāma O Heraldo ePaper job pipeline")
    parser.add_argument("--data-dir", type=Path, default=Path("data"), help="Output data directory")
    parser.add_argument("--check-only", action="store_true", help="Only check edition availability")
    parser.add_argument("--date", type=str, default=None, help="Target edition date (YYYY-MM-DD)")
    parser.add_argument("--force", action="store_true", help="Bypass 30-minute delay and processed check")
    parser.add_argument("--local-images-dir", type=Path, default=None, help="Process local page images")
    args = parser.parse_args(argv)
    return run_pipeline(
        data_dir=args.data_dir,
        check_only=args.check_only,
        target_date=args.date,
        force=args.force,
        local_images_dir=args.local_images_dir,
    )


if __name__ == "__main__":
    sys.exit(main())
