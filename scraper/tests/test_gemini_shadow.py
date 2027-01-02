"""Mocked unit and integration tests for text-only Gemini shadow mode & execution guard (no live API calls)."""

from __future__ import annotations

import json
import re
from pathlib import Path
from unittest.mock import MagicMock

import cv2
import numpy as np
import requests

from ai.gemini_shadow import (
    GeminiExecutionGuard,
    GeminiShadowAnalyzer,
    compare_with_classifier,
    is_text_safe_for_gemini,
    mask_contact_info,
    run_shadow_analysis,
    select_shadow_candidates,
)
from config import DEFAULT_GEMINI_MODEL, HARD_MAX_GEMINI_REQUESTS, PipelineConfig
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


def test_contact_information_masking_and_unsafe_text_skip():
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
    assert "2026037479" in masked
    assert is_text_safe_for_gemini(masked) is True

    # Unsafe text containing residual '@' or unredacted digits must be skipped before any HTTP call
    assert is_text_safe_for_gemini("Contact foo @ bar") is False
    assert is_text_safe_for_gemini("Call 12345678") is False

    session = MagicMock()
    analyzer = GeminiShadowAnalyzer(api_key="test-key", session=session)
    res, err, meta = analyzer.analyze_candidate("", section_heading="WANTED")
    assert res is None
    assert err == "skipped_unsafe_or_empty_ocr_text"
    assert meta["imageSent"] is False
    session.post.assert_not_called()


def test_requests_are_text_only_and_no_image_ever_transmitted():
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
    analyzer = GeminiShadowAnalyzer(
        api_key="test-key",
        model=DEFAULT_GEMINI_MODEL,
        session=session,
    )
    # Pass a crop image explicitly and verify it is NEVER encoded or sent
    crop = np.full((80, 160, 3), 255, dtype=np.uint8)
    jan1_text = (
        "Urgently Wanted Rental Fiat, Bungalow, Room, for transferable family's, "
        "Banker, manager in Fatorda 8888083558"
    )
    res, err, meta = analyzer.analyze_candidate(
        jan1_text,
        crop_image=crop,
        section_heading="WANTED Ph: 9822000001",
    )
    assert err is None
    assert res is not None
    assert res.classification == "non_job"
    assert meta["imageSent"] is False

    call_kwargs = session.post.call_args.kwargs
    assert call_kwargs["headers"]["x-goog-api-key"] == "test-key"
    parts = call_kwargs["json"]["contents"][0]["parts"]
    assert len(parts) == 1
    assert "inline_data" not in parts[0]
    assert "text" in parts[0]
    assert "8888083558" not in parts[0]["text"]
    assert "9822000001" not in parts[0]["text"]
    assert "[PHONE_REDACTED]" in parts[0]["text"]


def test_zero_automatic_retries_on_timeout_and_quota_exhaustion():
    session = MagicMock()
    session.post.side_effect = requests.Timeout("timed out")
    analyzer = GeminiShadowAnalyzer(api_key="test-key", session=session)
    res, err, _ = analyzer.analyze_candidate("Wanted Clerk 9822123456", candidate_id="r1")
    assert res is None
    assert err == "timeout"
    assert session.post.call_count == 1  # Strictly 1 attempt, zero retries

    # Already-attempted candidate cannot be retried
    res_dup, err_dup, _ = analyzer.analyze_candidate("Wanted Clerk 9822123456", candidate_id="r1")
    assert res_dup is None
    assert err_dup == "duplicate_candidate_attempt_blocked"
    assert session.post.call_count == 1

    # HTTP 429 stops immediately without retrying remaining candidates
    session.post.side_effect = None
    session.post.return_value = _mock_response(429, text="RESOURCE_EXHAUSTED: quota exceeded")
    analyzer2 = GeminiShadowAnalyzer(api_key="test-key", session=session)
    res2, err2, _ = analyzer2.analyze_candidate("Wanted Clerk 9822123456", candidate_id="r2")
    assert res2 is None
    assert err2 == "rate_limited_or_quota_exhausted"
    assert analyzer2.quota_exhausted is True
    calls_before = session.post.call_count
    res3, err3, _ = analyzer2.analyze_candidate("Wanted Driver 9822123456", candidate_id="r3")
    assert res3 is None
    assert err3 == "quota_exhausted_skipped"
    assert session.post.call_count == calls_before


def test_hard_cap_10_requests_even_if_env_exceeds_10(monkeypatch, tmp_path: Path):
    monkeypatch.setenv("GEMINI_MAX_REQUESTS", "50")
    cfg = PipelineConfig()
    assert cfg.gemini_max_requests == HARD_MAX_GEMINI_REQUESTS == 10

    session = MagicMock()
    session.post.return_value = _mock_response(
        200,
        _gemini_envelope({"classification": "uncertain", "is_recruitment": None, "confidence": 0.4, "reason": "Ambiguous"}),
    )
    analyzer = GeminiShadowAnalyzer(api_key="test-key", max_requests=50, session=session)
    assert analyzer.max_requests == 10

    candidates = [
        {"regionId": f"r-{i:02d}", "pageNumber": 1, "reviewStatus": "review_required", "adCategory": "uncertain_review", "fullOcrText": f"Wanted Clerk {i} in Panjim"}
        for i in range(15)
    ]
    shortlist = select_shadow_candidates(candidates, max_requests=50)
    assert len(shortlist) == 10

    out_path = run_shadow_analysis(candidates, analyzer, "2027-01-02", tmp_path)
    assert out_path is not None
    assert session.post.call_count == 10
    report = json.loads(out_path.read_text(encoding="utf-8"))
    assert report["requestsAttempted"] == 10
    assert all(r["imageSent"] is False for r in report["results"])


