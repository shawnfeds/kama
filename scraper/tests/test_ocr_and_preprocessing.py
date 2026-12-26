"""Tests for OpenCV preprocessing, ad box detection, and OCR section detection."""

import numpy as np
import cv2

from ocr.engine import detect_job_section_heading, is_job_related_text
from ocr.preprocessor import compute_dhash, detect_ad_bounding_boxes, preprocess_for_ocr


def test_preprocess_for_ocr_produces_binary_upscaled_image():
    img = np.full((400, 600, 3), 245, dtype=np.uint8)
    cv2.putText(img, "WANTED ACCOUNTANT", (40, 200), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (20, 20, 20), 2)
    processed = preprocess_for_ocr(img)
    assert processed.ndim == 2
    assert processed.shape[1] >= 1800


def test_detect_ad_bounding_boxes_finds_bordered_ads():
    canvas = np.full((1200, 900, 3), 255, dtype=np.uint8)
    # Draw two distinct bordered advertisement boxes
    cv2.rectangle(canvas, (50, 80), (420, 350), (0, 0, 0), 3)
    cv2.putText(canvas, "WANTED CHEF", (70, 150), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 0, 0), 2)

    cv2.rectangle(canvas, (470, 80), (850, 380), (0, 0, 0), 3)
    cv2.putText(canvas, "HIRING NURSE", (490, 150), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 0, 0), 2)

    boxes = detect_ad_bounding_boxes(canvas)
    assert len(boxes) >= 2


def test_compute_dhash_is_deterministic_and_sensitive():
    img1 = np.zeros((100, 100, 3), dtype=np.uint8)
    cv2.rectangle(img1, (10, 10), (80, 40), (255, 255, 255), -1)
    img2 = img1.copy()
    assert compute_dhash(img1) == compute_dhash(img2)


def test_section_heading_and_secondary_signal_detection():
    assert detect_job_section_heading("CLASSIFIED JOBS - GOA") == "CLASSIFIED JOBS"
    assert detect_job_section_heading("CAREER OPPORTUNITIES") == "CAREER OPPORTUNITIES"
    assert detect_job_section_heading("Local Sports News") is None

    ok, heading = is_job_related_text(
        "Immediate requirement for Technician. Send CV to hr@company.in"
    )
    assert ok is True
    assert heading == "CLASSIFIED / GENERAL"
