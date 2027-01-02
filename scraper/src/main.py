"""CLI entrypoint for the kāma newspaper scraping, OCR, and publishing pipeline."""

from __future__ import annotations

import argparse
import json
import logging
import os
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional

from ai.gemini_shadow import GeminiExecutionGuard, GeminiShadowAnalyzer, run_shadow_analysis
from availability.checker import AvailabilityTracker, utc_now
from config import PipelineConfig
from deduplication.history import AdHistoryStore
from models import AdBlock, EditionInfo, JobVacancy, PageInfo, PipelineMetrics
from newspaper.client import HeraldEpaperClient, format_edition_label
from ocr.engine import TesseractOcrEngine
from ocr.preprocessor import load_image
from pipeline.processor import process_page_regions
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
    metrics: Optional[PipelineMetrics] = None,
    diagnostics_out: Optional[List[Dict[str, Any]]] = None,
    shadow_candidates_out: Optional[List[Dict[str, Any]]] = None,
) -> tuple[List[AdBlock], List[JobVacancy], bool]:
    """Scan a newspaper page using the shared segmentation, deduplication, classification, and extraction pipeline."""
    cfg = config or PipelineConfig()
    img = load_image(image_path)

    page_res = process_page_regions(
        img=img,
        page_number=page_number,
        source_url=source_url,
        publication_date=publication_date,
        source_image_name=image_path.name,
        region_id_prefix=f"{publication_date}-p{page_number:02d}",
        ocr_engine=ocr_engine,
        config=cfg,
        crops_dir=crops_dir,
        save_crops=True,
    )

    if metrics is not None:
        metrics.ads_excluded_non_job += page_res.excluded_non_jobs
        metrics.ads_marked_review += page_res.review_required
        metrics.ads_classified_job += page_res.confirmed_ads
        metrics.errors.extend(page_res.ocr_errors)

    if diagnostics_out is not None:
        for cand in page_res.candidates:
            # Store metadata-only diagnostics (never include raw newspaper OCR text)
            diagnostics_out.append({
                "regionId": cand["regionId"],
                "parentRegionId": cand["parentRegionId"],
                "childRegionId": cand["childRegionId"],
                "pageNumber": cand["pageNumber"],
                "splitStatus": cand["splitStatus"],
                "bboxSource": cand["bboxSource"],
                "adCategory": cand["adCategory"],
                "reviewStatus": cand["reviewStatus"],
                "isDuplicate": cand["isDuplicate"],
                "duplicateOf": cand["duplicateOf"],
                "titleValidationResult": cand["titleValidationResult"],
                "contactValidationResult": cand["contactValidationResult"],
                "publicationEligible": cand["publicationEligible"],
                "publicationExclusionReasons": cand["publicationExclusionReasons"],
                "extractedTitles": [j["title"] for j in cand["extractedJobs"]],
            })

    if shadow_candidates_out is not None:
        shadow_candidates_out.extend(page_res.candidates)

    return page_res.ads, page_res.jobs, bool(page_res.jobs)


def _is_suspicious_zero_job_run(
    all_ads: List[AdBlock],
    all_jobs: List[JobVacancy],
    metrics: PipelineMetrics,
) -> tuple[bool, str]:
    """Detect suspicious runs where plausible employment candidates exist but zero publishable jobs were extracted."""
    if all_jobs:
        return False, ""

    plausible_candidates = [
        ad for ad in all_ads
        if ad.ad_category in {"job_vacancy", "walk_in_interview", "internship"}
        or ad.review_status == "confirmed"
    ]
    if metrics.ads_classified_job > 0 or len(plausible_candidates) > 0 or len(all_ads) >= 5:
        reason = (
            f"Suspicious zero-job run: 0 publishable jobs extracted despite "
            f"{len(all_ads)} retained candidates ({metrics.ads_classified_job} confirmed, "
            f"{metrics.ads_marked_review} review_required, {len(plausible_candidates)} plausible job categories)."
        )
        return True, reason

    return False, "Legitimate zero-job edition: no plausible employment candidates detected."


def _classify_availability_outcome(reason: str, edition_available: bool) -> str:
    lowered = reason.lower()
    if "already processed" in lowered:
        return "skipped"
    if "waiting" in lowered or "delay" in lowered or "newly detected" in lowered:
        return "waiting"
    if not edition_available:
        return "skipped"
    return "waiting"


