"""Multi-column newspaper layout analysis and individual advertisement segmentation."""

from __future__ import annotations

from dataclasses import dataclass
from typing import List, Tuple

import cv2
import numpy as np


@dataclass(frozen=True)
class SegmentedRegion:
    """Represents a candidate advertisement region detected on a newspaper page."""

    bbox: Tuple[int, int, int, int]  # (x, y, width, height)
    detection_confidence: float
    layout_type: str  # "bordered_box", "column_split", "full_page_fallback"


def segment_newspaper_page(
    image: np.ndarray,
    min_width_ratio: float = 0.08,
    min_height_ratio: float = 0.025,
    max_area_ratio: float = 0.45,
) -> List[SegmentedRegion]:
    """Detect individual advertisement regions using borders, column gutters, and horizontal gaps."""
    h, w = image.shape[:2]
    page_area = float(max(1, h * w))
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY) if len(image.shape) == 3 else image

    # 1. Detect bordered rectangular advertisements; subdivide wide multi-column bordered blocks
    bordered_boxes = _detect_bordered_boxes(gray, w, h, page_area, min_width_ratio, min_height_ratio, max_area_ratio)
    _, binary = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    min_ad_w = max(40, int(w * min_width_ratio))
    min_ad_h = max(24, int(h * min_height_ratio))

    regions: List[SegmentedRegion] = []
    for bx, by, bw, bh in bordered_boxes:
        if bw > w * 0.18 and bh > h * 0.18:
            sub_img = image[by : by + bh, bx : bx + bw]
            sub_bin = binary[by : by + bh, bx : bx + bw]
            sub_cols = _detect_column_ranges(sub_img, sub_bin, bw, bh, min_rule_ratio=0.35)
            if len(sub_cols) > 1:
                added_sub = False
                for sx1, sx2 in sub_cols:
                    scw = sx2 - sx1
                    if scw < min_ad_w:
                        continue
                    sub_y_segs = _split_column_horizontally(sub_bin[:, sx1:sx2], scw, bh, min_ad_h)
                    for sy1, sy2 in sub_y_segs:
                        regions.append(
                            SegmentedRegion(
                                bbox=(bx + sx1, by + sy1, scw, sy2 - sy1),
                                detection_confidence=0.86,
                                layout_type="column_split",
                            )
                        )
                        added_sub = True
                if added_sub:
                    continue
        regions.append(
            SegmentedRegion(bbox=(bx, by, bw, bh), detection_confidence=0.90, layout_type="bordered_box")
        )

    # 2. Detect vertical column boundaries (using both colour and grayscale) and split by horizontal rules
    col_ranges = _detect_column_ranges(image, binary, w, h)

    for col_x1, col_x2 in col_ranges:
        col_w = col_x2 - col_x1
        if col_w < min_ad_w:
            continue
        col_bin = binary[:, col_x1:col_x2]
        y_segments = _split_column_horizontally(col_bin, col_w, h, min_ad_h)
        for y1, y2 in y_segments:
            bh = y2 - y1
            if (col_w * bh) / page_area > max_area_ratio:
                continue

            # If a horizontal band spans multiple columns (e.g., classifieds below a 2-col news block),
            # re-run colour/whitespace column detection locally on that band regardless of band height.
            if col_w > w * 0.16:
                sub_img = image[y1:y2, col_x1:col_x2]
                sub_bin = binary[y1:y2, col_x1:col_x2]
                sub_cols = _detect_column_ranges(sub_img, sub_bin, col_w, bh, min_rule_ratio=0.40)
                if len(sub_cols) > 1:
                    for sx1, sx2 in sub_cols:
                        scw = sx2 - sx1
                        if scw < min_ad_w:
                            continue
                        sub_y_segs = _split_column_horizontally(sub_bin[:, sx1:sx2], scw, bh, min_ad_h)
                        for sy1, sy2 in sub_y_segs:
                            cand = (col_x1 + sx1, y1 + sy1, scw, sy2 - sy1)
                            if not _overlaps_any(cand, [r.bbox for r in regions], threshold=0.55):
                                regions.append(
                                    SegmentedRegion(
                                        bbox=cand,
                                        detection_confidence=0.84,
                                        layout_type="column_split",
                                    )
                                )
                    continue

            cand = (col_x1, y1, col_w, bh)
            if not _overlaps_any(cand, [r.bbox for r in regions], threshold=0.55):
                regions.append(
                    SegmentedRegion(
                        bbox=cand,
                        detection_confidence=0.82,
                        layout_type="column_split",
                    )
                )

    regions.sort(key=lambda r: (r.bbox[0] // max(1, w // 8), r.bbox[1]))
    return regions


def _detect_bordered_boxes(
    gray: np.ndarray,
    w: int,
    h: int,
    page_area: float,
    min_width_ratio: float,
    min_height_ratio: float,
    max_area_ratio: float,
) -> List[Tuple[int, int, int, int]]:
    blurred = cv2.GaussianBlur(gray, (5, 5), 0)
    edges = cv2.Canny(blurred, 50, 150)
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (15, 10))
    closed = cv2.morphologyEx(edges, cv2.MORPH_CLOSE, kernel)

    contours, _ = cv2.findContours(closed, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    boxes: List[Tuple[int, int, int, int]] = []
    for cnt in contours:
        x, y, bw, bh = cv2.boundingRect(cnt)
        area_ratio = (bw * bh) / page_area
        if (
            bw >= w * min_width_ratio
            and bh >= h * min_height_ratio
            and area_ratio <= max_area_ratio
        ):
            boxes.append((x, y, bw, bh))

    boxes.sort(key=lambda b: (b[1] // max(1, h // 12), b[0]))
    return _merge_overlapping_boxes(boxes)


def _detect_column_ranges(
    image: np.ndarray,
    binary: np.ndarray,
    w: int,
    h: int,
    min_rule_ratio: float = 0.55,
) -> List[Tuple[int, int]]:
    """Find vertical column gutters (whitespace or solid/dotted/coloured vertical rule lines)."""
    col_ink = np.sum(binary > 0, axis=0) / float(max(1, h))

    # Build a colour-aware foreground mask so light-blue/coloured dotted separators are preserved
    if len(image.shape) == 3:
        min_ch = np.min(image, axis=2)
        max_ch = np.max(image, axis=2)
        chroma = (max_ch - min_ch) > 28
        fg_mask = np.where((binary > 0) | chroma, 255, 0).astype(np.uint8)
    else:
        fg_mask = binary

    # Dilate vertically so dotted/dashed coloured or gray separators become continuous vertical rules
    vk = cv2.getStructuringElement(cv2.MORPH_RECT, (1, 23))
    v_dilated = cv2.dilate(fg_mask, vk)
    vrule_ink = np.sum(v_dilated > 0, axis=0) / float(max(1, h))

    is_gutter = col_ink < 0.015
    raw_vrule = vrule_ink > min_rule_ratio

    # Only treat thin vertical runs (<= 10px wide) as separator rules so text columns are never skipped
    is_vrule = np.zeros(w, dtype=bool)
    x = 0
    while x < w:
        if raw_vrule[x]:
            end_x = x
            while end_x < w and raw_vrule[end_x]:
                end_x += 1
            if (end_x - x) <= 10:
                is_vrule[x:end_x] = True
            x = end_x
        else:
            x += 1

    split_mask = is_gutter | is_vrule
    min_gutter_width = max(4, int(w * 0.005))

    ranges: List[Tuple[int, int]] = []
    in_content = False
    start_x = 0
    gutter_run = 0

    for x in range(w):
        if split_mask[x]:
            gutter_run += 1
            if in_content and gutter_run >= min_gutter_width:
                end_x = x - gutter_run + 1
                if end_x > start_x:
                    ranges.append((start_x, end_x))
                in_content = False
        else:
            if not in_content:
                start_x = x
                in_content = True
            gutter_run = 0

    if in_content and w > start_x:
        ranges.append((start_x, w))

    return ranges if ranges else [(0, w)]


def _split_column_horizontally(
    col_bin: np.ndarray,
    col_w: int,
    h: int,
    min_ad_h: int,
) -> List[Tuple[int, int]]:
    """Split a column vertically into individual ads using horizontal rules and whitespace gaps."""
    row_ink = np.sum(col_bin > 0, axis=1) / float(max(1, col_w))
    is_blank = row_ink < 0.012

    # Detect thin horizontal separator rules via morphological opening
    rule_w = max(20, int(col_w * 0.38))
    hk = cv2.getStructuringElement(cv2.MORPH_RECT, (rule_w, 1))
    hlines = cv2.morphologyEx(col_bin, cv2.MORPH_OPEN, hk)
    is_hrule = (np.sum(hlines > 0, axis=1) > (col_w * 0.30)) | (row_ink > 0.72)

    min_gap_h = max(12, int(h * 0.004))
    raw_blocks: List[Tuple[int, int]] = []
    in_block = False
    start_y = 0
    gap_run = 0

    for y in range(h):
        if is_hrule[y]:
            if in_block and y > start_y:
                raw_blocks.append((start_y, y))
                in_block = False
            gap_run = 0
        elif is_blank[y]:
            gap_run += 1
            if in_block and gap_run >= min_gap_h:
                end_y = y - gap_run + 1
                if end_y > start_y:
                    raw_blocks.append((start_y, end_y))
                in_block = False
        else:
            if not in_block:
                start_y = y
                in_block = True
            gap_run = 0

    if in_block and h > start_y:
        raw_blocks.append((start_y, h))

    # Merge tiny header-like fragments into the block immediately below if close
    merged: List[Tuple[int, int]] = []
    i = 0
    while i < len(raw_blocks):
        y1, y2 = raw_blocks[i]
        if (y2 - y1) < min_ad_h and i + 1 < len(raw_blocks):
            next_y1, next_y2 = raw_blocks[i + 1]
            if (next_y1 - y2) <= min_gap_h * 3:
                merged.append((y1, next_y2))
                i += 2
                continue
        if (y2 - y1) >= min_ad_h:
            merged.append((y1, y2))
        i += 1

    return merged


def _overlaps_any(
    box: Tuple[int, int, int, int],
    others: List[Tuple[int, int, int, int]],
    threshold: float = 0.55,
) -> bool:
    x1, y1, w1, h1 = box
    area1 = max(1, w1 * h1)
    for x2, y2, w2, h2 in others:
        ix1 = max(x1, x2)
        iy1 = max(y1, y2)
        ix2 = min(x1 + w1, x2 + w2)
        iy2 = min(y1 + h1, y2 + h2)
        if ix2 > ix1 and iy2 > iy1:
            inter = (ix2 - ix1) * (iy2 - iy1)
            if (inter / area1) >= threshold:
                return True
    return False


def _merge_overlapping_boxes(
    boxes: List[Tuple[int, int, int, int]], iou_threshold: float = 0.35
) -> List[Tuple[int, int, int, int]]:
    if not boxes:
        return []
    kept: List[Tuple[int, int, int, int]] = []
    for box in boxes:
        x1, y1, w1, h1 = box
        merged = False
        for i, (x2, y2, w2, h2) in enumerate(kept):
            ix1 = max(x1, x2)
            iy1 = max(y1, y2)
            ix2 = min(x1 + w1, x2 + w2)
            iy2 = min(y1 + h1, y2 + h2)
            if ix2 > ix1 and iy2 > iy1:
                inter = (ix2 - ix1) * (iy2 - iy1)
                min_area = min(w1 * h1, w2 * h2)
                if min_area > 0 and (inter / min_area) >= iou_threshold:
                    nx1 = min(x1, x2)
                    ny1 = min(y1, y2)
                    nx2 = max(x1 + w1, x2 + w2)
                    ny2 = max(y1 + h1, y2 + h2)
                    kept[i] = (nx1, ny1, nx2 - nx1, ny2 - ny1)
                    merged = True
                    break
        if not merged:
            kept.append(box)
    return kept
