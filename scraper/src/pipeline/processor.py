"""Shared newspaper page processing pipeline for production and evaluation parity."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np

from classification.classifier import classify_advertisement
from config import PipelineConfig
from deduplication.region_dedup import deduplicate_same_page_regions, split_multi_ad_text
from extraction.parser import (
    clean_ocr_text,
    extract_emails,
    extract_jobs_from_ad,
    extract_phones,
    is_reliable_title,
    validate_contacts,
)
from models import AdBlock, JobVacancy
from ocr.engine import TesseractOcrEngine, detect_job_section_heading
from ocr.preprocessor import compute_dhash, crop_and_save_ad
from ocr.segmenter import segment_newspaper_page

MAX_OCR_PREVIEW_CHARS = 500


@dataclass
class PageProcessResult:
    """Unified output for a single processed newspaper page."""

    candidates: List[Dict[str, Any]] = field(default_factory=list)
    duplicate_pairs: List[Dict[str, Any]] = field(default_factory=list)
    ads: List[AdBlock] = field(default_factory=list)
    jobs: List[JobVacancy] = field(default_factory=list)
    ocr_errors: List[str] = field(default_factory=list)
    original_detected_regions: int = 0
    additional_split_regions: int = 0
    excluded_non_jobs: int = 0
    duplicates_suppressed: int = 0
    review_required: int = 0
    confirmed_ads: int = 0
    publishable_jobs: int = 0
    ambiguous_overlaps: int = 0


def process_page_regions(
    img: np.ndarray,
    page_number: int,
    source_url: str,
    publication_date: str,
    source_image_name: str,
    region_id_prefix: str,
    ocr_engine: TesseractOcrEngine,
    config: Optional[PipelineConfig] = None,
    crops_dir: Optional[Path] = None,
    save_crops: bool = False,
) -> PageProcessResult:
    """Run segmentation, multi-ad splitting, same-page deduplication, classification, and extraction."""
    cfg = config or PipelineConfig()
    result = PageProcessResult()

    try:
        page_ocr = ocr_engine.ocr_image(img, psm=3, preprocess=True)
        page_heading = detect_job_section_heading(page_ocr.text)
    except Exception as exc:
        page_heading = None
        result.ocr_errors.append(f"{source_image_name} full-page OCR failed: {exc}")

    regions = segment_newspaper_page(img)
    if not regions:
        return result

    raw_page_items: List[Dict[str, Any]] = []
    for reg_idx, region in enumerate(regions, start=1):
        x, y, bw, bh = region.bbox
        crop = img[y : y + bh, x : x + bw]
        base_region_id = f"{region_id_prefix}-r{reg_idx:03d}"

        try:
            box_ocr = ocr_engine.ocr_image(crop, psm=6, preprocess=True)
        except Exception as exc:
            err_msg = f"{base_region_id}: OCR failed ({exc})"
            result.ocr_errors.append(err_msg)
            result.candidates.append({
                "regionId": base_region_id,
                "parentRegionId": base_region_id,
                "childRegionId": None,
                "isSplitChild": False,
                "bboxSource": "physical",
                "splitStatus": "ocr_error",
                "sourceImage": source_image_name,
                "editionDate": publication_date,
                "pageNumber": page_number,
                "bbox": list(region.bbox),
                "layoutType": region.layout_type,
                "sectionHeading": page_heading,
                "detectionConfidence": round(region.detection_confidence, 4),
                "ocrConfidence": 0.0,
                "classificationConfidence": 0.0,
                "adCategory": "ocr_error",
                "reviewStatus": "review_required",
                "isDuplicate": False,
                "duplicateOf": None,
                "duplicateRegionIds": [],
                "ambiguousOverlap": False,
                "multiAdAmbiguous": False,
                "hasValidContact": False,
                "titleValidationResult": "not_applicable",
                "contactValidationResult": "missing",
                "publicationEligible": False,
                "publicationExclusionReasons": ["ocr_error"],
                "positiveEvidence": [],
                "negativeEvidence": [err_msg],
                "ocrPreview": "",
                "fullOcrText": "",
                "extractedJobs": [],
            })
            result.review_required += 1
            continue

        if box_ocr.word_count < 4:
            continue

        sub_texts, multi_ambiguous = split_multi_ad_text(box_ocr.text)
        is_split = len(sub_texts) > 1
        img_hash = compute_dhash(crop)
        for sub_i, sub_text in enumerate(sub_texts, start=1):
            rid = base_region_id if not is_split else f"{base_region_id}-s{sub_i}"
            split_status = "split_child" if is_split else ("split_ambiguous" if multi_ambiguous else "single")
            raw_page_items.append({
                "regionId": rid,
                "parentRegionId": base_region_id,
                "childRegionId": rid if is_split else None,
                "isSplitChild": is_split,
                "bboxSource": "inherited_from_parent" if is_split else "physical",
                "splitStatus": split_status,
                "sourceImage": source_image_name,
                "editionDate": publication_date,
                "pageNumber": page_number,
                "bbox": list(region.bbox),
                "layoutType": region.layout_type,
                "detectionConfidence": round(region.detection_confidence, 4),
                "ocrConfidence": round(box_ocr.confidence, 4),
                "ocrText": sub_text,
                "multiAdAmbiguous": multi_ambiguous,
                "imageHash": img_hash,
            })

    deduped_items, dup_pairs = deduplicate_same_page_regions(raw_page_items)
    result.duplicate_pairs.extend(dup_pairs)

    seen_parents: set[str] = set()
    for c in result.candidates:
        seen_parents.add(c.get("parentRegionId", c["regionId"]))

    for item in deduped_items:
        seen_parents.add(item.get("parentRegionId", item["regionId"]))
        cleaned = clean_ocr_text(item["ocrText"])
        ad_heading = detect_job_section_heading(cleaned) or page_heading
        clf = classify_advertisement(
            cleaned,
            section_heading=ad_heading,
            classification_threshold=cfg.min_classification_confidence,
        )

        review_status = clf.review_status
        neg_ev = list(clf.negative_evidence)
        if (
            review_status == "confirmed"
            and (
                item["detectionConfidence"] < cfg.min_detection_confidence
                or clf.confidence < cfg.min_classification_confidence
            )
        ):
            review_status = "review_required"
            neg_ev.append("Below confidence threshold")

        if item.get("ambiguousOverlap") and review_status == "confirmed":
            review_status = "review_required"
            neg_ev.append("Ambiguous same-page region overlap")

        if item.get("multiAdAmbiguous") and review_status == "confirmed":
            review_status = "review_required"
            neg_ev.append("Multiple advertisements detected without reliable split boundary")

        ad_id = f"ad-{item['regionId']}"
        crop_rel = None
        thumb_rel = None
        if save_crops and crops_dir and cfg.redistribution_mode == "crops_if_permitted" and review_status != "excluded" and not item.get("isDuplicate"):
            crop_file = crops_dir / f"{ad_id}.jpg"
            thumb_file = crops_dir / f"{ad_id}_thumb.jpg"
            item["imageHash"] = crop_and_save_ad(img, tuple(item["bbox"]), crop_file, thumb_file)
            crop_rel = f"crops/{publication_date}/{crop_file.name}"
            thumb_rel = f"crops/{publication_date}/{thumb_file.name}"

        ad = AdBlock(
            ad_id=ad_id,
            page_number=page_number,
            source_url=source_url,
            section_heading=ad_heading,
            raw_text=item["ocrText"],
            ocr_confidence=item["ocrConfidence"],
            bbox=tuple(item["bbox"]),
            crop_path=crop_rel,
            thumbnail_path=thumb_rel,
            image_hash=item.get("imageHash"),
            ad_category=clf.ad_category,
            detection_confidence=item["detectionConfidence"],
            classification_confidence=clf.confidence,
            review_status=review_status,
            classification_reasons=clf.reasons,
        )

        pub_exclusions: List[str] = []
        if item.get("isDuplicate"):
            pub_exclusions.append("duplicate_region")
        if item.get("ambiguousOverlap"):
            pub_exclusions.append("ambiguous_overlap")
        if item.get("multiAdAmbiguous"):
            pub_exclusions.append("multi_ad_ambiguous")

        contact_info = validate_contacts(
            cleaned, extract_phones(cleaned), extract_emails(cleaned)
        )

        vacancies: List[JobVacancy] = []
        job_summaries: List[Dict[str, Any]] = []
        if clf.is_job or review_status in {"confirmed", "review_required"}:
            vacancies = extract_jobs_from_ad(ad, publication_date, cfg.low_confidence_threshold)
            for v in vacancies:
                title_ok = is_reliable_title(v.title)
                if not title_ok and review_status == "confirmed":
                    review_status = "review_required"
                    neg_ev.append(f"Unreliable job title: {v.title!r}")
                if not title_ok and "unreliable_job_title" not in pub_exclusions:
                    pub_exclusions.append("unreliable_job_title")
                job_summaries.append({
                    "id": v.id,
                    "title": v.title,
                    "titleReliable": title_ok,
                    "company": v.company,
                    "location": v.location,
                    "contactPhone": v.contact_phone,
                    "contactEmail": v.contact_email,
                    "salary": v.salary,
                    "extractionConfidence": round(v.extraction_confidence, 4),
                })

        ad.review_status = review_status
        for v in vacancies:
            v.review_status = review_status

        if review_status != "confirmed":
            pub_exclusions.append(f"status_{review_status}")
        elif not contact_info["hasValidContact"] and contact_info["contactExclusionReason"]:
            pub_exclusions.append(contact_info["contactExclusionReason"])

        pub_exclusions = list(dict.fromkeys(pub_exclusions))
        publication_eligible = (
            review_status == "confirmed"
            and not item.get("isDuplicate")
            and not item.get("ambiguousOverlap")
            and not item.get("multiAdAmbiguous")
            and contact_info["hasValidContact"]
            and any(j["titleReliable"] for j in job_summaries)
        )

        if item.get("ambiguousOverlap"):
            result.ambiguous_overlaps += 1

        if item.get("isDuplicate"):
            result.duplicates_suppressed += 1
        elif review_status == "excluded":
            result.excluded_non_jobs += 1
        elif review_status == "review_required":
            result.review_required += 1
            result.ads.append(ad)
        elif review_status == "confirmed":
            result.confirmed_ads += 1
            result.ads.append(ad)
            if publication_eligible:
                eligible_vacancies = [
                    v for v, js in zip(vacancies, job_summaries) if js["titleReliable"]
                ]
                if eligible_vacancies:
                    ad.extraction_confidence = sum(
                        j.extraction_confidence for j in eligible_vacancies
                    ) / len(eligible_vacancies)
                    result.jobs.extend(eligible_vacancies)
                    result.publishable_jobs += len(eligible_vacancies)

        contact_val_result = (
            "valid"
            if contact_info["hasValidContact"]
            else ("invalid" if contact_info["contactExclusionReason"] == "invalid_contact_information" else "missing")
        )
        title_val_result = (
            "not_applicable"
            if not job_summaries
            else ("valid" if any(j["titleReliable"] for j in job_summaries) else "unreliable")
        )

        result.candidates.append({
            "regionId": item["regionId"],
            "parentRegionId": item.get("parentRegionId", item["regionId"]),
            "childRegionId": item.get("childRegionId"),
            "isSplitChild": bool(item.get("isSplitChild", False)),
            "bboxSource": item.get("bboxSource", "physical"),
            "splitStatus": item.get("splitStatus", "single"),
            "sourceImage": source_image_name,
            "editionDate": publication_date,
            "pageNumber": page_number,
            "bbox": item["bbox"],
            "layoutType": item["layoutType"],
            "sectionHeading": ad_heading,
            "detectionConfidence": item["detectionConfidence"],
            "ocrConfidence": item["ocrConfidence"],
            "classificationConfidence": round(clf.confidence, 4),
            "adCategory": clf.ad_category,
            "reviewStatus": review_status,
            "isDuplicate": bool(item.get("isDuplicate")),
            "duplicateOf": item.get("duplicateOf"),
            "duplicateRegionIds": item.get("duplicateRegionIds", []),
            "ambiguousOverlap": bool(item.get("ambiguousOverlap")),
            "multiAdAmbiguous": bool(item.get("multiAdAmbiguous")),
            "hasValidContact": contact_info["hasValidContact"],
            "titleValidationResult": title_val_result,
            "contactValidationResult": contact_val_result,
            "publicationEligible": publication_eligible,
            "publicationExclusionReasons": pub_exclusions,
            "positiveEvidence": clf.positive_evidence,
            "negativeEvidence": neg_ev,
            "ocrPreview": cleaned[:MAX_OCR_PREVIEW_CHARS],
            "fullOcrText": cleaned,
            "extractedJobs": job_summaries,
        })

    result.original_detected_regions = len(seen_parents)
    result.additional_split_regions = max(0, len(result.candidates) - result.original_detected_regions)
    return result
