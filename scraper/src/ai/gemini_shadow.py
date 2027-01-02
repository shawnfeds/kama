"""Shadow-mode Google Gemini advertisement analyzer (diagnostic only, never alters production)."""

from __future__ import annotations

import base64
import json
import logging
import re
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

import cv2
import numpy as np
import pytesseract
import requests

from config import DEFAULT_GEMINI_MODEL, GEMINI_MAX_RETRIES, GEMINI_TIMEOUT_SECONDS
from ocr.preprocessor import resize_for_ocr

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


@dataclass(frozen=True)
class OcrWordBox:
    """Single OCR word token and its bounding box in crop-image pixel coordinates."""

    text: str
    x: int
    y: int
    w: int
    h: int


@dataclass
class ImageRedactionResult:
    """Outcome of attempting to redact contact regions from an ad crop."""

    redacted_image: Optional[np.ndarray]
    image_redacted: bool
    redacted_regions_count: int
    text_only_fallback: bool
    reason: Optional[str] = None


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


def _has_contact_signals(text: str) -> bool:
    """Return True if text appears to contain a phone number or email address."""
    if not text:
        return False
    if "@" in text or _COMPACT_EMAIL_RE.search(text):
        return True
    for m in _PHONE_MASK_RE.finditer(text):
        digits = re.sub(r"\D", "", m.group(0))
        if len(digits) >= 7 and not _BOOKING_ID_RE.match(digits):
            return True
    return False


def extract_ocr_word_boxes(image: np.ndarray) -> List[OcrWordBox]:
    """Extract word bounding boxes in original crop coordinates using Tesseract."""
    if image is None or image.size == 0:
        return []
    orig_h, orig_w = image.shape[:2]
    upscaled = resize_for_ocr(image)
    up_h, up_w = upscaled.shape[:2]
    scale_x = up_w / float(max(1, orig_w))
    scale_y = up_h / float(max(1, orig_h))

    gray = cv2.cvtColor(upscaled, cv2.COLOR_BGR2GRAY) if len(upscaled.shape) == 3 else upscaled
    data = pytesseract.image_to_data(
        gray,
        lang="eng",
        config="--oem 3 --psm 6",
        output_type=pytesseract.Output.DICT,
    )
    boxes: List[OcrWordBox] = []
    texts = data.get("text", [])
    for i, raw_tok in enumerate(texts):
        tok = (raw_tok or "").strip()
        if not tok:
            continue
        x = int(round(int(data["left"][i]) / scale_x))
        y = int(round(int(data["top"][i]) / scale_y))
        w = int(round(int(data["width"][i]) / scale_x))
        h = int(round(int(data["height"][i]) / scale_y))
        if w > 0 and h > 0:
            boxes.append(OcrWordBox(text=tok, x=x, y=y, w=w, h=h))
    return boxes


def _is_valid_box(box: OcrWordBox, img_w: int, img_h: int) -> bool:
    return (
        box.w > 0
        and box.h > 0
        and box.x >= 0
        and box.y >= 0
        and box.x < img_w
        and box.y < img_h
    )


