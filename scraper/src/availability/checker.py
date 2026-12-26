"""Edition availability detection with persisted 30-minute delay gate."""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional

from config import PipelineConfig
from models import EditionInfo
from newspaper.client import HeraldEpaperClient, format_edition_label

logger = logging.getLogger(__name__)


@dataclass
class AvailabilityDecision:
    """Result of evaluating whether an edition should be processed now."""

    edition_available: bool
    should_process: bool
    reason: str
    edition_date: Optional[str] = None
    edition_url: Optional[str] = None
    first_detected_at: Optional[str] = None
    seconds_since_detection: float = 0.0


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def parse_iso_utc(value: str) -> datetime:
    dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


class AvailabilityTracker:
    """Manages persisted edition detection timestamps and 30-minute processing delay."""

    def __init__(self, state_path: Path, config: Optional[PipelineConfig] = None) -> None:
        self.state_path = state_path
        self.config = config or PipelineConfig()

    def load_state(self) -> Dict[str, Any]:
        if not self.state_path.exists():
            return {
                "lastCheckedAt": None,
                "latestAvailableDate": None,
                "editions": {},
            }
        try:
            data = json.loads(self.state_path.read_text(encoding="utf-8"))
            if not isinstance(data, dict):
                raise ValueError("State root must be a JSON object")
            data.setdefault("editions", {})
            return data
        except (OSError, ValueError, json.JSONDecodeError) as exc:
            logger.warning("Corrupt or unreadable availability state (%s); resetting: %s", self.state_path, exc)
            return {
                "lastCheckedAt": None,
                "latestAvailableDate": None,
                "editions": {},
            }

    def save_state(self, state: Dict[str, Any]) -> None:
        self.state_path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = self.state_path.with_suffix(".tmp")
        tmp_path.write_text(json.dumps(state, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        tmp_path.replace(self.state_path)

    def check_and_record(
        self,
        client: HeraldEpaperClient,
        target_date: Optional[str] = None,
        now: Optional[datetime] = None,
        force: bool = False,
    ) -> AvailabilityDecision:
        """Check ePaper for latest edition, persist detection timestamp, and decide whether to process."""
        current_time = now or utc_now()
        now_iso = current_time.strftime("%Y-%m-%dT%H:%M:%SZ")
        state = self.load_state()
        state["lastCheckedAt"] = now_iso

        if target_date:
            edition = EditionInfo(
                publication_date=target_date,
                edition_label=format_edition_label(target_date),
                edition_url=f"{self.config.base_url}/epaper/{self.config.edition_slug}/{format_edition_label(target_date)}",
                detected_at=now_iso,
            )
        else:
            edition = client.discover_latest_edition(now_iso)

        if edition is None:
            self.save_state(state)
            return AvailabilityDecision(
                edition_available=False,
                should_process=False,
                reason="No edition link found on O Heraldo ePaper landing page.",
            )

        state["latestAvailableDate"] = edition.publication_date
        editions = state.setdefault("editions", {})
        entry = editions.get(edition.publication_date)

        if entry is None:
            entry = {
                "editionDate": edition.publication_date,
                "editionUrl": edition.edition_url,
                "firstDetectedAt": now_iso,
                "processed": False,
                "processedAt": None,
                "lastError": None,
                "attemptCount": 0,
            }
            editions[edition.publication_date] = entry
            self.save_state(state)

            if force:
                return AvailabilityDecision(
                    edition_available=True,
                    should_process=True,
                    reason="Edition newly detected; processing immediately due to --force.",
                    edition_date=edition.publication_date,
                    edition_url=edition.edition_url,
                    first_detected_at=entry["firstDetectedAt"],
                    seconds_since_detection=0.0,
                )

            return AvailabilityDecision(
                edition_available=True,
                should_process=False,
                reason=(
                    f"Edition {edition.publication_date} newly detected at {now_iso}. "
                    f"Waiting {self.config.processing_delay_seconds // 60} minutes before processing."
                ),
                edition_date=edition.publication_date,
                edition_url=edition.edition_url,
                first_detected_at=entry["firstDetectedAt"],
                seconds_since_detection=0.0,
            )

        self.save_state(state)

        if entry.get("processed") and not force:
            return AvailabilityDecision(
                edition_available=True,
                should_process=False,
                reason=f"Edition {edition.publication_date} was already processed at {entry.get('processedAt')}.",
                edition_date=edition.publication_date,
                edition_url=entry.get("editionUrl", edition.edition_url),
                first_detected_at=entry.get("firstDetectedAt"),
            )

        first_detected_dt = parse_iso_utc(entry["firstDetectedAt"])
        elapsed = (current_time - first_detected_dt).total_seconds()

        if elapsed < self.config.processing_delay_seconds and not force:
            remaining_min = max(1, int((self.config.processing_delay_seconds - elapsed) // 60))
            return AvailabilityDecision(
                edition_available=True,
                should_process=False,
                reason=(
                    f"Edition {edition.publication_date} detected {int(elapsed // 60)}m ago; "
                    f"waiting ~{remaining_min}m more for complete upload."
                ),
                edition_date=edition.publication_date,
                edition_url=entry.get("editionUrl", edition.edition_url),
                first_detected_at=entry["firstDetectedAt"],
                seconds_since_detection=elapsed,
            )

        return AvailabilityDecision(
            edition_available=True,
            should_process=True,
            reason=f"Edition {edition.publication_date} is ready for processing (elapsed={int(elapsed)}s).",
            edition_date=edition.publication_date,
            edition_url=entry.get("editionUrl", edition.edition_url),
            first_detected_at=entry["firstDetectedAt"],
            seconds_since_detection=elapsed,
        )

    def mark_processed(self, edition_date: str, processed_at: Optional[datetime] = None) -> None:
        state = self.load_state()
        now_iso = (processed_at or utc_now()).strftime("%Y-%m-%dT%H:%M:%SZ")
        entry = state.setdefault("editions", {}).setdefault(edition_date, {"editionDate": edition_date})
        entry["processed"] = True
        entry["processedAt"] = now_iso
        entry["lastError"] = None
        entry["attemptCount"] = int(entry.get("attemptCount", 0)) + 1
        self.save_state(state)

    def mark_failed(self, edition_date: str, error_message: str) -> None:
        state = self.load_state()
        entry = state.setdefault("editions", {}).setdefault(edition_date, {"editionDate": edition_date})
        entry["processed"] = False
        entry["lastError"] = error_message[:500]
        entry["attemptCount"] = int(entry.get("attemptCount", 0)) + 1
        self.save_state(state)
