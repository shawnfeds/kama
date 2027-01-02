"""Mocked unit and integration tests for Gemini AI shadow mode (no live API calls)."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import MagicMock

import cv2
import numpy as np
import requests

from ai.gemini_shadow import (
    GeminiShadowAnalyzer,
    compare_with_classifier,
    mask_contact_info,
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
    res, err = analyzer.analyze_candidate("Wanted Accountant in Panjim 9822123456")
    assert res is None
    assert err == "disabled_or_missing_api_key"
    session.post.assert_not_called()


def test_contact_information_masking():
    raw = (
        "Wanted Accountant in Panjim. Call +91 98221-23456 or 0832-2412345. "
        "Email cv to hr.team@goahotels.in. Ref: 2026037479"
    )
    masked = mask_contact_info(raw)
    assert "98221" not in masked
    assert "2412345" not in masked
    assert "hr.team@goahotels.in" not in masked
    assert "[PHONE_REDACTED]" in masked
    assert "[EMAIL_REDACTED]" in masked
    # Booking ID is preserved as non-contact metadata
    assert "2026037479" in masked


def test_successful_structured_response_and_image_crop():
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
    analyzer = GeminiShadowAnalyzer(api_key="test-key", model="gemini-3-flash-preview", session=session)
    crop = np.full((80, 160, 3), 255, dtype=np.uint8)
    jan1_text = (
        "Urgently Wanted Rental Fiat, Bungalow, Room, for transferable family's, "
        "Banker, manager in Fatorda 8888083558"
    )
    res, err = analyzer.analyze_candidate(jan1_text, crop_image=crop, section_heading="WANTED")
    assert err is None
    assert res is not None
    assert res.classification == "non_job"
    assert res.is_recruitment is False
    assert res.confidence == 0.96

    # Verify phone number was redacted in the request payload and key sent via header
    call_kwargs = session.post.call_args.kwargs
    assert call_kwargs["headers"]["x-goog-api-key"] == "test-key"
    sent_prompt = call_kwargs["json"]["contents"][0]["parts"][0]["text"]
    assert "8888083558" not in sent_prompt
    assert "[PHONE_REDACTED]" in sent_prompt
    assert len(call_kwargs["json"]["contents"][0]["parts"]) == 2  # text + inline_data image


def test_invalid_json_and_unexpected_classification_handled_gracefully():
    session = MagicMock()
    session.post.return_value = _mock_response(200, _gemini_envelope("not valid json {"))
    analyzer = GeminiShadowAnalyzer(api_key="test-key", max_retries=0, session=session)
    res, err = analyzer.analyze_candidate("Wanted Driver 9822123456")
    assert res is None
    assert err == "invalid_structured_json"

    session.post.return_value = _mock_response(
        200,
        _gemini_envelope({"classification": "advertisement_maybe", "confidence": 0.8, "reason": "bad"}),
    )
    res2, err2 = analyzer.analyze_candidate("Wanted Driver 9822123456")
    assert res2 is None
    assert err2 == "invalid_structured_json"


def test_timeout_rate_limit_and_quota_exhaustion():
    session = MagicMock()
    session.post.side_effect = requests.Timeout("timed out")
    analyzer = GeminiShadowAnalyzer(api_key="test-key", max_retries=1, session=session)
    res, err = analyzer.analyze_candidate("Wanted Clerk 9822123456")
    assert res is None
    assert err == "timeout"

    # Rate limit then quota exhaustion stops further calls
    session.post.side_effect = None
    session.post.return_value = _mock_response(429, text="RESOURCE_EXHAUSTED: quota exceeded")
    analyzer2 = GeminiShadowAnalyzer(api_key="test-key", max_retries=2, session=session)
    res2, err2 = analyzer2.analyze_candidate("Wanted Clerk 9822123456")
    assert res2 is None
    assert err2 == "quota_exhausted"
    assert analyzer2.quota_exhausted is True

    # Subsequent call is skipped without hitting API
    calls_before = session.post.call_count
    res3, err3 = analyzer2.analyze_candidate("Wanted Driver 9822123456")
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
    res3, err3 = analyzer.analyze_candidate("Ad 3")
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
        # Priority order: 1. review_required (r-amb), 2. confirmed <0.85 (r-rental-job), 3. excluded job-like (r-jan1)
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
    report = json.loads(out_file.read_text(encoding="utf-8"))
    assert report["summary"]["Agreement"] == 2
    assert report["summary"]["Inconclusive"] == 1
    assert "8888083558" not in out_file.read_text(encoding="utf-8")
    assert "9822123456" not in out_file.read_text(encoding="utf-8")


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

    # 1. Run without Gemini
    data_no_ai = tmp_path / "data_no_ai"
    rc1 = run_pipeline(
        data_dir=data_no_ai,
        target_date="2027-01-02",
        local_images_dir=pages_dir,
        config=PipelineConfig(gemini_api_key=None),
    )
    assert rc1 == 0

    # 2. Run with Gemini returning OPPOSITE classification ("non_job")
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

    # Production feeds must be identical (ignoring generatedAt/firstSeenDate timestamps)
    feed1 = json.loads((data_no_ai / "latest.json").read_text(encoding="utf-8"))
    feed2 = json.loads((data_with_ai / "latest.json").read_text(encoding="utf-8"))
    assert feed1["jobs"] == feed2["jobs"]
    assert feed1["advertisements"] == feed2["advertisements"]
    assert feed1["metrics"] == feed2["metrics"]

    # Shadow diagnostic recorded the Disagreement separately
    shadow_file = shadow_dir / "2027-01-02.json"
    assert shadow_file.exists()
    shadow_data = json.loads(shadow_file.read_text(encoding="utf-8"))
    assert shadow_data["summary"]["Disagreement"] == 1
