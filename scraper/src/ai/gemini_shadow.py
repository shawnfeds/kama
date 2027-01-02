"""Shadow-mode Google Gemini advertisement analyzer (text-only, diagnostic only, never alters production)."""

from __future__ import annotations

import json
import logging
import re
import subprocess
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

import requests

from config import (
    DEFAULT_GEMINI_MODEL,
    GEMINI_TIMEOUT_SECONDS,
    HARD_MAX_GEMINI_REQUESTS,
)

logger = logging.getLogger("kama.gemini_shadow")

GEMINI_API_BASE = "https://generativelanguage.googleapis.com/v1beta/models"
VALID_CLASSIFICATIONS = {"job_vacancy", "non_job", "uncertain"}

_EMAIL_MASK_RE = re.compile(
    r"\b(?:[a-zA-Z0-9._%+-]+|(?:[a-zA-Z0-9._%+-]\s+){2,}[a-zA-Z0-9._%+-])\s*@\s*"
    r"(?:[a-zA-Z0-9.-]+|(?:[a-zA-Z0-9.-]\s+){2,}[a-zA-Z0-9.-])\s*\.\s*"
    r"(?:[a-zA-Z]{2,}|(?:[a-zA-Z]\s+){1,5}[a-zA-Z])\b"
)
_COMPACT_EMAIL_RE = re.compile(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}")
_PHONE_MASK_RE = re.compile(
    r"(?:\+?\s*(?:91|0091)[\s\-/]*)?(?:0832[\s\-/]*\d{6,7}|\b[6-9]\d{4}[\s\-/]*\d{5}\b|\b\d[\d\s\-/]{6,14}\d\b)"
)
_CONTACT_CUE_RE = re.compile(
    r"\b(?:call|ph|phone|mob|mobile|whatsapp|wa|contact|tel|email|e-mail|mail)\b",
    re.IGNORECASE,
)
_BOOKING_ID_RE = re.compile(r"^20\d{8}$")


def mask_contact_info(text: str) -> str:
    """Redact email addresses and phone numbers before sending text to Gemini."""
    if not text:
        return ""
    masked = _EMAIL_MASK_RE.sub("[EMAIL_REDACTED]", text)
    masked = _COMPACT_EMAIL_RE.sub("[EMAIL_REDACTED]", masked)

    def _replace_phone(match: re.Match[str]) -> str:
        raw = match.group(0)
        digits = re.sub(r"\D", "", raw)
        if len(digits) < 7:
            return raw
        # Preserve O Heraldo 10-digit booking IDs (2026xxxxxx) only when not preceded by a contact cue
        if _BOOKING_ID_RE.match(digits):
            prefix = masked[max(0, match.start() - 25) : match.start()]
            if not _CONTACT_CUE_RE.search(prefix):
                return raw
        return "[PHONE_REDACTED]"

    return _PHONE_MASK_RE.sub(_replace_phone, masked)


def is_text_safe_for_gemini(masked_text: str) -> bool:
    """Verify that masked text contains no residual email '@' or unmasked >=7-digit contact numbers."""
    if not (masked_text or "").strip():
        return False
    if "@" in masked_text:
        return False
    for m in re.finditer(r"\b\d[\d\s\-/]{5,14}\d\b", masked_text):
        digits = re.sub(r"\D", "", m.group(0))
        if len(digits) >= 7 and not _BOOKING_ID_RE.match(digits):
            return False
    return True


def git_persist_execution_marker(state_path: Path, edition_date: str) -> bool:
    """Commit and push the execution marker to Git before any Gemini API call."""
    try:
        repo_root = state_path.resolve().parents[2]
        rel_path = state_path.resolve().relative_to(repo_root).as_posix()
        subprocess.run(
            ["git", "add", rel_path],
            cwd=str(repo_root),
            check=True,
            capture_output=True,
            text=True,
        )
        diff = subprocess.run(
            ["git", "diff", "--cached", "--quiet", "--", rel_path],
            cwd=str(repo_root),
            capture_output=True,
        )
        if diff.returncode != 0:
            subprocess.run(
                ["git", "commit", "-m", f"chore(state): mark gemini shadow started for {edition_date} [skip ci]"],
                cwd=str(repo_root),
                check=True,
                capture_output=True,
                text=True,
            )
            subprocess.run(
                ["git", "push"],
                cwd=str(repo_root),
                check=True,
                capture_output=True,
                text=True,
            )
        return True
    except Exception as exc:
        logger.warning("Failed to durably persist Gemini execution marker for %s: %s", edition_date, exc)
        return False


