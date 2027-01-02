"""Shadow-mode Google Gemini advertisement analyzer (diagnostic only, never alters production)."""

from __future__ import annotations

import base64
import json
import logging
import re
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional

import cv2
import numpy as np
import requests

from config import DEFAULT_GEMINI_MODEL, GEMINI_MAX_RETRIES, GEMINI_TIMEOUT_SECONDS

logger = logging.getLogger("kama.gemini_shadow")

GEMINI_API_BASE = "https://generativelanguage.googleapis.com/v1beta/models"
VALID_CLASSIFICATIONS = {"job_vacancy", "non_job", "uncertain"}

_EMAIL_MASK_RE = re.compile(r"\b[a-zA-Z0-9._%+-]+\s*@\s*[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}\b")
_PHONE_MASK_RE = re.compile(
    r"(?:\+?\s*91[\s-]?)?(?:0832[\s-]?\d{6,7}|\b[6-9]\d{4}[\s-]?\d{5}\b|\b\d{8,13}\b)"
)
_BOOKING_ID_RE = re.compile(r"^20\d{8}$")


def mask_contact_info(text: str) -> str:
    """Redact email addresses and phone numbers before sending text to Gemini."""
    masked = _EMAIL_MASK_RE.sub("[EMAIL_REDACTED]", text or "")

    def _replace_phone(match: re.Match[str]) -> str:
        raw = match.group(0)
        digits = re.sub(r"\D", "", raw)
        # Preserve O Heraldo 10-digit booking IDs (2026xxxxxx) as non-contact metadata
        if _BOOKING_ID_RE.match(digits):
            return raw
        return "[PHONE_REDACTED]"

    return _PHONE_MASK_RE.sub(_replace_phone, masked)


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
    max_requests: int = 15,
) -> List[Dict[str, Any]]:
    """Prioritize review_required and conflicting/borderline candidates within request cap."""
    if max_requests <= 0:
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

    # Focus on review_required, conflicting/borderline confirmed, and job-like excluded items
    shortlisted = [
        c for c in eligible
        if c.get("reviewStatus") in {"review_required", "confirmed"}
        or any(w in (c.get("fullOcrText") or "").lower() for w in ("wanted", "required", "hiring", "vacancy"))
    ]
    shortlisted.sort(key=_priority)
    return shortlisted[:max_requests]


