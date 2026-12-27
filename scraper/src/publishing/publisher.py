"""Publishes validated kāma JSON feeds and updates the edition index."""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from config import EDITION_REGION, NEWSPAPER_SOURCE, PipelineConfig, SCHEMA_VERSION
from models import AdBlock, EditionInfo, JobVacancy, PipelineMetrics
from validation.validator import validate_feed

logger = logging.getLogger(__name__)


def build_edition_feed(
    edition: EditionInfo,
    total_pages: int,
    job_pages: List[int],
    ads: List[AdBlock],
    jobs: List[JobVacancy],
    metrics: PipelineMetrics,
    config: Optional[PipelineConfig] = None,
    processed_at_iso: Optional[str] = None,
) -> Dict[str, Any]:
    cfg = config or PipelineConfig()
    now_iso = processed_at_iso or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    include_crops = cfg.redistribution_mode == "crops_if_permitted"

    return {
        "schemaVersion": SCHEMA_VERSION,
        "generatedAt": now_iso,
        "source": {
            "name": NEWSPAPER_SOURCE,
            "edition": EDITION_REGION,
            "baseUrl": cfg.base_url,
            "editionUrl": edition.edition_url,
            "redistributionMode": cfg.redistribution_mode,
        },
        "edition": {
            "publicationDate": edition.publication_date,
            "editionLabel": edition.edition_label,
            "detectedAt": edition.detected_at,
            "processedAt": now_iso,
            "totalPages": total_pages,
            "pagesProcessed": metrics.pages_processed,
            "jobPagesDetected": sorted(set(job_pages)),
            "status": "complete" if not metrics.errors else "partial",
        },
        "metrics": metrics.to_dict(),
        "advertisements": [
            ad.to_dict(include_raw_text=include_crops, include_crops=include_crops)
            for ad in ads
        ],
        "jobs": [job.to_dict(include_crops=include_crops) for job in jobs],
    }


def _write_if_changed(path: Path, payload: Dict[str, Any]) -> bool:
    """Write JSON atomically only if content changed (ignoring generatedAt/processedAt noise)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    serialized = json.dumps(payload, indent=2, ensure_ascii=False) + "\n"
    if path.exists():
        try:
            existing = json.loads(path.read_text(encoding="utf-8"))
            if _semantic_equal(existing, payload):
                logger.info("No semantic changes for %s; skipping write.", path)
                return False
        except (OSError, json.JSONDecodeError):
            pass

    tmp = path.with_suffix(".tmp")
    tmp.write_text(serialized, encoding="utf-8")
    tmp.replace(path)
    return True


def _semantic_equal(a: Dict[str, Any], b: Dict[str, Any]) -> bool:
    a_copy = dict(a)
    b_copy = dict(b)
    a_copy.pop("generatedAt", None)
    b_copy.pop("generatedAt", None)
    a_copy.pop("updatedAt", None)
    b_copy.pop("updatedAt", None)
    if isinstance(a_copy.get("edition"), dict) and isinstance(b_copy.get("edition"), dict):
        a_ed = dict(a_copy["edition"])
        b_ed = dict(b_copy["edition"])
        a_ed.pop("processedAt", None)
        b_ed.pop("processedAt", None)
        a_copy["edition"] = a_ed
        b_copy["edition"] = b_ed
    return a_copy == b_copy


def publish_feed(feed: Dict[str, Any], data_dir: Path) -> bool:
    """Validate and atomically publish edition JSON, latest.json, and index.json."""
    # Publishing safety gate: only publish jobs whose source advertisement is confirmed
    ads_status = {
        ad.get("adId"): ad.get("reviewStatus", "confirmed")
        for ad in feed.get("advertisements", [])
        if isinstance(ad, dict) and ad.get("adId")
    }
    if ads_status:
        filtered_jobs = [
            job for job in feed.get("jobs", [])
            if ads_status.get(job.get("adId"), job.get("reviewStatus", "confirmed")) == "confirmed"
            and job.get("reviewStatus", "confirmed") == "confirmed"
        ]
        if len(filtered_jobs) != len(feed.get("jobs", [])):
            logger.warning(
                "Publishing safety gate filtered %d non-confirmed job(s).",
                len(feed.get("jobs", [])) - len(filtered_jobs),
            )
            feed["jobs"] = filtered_jobs
            if isinstance(feed.get("metrics"), dict):
                feed["metrics"]["vacanciesExtracted"] = len(filtered_jobs)
                feed["metrics"]["adsClassifiedJob"] = len({j.get("adId") for j in filtered_jobs})

    is_valid, errors = validate_feed(feed, data_dir=data_dir)
    if not is_valid:
        raise ValueError("Refusing to publish invalid feed: " + "; ".join(errors))

    pub_date = feed["edition"]["publicationDate"]
    edition_path = data_dir / "editions" / f"{pub_date}.json"
    latest_path = data_dir / "latest.json"
    index_path = data_dir / "index.json"

    # Never overwrite an existing non-empty edition feed with an empty job list
    if not feed.get("jobs") and edition_path.exists():
        try:
            existing_ed = json.loads(edition_path.read_text(encoding="utf-8"))
            if existing_ed.get("jobs"):
                raise ValueError(
                    f"Refusing to overwrite non-empty edition {pub_date} with an empty feed."
                )
        except (OSError, json.JSONDecodeError):
            pass

    changed = _write_if_changed(edition_path, feed)

    # Update latest.json only if this edition is >= current latestPublicationDate
    should_update_latest = True
    if latest_path.exists():
        try:
            current_latest = json.loads(latest_path.read_text(encoding="utf-8"))
            current_date = current_latest.get("edition", {}).get("publicationDate", "")
            if current_date > pub_date:
                should_update_latest = False
        except (OSError, json.JSONDecodeError):
            pass

    if should_update_latest:
        changed = _write_if_changed(latest_path, feed) or changed

    # Rebuild index.json from all valid edition files on disk
    editions_list: List[Dict[str, Any]] = []
    editions_dir = data_dir / "editions"
    if editions_dir.exists():
        for fp in sorted(editions_dir.glob("*.json"), reverse=True):
            try:
                ed = json.loads(fp.read_text(encoding="utf-8"))
                editions_list.append({
                    "publicationDate": ed["edition"]["publicationDate"],
                    "file": f"editions/{fp.name}",
                    "jobCount": len(ed.get("jobs", [])),
                    "adCount": len(ed.get("advertisements", [])),
                    "status": ed["edition"].get("status", "complete"),
                })
            except (OSError, KeyError, json.JSONDecodeError):
                continue

    index_payload = {
        "schemaVersion": SCHEMA_VERSION,
        "updatedAt": feed["generatedAt"],
        "latestPublicationDate": editions_list[0]["publicationDate"] if editions_list else pub_date,
        "editions": editions_list,
    }
    _write_if_changed(index_path, index_payload)
    return changed