def run_pipeline(
    data_dir: Path,
    check_only: bool = False,
    target_date: Optional[str] = None,
    force: bool = False,
    local_images_dir: Optional[Path] = None,
    config: Optional[PipelineConfig] = None,
    allow_zero_jobs: bool = False,
    shadow_output_dir: Optional[Path] = None,
    run_gemini_shadow: Optional[bool] = None,
    gemini_guard: Optional[GeminiExecutionGuard] = None,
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
            outcome = _classify_availability_outcome(decision.reason, decision.edition_available)
            _write_github_summary(
                outcome=outcome,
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
            _write_github_summary(
                outcome="failed",
                edition_detected=True,
                pub_date=edition.publication_date,
                status_note=f"Failed to fetch edition pages: {exc}",
                metrics=PipelineMetrics(),
            )
            logger.exception("Failed to fetch edition pages")
            return 1

    if not pages:
        msg = f"No pages found for edition {edition.publication_date}"
        logger.warning(msg)
        if local_images_dir is None:
            tracker.mark_failed(edition.publication_date, msg)
        _write_github_summary(
            outcome="failed",
            edition_detected=True,
            pub_date=edition.publication_date,
            status_note=msg,
            metrics=PipelineMetrics(),
        )
        return 1

    ocr_engine = TesseractOcrEngine(config=cfg)
    history_store = AdHistoryStore(history_path=history_path)
    metrics = PipelineMetrics()
    all_ads: List[AdBlock] = []
    all_jobs: List[JobVacancy] = []
    shadow_enabled_flag = (
        run_gemini_shadow
        if run_gemini_shadow is not None
        else os.environ.get("KAMA_RUN_GEMINI_SHADOW", "false").strip().lower() == "true"
    )
    job_pages: List[int] = []
    diagnostics_rows: List[Dict[str, Any]] = []
    shadow_candidates: Optional[List[Dict[str, Any]]] = [] if (cfg.gemini_api_key and shadow_enabled_flag) else None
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
                    metrics=metrics,
                    diagnostics_out=diagnostics_rows,
                    shadow_candidates_out=shadow_candidates,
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

    suspicious_zero, zero_reason = _is_suspicious_zero_job_run(all_ads, all_jobs, metrics)
    if suspicious_zero and not allow_zero_jobs:
        logger.error("ZERO-JOB PROTECTION TRIGGERED: %s", zero_reason)
        diag_dir = data_dir / "state" / "diagnostics"
        diag_dir.mkdir(parents=True, exist_ok=True)
        diag_path = diag_dir / f"{edition.publication_date}.json"
        diag_path.write_text(
            json.dumps(
                {
                    "editionDate": edition.publication_date,
                    "outcome": "suspicious_zero",
                    "reason": zero_reason,
                    "metrics": metrics.to_dict(),
                    "candidates": diagnostics_rows,
                },
                indent=2,
                ensure_ascii=False,
            ) + "\n",
            encoding="utf-8",
        )
        if local_images_dir is None:
            tracker.mark_failed(edition.publication_date, zero_reason)
        _write_github_summary(
            outcome="suspicious_zero",
            edition_detected=True,
            pub_date=edition.publication_date,
            status_note=zero_reason,
            metrics=metrics,
        )
        return 2

    feed = build_edition_feed(
        edition=edition,
        total_pages=len(pages),
        job_pages=job_pages,
        ads=all_ads,
        jobs=all_jobs,
        metrics=metrics,
        config=cfg,
    )
    try:
        publish_feed(feed, data_dir)
    except Exception as exc:
        logger.exception("Publishing validation failed; preserving last valid feed")
        if local_images_dir is None:
            tracker.mark_failed(edition.publication_date, str(exc))
        _write_github_summary(
            outcome="failed",
            edition_detected=True,
            pub_date=edition.publication_date,
            status_note=f"Publishing failed (last valid feed preserved): {exc}",
            metrics=metrics,
        )
        return 1

    history_store.save()
    if local_images_dir is None:
        tracker.mark_processed(edition.publication_date)

    # Shadow-mode Gemini analysis (text-only diagnostic, never alters production data or exit code)
    if cfg.gemini_api_key and shadow_enabled_flag and shadow_candidates is not None:
        try:
            analyzer = GeminiShadowAnalyzer(
                api_key=cfg.gemini_api_key,
                model=cfg.gemini_model,
                max_requests=cfg.gemini_max_requests,
            )
            guard = gemini_guard or GeminiExecutionGuard(
                state_path=data_dir / "state" / "gemini_executions.json"
            )
            out_dir = shadow_output_dir or (Path(__file__).resolve().parents[1] / "evaluation-results" / "gemini-shadow")
            shadow_path = run_shadow_analysis(
                candidates=shadow_candidates,
                analyzer=analyzer,
                edition_date=edition.publication_date,
                output_dir=out_dir,
                guard=guard,
            )
            if shadow_path:
                logger.info("Gemini shadow diagnostics saved to %s", shadow_path)
        except Exception as exc:
            logger.warning("Gemini shadow analysis failed safely: %s", type(exc).__name__)

    note = (
        f"Edition processed with documented zero-job policy ({zero_reason})."
        if not all_jobs
        else "Edition processed and published successfully."
    )
    _write_github_summary(
        outcome="processed",
        edition_detected=True,
        pub_date=edition.publication_date,
        status_note=note,
        metrics=metrics,
    )
    logger.info("Pipeline complete: %s", json.dumps(metrics.to_dict()))
    return 0


def _write_github_summary(
    outcome: str,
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
        f"- **Outcome:** `{outcome}`",
        f"- **Edition Detected:** {edition_detected}",
        f"- **Publication Date:** {pub_date}",
        f"- **Status:** {status_note}",
        f"- **Pages Processed:** {metrics.pages_processed}",
        f"- **Retained Candidates (Confirmed + Review):** {metrics.ads_detected}",
        f"- **Confirmed Job Ads:** {metrics.ads_classified_job}",
        f"- **Review-Required Ads:** {metrics.ads_marked_review}",
        f"- **Excluded Non-Jobs:** {metrics.ads_excluded_non_job}",
        f"- **Publishable Vacancies Extracted:** {metrics.vacancies_extracted}",
        f"- **Cross-Date Duplicates Identified:** {metrics.duplicates_identified}",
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
    parser.add_argument(
        "--allow-zero-jobs",
        action="store_true",
        help="Explicitly allow publishing a zero-job edition when verified as job-free",
    )
    parser.add_argument("--local-images-dir", type=Path, default=None, help="Process local page images")
    args = parser.parse_args(argv)
    return run_pipeline(
        data_dir=args.data_dir,
        check_only=args.check_only,
        target_date=args.date,
        force=args.force,
        local_images_dir=args.local_images_dir,
        allow_zero_jobs=args.allow_zero_jobs,
    )


if __name__ == "__main__":
    sys.exit(main())