def _find_contact_box_indices(word_boxes: List[OcrWordBox]) -> set[int]:
    """Identify indices of word boxes that contain or form part of phone/email contacts."""
    hit_indices: set[int] = set()
    n = len(word_boxes)

    # 1. Single-token checks
    for i, wb in enumerate(word_boxes):
        tok = wb.text.strip()
        digits = re.sub(r"\D", "", tok)
        if "@" in tok or _COMPACT_EMAIL_RE.search(tok):
            hit_indices.add(i)
            continue
        if len(digits) >= 7 and not _BOOKING_ID_RE.match(digits):
            hit_indices.add(i)
            continue
        if re.match(r"^(?:\+91|0091|0832)$", re.sub(r"[\s\-()]", "", tok)):
            hit_indices.add(i)

    # 2. Multi-token / cross-line sliding window (handles split phones & spaced emails)
    max_window = 8
    for start in range(n):
        joined_space = ""
        joined_compact = ""
        for end in range(start, min(n, start + max_window)):
            tok = word_boxes[end].text.strip()
            joined_space = f"{joined_space} {tok}".strip()
            joined_compact += tok
            if end == start:
                continue

            if _COMPACT_EMAIL_RE.search(joined_compact):
                # Only treat multi-token span as a split/spaced email if tokens look like email fragments (not unrelated prose)
                if all(
                    len(word_boxes[k].text.strip()) <= 2
                    or "@" in word_boxes[k].text
                    or "." in word_boxes[k].text
                    for k in range(start, end + 1)
                ):
                    hit_indices.update(range(start, end + 1))
                continue

            digits_compact = re.sub(r"\D", "", joined_compact)
            # Only treat as a split phone span if tokens in the span are primarily numeric/phone punctuation
            non_phone_alpha = re.findall(r"[A-Za-z]{3,}", joined_space)
            if (
                not non_phone_alpha
                and 7 <= len(digits_compact) <= 14
                and not _BOOKING_ID_RE.match(digits_compact)
                and _PHONE_MASK_RE.search(joined_space)
            ):
                hit_indices.update(range(start, end + 1))

    return hit_indices


