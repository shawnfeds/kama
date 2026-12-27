"""Tests for the offline historical evaluation runner and ground-truth metrics."""

import json
from pathlib import Path
from unittest.mock import MagicMock

import cv2
import numpy as np

from evaluation.historical_runner import compute_metrics_from_worksheet, run_historical_evaluation
from ocr.engine import OcrResult, TesseractOcrEngine


def _make_sample_page(path: Path) -> None:
    canvas = np.full((900, 700, 3), 255, dtype=np.uint8)
    cv2.rectangle(canvas, (30, 40), (320, 260), (0, 0, 0), 3)
    cv2.putText(canvas, "WANTED ACCOUNTANT", (45, 110), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 0, 0), 2)
    cv2.rectangle(canvas, (360, 40), (660, 260), (0, 0, 0), 3)
    cv2.putText(canvas, "2BHK FLAT FOR RENT", (375, 110), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 0, 0), 2)
    cv2.imwrite(str(path), canvas)


def test_historical_runner_processes_multiple_fixtures_and_handles_region_ocr_failure(tmp_path: Path):
    fixtures = tmp_path / "fixtures"
    fixtures.mkdir()
    _make_sample_page(fixtures / "2026-12-24.jpg")
    _make_sample_page(fixtures / "2026-12-25.jpg")
    out_dir = tmp_path / "eval_out"

    engine = MagicMock(spec=TesseractOcrEngine)
    calls = {"n": 0}

    def fake_ocr(image, psm=6, preprocess=True):
        if psm == 3:
            return OcrResult(text="WANTED", confidence=0.90, word_count=1)
        calls["n"] += 1
        if calls["n"] == 2:
            raise RuntimeError("Simulated Tesseract failure")
        if calls["n"] % 2 == 1:
            return OcrResult(
                text="Wanted Accountant in Panjim. B.Com with Tally. Call 9822012345",
                confidence=0.91,
                word_count=10,
            )
        return OcrResult(
            text="2BHK Flat for Rent in Porvorim. Call 9822111222",
            confidence=0.88,
            word_count=9,
        )

    engine.ocr_image.side_effect = fake_ocr

    report = run_historical_evaluation(fixtures, out_dir, ocr_engine=engine)
    assert report["summary"]["pagesProcessed"] == 2
    assert report["summary"]["ocrErrors"] == 1
    assert report["summary"]["confirmedJobs"] >= 1
    assert report["groundTruthMetrics"]["status"] == "NOT AVAILABLE"
    assert (out_dir / "historical-evaluation.json").exists()
    assert (out_dir / "historical-evaluation.md").exists()

    ws = json.loads((out_dir / "ground-truth-worksheet.json").read_text(encoding="utf-8"))
    # Ground-truth labels must remain null (never auto-filled from classifier predictions)
    assert len(ws["candidates"]) == report["summary"]["regionsDetected"]
    assert all(c["human_label"] is None for c in ws["candidates"])


def test_historical_runner_handles_missing_or_empty_fixtures_dir(tmp_path: Path):
    missing = tmp_path / "does_not_exist"
    out_dir = tmp_path / "out_missing"
    engine = MagicMock(spec=TesseractOcrEngine)

    report = run_historical_evaluation(missing, out_dir, ocr_engine=engine)
    assert report["summary"]["pagesProcessed"] == 0
    assert report["summary"]["regionsDetected"] == 0
    assert report["groundTruthMetrics"]["status"] == "NOT AVAILABLE"


def test_compute_metrics_from_worksheet_excludes_ambiguous_and_unlabelled():
    candidates = [
        {"regionId": "r1", "reviewStatus": "confirmed"},
        {"regionId": "r2", "reviewStatus": "confirmed"},
        {"regionId": "r3", "reviewStatus": "excluded"},
        {"regionId": "r4", "reviewStatus": "review_required"},
        {"regionId": "r5", "reviewStatus": "excluded"},
        {"regionId": "r6", "reviewStatus": "confirmed"},
    ]
    worksheet = [
        {"regionId": "r1", "human_label": "genuine_job"},   # TP
        {"regionId": "r2", "human_label": "non_job"},       # FP
        {"regionId": "r3", "human_label": "genuine_job"},   # FN
        {"regionId": "r4", "human_label": "non_job"},       # TN
        {"regionId": "r5", "human_label": "ambiguous"},     # Excluded
        {"regionId": "r6", "human_label": None},            # Unlabelled -> Excluded
    ]
    m = compute_metrics_from_worksheet(candidates, worksheet)
    assert m["status"] == "AVAILABLE"
    assert m["truePositives"] == 1
    assert m["falsePositives"] == 1
    assert m["falseNegatives"] == 1
    assert m["trueNegatives"] == 1
    assert m["excludedAmbiguousOrUnlabelled"] == 2
    assert m["precision"] == 0.5
    assert m["recall"] == 0.5
    assert m["f1Score"] == 0.5