def test_durable_execution_guard_blocks_duplicates_interrupted_failed_and_persist_failure(tmp_path: Path):
    state_path = tmp_path / "data" / "state" / "gemini_executions.json"

    # 1. If marker persistence fails, Gemini must NOT run
    guard_fail_persist = GeminiExecutionGuard(state_path=state_path, persist_fn=lambda _p, _d: False)
    session = MagicMock()
    analyzer = GeminiShadowAnalyzer(api_key="test-key", session=session)
    candidates = [{"regionId": "r1", "pageNumber": 1, "reviewStatus": "review_required", "adCategory": "uncertain_review", "fullOcrText": "Wanted Clerk"}]
    out = run_shadow_analysis(candidates, analyzer, "2027-01-02", tmp_path / "out", guard=guard_fail_persist)
    assert out is None
    session.post.assert_not_called()

    # 2. Interrupted execution ('started' left on disk) remains blocked
    guard_ok = GeminiExecutionGuard(state_path=state_path, persist_fn=lambda _p, _d: True)
    acquired_again, reason = guard_ok.try_acquire("2027-01-02", DEFAULT_GEMINI_MODEL)
    assert acquired_again is False
    assert reason == "blocked_existing_status_started"

    # 3. Failed execution cannot be automatically retried
    guard_ok.mark_finished("2027-01-02", "failed", requests_attempted=1, requests_succeeded=0)
    acquired_failed, reason_failed = guard_ok.try_acquire("2027-01-02", DEFAULT_GEMINI_MODEL)
    assert acquired_failed is False
    assert reason_failed == "blocked_existing_status_failed"

    # 4. Completed execution blocks duplicate edition runs
    guard_ok.mark_finished("2027-01-03", "completed", requests_attempted=2, requests_succeeded=2)
    acquired_completed, reason_completed = guard_ok.try_acquire("2027-01-03", DEFAULT_GEMINI_MODEL)
    assert acquired_completed is False
    assert reason_completed == "blocked_existing_status_completed"


def test_workflow_schedule_and_manual_dispatch_defaults():
    wf_text = Path(".github/workflows/daily-update.yml").read_text(encoding="utf-8")
    crons = re.findall(r'-\s*cron:\s*"([^"]+)"', wf_text)
    assert crons == ["0 3 * * *"]
    assert "run_gemini_shadow:" in wf_text
    assert "default: false" in wf_text
    assert "gemini-3.5-flash-lite" in wf_text
    assert "github.event_name == 'schedule'" in wf_text


def test_shadow_mode_cannot_alter_production_pipeline_with_force_and_errors(tmp_path: Path, monkeypatch):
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

    # 1. Missing API key -> normal processing succeeds
    data_no_ai = tmp_path / "data_no_ai"
    rc1 = run_pipeline(
        data_dir=data_no_ai,
        target_date="2027-01-02",
        local_images_dir=pages_dir,
        config=PipelineConfig(gemini_api_key=None),
    )
    assert rc1 == 0

    # 2. Gemini enabled with API failure -> production publishing unaffected
    monkeypatch.setattr(requests.Session, "post", MagicMock(side_effect=requests.Timeout("timeout")))
    data_with_ai = tmp_path / "data_with_ai"
    shadow_dir = tmp_path / "shadow_out"
    guard = GeminiExecutionGuard(
        state_path=data_with_ai / "state" / "gemini_executions.json",
        persist_fn=lambda _p, _d: True,
    )
    rc2 = run_pipeline(
        data_dir=data_with_ai,
        target_date="2027-01-02",
        force=True,
        local_images_dir=pages_dir,
        config=PipelineConfig(gemini_api_key="test-key", gemini_model=DEFAULT_GEMINI_MODEL, gemini_max_requests=10),
        shadow_output_dir=shadow_dir,
        run_gemini_shadow=True,
        gemini_guard=guard,
    )
    assert rc2 == 0

    feed1 = json.loads((data_no_ai / "latest.json").read_text(encoding="utf-8"))
    feed2 = json.loads((data_with_ai / "latest.json").read_text(encoding="utf-8"))
    assert feed1["jobs"] == feed2["jobs"]
    assert feed1["advertisements"] == feed2["advertisements"]
    assert feed1["metrics"] == feed2["metrics"]

    # 3. Subsequent run with force=True cannot bypass the guard for 2027-01-02
    mock_post_2 = MagicMock()
    monkeypatch.setattr(requests.Session, "post", mock_post_2)
    rc3 = run_pipeline(
        data_dir=data_with_ai,
        target_date="2027-01-02",
        force=True,
        local_images_dir=pages_dir,
        config=PipelineConfig(gemini_api_key="test-key", gemini_model=DEFAULT_GEMINI_MODEL, gemini_max_requests=10),
        shadow_output_dir=shadow_dir,
        run_gemini_shadow=True,
        gemini_guard=guard,
    )
    assert rc3 == 0
    mock_post_2.assert_not_called()
