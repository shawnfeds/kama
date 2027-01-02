"""Mocked unit and integration tests for Gemini AI shadow mode & image privacy (no live API calls)."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import MagicMock

import cv2
import numpy as np
import requests

from ai.gemini_shadow import (
    GeminiShadowAnalyzer,
    OcrWordBox,
    compare_with_classifier,
    mask_contact_info,
    prepare_redacted_image,
    run_shadow_analysis,
    select_shadow_candidates,
)
from config import PipelineConfig
from main import run_pipeline
from ocr.engine import OcrResult


def _mock_response(status_code: int = 200, json_body: dict | None = None, text: str = "") -> MagicMock:
    resp = MagicMock()
    resp.status_code = status_code
    resp.text = text
    if json_body is not None:
        resp.json.return_value = json_body
    else:
        resp.json.side_effect = ValueError("No JSON")
    return resp


def _gemini_envelope(payload_obj: dict | str) -> dict:
    text = payload_obj if isinstance(payload_obj, str) else json.dumps(payload_obj)
    return {"candidates": [{"content": {"parts": [{"text": text}]}}]}


def test_missing_api_key_skips_cleanly():
    session = MagicMock()
    analyzer = GeminiShadowAnalyzer(api_key=None, session=session)
    assert analyzer.enabled is False
    res, err, meta = analyzer.analyze_candidate("Wanted Accountant in Panjim 9822123456")
    assert res is None
    assert err == "disabled_or_missing_api_key"
    assert meta["imageSent"] is False
    session.post.assert_not_called()


def test_contact_information_masking():
    raw = (
        "Wanted Accountant in Panjim. Call +91 98221-23456 or 0832-2412345. "
        "Email cv to hr.team@goahotels.in or c l a s s i c @ g m a i l . c o m. Ref: 2026037479"
    )
    masked = mask_contact_info(raw)
    assert "98221" not in masked
    assert "2412345" not in masked
    assert "hr.team@goahotels.in" not in masked
    assert "g m a i l" not in masked
    assert "[PHONE_REDACTED]" in masked
    assert "[EMAIL_REDACTED]" in masked
    # Booking ID is preserved as non-contact metadata when not preceded by contact cue
    assert "2026037479" in masked


def test_image_redaction_mobile_landline_email_split_and_original_preserved():
    # White synthetic crop with dark synthetic text/contact regions
    original = np.full((220, 400, 3), 255, dtype=np.uint8)
    # Paint dark pixels inside each contact region to verify original stays intact while copy is redacted
    cv2.rectangle(original, (20, 20), (180, 45), (50, 50, 50), -1)    # "Wanted"
    cv2.rectangle(original, (20, 60), (190, 85), (50, 50, 50), -1)    # "+91 98221 23456" split across 3 tokens
    cv2.rectangle(original, (20, 100), (190, 125), (50, 50, 50), -1)  # "0832-2412345" landline
    cv2.rectangle(original, (20, 140), (260, 165), (50, 50, 50), -1)  # "hr@goaresorts.in" email
    original_snapshot = original.copy()

    boxes = [
        OcrWordBox("Wanted", 20, 20, 70, 22),
        OcrWordBox("Accountant", 100, 20, 80, 22),
        OcrWordBox("+91", 20, 60, 35, 22),
        OcrWordBox("98221", 60, 60, 55, 22),
        OcrWordBox("23456", 120, 60, 55, 22),
        OcrWordBox("0832-2412345", 20, 100, 140, 22),
        OcrWordBox("hr@goaresorts.in", 20, 140, 200, 22),
    ]
    res = prepare_redacted_image(
        original,
        "Wanted Accountant +91 98221 23456 0832-2412345 hr@goaresorts.in",
        word_box_fn=lambda _: boxes,
    )

    assert res.image_redacted is True
    assert res.text_only_fallback is False
    assert res.redacted_regions_count == 5  # +91, 98221, 23456, 0832-2412345, hr@goaresorts.in
    assert res.redacted_image is not None

    # Original image must be completely unmodified
    assert np.array_equal(original, original_snapshot)

    # Redacted copy must have solid black (0,0,0) over all contact boxes + padding
    assert np.all(res.redacted_image[60:82, 20:175] == 0)
    assert np.all(res.redacted_image[100:122, 20:160] == 0)
    assert np.all(res.redacted_image[140:162, 20:220] == 0)
    # Non-contact region ("Wanted") remains unredacted (50,50,50)
    assert np.all(res.redacted_image[25:40, 25:80] == 50)


def test_fail_closed_text_only_fallback_on_missing_or_invalid_boxes():
    crop = np.full((120, 300, 3), 255, dtype=np.uint8)

    # 1. Empty boxes -> never send original image
    r1 = prepare_redacted_image(crop, "Wanted Clerk 9822123456", word_box_fn=lambda _: [])
    assert r1.redacted_image is None
    assert r1.image_redacted is False
    assert r1.text_only_fallback is True
    assert r1.reason == "no_ocr_word_boxes_text_only_fallback"

    # 2. OCR word-box extraction raises -> never send original image
    def _boom(_):
        raise RuntimeError("tesseract error")

    r2 = prepare_redacted_image(crop, "Wanted Clerk 9822123456", word_box_fn=_boom)
    assert r2.redacted_image is None
    assert r2.text_only_fallback is True
    assert r2.reason == "ocr_word_box_extraction_failed_text_only_fallback"

    # 3. Contact exists in ocr_text but boxes failed to locate it -> never send original image
    r3 = prepare_redacted_image(
        crop,
        "Wanted Clerk Call 9822123456",
        word_box_fn=lambda _: [OcrWordBox("Wanted", 10, 10, 50, 20)],
    )
    assert r3.redacted_image is None
    assert r3.text_only_fallback is True
    assert r3.reason == "contact_detected_but_boxes_not_located_text_only_fallback"

    # 4. Out-of-bounds / invalid contact bounding box -> never send original image
    r4 = prepare_redacted_image(
        crop,
        "Wanted Clerk 9822123456",
        word_box_fn=lambda _: [OcrWordBox("9822123456", 999, 999, 50, 20)],
    )
    assert r4.redacted_image is None
    assert r4.text_only_fallback is True
    assert r4.reason == "invalid_contact_bounding_box_text_only_fallback"


def test_successful_structured_response_with_redacted_image_and_text_only_fallback():
    session = MagicMock()
    session.post.return_value = _mock_response(
        200,
        _gemini_envelope({
            "classification": "non_job",
            "is_recruitment": False,
            "job_title": None,
            "company_name": None,
            "location": "Fatorda, Goa",
            "requirements_summary": None,
            "confidence": 0.96,
            "reason": "Rental accommodation wanted for transferable banker/manager family.",
        }),
    )
    boxes = [
        OcrWordBox("Urgently", 10, 10, 60, 20),
        OcrWordBox("8888083558", 10, 40, 90, 20),
    ]
    analyzer = GeminiShadowAnalyzer(
        api_key="test-key",
        model="gemini-3-flash-preview",
        session=session,
        word_box_fn=lambda _: boxes,
    )
    crop = np.full((80, 160, 3), 255, dtype=np.uint8)
    jan1_text = (
        "Urgently Wanted Rental Fiat, Bungalow, Room, for transferable family's, "
        "Banker, manager in Fatorda 8888083558"
    )
    res, err, meta = analyzer.analyze_candidate(jan1_text, crop_image=crop, section_heading="WANTED")
    assert err is None
    assert res is not None
    assert res.classification == "non_job"
    assert meta["imageRedacted"] is True
    assert meta["redactedRegionsCount"] == 1
    assert meta["imageSent"] is True
    assert meta["textOnlyFallback"] is False

    # Verify phone number was redacted in prompt and image was attached
    call_kwargs = session.post.call_args.kwargs
    assert call_kwargs["headers"]["x-goog-api-key"] == "test-key"
    sent_prompt = call_kwargs["json"]["contents"][0]["parts"][0]["text"]
    assert "8888083558" not in sent_prompt
    assert "[PHONE_REDACTED]" in sent_prompt
    assert len(call_kwargs["json"]["contents"][0]["parts"]) == 2

    # Now verify that when redaction fails, NO image is attached (text-only fallback)
    analyzer_fallback = GeminiShadowAnalyzer(
        api_key="test-key",
        model="gemini-3-flash-preview",
        session=session,
        word_box_fn=lambda _: [],
    )
    res2, err2, meta2 = analyzer_fallback.analyze_candidate(jan1_text, crop_image=crop, section_heading="WANTED")
    assert err2 is None
    assert res2 is not None
    assert meta2["imageRedacted"] is False
    assert meta2["imageSent"] is False
    assert meta2["textOnlyFallback"] is True
    call_kwargs2 = session.post.call_args.kwargs
    assert len(call_kwargs2["json"]["contents"][0]["parts"]) == 1  # text-only, NO image


def test_invalid_json_and_unexpected_classification_handled_gracefully():
    session = MagicMock()
    session.post.return_value = _mock_response(200, _gemini_envelope("not valid json {"))
    analyzer = GeminiShadowAnalyzer(api_key="test-key", max_retries=0, session=session)
    res, err, _ = analyzer.analyze_candidate("Wanted Driver 9822123456")
    assert res is None
    assert err == "invalid_structured_json"

    session.post.return_value = _mock_response(
        200,
        _gemini_envelope({"classification": "advertisement_maybe", "confidence": 0.8, "reason": "bad"}),
    )
    res2, err2, _ = analyzer.analyze_candidate("Wanted Driver 9822123456")
    assert res2 is None
    assert err2 == "invalid_structured_json"


def test_timeout_rate_limit_and_quota_exhaustion():
    session = MagicMock()
    session.post.side_effect = requests.Timeout("timed out")
    analyzer = GeminiShadowAnalyzer(api_key="test-key", max_retries=1, session=session)
    res, err, _ = analyzer.analyze_candidate("Wanted Clerk 9822123456")
    assert res is None
    assert err == "timeout"

    session.post.side_effect = None
    session.post.return_value = _mock_response(429, text="RESOURCE_EXHAUSTED: quota exceeded")
    analyzer2 = GeminiShadowAnalyzer(api_key="test-key", max_retries=2, session=session)
    res2, err2, _ = analyzer2.analyze_candidate("Wanted Clerk 9822123456")
    assert res2 is None
    assert err2 == "quota_exhausted"
    assert analyzer2.quota_exhausted is True

    calls_before = session.post.call_count
    res3, err3, _ = analyzer2.analyze_candidate("Wanted Driver 9822123456")
    assert res3 is None
    assert err3 == "quota_exhausted_skipped"
    assert session.post.call_count == calls_before


def test_request_limit_enforcement_and_prioritization():
    candidates = [
        {"regionId": "r-conf", "reviewStatus": "confirmed", "publicationEligible": True, "classificationConfidence": 0.95, "fullOcrText": "Wanted Accountant"},
        {"regionId": "r-dup", "reviewStatus": "confirmed", "isDuplicate": True, "fullOcrText": "Wanted Accountant"},
        {"regionId": "r-rev-amb", "reviewStatus": "review_required", "ambiguousOverlap": True, "classificationConfidence": 0.45, "fullOcrText": "Wanted Manager"},
        {"regionId": "r-rev", "reviewStatus": "review_required", "classificationConfidence": 0.50, "fullOcrText": "Wanted Clerk"},
    ]
    shortlist = select_shadow_candidates(candidates, max_requests=2)
    assert [c["regionId"] for c in shortlist] == ["r-rev-amb", "r-rev"]

    session = MagicMock()
    session.post.return_value = _mock_response(
        200,
        _gemini_envelope({"classification": "uncertain", "is_recruitment": None, "confidence": 0.4, "reason": "Ambiguous"}),
    )
    analyzer = GeminiShadowAnalyzer(api_key="test-key", max_requests=2, session=session)
    assert analyzer.analyze_candidate("Ad 1")[0] is not None
    assert analyzer.analyze_candidate("Ad 2")[0] is not None
    res3, err3, _ = analyzer.analyze_candidate("Ad 3")
    assert res3 is None
    assert err3 == "max_requests_limit_reached"
    assert session.post.call_count == 2


def test_diagnostic_comparison_matrix_and_regression_scenarios(tmp_path: Path):
    assert compare_with_classifier("confirmed", "job_vacancy") == "Agreement"
    assert compare_with_classifier("confirmed", "non_job") == "Disagreement"
    assert compare_with_classifier("excluded", "job_vacancy") == "Disagreement"
    assert compare_with_classifier("excluded", "non_job") == "Agreement"
    assert compare_with_classifier("review_required", "job_vacancy") == "Potentially useful signal"
    assert compare_with_classifier("review_required", "non_job") == "Potentially useful signal"
    assert compare_with_classifier("confirmed", "uncertain") == "Inconclusive"

    session = MagicMock()
    session.post.side_effect = [
        _mock_response(200, _gemini_envelope({"classification": "uncertain", "is_recruitment": None, "confidence": 0.40, "reason": "Insufficient context"})),
        _mock_response(200, _gemini_envelope({"classification": "job_vacancy", "is_recruitment": True, "job_title": "Office Manager", "confidence": 0.92, "reason": "Car rental company hiring manager"})),
        _mock_response(200, _gemini_envelope({"classification": "non_job", "is_recruitment": False, "confidence": 0.95, "reason": "Rental housing notice"})),
    ]
    analyzer = GeminiShadowAnalyzer(api_key="test-key", max_requests=5, session=session)
    candidates = [
        {"regionId": "r-jan1", "pageNumber": 4, "reviewStatus": "excluded", "adCategory": "property_advertisement", "fullOcrText": "Urgently Wanted Rental Fiat, Bungalow, Room, for transferable family's, Banker, manager 8888083558"},
        {"regionId": "r-rental-job", "pageNumber": 4, "reviewStatus": "confirmed", "adCategory": "job_vacancy", "publicationEligible": True, "classificationConfidence": 0.80, "fullOcrText": "Office Manager required at a car rental company in Panjim. Call 9822123456"},
        {"regionId": "r-amb", "pageNumber": 5, "reviewStatus": "review_required", "adCategory": "uncertain_review", "classificationConfidence": 0.45, "fullOcrText": "Urgently required contact 9822123456"},
    ]
    out_file = run_shadow_analysis(candidates, {}, analyzer, "2027-01-01", tmp_path)
    assert out_file is not None and out_file.exists()
    raw_json = out_file.read_text(encoding="utf-8")
    report = json.loads(raw_json)
    assert report["summary"]["Agreement"] == 2
    assert report["summary"]["Inconclusive"] == 1
    assert "8888083558" not in raw_json
    assert "9822123456" not in raw_json
    assert "privacy" in report["results"][0]


def test_shadow_mode_cannot_alter_production_pipeline_output(tmp_path: Path, monkeypatch):
    pages_dir = tmp_path / "pages"
    pages_dir.mkdir()
    img = np.full((800, 600, 3), 255, dtype=np.uint8)
    cv2.rectangle(img, (40, 40), (540, 300), (0, 0, 0), 2)
    cv2.imwrite(str(pages_dir / "page_001.jpg"), img)

    class OcrStub:
        def __init__(self, config=None):
            pass

        def ocr_image(self, image, psm=6, preprocess=True):
            if psm == 3:
                return OcrResult(text="SITUATIONS VACANT", confidence=0.92, word_count=2)
            return OcrResult(
                text="Wanted Accountant in Panjim. Call 9822123456.",
                confidence=0.90,
                word_count=7,
            )

    monkeypatch.setattr("main.TesseractOcrEngine", OcrStub)
    monkeypatch.setattr(
        "ai.gemini_shadow.extract_ocr_word_boxes",
        lambda _img: [OcrWordBox("Wanted", 10, 10, 50, 20), OcrWordBox("9822123456", 10, 40, 90, 20)],
    )

    data_no_ai = tmp_path / "data_no_ai"
    rc1 = run_pipeline(
        data_dir=data_no_ai,
        target_date="2027-01-02",
        local_images_dir=pages_dir,
        config=PipelineConfig(gemini_api_key=None),
    )
    assert rc1 == 0

    mock_post = MagicMock(
        return_value=_mock_response(
            200,
            _gemini_envelope({"classification": "non_job", "is_recruitment": False, "confidence": 0.99, "reason": "Opposite"}),
        )
    )
    monkeypatch.setattr(requests.Session, "post", mock_post)

    data_with_ai = tmp_path / "data_with_ai"
    shadow_dir = tmp_path / "shadow_out"
    rc2 = run_pipeline(
        data_dir=data_with_ai,
        target_date="2027-01-02",
        local_images_dir=pages_dir,
        config=PipelineConfig(gemini_api_key="test-key", gemini_model="gemini-3-flash-preview", gemini_max_requests=5),
        shadow_output_dir=shadow_dir,
    )
    assert rc2 == 0

    feed1 = json.loads((data_no_ai / "latest.json").read_text(encoding="utf-8"))
    feed2 = json.loads((data_with_ai / "latest.json").read_text(encoding="utf-8"))
    assert feed1["jobs"] == feed2["jobs"]
    assert feed1["advertisements"] == feed2["advertisements"]
    assert feed1["metrics"] == feed2["metrics"]

    shadow_file = shadow_dir / "2027-01-02.json"
    assert shadow_file.exists()
    shadow_data = json.loads(shadow_file.read_text(encoding="utf-8"))
    assert shadow_data["summary"]["Disagreement"] == 1
    assert shadow_data["results"][0]["privacy"]["imageRedacted"] is True
    assert shadow_data["results"][0]["privacy"]["redactedRegionsCount"] == 1