def prepare_redacted_image(
    crop_image: Optional[np.ndarray],
    ocr_text: str,
    word_box_fn: Optional[Callable[[np.ndarray], List[OcrWordBox]]] = None,
) -> ImageRedactionResult:
    """Create a redacted copy of crop_image for Gemini, or fail closed to text-only."""
    if crop_image is None or crop_image.size == 0:
        return ImageRedactionResult(
            redacted_image=None,
            image_redacted=False,
            redacted_regions_count=0,
            text_only_fallback=False,
            reason=None,
        )

    img_h, img_w = crop_image.shape[:2]
    extractor = word_box_fn or extract_ocr_word_boxes
    try:
        word_boxes = extractor(crop_image)
    except Exception:
        return ImageRedactionResult(
            redacted_image=None,
            image_redacted=False,
            redacted_regions_count=0,
            text_only_fallback=True,
            reason="ocr_word_box_extraction_failed_text_only_fallback",
        )

    if not word_boxes:
        return ImageRedactionResult(
            redacted_image=None,
            image_redacted=False,
            redacted_regions_count=0,
            text_only_fallback=True,
            reason="no_ocr_word_boxes_text_only_fallback",
        )

    contact_indices = _find_contact_box_indices(word_boxes)
    if _has_contact_signals(ocr_text) and not contact_indices:
        # Fail closed: text has contacts but we could not locate them in image boxes
        return ImageRedactionResult(
            redacted_image=None,
            image_redacted=False,
            redacted_regions_count=0,
            text_only_fallback=True,
            reason="contact_detected_but_boxes_not_located_text_only_fallback",
        )

    for idx in contact_indices:
        if not _is_valid_box(word_boxes[idx], img_w, img_h):
            return ImageRedactionResult(
                redacted_image=None,
                image_redacted=False,
                redacted_regions_count=0,
                text_only_fallback=True,
                reason="invalid_contact_bounding_box_text_only_fallback",
            )

    # Always draw on a separate copy; never mutate crop_image
    redacted = crop_image.copy()
    fill_color: Any = (0, 0, 0) if len(redacted.shape) == 3 else 0
    for idx in sorted(contact_indices):
        wb = word_boxes[idx]
        pad_x = max(8, int(wb.w * 0.15))
        pad_y = max(6, int(wb.h * 0.25))
        x1 = max(0, wb.x - pad_x)
        y1 = max(0, wb.y - pad_y)
        x2 = min(img_w, wb.x + wb.w + pad_x)
        y2 = min(img_h, wb.y + wb.h + pad_y)
        cv2.rectangle(redacted, (x1, y1), (x2, y2), fill_color, thickness=-1)

    return ImageRedactionResult(
        redacted_image=redacted,
        image_redacted=True,
        redacted_regions_count=len(contact_indices),
        text_only_fallback=False,
        reason=None,
    )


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
        word_box_fn: Optional[Callable[[np.ndarray], List[OcrWordBox]]] = None,
    ) -> None:
        self.api_key = (api_key or "").strip() or None
        self.model = (model or DEFAULT_GEMINI_MODEL).strip()
        self.max_requests = max(0, int(max_requests))
        self.timeout_seconds = timeout_seconds
        self.max_retries = max_retries
        self.session = session or requests.Session()
        self.word_box_fn = word_box_fn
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
    ) -> tuple[Optional[GeminiAnalysis], Optional[str], Dict[str, Any]]:
        """Analyze one masked/redacted advertisement. Never raises and never sends unredacted images."""
        privacy_meta: Dict[str, Any] = {
            "imageRedacted": False,
            "redactedRegionsCount": 0,
            "imageSent": False,
            "textOnlyFallback": False,
            "fallbackReason": None,
        }
        if not self.enabled:
            return None, "disabled_or_missing_api_key", privacy_meta
        if self.quota_exhausted:
            return None, "quota_exhausted_skipped", privacy_meta
        if self.requests_made >= self.max_requests:
            return None, "max_requests_limit_reached", privacy_meta

        masked_text = mask_contact_info(ocr_text)
        masked_heading = mask_contact_info(section_heading or "") or "Unknown"

        redaction = prepare_redacted_image(crop_image, ocr_text, word_box_fn=self.word_box_fn)
        privacy_meta["imageRedacted"] = redaction.image_redacted
        privacy_meta["redactedRegionsCount"] = redaction.redacted_regions_count
        privacy_meta["textOnlyFallback"] = redaction.text_only_fallback
        privacy_meta["fallbackReason"] = redaction.reason

        if not masked_text.strip() and redaction.redacted_image is None:
            return None, "skipped_no_safe_text_or_redacted_image", privacy_meta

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

        parts: List[Dict[str, Any]] = [{"text": prompt}]
        if redaction.redacted_image is not None:
            encoded_img = _encode_crop_jpeg(redaction.redacted_image)
            if encoded_img:
                parts.append({"inline_data": {"mime_type": "image/jpeg", "data": encoded_img}})
                privacy_meta["imageSent"] = True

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
                        return None, "quota_exhausted", privacy_meta
                    last_err = "rate_limited_429"
                elif resp.status_code >= 500:
                    last_err = f"server_error_{resp.status_code}"
                elif resp.status_code != 200:
                    return None, f"http_error_{resp.status_code}", privacy_meta
                else:
                    try:
                        body = resp.json()
                        cand_text = body["candidates"][0]["content"]["parts"][0]["text"]
                    except (ValueError, KeyError, IndexError, TypeError):
                        return None, "malformed_api_envelope", privacy_meta
                    parsed = _parse_gemini_json(cand_text)
                    if parsed is None:
                        return None, "invalid_structured_json", privacy_meta
                    return parsed, None, privacy_meta

            if attempt < self.max_retries and self.requests_made < self.max_requests:
                time.sleep(min(2.0, 0.5 * (attempt + 1)))
            else:
                break

        return None, last_err, privacy_meta


def run_shadow_analysis(
    candidates: List[Dict[str, Any]],
    crops_by_region_id: Dict[str, np.ndarray],
    analyzer: GeminiShadowAnalyzer,
    edition_date: str,
    output_dir: Path,
) -> Optional[Path]:
    """Run shadow-mode Gemini analysis on shortlisted candidates and save non-sensitive diagnostics."""
    if not analyzer.enabled:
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

    for cand in shortlist:
        rid = cand["regionId"]
        crop = crops_by_region_id.get(rid)
        raw_text = cand.get("fullOcrText") or cand.get("ocrPreview") or ""
        analysis, err, privacy_meta = analyzer.analyze_candidate(
            ocr_text=raw_text,
            crop_image=crop,
            section_heading=cand.get("sectionHeading"),
        )
        if analysis is None:
            counts["skippedOrErrors"] += 1
            results.append({
                "regionId": rid,
                "pageNumber": cand.get("pageNumber"),
                "existingStatus": cand.get("reviewStatus"),
                "existingCategory": cand.get("adCategory"),
                "maskedOcrPreview": mask_contact_info(raw_text)[:300],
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
