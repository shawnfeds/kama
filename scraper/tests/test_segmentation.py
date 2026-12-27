"""Tests for dense multi-column newspaper segmentation."""

import cv2
import numpy as np

from ocr.segmenter import segment_newspaper_page


def test_segment_dense_multi_column_classifieds_separates_individual_ads():
    # Create a synthetic 2-column classified page with horizontal gaps & rules
    canvas = np.full((1000, 800, 3), 255, dtype=np.uint8)

    # Vertical column divider line in the middle
    cv2.line(canvas, (400, 20), (400, 980), (0, 0, 0), 2)

    # Left column: 2 distinct ads separated by a horizontal rule + whitespace
    cv2.putText(canvas, "WANTED ACCOUNTANT", (30, 80), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 0), 2)
    cv2.putText(canvas, "B.Com Panjim", (30, 102), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 2)
    cv2.putText(canvas, "Call 9822012345", (30, 124), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 2)
    cv2.line(canvas, (20, 180), (380, 180), (0, 0, 0), 2)
    cv2.putText(canvas, "2BHK FLAT WANTED", (30, 260), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 0), 2)
    cv2.putText(canvas, "Porvorim Goa", (30, 282), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 2)
    cv2.putText(canvas, "Call 9822111222", (30, 304), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 2)

    # Right column: 1 bordered display ad
    cv2.rectangle(canvas, (430, 50), (770, 240), (0, 0, 0), 3)
    cv2.putText(canvas, "WALK-IN INTERVIEW", (450, 120), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 0), 2)
    cv2.putText(canvas, "Driver Verna Goa", (450, 170), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 2)

    regions = segment_newspaper_page(canvas)
    assert len(regions) >= 3
    assert any(r.layout_type == "bordered_box" for r in regions)
    assert all(0.0 < r.detection_confidence <= 1.0 for r in regions)


def test_segment_separates_light_blue_dotted_column_divider():
    # Simulate 2026-12-26 layout: light-blue dotted vertical line between Col 1 (jobs) and Col 2 (vehicles)
    canvas = np.full((800, 600, 3), 255, dtype=np.uint8)
    for y in range(20, 780, 12):
        cv2.circle(canvas, (300, y), 2, (240, 175, 110), -1)  # BGR light blue

    for block_y in range(60, 700, 120):
        cv2.putText(canvas, "Sales Assistant", (20, block_y), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 0, 0), 2)
        cv2.putText(canvas, "Panjim 9822012345", (20, block_y + 22), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 0, 0), 2)
        cv2.putText(canvas, "Car For Sale", (330, block_y), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 0, 0), 2)
        cv2.putText(canvas, "Swift 2022 Model", (330, block_y + 22), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 0, 0), 2)

    regions = segment_newspaper_page(canvas)
    assert len(regions) >= 2
    # No region should span across x=300
    assert all(not (r.bbox[0] < 290 and (r.bbox[0] + r.bbox[2]) > 310) for r in regions)
