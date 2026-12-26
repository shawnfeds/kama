"""OpenCV & Pillow image preprocessing and advertisement boundary detection."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import List, Tuple

import cv2
import numpy as np
from PIL import Image


def load_image(image_path: Path) -> np.ndarray:
    """Load an image from disk as BGR numpy array."""
    img = cv2.imread(str(image_path))
    if img is None:
        raise ValueError(f"Unable to read image: {image_path}")
    return img


def resize_for_ocr(image: np.ndarray, min_width: int = 1800) -> np.ndarray:
    """Upscale low-resolution newspaper crops so Tesseract reads small classified text cleanly."""
    h, w = image.shape[:2]
    if w >= min_width:
        return image
    scale = min_width / float(max(w, 1))
    new_size = (int(w * scale), int(h * scale))
    return cv2.resize(image, new_size, interpolation=cv2.INTER_CUBIC)


def deskew_image(gray: np.ndarray) -> np.ndarray:
    """Estimate and correct slight page/scan skew using minAreaRect on foreground pixels."""
    coords = np.column_stack(np.where(gray < 200))
    if len(coords) < 100:
        return gray
    rect = cv2.minAreaRect(coords)
    angle = rect[-1]
    if angle < -45:
        angle = -(90 + angle)
    else:
        angle = -angle
    # Only correct small realistic scan skews (-10 to +10 degrees)
    if abs(angle) < 0.3 or abs(angle) > 10.0:
        return gray
    h, w = gray.shape[:2]
    center = (w // 2, h // 2)
    matrix = cv2.getRotationMatrix2D(center, angle, 1.0)
    return cv2.warpAffine(
        gray, matrix, (w, h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE
    )


def preprocess_for_ocr(image: np.ndarray, deskew: bool = True) -> np.ndarray:
    """Apply resizing, grayscale, CLAHE contrast enhancement, denoising, deskew, and thresholding."""
    upscaled = resize_for_ocr(image)
    if len(upscaled.shape) == 3:
        gray = cv2.cvtColor(upscaled, cv2.COLOR_BGR2GRAY)
    else:
        gray = upscaled.copy()

    # Contrast Limited Adaptive Histogram Equalization
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    enhanced = clahe.apply(gray)

    # Gentle noise reduction preserving crisp character edges
    denoised = cv2.bilateralFilter(enhanced, d=5, sigmaColor=50, sigmaSpace=50)

    if deskew:
        denoised = deskew_image(denoised)

    # Adaptive thresholding handles uneven newspaper lighting/scans
    thresh = cv2.adaptiveThreshold(
        denoised,
        255,
        cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
        cv2.THRESH_BINARY,
        31,
        11,
    )
    return thresh


def detect_ad_bounding_boxes(
    image: np.ndarray,
    min_width_ratio: float = 0.08,
    min_height_ratio: float = 0.03,
    max_area_ratio: float = 0.85,
) -> List[Tuple[int, int, int, int]]:
    """Detect rectangular/columnar advertisement regions using morphological dilation & contours."""
    h, w = image.shape[:2]
    page_area = float(h * w)
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY) if len(image.shape) == 3 else image

    # Edge detection + morphological closing to find bordered boxes & text blocks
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

    # Sort top-to-bottom, left-to-right
    boxes.sort(key=lambda b: (b[1] // max(1, h // 12), b[0]))
    return _merge_overlapping_boxes(boxes)


def _merge_overlapping_boxes(
    boxes: List[Tuple[int, int, int, int]], iou_threshold: float = 0.35
) -> List[Tuple[int, int, int, int]]:
    """Suppress heavily overlapping boxes while keeping distinct ad blocks."""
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


def crop_and_save_ad(
    image: np.ndarray,
    bbox: Tuple[int, int, int, int],
    crop_path: Path,
    thumb_path: Path | None = None,
    padding: int = 8,
) -> str:
    """Crop an ad bounding box, save crop + optional thumbnail, and return a perceptual dHash."""
    h, w = image.shape[:2]
    x, y, bw, bh = bbox
    x1 = max(0, x - padding)
    y1 = max(0, y - padding)
    x2 = min(w, x + bw + padding)
    y2 = min(h, y + bh + padding)
    crop = image[y1:y2, x1:x2]

    crop_path.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(crop_path), crop)

    if thumb_path is not None:
        thumb_path.parent.mkdir(parents=True, exist_ok=True)
        pil_img = Image.fromarray(cv2.cvtColor(crop, cv2.COLOR_BGR2RGB))
        pil_img.thumbnail((320, 320))
        pil_img.save(str(thumb_path), format="JPEG", quality=82)

    return compute_dhash(crop)


def compute_dhash(image: np.ndarray, hash_size: int = 8) -> str:
    """Compute a 64-bit difference hash (dHash) for image similarity comparison."""
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY) if len(image.shape) == 3 else image
    resized = cv2.resize(gray, (hash_size + 1, hash_size), interpolation=cv2.INTER_AREA)
    diff = resized[:, 1:] > resized[:, :-1]
    bits = "".join("1" if val else "0" for val in diff.flatten())
    return f"{int(bits, 2):016x}"