def _encode_crop_jpeg(crop: Optional[np.ndarray], max_dim: int = 1024) -> Optional[str]:
    if crop is None or crop.size == 0:
        return None
    h, w = crop.shape[:2]
    if max(h, w) > max_dim:
        scale = max_dim / float(max(h, w))
        crop = cv2.resize(crop, (max(1, int(w * scale)), max(1, int(h * scale))), interpolation=cv2.INTER_AREA)
    ok, buf = cv2.imencode(".jpg", crop, [int(cv2.IMWRITE_JPEG_QUALITY), 85])
    if not ok:
        return None
    return base64.b64encode(buf.tobytes()).decode("ascii")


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
    """Optional shadow-mode Gemini analyzer using the official REST API."""

    def __init__(
        self,
        api_key: Optional[str],
        model: str = DEFAULT_GEMINI_MODEL,
        max_requests: int = 15,
        timeout_seconds: int = GEMINI_TIMEOUT_SECONDS,
        max_retries: int = GEMINI_MAX_RETRIES,
        session: Optional[requests.Session] = None,
    ) -> None:
        self.api_key = (api_key or "").strip() or None
        self.model = (model or DEFAULT_GEMINI_MODEL).strip()
        self.max_requests = max(0, int(max_requests))
        self.timeout_seconds = timeout_seconds
        self.max_retries = max_retries
        self.session = session or requests.Session()
        self.requests_made = 0
        self.quota_exhausted = False

    @property
    def enabled(self) -> bool:
        return bool(self.api_key and self.max_requests > 0)

    def analyze_candidate(
        self,
        ocr_text: str,
        crop_image: Optional[np.ndarray] = None,
        section_heading: Optional[str] = None,
    ) -> tuple[Optional[GeminiAnalysis], Optional[str]]:
        """Analyze one masked advertisement crop + OCR text. Never raises."""
        if not self.enabled:
            return None, "disabled_or_missing_api_key"
        if self.quota_exhausted:
            return None, "quota_exhausted_skipped"
        if self.requests_made >= self.max_requests:
            return None, "max_requests_limit_reached"

        masked_text = mask_contact_info(ocr_text)
        prompt = (
            "You are analyzing a single Indian newspaper classified advertisement from Goa (O Heraldo).\n"
            "Classify whether this advertisement is genuinely recruiting for an open job vacancy.\n"
            "Rules:\n"
            "- Words like 'wanted', 'manager', 'driver', or 'required' do NOT automatically mean a job.\n"
            "- Rental/property/accommodation/vehicle-wanted notices (even mentioning a tenant's occupation like "
            "'Banker, manager' or 'transferable family') are 'non_job'.\n"
            "- Genuine hiring by a rental, property, or vehicle company IS 'job_vacancy'.\n"
            "- Return 'uncertain' if ambiguous or OCR is unreadable. Never invent missing details.\n"
            f"Section heading: {section_heading or 'Unknown'}\n"
            f"OCR text (contacts redacted):\n{masked_text}\n\n"
            "Return strictly JSON with keys: classification ('job_vacancy'|'non_job'|'uncertain'), "
            "is_recruitment (boolean|null), job_title (string|null), company_name (string|null), "
            "location (string|null), requirements_summary (string|null), confidence (0..1), reason (short string)."
        )

        parts: List[Dict[str, Any]] = [{"text": prompt}]
        encoded_img = _encode_crop_jpeg(crop_image)
        if encoded_img:
            parts.append({"inline_data": {"mime_type": "image/jpeg", "data": encoded_img}})

        payload = {
            "contents": [{"parts": parts}],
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

        last_err = "unknown_error"
        for attempt in range(self.max_retries + 1):
            self.requests_made += 1
            try:
                resp = self.session.post(
                    url,
                    headers=headers,
                    json=payload,
                    timeout=self.timeout_seconds,
                )
            except requests.Timeout:
                last_err = "timeout"
            except requests.RequestException as exc:
                last_err = f"request_error:{type(exc).__name__}"
            else:
                if resp.status_code == 429:
                    body_low = (resp.text or "").lower()
                    if "quota" in body_low or "resource_exhausted" in body_low:
                        self.quota_exhausted = True
                        return None, "quota_exhausted"
                    last_err = "rate_limited_429"
                elif resp.status_code >= 500:
                    last_err = f"server_error_{resp.status_code}"
                elif resp.status_code != 200:
                    return None, f"http_error_{resp.status_code}"
                else:
                    try:
                        body = resp.json()
                        cand_text = body["candidates"][0]["content"]["parts"][0]["text"]
                    except (ValueError, KeyError, IndexError, TypeError):
                        return None, "malformed_api_envelope"
                    parsed = _parse_gemini_json(cand_text)
                    if parsed is None:
                        return None, "invalid_structured_json"
                    return parsed, None

            if attempt < self.max_retries and self.requests_made < self.max_requests:
                time.sleep(min(2.0, 0.5 * (attempt + 1)))
            else:
                break

        return None, last_err


def run_shadow_analysis(
    candidates: List[Dict[str, Any]],
    crops_by_region_id: Dict[str, np.ndarray],
    analyzer: GeminiShadowAnalyzer,
    edition_date: str,
    output_dir: Path,
) -> Optional[Path]:
    """Run shadow-mode Gemini analysis on shortlisted candidates and save local diagnostic JSON."""
    if not analyzer.enabled:
        return None

    shortlist = select_shadow_candidates(candidates, max_requests=analyzer.max_requests)
    results: List[Dict[str, Any]] = []
    counts: Dict[str, int] = {
        "Agreement": 0,
        "Disagreement": 0,
        "Potentially useful signal": 0,
        "Inconclusive": 0,
        "errors": 0,
    }

    for cand in shortlist:
        rid = cand["regionId"]
        crop = crops_by_region_id.get(rid)
        raw_text = cand.get("fullOcrText") or cand.get("ocrPreview") or ""
        analysis, err = analyzer.analyze_candidate(
            ocr_text=raw_text,
            crop_image=crop,
            section_heading=cand.get("sectionHeading"),
        )
        if analysis is None:
            counts["errors"] += 1
            results.append({
                "regionId": rid,
                "pageNumber": cand.get("pageNumber"),
                "existingStatus": cand.get("reviewStatus"),
                "existingCategory": cand.get("adCategory"),
                "maskedOcrPreview": mask_contact_info(raw_text)[:300],
                "gemini": None,
                "diagnostic": "Error",
                "error": err,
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
            "gemini": analysis.to_dict(),
            "diagnostic": diag,
            "error": None,
        })

    output_dir.mkdir(parents=True, exist_ok=True)
    out_path = output_dir / f"{edition_date}.json"
    out_path.write_text(
        json.dumps(
            {
                "editionDate": edition_date,
                "model": analyzer.model,
                "requestsMade": analyzer.requests_made,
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
    return out_path