class GeminiExecutionGuard:
    """Durable per-edition execution guard preventing duplicate or retried Gemini runs."""

    def __init__(
        self,
        state_path: Path,
        persist_fn: Optional[Callable[[Path, str], bool]] = None,
    ) -> None:
        self.state_path = state_path
        self.persist_fn = persist_fn or git_persist_execution_marker

    def load_state(self) -> Dict[str, Any]:
        if not self.state_path.exists():
            return {"editions": {}}
        try:
            data = json.loads(self.state_path.read_text(encoding="utf-8"))
            if isinstance(data, dict) and isinstance(data.get("editions"), dict):
                return data
        except (OSError, json.JSONDecodeError):
            pass
        return {"editions": {}}

    def save_state(self, state: Dict[str, Any]) -> None:
        self.state_path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.state_path.with_suffix(".tmp")
        tmp.write_text(json.dumps(state, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        tmp.replace(self.state_path)

    def try_acquire(self, edition_date: str, model: str) -> tuple[bool, str]:
        """Acquire exclusive per-edition lock and durably persist 'started' before any API call.

        Cannot be bypassed by --force, manual dispatch, or reruns.
        Interrupted ('started') or 'failed' executions remain blocked from automatic retry.
        """
        state = self.load_state()
        existing = state["editions"].get(edition_date)
        if isinstance(existing, dict) and existing.get("status") in {"started", "completed", "failed"}:
            return False, f"blocked_existing_status_{existing.get('status')}"

        now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        state["editions"][edition_date] = {
            "editionDate": edition_date,
            "status": "started",
            "startedAt": now_iso,
            "finishedAt": None,
            "model": model,
            "requestsAttempted": 0,
            "requestsSucceeded": 0,
        }
        self.save_state(state)

        if not self.persist_fn(self.state_path, edition_date):
            return False, "marker_persistence_failed"

        return True, "acquired"

    def mark_finished(
        self,
        edition_date: str,
        status: str,
        requests_attempted: int,
        requests_succeeded: int,
        persist: bool = False,
    ) -> None:
        """Record final 'completed' or 'failed' status without storing any API keys or PII."""
        if status not in {"completed", "failed"}:
            status = "failed"
        state = self.load_state()
        entry = state["editions"].setdefault(edition_date, {"editionDate": edition_date})
        entry["status"] = status
        entry["finishedAt"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        entry["requestsAttempted"] = int(requests_attempted)
        entry["requestsSucceeded"] = int(requests_succeeded)
        self.save_state(state)
        if persist:
            self.persist_fn(self.state_path, edition_date)


@dataclass(frozen=True)
class GeminiAnalysis:
    """Validated structured response from Gemini shadow analysis."""

    classification: str  # "job_vacancy", "non_job", "uncertain"
    is_recruitment: Optional[bool]
    job_title: Optional[str]
    company_name: Optional[str]
    location: Optional[str]
    requirements_summary: Optional[str]
    confidence: float
    reason: str

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def compare_with_classifier(existing_review_status: str, gemini_classification: str) -> str:
    """Compare existing pipeline outcome against Gemini shadow classification."""
    if gemini_classification == "uncertain":
        return "Inconclusive"
    if existing_review_status == "confirmed":
        return "Agreement" if gemini_classification == "job_vacancy" else "Disagreement"
    if existing_review_status == "excluded":
        return "Agreement" if gemini_classification == "non_job" else "Disagreement"
    if existing_review_status == "review_required":
        if gemini_classification in {"job_vacancy", "non_job"}:
            return "Potentially useful signal"
    return "Inconclusive"


def select_shadow_candidates(
    candidates: List[Dict[str, Any]],
    max_requests: int = HARD_MAX_GEMINI_REQUESTS,
) -> List[Dict[str, Any]]:
    """Prioritize review_required and conflicting/borderline candidates within hard request cap."""
    capped = min(HARD_MAX_GEMINI_REQUESTS, max(0, int(max_requests)))
    if capped <= 0:
        return []

    eligible = [c for c in candidates if not c.get("isDuplicate")]

    def _priority(cand: Dict[str, Any]) -> tuple[int, float]:
        status = cand.get("reviewStatus", "")
        if status == "review_required":
            if cand.get("ambiguousOverlap") or cand.get("multiAdAmbiguous"):
                return (0, float(cand.get("classificationConfidence", 0.0)))
            return (1, float(cand.get("classificationConfidence", 0.0)))
        if status == "confirmed":
            if not cand.get("publicationEligible") or float(cand.get("classificationConfidence", 1.0)) < 0.85:
                return (2, float(cand.get("classificationConfidence", 0.0)))
            return (3, float(cand.get("classificationConfidence", 0.0)))
        return (4, float(cand.get("classificationConfidence", 0.0)))

    shortlisted = [
        c for c in eligible
        if c.get("reviewStatus") in {"review_required", "confirmed"}
        or any(w in (c.get("fullOcrText") or "").lower() for w in ("wanted", "required", "hiring", "vacancy"))
    ]
    shortlisted.sort(key=_priority)
    return shortlisted[:capped]


def _parse_gemini_json(raw_text: str) -> Optional[GeminiAnalysis]:
    cleaned = (raw_text or "").strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", cleaned, flags=re.IGNORECASE | re.DOTALL).strip()
    try:
        data = json.loads(cleaned)
    except json.JSONDecodeError:
        return None
    if not isinstance(data, dict):
        return None

    cls = str(data.get("classification") or "").strip().lower()
    if cls not in VALID_CLASSIFICATIONS:
        return None

    is_rec = data.get("is_recruitment")
    if is_rec is not None and not isinstance(is_rec, bool):
        is_rec = None

    try:
        conf = float(data.get("confidence", 0.0))
    except (TypeError, ValueError):
        conf = 0.0
    conf = round(max(0.0, min(1.0, conf)), 4)

    def _opt_str(val: Any) -> Optional[str]:
        if val is None:
            return None
        s = str(val).strip()
        return s if s else None

    return GeminiAnalysis(
        classification=cls,
        is_recruitment=is_rec,
        job_title=_opt_str(data.get("job_title")),
        company_name=_opt_str(data.get("company_name")),
        location=_opt_str(data.get("location")),
        requirements_summary=_opt_str(data.get("requirements_summary")),
        confidence=conf,
        reason=_opt_str(data.get("reason")) or "No reason provided",
    )


class GeminiShadowAnalyzer:
    """Optional text-only shadow-mode Gemini analyzer with strict 10-request cap and zero retries."""

    def __init__(
        self,
        api_key: Optional[str],
        model: str = DEFAULT_GEMINI_MODEL,
        max_requests: int = HARD_MAX_GEMINI_REQUESTS,
        timeout_seconds: int = GEMINI_TIMEOUT_SECONDS,
        session: Optional[requests.Session] = None,
    ) -> None:
        self.api_key = (api_key or "").strip() or None
        self.model = (model or DEFAULT_GEMINI_MODEL).strip()
        self.max_requests = min(HARD_MAX_GEMINI_REQUESTS, max(0, int(max_requests)))
        self.timeout_seconds = timeout_seconds
        self.session = session or requests.Session()
        self.requests_attempted = 0
        self.requests_succeeded = 0
        self.requests_skipped = 0
        self.requests_failed = 0
        self.quota_exhausted = False
        self._attempted_ids: set[str] = set()

    @property
    def enabled(self) -> bool:
        return bool(self.api_key and self.max_requests > 0)

    def analyze_candidate(
        self,
        ocr_text: str,
        crop_image: Any = None,  # Ignored: images are never encoded or transmitted to Gemini
        section_heading: Optional[str] = None,
        candidate_id: Optional[str] = None,
    ) -> tuple[Optional[GeminiAnalysis], Optional[str], Dict[str, Any]]:
        """Analyze one masked advertisement text. Never transmits images and never retries."""
        del crop_image  # Explicitly discard any image input
        privacy_meta: Dict[str, Any] = {
            "imageSent": False,
            "textMasked": True,
        }
        if not self.enabled:
            self.requests_skipped += 1
            return None, "disabled_or_missing_api_key", privacy_meta
        if candidate_id and candidate_id in self._attempted_ids:
            self.requests_skipped += 1
            return None, "duplicate_candidate_attempt_blocked", privacy_meta
        if self.quota_exhausted:
            self.requests_skipped += 1
            return None, "quota_exhausted_skipped", privacy_meta
        if self.requests_attempted >= self.max_requests:
            self.requests_skipped += 1
            return None, "max_requests_limit_reached", privacy_meta

        masked_text = mask_contact_info(ocr_text)
        masked_heading = mask_contact_info(section_heading or "") or "Unknown"

        if not is_text_safe_for_gemini(masked_text):
            self.requests_skipped += 1
            return None, "skipped_unsafe_or_empty_ocr_text", privacy_meta

        if candidate_id:
            self._attempted_ids.add(candidate_id)

        prompt = (
            "You are analyzing a single Indian newspaper classified advertisement from Goa (O Heraldo).\n"
            "Classify whether this advertisement is genuinely recruiting for an open job vacancy.\n"
            "Rules:\n"
            "- Words like 'wanted', 'manager', 'driver', or 'required' do NOT automatically mean a job.\n"
            "- Rental/property/accommodation/vehicle-wanted notices (even mentioning a tenant's occupation like "
            "'Banker, manager' or 'transferable family') are 'non_job'.\n"
            "- Genuine hiring by a rental, property, or vehicle company IS 'job_vacancy'.\n"
            "- Return 'uncertain' if ambiguous or OCR is unreadable. Never invent missing details.\n"
            f"Section heading: {masked_heading}\n"
            f"OCR text (contacts redacted):\n{masked_text}\n\n"
            "Return strictly JSON with keys: classification ('job_vacancy'|'non_job'|'uncertain'), "
            "is_recruitment (boolean|null), job_title (string|null), company_name (string|null), "
            "location (string|null), requirements_summary (string|null), confidence (0..1), reason (short string)."
        )

        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {
                "temperature": 0.0,
                "responseMimeType": "application/json",
            },
        }
        url = f"{GEMINI_API_BASE}/{self.model}:generateContent"
        headers = {
            "Content-Type": "application/json",
            "x-goog-api-key": self.api_key,
        }

        # Strictly 1 HTTP attempt per candidate (zero automatic retries)
        self.requests_attempted += 1
        try:
            resp = self.session.post(
                url,
                headers=headers,
                json=payload,
                timeout=self.timeout_seconds,
            )
        except requests.Timeout:
            self.requests_failed += 1
            return None, "timeout", privacy_meta
        except requests.RequestException as exc:
            self.requests_failed += 1
            return None, f"request_error:{type(exc).__name__}", privacy_meta

        if resp.status_code == 429:
            self.requests_failed += 1
            self.quota_exhausted = True
            return None, "rate_limited_or_quota_exhausted", privacy_meta
        if resp.status_code != 200:
            self.requests_failed += 1
            return None, f"http_error_{resp.status_code}", privacy_meta

        try:
            body = resp.json()
            cand_text = body["candidates"][0]["content"]["parts"][0]["text"]
        except (ValueError, KeyError, IndexError, TypeError):
            self.requests_failed += 1
            return None, "malformed_api_envelope", privacy_meta

        parsed = _parse_gemini_json(cand_text)
        if parsed is None:
            self.requests_failed += 1
            return None, "invalid_structured_json", privacy_meta

        self.requests_succeeded += 1
        return parsed, None, privacy_meta


def run_shadow_analysis(
    candidates: List[Dict[str, Any]],
    analyzer: GeminiShadowAnalyzer,
    edition_date: str,
    output_dir: Path,
    guard: Optional[GeminiExecutionGuard] = None,
) -> Optional[Path]:
    """Run text-only shadow-mode Gemini analysis on shortlisted candidates and save diagnostics."""
    if not analyzer.enabled:
        return None

    if guard is not None:
        acquired, reason = guard.try_acquire(edition_date, analyzer.model)
        if not acquired:
            logger.info("Gemini shadow execution skipped by guard for %s: %s", edition_date, reason)
            return None

    shortlist = select_shadow_candidates(candidates, max_requests=analyzer.max_requests)
    results: List[Dict[str, Any]] = []
    counts: Dict[str, int] = {
        "Agreement": 0,
        "Disagreement": 0,
        "Potentially useful signal": 0,
        "Inconclusive": 0,
        "skippedOrErrors": 0,
    }

    try:
        for cand in shortlist:
            rid = cand["regionId"]
            raw_text = cand.get("fullOcrText") or cand.get("ocrPreview") or ""
            analysis, err, privacy_meta = analyzer.analyze_candidate(
                ocr_text=raw_text,
                section_heading=cand.get("sectionHeading"),
                candidate_id=rid,
            )
            if analysis is None:
                counts["skippedOrErrors"] += 1
                results.append({
                    "regionId": rid,
                    "pageNumber": cand.get("pageNumber"),
                    "existingStatus": cand.get("reviewStatus"),
                    "existingCategory": cand.get("adCategory"),
                    "maskedOcrPreview": mask_contact_info(raw_text)[:300],
                    "imageSent": False,
                    "privacy": privacy_meta,
                    "gemini": None,
                    "diagnostic": "Skipped",
                    "skipReason": err,
                })
                continue

            diag = compare_with_classifier(cand.get("reviewStatus", ""), analysis.classification)
            counts[diag] = counts.get(diag, 0) + 1
            results.append({
                "regionId": rid,
                "pageNumber": cand.get("pageNumber"),
                "existingStatus": cand.get("reviewStatus"),
                "existingCategory": cand.get("adCategory"),
                "maskedOcrPreview": mask_contact_info(raw_text)[:300],
                "imageSent": False,
                "privacy": privacy_meta,
                "gemini": {
                    "classification": analysis.classification,
                    "is_recruitment": analysis.is_recruitment,
                    "job_title": mask_contact_info(analysis.job_title or "") or None,
                    "company_name": mask_contact_info(analysis.company_name or "") or None,
                    "location": analysis.location,
                    "requirements_summary": mask_contact_info(analysis.requirements_summary or "") or None,
                    "confidence": analysis.confidence,
                    "reason": mask_contact_info(analysis.reason),
                },
                "diagnostic": diag,
                "skipReason": None,
            })

        logger.info(
            "Gemini shadow summary (%s): attempted=%d succeeded=%d skipped=%d failed=%d",
            edition_date,
            analyzer.requests_attempted,
            analyzer.requests_succeeded,
            analyzer.requests_skipped,
            analyzer.requests_failed,
        )

        output_dir.mkdir(parents=True, exist_ok=True)
        out_path = output_dir / f"{edition_date}.json"
        out_path.write_text(
            json.dumps(
                {
                    "editionDate": edition_date,
                    "model": analyzer.model,
                    "requestsAttempted": analyzer.requests_attempted,
                    "requestsSucceeded": analyzer.requests_succeeded,
                    "requestsSkipped": analyzer.requests_skipped,
                    "requestsFailed": analyzer.requests_failed,
                    "maxRequests": analyzer.max_requests,
                    "shortlistedCount": len(shortlist),
                    "summary": counts,
                    "results": results,
                },
                indent=2,
                ensure_ascii=False,
            ) + "\n",
            encoding="utf-8",
        )
        if guard is not None:
            final_status = "failed" if (analyzer.requests_attempted > 0 and analyzer.requests_succeeded == 0) else "completed"
            guard.mark_finished(
                edition_date,
                status=final_status,
                requests_attempted=analyzer.requests_attempted,
                requests_succeeded=analyzer.requests_succeeded,
                persist=False,
            )
        return out_path
    except Exception:
        if guard is not None:
            guard.mark_finished(
                edition_date,
                status="failed",
                requests_attempted=analyzer.requests_attempted,
                requests_succeeded=analyzer.requests_succeeded,
                persist=False,
            )
        raise
