"""Cross-edition duplicate advertisement detection and history persistence."""

from __future__ import annotations

import hashlib
import json
import re
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from models import AdBlock, JobVacancy


def normalize_for_fingerprint(text: str) -> str:
    cleaned = re.sub(r"[^a-z0-9\s]", " ", text.lower())
    return re.sub(r"\s+", " ", cleaned).strip()


def compute_ad_fingerprint(text: str, phones: List[str], emails: List[str]) -> str:
    """Compute a deterministic fingerprint from normalized text and contact details."""
    contacts = "|".join(sorted(set(phones + emails)))
    normalized = normalize_for_fingerprint(text)
    payload = f"{contacts}::{normalized}"
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:24]


def hamming_distance_hex(h1: Optional[str], h2: Optional[str]) -> int:
    if not h1 or not h2 or len(h1) != len(h2):
        return 64
    return bin(int(h1, 16) ^ int(h2, 16)).count("1")


class AdHistoryStore:
    """Tracks advertisement appearances across newspaper editions."""

    def __init__(self, history_path: Path, text_similarity_threshold: float = 0.86) -> None:
        self.history_path = history_path
        self.text_similarity_threshold = text_similarity_threshold
        self._records: Dict[str, Dict[str, Any]] = {}
        self.load()

    def load(self) -> None:
        if not self.history_path.exists():
            self._records = {}
            return
        try:
            data = json.loads(self.history_path.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                self._records = data.get("ads", {})
        except (OSError, json.JSONDecodeError):
            self._records = {}

    def save(self) -> None:
        self.history_path.parent.mkdir(parents=True, exist_ok=True)
        payload = {"ads": self._records}
        tmp = self.history_path.with_suffix(".tmp")
        tmp.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        tmp.replace(self.history_path)

    def _find_matching_key(
        self,
        fingerprint: str,
        normalized_text: str,
        contacts: List[str],
        titles: List[str],
        image_hash: Optional[str],
    ) -> Optional[str]:
        if fingerprint in self._records:
            return fingerprint

        contact_set = set(contacts)
        title_set = {normalize_for_fingerprint(t) for t in titles if t}
        for key, rec in self._records.items():
            rec_titles = set(rec.get("titles", []))
            # Never merge ads whose extracted job roles are completely disjoint
            if title_set and rec_titles and not (title_set & rec_titles):
                continue

            rec_contacts = set(rec.get("contacts", []))
            # Require either matching contact or strong image hash match to consider fuzzy text match
            contact_overlap = bool(contact_set and rec_contacts and (contact_set & rec_contacts))
            img_close = hamming_distance_hex(image_hash, rec.get("imageHash")) <= 6

            rec_text = rec.get("normalizedText", "")
            sim = SequenceMatcher(None, normalized_text, rec_text).ratio() if rec_text else 0.0

            if (contact_overlap and sim >= self.text_similarity_threshold) or (img_close and sim >= 0.72):
                return key
        return None

    def register_and_enrich(
        self,
        ad: AdBlock,
        vacancies: List[JobVacancy],
        publication_date: str,
    ) -> bool:
        """Record an ad occurrence and enrich ad + vacancies with history. Returns True if duplicate."""
        phones = sorted({p for v in vacancies for p in v.contact_phone})
        emails = sorted({e for v in vacancies for e in v.contact_email})
        titles = sorted({v.title for v in vacancies if v.title})
        contacts = phones + emails
        fp = compute_ad_fingerprint(ad.raw_text, phones, emails)
        norm_text = normalize_for_fingerprint(ad.raw_text)

        matched_key = self._find_matching_key(fp, norm_text, contacts, titles, ad.image_hash)
        is_duplicate = matched_key is not None

        if matched_key is None:
            matched_key = fp
            self._records[matched_key] = {
                "fingerprint": fp,
                "firstSeenDate": publication_date,
                "lastSeenDate": publication_date,
                "publicationDates": [publication_date],
                "occurrenceCount": 1,
                "contacts": contacts,
                "titles": [normalize_for_fingerprint(t) for t in titles],
                "normalizedText": norm_text[:600],
                "imageHash": ad.image_hash,
            }
        else:
            rec = self._records[matched_key]
            dates = sorted(set(rec.get("publicationDates", []) + [publication_date]))
            rec["publicationDates"] = dates
            rec["firstSeenDate"] = dates[0]
            rec["lastSeenDate"] = dates[-1]
            rec["occurrenceCount"] = len(dates)
            if not rec.get("imageHash") and ad.image_hash:
                rec["imageHash"] = ad.image_hash

        rec = self._records[matched_key]
        ad.fingerprint = matched_key
        ad.first_seen_date = rec["firstSeenDate"]
        ad.last_seen_date = rec["lastSeenDate"]
        ad.publication_dates = list(rec["publicationDates"])
        ad.occurrence_count = rec["occurrenceCount"]

        for v in vacancies:
            v.first_seen_date = ad.first_seen_date
            v.last_seen_date = ad.last_seen_date
            v.publication_dates = list(ad.publication_dates)
            v.occurrence_count = ad.occurrence_count

        return is_duplicate and ad.occurrence_count > 1
