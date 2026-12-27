"""Tesseract OCR engine, section heading detection, and confidence scoring."""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from typing import List, Optional, Tuple

import cv2
import numpy as np
import pytesseract

from config import (
    JOB_SECTION_KEYWORDS,
    PipelineConfig,
    SECONDARY_JOB_SIGNALS,
)
from ocr.preprocessor import preprocess_for_ocr, preprocess_otsu_for_ocr, resize_for_ocr

logger = logging.getLogger(__name__)


@dataclass
class OcrResult:
    """Text and normalized confidence score [0.0, 1.0] from Tesseract."""

    text: str
    confidence: float
    word_count: int


class TesseractOcrEngine:
    """Runs Tesseract OCR with newspaper-tuned preprocessing and confidence calculation."""

    def __init__(self, config: Optional[PipelineConfig] = None) -> None:
        self.config = config or PipelineConfig()
        if self.config.tesseract_cmd:
            pytesseract.pytesseract.tesseract_cmd = self.config.tesseract_cmd

    def ocr_image(self, image: np.ndarray, psm: int = 6, preprocess: bool = True) -> OcrResult:
        """Run confidence-based multi-pass Tesseract OCR and return best text + mean confidence."""
        if not preprocess:
            return self._run_tesseract(image, psm=psm)

        best = self._run_tesseract(preprocess_for_ocr(image), psm=psm)
        if best.confidence >= 0.78 and best.word_count >= 6:
            return best

        # Second pass with Otsu thresholding (often cleaner on thin serifs in digital ePapers)
        otsu_res = self._run_tesseract(preprocess_otsu_for_ocr(image), psm=psm)
        if self._is_better_ocr(otsu_res, best):
            best = otsu_res

        if best.confidence < 0.72:
            # Third pass on clean upscaled grayscale
            upscaled = resize_for_ocr(image)
            gray = cv2.cvtColor(upscaled, cv2.COLOR_BGR2GRAY) if len(upscaled.shape) == 3 else upscaled
            gray_res = self._run_tesseract(gray, psm=psm)
            if self._is_better_ocr(gray_res, best):
                best = gray_res

        return best

    @staticmethod
    def _is_better_ocr(candidate: OcrResult, current: OcrResult) -> bool:
        if candidate.word_count == 0:
            return False
        if current.word_count == 0:
            return True
        if candidate.word_count >= current.word_count * 0.75:
            return candidate.confidence > current.confidence
        return False

    def _run_tesseract(self, target: np.ndarray, psm: int) -> OcrResult:
        tess_config = f"--oem 3 --psm {psm}"

        data = pytesseract.image_to_data(
            target,
            lang="eng",
            config=tess_config,
            output_type=pytesseract.Output.DICT,
        )

        words: List[str] = []
        confidences: List[float] = []
        n_items = len(data.get("text", []))
        lines_by_block: dict[Tuple[int, int, int], List[str]] = {}

        for i in range(n_items):
            word = (data["text"][i] or "").strip()
            raw_conf = data["conf"][i]
            try:
                conf = float(raw_conf)
            except (TypeError, ValueError):
                conf = -1.0

            if word:
                key = (
                    int(data.get("block_num", [0])[i]),
                    int(data.get("par_num", [0])[i]),
                    int(data.get("line_num", [0])[i]),
                )
                lines_by_block.setdefault(key, []).append(word)
                words.append(word)
                if conf >= 0:
                    confidences.append(conf / 100.0)

        reconstructed_lines = [" ".join(lines_by_block[k]) for k in sorted(lines_by_block.keys())]
        text = "\n".join(reconstructed_lines).strip()
        mean_conf = sum(confidences) / len(confidences) if confidences else 0.0
        return OcrResult(
            text=text,
            confidence=max(0.0, min(1.0, mean_conf)),
            word_count=len(words),
        )


def detect_job_section_heading(text: str) -> Optional[str]:
    """Return the matched job section heading if text contains a recognized job section title."""
    lowered = re.sub(r"\s+", " ", text.lower())
    for keyword in JOB_SECTION_KEYWORDS:
        pattern = r"\b" + re.escape(keyword) + r"\b"
        if re.search(pattern, lowered):
            return keyword.upper()
    return None


def is_job_related_text(text: str) -> Tuple[bool, Optional[str]]:
    """Determine if text belongs to a job section or contains job advertisement signals."""
    heading = detect_job_section_heading(text)
    if heading:
        return True, heading

    lowered = re.sub(r"\s+", " ", text.lower())
    signal_hits = sum(1 for sig in SECONDARY_JOB_SIGNALS if sig in lowered)
    if signal_hits >= 2:
        return True, "CLASSIFIED / GENERAL"

    # Also detect standalone job ad cues with contact details
    has_contact = bool(re.search(r"(@|\b\d{10}\b|\b0832\b)", lowered))
    if signal_hits >= 1 and has_contact:
        return True, "CLASSIFIED / GENERAL"

    return False, None
